"""Execution-accuracy evaluation: does the generated SQL return the same rows as the reference SQL?"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from t2s_guard import GuardError, Policy, run_query


def evaluate(db_path, policy: Policy, golden: list[dict], ask: Callable[[str], str | None]) -> dict:
    """`ask(question)` returns the SQL the system executed (or None if it refused/asked back)."""
    rows = []
    for item in golden:
        expected = run_query(db_path, item["reference_sql"], policy).rows
        sql = ask(item["question"])
        try:
            got = run_query(db_path, sql, policy).rows if sql else None
        except GuardError:
            got = None
        # row order only matters when the reference has ORDER BY
        same = got is not None and (got == expected if "ORDER BY" in item["reference_sql"].upper() else sorted(got, key=repr) == sorted(expected, key=repr))
        rows.append({"id": item["id"], "ok": same, "sql": sql})
    return {"accuracy": sum(r["ok"] for r in rows) / len(rows), "cases": rows}


def load_golden(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
