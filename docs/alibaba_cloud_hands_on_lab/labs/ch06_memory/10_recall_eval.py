"""Chapter 06, step 9: a small offline recall evaluation over labs/data/ch06/recall_cases.jsonl (fictional users).

With FakeEmbeddings this measures the harness and plain word overlap, NOT the quality of Qwen embeddings.
"""
from __future__ import annotations

import json
from pathlib import Path

from langchain_core.embeddings import Embeddings

from memory_core import Fact, make_store, recall, upsert_fact
from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.fakes import FakeEmbeddings
from qwenlab.models import get_embeddings

DATA = Path(__file__).resolve().parents[1] / "data" / "ch06" / "recall_cases.jsonl"


def load_cases(path: Path = DATA) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_store(cases: list[dict], embed: Embeddings, dims: int):
    store = make_store(embed, dims)
    for case in cases:
        for f in case["facts"]:
            upsert_fact(store, case["user"], Fact(text=f["text"], key=f["key"], confidence=0.95))
    return store


def evaluate(store, cases: list[dict], *, k: int = 3, search=None) -> dict:
    """hit@1 / hit@k: the expected key is first / among the first k results. leaks: results that belong to another user."""
    owner = {f["text"]: c["user"] for c in cases for f in c["facts"]}
    search = search or (lambda user, q: recall(store, user, q, limit=k))
    n = hit1 = hitk = leaks = 0
    for case in cases:
        for item in case["questions"]:
            found = search(case["user"], item["q"])
            keys = [r.key for r in found if r.namespace == ("memories", case["user"])]
            n += 1
            hit1 += keys[:1] == [item["expect"]]
            hitk += item["expect"] in keys[:k]
            leaks += sum(owner[r.value["text"]] != case["user"] for r in found)
    return {"questions": n, "hit@1": hit1, f"hit@{k}": hitk, "leaks": leaks}


def main() -> None:
    cases = load_cases()
    fake = FakeEmbeddings(256)
    print("FakeEmbeddings(단어 겹침 기준선):", evaluate(build_store(cases, fake, 256), cases))
    try:
        embed, dims = get_embeddings(), load_settings().embed_dimensions
    except MissingApiKeyError:
        print("API 키가 없어 Qwen 임베딩 평가는 건너뜁니다 (no key: skipping the real-embedding run).")
        return
    print("text-embedding-v4:", evaluate(build_store(cases, embed, dims), cases))


if __name__ == "__main__":
    main()
