"""Chapter 12 · 01 — record tokens and USD per call / model / graph node, and stop a runaway agent at a budget."""
from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, MessagesState, StateGraph

PRICES = json.loads((Path(__file__).resolve().parents[1] / "data/ch12/prices.json").read_text("utf-8"))


class BudgetExceeded(RuntimeError):
    def __init__(self, spent: float, budget: float, reserved: float = 0.0, requested: float = 0.0):
        super().__init__(f"budget ${budget:.6f} exceeded (spent ${spent:.6f}, in flight ${reserved:.6f}, this call needs up to ${requested:.6f})")
        self.spent, self.budget, self.reserved, self.requested = spent, budget, reserved, requested


def price_row(model: str, input_tokens: int) -> dict:
    """Tier = total input tokens of ONE request, upper bound inclusive (0<T<=256K, 256K<T<=1M; K = 1,000), and the whole request pays that row.
    Unknown ids get the dearest row (over-report, never free)."""
    entry = PRICES["models"].get(model)
    rows = entry["tiers"] if entry else [max((t for m in PRICES["models"].values() for t in m["tiers"]), key=lambda t: t["out"])]
    return next((t for t in rows if input_tokens <= t["max_input"]), rows[-1])


def usd(model: str, input_tokens: int, output_tokens: int, cached_tokens: int = 0) -> float:
    """List price of one request; reasoning tokens are already inside output."""
    row, cache = price_row(model, input_tokens), PRICES["cache"]
    hit = 1.0 if model in cache["ratio_unconfirmed_models"] else cache["implicit_hit"]  # ratio unknown -> no discount
    return ((input_tokens - cached_tokens + cached_tokens * hit) * row["in"] + output_tokens * row["out"]) / 1e6


@dataclass
class CallRecord:
    ts: str
    model: str
    node: str | None
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cached_tokens: int
    usd: float


def estimate_input_tokens(messages) -> int:
    """No tokenizer offline: one token per character plus a few per message. A heuristic, not a bound; the reconcile step fixes the error."""
    return sum(len(str(m.content)) + 4 for batch in messages for m in batch)


class UsageTracker(BaseCallbackHandler):
    """Reserve-then-reconcile budget. A check-then-spend guard lets N concurrent calls all pass before any of them is billed,
    so each call first books its worst-case cost (input estimate + max_tokens) under a lock and is refused if that does not fit."""
    raise_error = True  # without this LangChain logs a callback exception and carries on

    def __init__(self, budget_usd: float | None = None, ledger: Path | None = None, default_max_tokens: int = 1024):
        self.budget_usd, self.ledger, self.default_max_tokens = budget_usd, ledger, default_max_tokens
        self.records: list[CallRecord] = []
        self._open: dict = {}  # run_id -> (model, node)
        self._held: dict = {}  # run_id -> reserved USD, released when the call ends or fails
        self._lock = threading.Lock()

    @property
    def spent(self) -> float:
        return sum(r.usd for r in self.records)

    @property
    def reserved(self) -> float:
        return sum(self._held.values())

    def _reserve(self, run_id, model: str | None, messages, max_tokens: int | None) -> None:
        if self.budget_usd is None:
            return
        # an unset max_tokens means "the model may write up to its own limit"; default_max_tokens is a declared assumption, so set max_tokens on the model
        worst = usd(model or "unknown", estimate_input_tokens(messages), max_tokens or self.default_max_tokens)
        with self._lock:
            spent, held = self.spent, self.reserved
            if spent + held + worst > self.budget_usd:
                raise BudgetExceeded(spent, self.budget_usd, held, worst)
            self._held[run_id] = worst

    def _check(self) -> None:
        if self.budget_usd is not None and self.spent >= self.budget_usd:
            raise BudgetExceeded(self.spent, self.budget_usd)

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, invocation_params=None, **kwargs):
        meta = metadata or {}
        self._reserve(run_id, meta.get("ls_model_name"), messages, (invocation_params or {}).get("max_tokens") or meta.get("ls_max_tokens"))
        self._open[run_id] = (meta.get("ls_model_name"), meta.get("langgraph_node"))

    def on_llm_end(self, response, *, run_id, **kwargs):
        msg = response.generations[0][0].message
        use = getattr(msg, "usage_metadata", None) or {}
        model, node = self._open.pop(run_id, (None, None))
        model = model or msg.response_metadata.get("model_name") or "unknown"
        i, o = use.get("input_tokens", 0), use.get("output_tokens", 0)
        cached = (use.get("input_token_details") or {}).get("cache_read", 0)
        reasoning = (use.get("output_token_details") or {}).get("reasoning", 0)
        rec = CallRecord(datetime.now(timezone.utc).isoformat(timespec="seconds"), model, node, i, o, reasoning, cached, usd(model, i, o, cached))
        with self._lock:  # the hold is replaced by the real cost in one step
            self._held.pop(run_id, None)
            self.records.append(rec)
        if self.ledger:
            with self.ledger.open("a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")
        self._check()  # the call that crossed the cap is already billed; stop the loop here

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._open.pop(run_id, None)
        with self._lock:
            self._held.pop(run_id, None)  # a failed call is not recorded, so its hold goes back to the budget

    def by(self, key: str) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for r in self.records:
            row = out.setdefault(str(getattr(r, key)), dict.fromkeys(("calls", "input", "output", "reasoning", "usd"), 0))
            for name, value in (("calls", 1), ("input", r.input_tokens), ("output", r.output_tokens), ("reasoning", r.reasoning_tokens)):
                row[name] += value
            row["usd"] = round(row["usd"] + r.usd, 8)
        return out


def build_loop_graph(llm, stop_word: str = "DONE"):
    """A deliberately runaway loop: it only ends when the model says the stop word."""
    g = StateGraph(MessagesState)
    g.add_node("think", lambda state: {"messages": [llm.invoke(state["messages"])]})
    g.add_edge(START, "think")
    g.add_conditional_edges("think", lambda state: END if stop_word in str(state["messages"][-1].content) else "think", ["think", END])
    return g.compile()


def main() -> None:
    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        llm = get_chat_model("cheap", thinking=False)
    except MissingApiKeyError as exc:
        return print(exc)
    tracker = UsageTracker(budget_usd=0.0005)
    try:
        build_loop_graph(llm).invoke({"messages": [HumanMessage("1부터 숫자를 하나씩 계속 세어 주세요.")]},
                                     config={"callbacks": [tracker], "recursion_limit": 200})
    except BudgetExceeded as exc:
        print("멈춤:", exc)
    print(json.dumps(tracker.by("model"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
