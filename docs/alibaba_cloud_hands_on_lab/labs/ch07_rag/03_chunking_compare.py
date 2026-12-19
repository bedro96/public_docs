"""Step 3 - chunk size / overlap / heading-aware splitting, measured on the corpus. No API call.

Retrieval quality is measured with BM25 (needs no embeddings) so the comparison runs offline.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chunking import chunk_stats, split_documents  # noqa: E402
from common import DATA_DIR, load_eval, retrieval_metrics  # noqa: E402
from hybrid import BM25  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_text_splitters import RecursiveCharacterTextSplitter  # noqa: E402
from loaders import load_documents  # noqa: E402

CONFIGS = [  # (label, chunk_size, overlap, heading_aware)
    ("recursive 100/10", 100, 10, False),
    ("recursive 200/30", 200, 30, False),
    ("recursive 400/60", 400, 60, False),
    ("recursive 800/100", 800, 100, False),
    ("heading-aware 400/60", 400, 60, True),
]


def compare(docs, items) -> list[dict]:
    rows = []
    for label, size, overlap, heading in CONFIGS:
        chunks = split_documents(docs, size, overlap, heading_aware=heading)
        bm25 = BM25(chunks)
        metrics = retrieval_metrics(lambda q: bm25.search(q, k=4), items)
        top4_chars = sum(len(c.page_content) for q in items if q["answerable"] for c in bm25.search(q["question"], k=4))
        rows.append({"config": label, **chunk_stats(chunks), **metrics,
                     "avg_context_chars": round(top4_chars / sum(1 for q in items if q["answerable"]))})
    return rows


def naive_vs_korean(docs) -> dict[str, dict]:
    """PDF text often has no newlines. Default separators then cut anywhere on a space; ours cut after a sentence end."""
    flat = [Document(page_content=" ".join(d.page_content.split()), metadata=d.metadata) for d in docs]
    naive = RecursiveCharacterTextSplitter(chunk_size=150, chunk_overlap=0).split_documents(flat)
    aware = split_documents(flat, 150, 0, heading_aware=False)
    return {"default separators": chunk_stats(naive), "Korean-aware": chunk_stats(aware)}


def main() -> None:
    docs, items = load_documents(DATA_DIR), load_eval()
    print("config | chunks | mean | min | max | ends_cleanly | hit@1 | hit@4 | mrr | context chars (top 4)")
    for r in compare(docs, items):
        print(f"{r['config']} | {r['chunks']} | {r['mean']} | {r['min']} | {r['max']} | {r['ends_cleanly']} | "
              f"{r['hit@1']} | {r['hit@4']} | {r['mrr']} | {r['avg_context_chars']}")
    print()
    for name, stats in naive_vs_korean(docs).items():
        print(f"{name}: {stats}")
    sample = split_documents(docs, 400, 60)[2]
    print(f"\n청크 예시 {sample.metadata['chunk_id']} {sample.metadata['section_key']}:\n{sample.page_content}")


if __name__ == "__main__":
    main()
