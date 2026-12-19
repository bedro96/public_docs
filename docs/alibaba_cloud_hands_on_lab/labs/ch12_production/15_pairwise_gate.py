"""Chapter 12 · 15 — pairwise model comparison with position swap, and a CI regression gate that exits non-zero."""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

ev = import_module("14_eval_harness")


class PairVerdict(BaseModel):
    winner: Literal["A", "B", "tie"]
    reason: str


def pairwise(judge_llm, item: dict, answer_a: str, answer_b: str) -> str:
    """Ask twice with the answers swapped. LLM judges favour a position; a win only counts if it survives the swap."""
    def ask(first: str, second: str) -> str:
        prompt = (f"질문: {item['question']}\n기준: {item['rubric']}\n"
                  f"{ev.inject.wrap_untrusted(first, 'A', 'pair')}\n{ev.inject.wrap_untrusted(second, 'B', 'pair')}\n어느 답변이 기준에 더 잘 맞습니까?")
        return judge_llm.invoke(prompt).winner

    forward, backward = ask(answer_a, answer_b), ask(answer_b, answer_a)
    flipped = {"A": "B", "B": "A", "tie": "tie"}[backward]
    return forward if forward == flipped else "inconsistent"


def compare_models(items: list[dict], answer_a, answer_b, judge_llm) -> dict[str, int]:
    """answer_x(item) -> (text, usd). Returns {'a': wins, 'b': wins, 'tie': n, 'inconsistent': n}."""
    tally = {"a": 0, "b": 0, "tie": 0, "inconsistent": 0}
    for item in items:
        result = pairwise(judge_llm, item, answer_a(item)[0], answer_b(item)[0])
        tally[{"A": "a", "B": "b"}.get(result, result)] += 1
    return tally


@dataclass
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)


def gate(current: dict, baseline: dict, max_accuracy_drop: float = 0.05, max_cost_increase: float = 0.25) -> GateResult:
    """Fail the build when quality drops, when a previously passing item now fails, or when cost per correct answer climbs."""
    reasons = []
    if current["accuracy"] < baseline["accuracy"] - max_accuracy_drop:
        reasons.append(f"accuracy {current['accuracy']:.2f} < baseline {baseline['accuracy']:.2f} - {max_accuracy_drop}")
    if regressed := sorted(set(current["failed"]) - set(baseline["failed"])):
        reasons.append(f"newly failing items: {regressed}")
    b, c = baseline.get("cost_per_correct"), current.get("cost_per_correct")
    if b and c and c > b * (1 + max_cost_increase):
        reasons.append(f"cost per correct answer {c:.6f} > {b:.6f} x {1 + max_cost_increase:.2f}")
    return GateResult(not reasons, reasons)


def main(argv: list[str] | None = None) -> int:
    """CI use: `python 15_pairwise_gate.py BASELINE.json CURRENT.json` exits 1 on regression. No arguments: demo on the shipped samples."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) not in (0, 2):
        print("usage: python 15_pairwise_gate.py [BASELINE.json CURRENT.json]")
        return 2
    demo = not args
    data = Path(__file__).resolve().parents[1] / "data/ch12"
    base, cur = (json.loads(Path(p).read_text("utf-8")) for p in (args or [data / "baseline.json", data / "current_regressed.json"]))
    result = gate(cur, base)
    print("PASS" if result.passed else "FAIL", *result.reasons, sep="\n  ")
    return 0 if result.passed or demo else 1


if __name__ == "__main__":
    sys.exit(main())
