"""Case 6 entry point: receipts -> OCR -> policy -> human approval -> report. Run: python 03_receipts.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model

sys.path.insert(0, str(Path(__file__).parent))
from rc_extract import Receipt
from rc_graph import build_graph
from rc_policy import Rules

DATA = Path(__file__).resolve().parents[2] / "data" / "ch11" / "receipts"


def ask_human(items: list[dict]) -> dict:
    """Terminal stand-in for an approval UI. Without a terminal the safe default is to reject."""
    decisions = {}
    for it in items:
        print(f"\n[검토 요청] {it['claim_id']} {it['employee']} {it['merchant']} {it['date']} {it['total']:,}원")
        print("  - " + "\n  - ".join(it["violations"]))
        yes = sys.stdin.isatty() and input("  승인하시겠습니까? (y/N) ").strip().lower() == "y"
        decisions[it["claim_id"]] = {"approve": yes, "reason": "담당자 승인" if yes else "반려(자동: 입력 없음)" if not sys.stdin.isatty() else "담당자 반려"}
    return decisions


def main() -> None:
    try:
        ocr_llm = get_chat_model("ocr", temperature=0.0)               # qwen-vl-ocr
        extractor = get_structured_model(Receipt, "cheap")              # qwen3.8-flash
    except MissingApiKeyError as exc:
        print(exc)
        return
    app = build_graph(ocr_llm, extractor, DATA, Rules(), InMemorySaver())
    cfg = {"configurable": {"thread_id": "expense-2026-12-w2"}}
    result = app.invoke({"claims": json.loads((DATA / "claims.json").read_text(encoding="utf-8"))}, cfg)
    if "__interrupt__" in result:
        result = app.invoke(Command(resume=ask_human(result["__interrupt__"][0].value["items"])), cfg)
    for row in result["report"]["rows"]:
        print(f"{row['claim_id']} {row['status']:<18} {row['total']:>9,}원 {row['merchant']} {row['codes']} {row['note']}")
    print(f"승인 합계 {result['report']['approved_total']:,}원 · OCR {result['report']['ocr_calls']}회 · 추정 OCR 비용 ${result['report']['est_ocr_cost_usd']}")


if __name__ == "__main__":
    main()
