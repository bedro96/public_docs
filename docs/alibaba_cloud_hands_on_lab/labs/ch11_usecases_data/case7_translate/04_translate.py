"""Case 7 entry point: translate and localize customer tickets. Run: python 04_translate.py [--limit 6] [--concurrency 3]"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_embeddings

sys.path.insert(0, str(Path(__file__).parent))
from tl_batch import cost_report, run_batch
from tl_pipeline import build_graph

TICKETS = Path(__file__).resolve().parents[2] / "data" / "ch11" / "tickets.jsonl"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=6, help="how many of the 30 sample tickets to process")
    parser.add_argument("--concurrency", type=int, default=3)
    args = parser.parse_args()
    try:
        app = build_graph(get_chat_model("chat", temperature=0.2), get_chat_model("cheap", temperature=0.0), get_embeddings())
    except MissingApiKeyError as exc:
        print(exc)
        return
    tickets = [json.loads(line) for line in TICKETS.read_text(encoding="utf-8").splitlines()][: args.limit]
    results = asyncio.run(run_batch(app, tickets, args.concurrency))
    for r in results:
        print(f"{r['id']} {r.get('lang', '?')} {r['status']:<12} {r.get('metrics', {}).get('similarity', '-')} {r.get('notes', [])}")
    print(json.dumps(cost_report(results), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
