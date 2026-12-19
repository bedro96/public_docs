"""Chapter 12 · 02 — daily / monthly cost report from the usage ledger, plus context-cache and batch price arithmetic."""
from __future__ import annotations

import json
from collections import defaultdict
from importlib import import_module
from pathlib import Path

usage = import_module("01_usage_tracker")
PRICES, usd, price_row = usage.PRICES, usage.usd, usage.price_row


def load_ledger(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def aggregate(records: list[dict], period: str = "day") -> dict[str, dict[str, dict[str, float]]]:
    """{'2026-12-19': {'qwen3.8-flash': {'calls': 3, 'usd': 0.0012}}}. period = day | month."""
    width = {"day": 10, "month": 7}[period]
    out: dict = defaultdict(lambda: defaultdict(lambda: {"calls": 0, "tokens": 0, "usd": 0.0}))
    for r in records:
        row = out[r["ts"][:width]][r["model"]]
        row["calls"] += 1
        row["tokens"] += r["input_tokens"] + r["output_tokens"]
        row["usd"] += r["usd"]
    return {p: dict(models) for p, models in sorted(out.items())}


def format_report(agg: dict) -> str:
    lines = ["기간        모델            호출  토큰      USD"]
    for period, models in agg.items():
        for model, row in sorted(models.items(), key=lambda kv: -kv[1]["usd"]):
            lines.append(f"{period:<11} {model:<15} {row['calls']:>4} {row['tokens']:>8}  {row['usd']:.6f}")
        lines.append(f"{period:<11} {'합계':<15} {'':>4} {'':>8}  {sum(m['usd'] for m in models.values()):.6f}")
    return "\n".join(lines)


def month_forecast(daily_usd: dict[str, float], days_in_month: int = 30) -> float:
    """Naive run-rate: mean of the days seen so far times the days in the month. A trend line is better; this is the floor."""
    return sum(daily_usd.values()) / len(daily_usd) * days_in_month


def _need_ratio(model: str) -> None:
    if model in PRICES["cache"]["ratio_unconfirmed_models"]:
        raise ValueError(f"{model}: 캐시 요율이 표준과 다르거나 리전별로 다릅니다. 가격 페이지를 확인하세요.")


def plan_costs(model: str, prefix: int, variable: int, output: int, calls: int, hit_rate: float = 1.0, creations: int = 1) -> dict[str, float]:
    """Total USD for `calls` requests that share a `prefix`-token system prompt. Documented ratios only (data/ch12/prices.json).
    The price tier follows the input size of one request (prefix + variable), so a long prompt is priced in the dearer tier."""
    _need_ratio(model)
    c = PRICES["cache"]
    if prefix + variable > PRICES["models"][model]["tiers"][-1]["max_input"]:
        raise ValueError(f"{model}: 요청 하나의 입력 {prefix + variable} 토큰이 가장 큰 구간을 넘습니다.")
    row = price_row(model, prefix + variable)
    p_in, p_out = row["in"] / 1e6, row["out"] / 1e6
    plain = calls * ((prefix + variable) * p_in + output * p_out)
    rest = calls * (variable * p_in + output * p_out)
    hits = calls - creations
    explicit = rest + prefix * p_in * (creations * c["explicit_create"] + hits * c["explicit_hit"])
    implicit = rest + prefix * p_in * (calls - (calls - 1) * hit_rate * (1 - c["implicit_hit"]))
    batch = plain * c["batch"]
    return {"plain": plain, "implicit": implicit, "explicit": explicit, "batch": batch,
            "best_single": min(explicit, implicit, batch)}  # cache and batch do not stack


def main() -> None:
    sample = Path(__file__).resolve().parents[1] / "data/ch12/ledger_sample.jsonl"
    print(format_report(aggregate(load_ledger(sample), "day")))
    plans = plan_costs("qwen3.7-plus", prefix=4000, variable=200, output=300, calls=1000)
    for name, value in plans.items():
        print(f"{name:<12} ${value:.4f}")


if __name__ == "__main__":
    main()
