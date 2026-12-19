"""Case 4 entry point: ask questions about a fictional retail DB in Korean. Run: python 01_text2sql.py [--sql-model chat|coder]"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model

sys.path.insert(0, str(Path(__file__).parent))
from t2s_agent import SqlDraft, build_graph
from t2s_db import build_retail_db, describe_schema
from t2s_guard import Policy

POLICY = Policy(tables=frozenset({"stores", "products", "customers", "orders"}), pii={"customers": frozenset({"phone"})})
QUESTIONS = ["지난달 완료된 주문의 총 매출은?", "카테고리별 매출 합계를 큰 순서로 알려줘", "고객 전화번호 목록을 보여줘"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql-model", choices=["chat", "coder"], default="chat")
    args = parser.parse_args()
    try:
        sql_writer = get_structured_model(SqlDraft, args.sql_model)   # qwen3.7-plus or qwen3-coder-flash
        answer_llm = get_chat_model("cheap")                            # answer text only needs the table: the cheap model is enough
    except MissingApiKeyError as exc:
        print(exc)
        return
    with tempfile.TemporaryDirectory() as tmp:
        db = build_retail_db(Path(tmp) / "retail.db")
        app = build_graph(sql_writer, answer_llm, db, POLICY, describe_schema(db, POLICY.pii), today=date(2026, 12, 19))
        for question in QUESTIONS:
            out = app.invoke({"question": question})
            print(f"\nQ. {question}\n{out['report']}")
            if "chart" in out:
                print("차트 스펙:", json.dumps(out["chart"], ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
