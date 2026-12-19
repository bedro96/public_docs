"""Shared helper for chapter 09 (not a lab script): per-node / per-model token and cost accounting from LangChain callbacks."""
import threading
from dataclasses import dataclass

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage
from qwenlab.fakes import ScriptedChatModel

# USD per 1M tokens (input, output). Source: Model Studio pricing as collected in research/R2_facts.json, checked 2026-12-19.
# Thinking tokens are billed as output tokens, so `output_tokens` already includes them.
PRICES = {
    "qwen4-max": (1.5, 4.5),
    "qwen3.7-plus": (0.4, 1.6),
    "qwen3.8-flash": (0.15, 0.47),
    "qwen3.7-flash": (0.03, 0.13),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price_in, price_out = PRICES.get(model, (0.0, 0.0))
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


@dataclass
class Row:
    node: str
    model: str
    input_tokens: int
    output_tokens: int

    @property
    def cost(self) -> float:
        return cost_usd(self.model, self.input_tokens, self.output_tokens)


class UsageTrace(BaseCallbackHandler):
    """Pass it as `config={"callbacks": [trace]}`. LangGraph puts the node name into the callback metadata
    (`langgraph_node`) and ChatQwen reports its model id as `ls_model_name`, so no node needs to know about tracing."""

    def __init__(self) -> None:
        self.rows: list[Row] = []
        self._pending: dict = {}
        self._lock = threading.Lock()  # parallel branches call back from worker threads

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kwargs):
        meta = metadata or {}
        with self._lock:
            # a nested agent's own graph reports its inner node name ("model"), so an explicit `agent` tag wins
            self._pending[run_id] = (meta.get("agent") or meta.get("langgraph_node", "-"), meta.get("ls_model_name", "?"))

    def on_llm_end(self, response, *, run_id, **kwargs):
        usage = getattr(response.generations[0][0].message, "usage_metadata", None) or {}
        with self._lock:
            node, model = self._pending.pop(run_id, ("-", "?"))
            self.rows.append(Row(node, model, usage.get("input_tokens", 0), usage.get("output_tokens", 0)))

    @property
    def total_cost(self) -> float:
        with self._lock:
            return sum(r.cost for r in self.rows)

    def by_node(self) -> dict[str, float]:
        out: dict[str, float] = {}
        with self._lock:
            for r in self.rows:
                out[r.node] = out.get(r.node, 0.0) + r.cost
        return out

    def table(self) -> str:
        lines = [f"{'node':<14}{'model':<16}{'in':>7}{'out':>7}{'USD':>12}"]
        with self._lock:
            rows = list(self.rows)
        lines += [f"{r.node:<14}{r.model:<16}{r.input_tokens:>7}{r.output_tokens:>7}{r.cost:>12.6f}" for r in rows]
        lines.append(f"{'total':<37}{sum(r.cost for r in rows):>19.6f}")
        return "\n".join(lines)


class NamedScripted(ScriptedChatModel):
    """A scripted model that reports a model id, like ChatQwen does, so the trace table has something to show."""

    model_name: str = "scripted"


def scripted_as(model_name: str, responses: list, **kwargs) -> NamedScripted:
    return NamedScripted(model_name=model_name, responses=responses, **kwargs)


def with_usage(content: str | AIMessage, input_tokens: int, output_tokens: int) -> AIMessage:
    msg = AIMessage(content=content) if isinstance(content, str) else content
    return msg.model_copy(update={"usage_metadata": {"input_tokens": input_tokens, "output_tokens": output_tokens, "total_tokens": input_tokens + output_tokens}})
