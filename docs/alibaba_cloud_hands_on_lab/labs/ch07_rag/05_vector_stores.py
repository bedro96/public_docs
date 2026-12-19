"""Step 5 - vector stores: InMemoryVectorStore, FAISS with save/load, and metadata filters.

Needs embeddings: live with DASHSCOPE_API_KEY, or `--mock` for FakeDashScope. The functions take any `Embeddings`.
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, get_backends, load_chunks, run_main, wants_mock  # noqa: E402
from langchain_community.vectorstores import FAISS  # noqa: E402
from langchain_core.embeddings import Embeddings  # noqa: E402

QUESTION = "정보보안 수칙에서 비밀번호는 몇 자 이상이어야 하나요?"


def show(title: str, docs) -> None:
    print(f"{title}: " + ", ".join(f"{d.metadata['source']}{'(' + d.metadata['status'] + ')' if d.metadata['source'].startswith('03') else ''}" for d in docs))


def memory_filter(embeddings: Embeddings, chunks) -> tuple[list, list]:
    """InMemoryVectorStore filter = a function on the Document, applied BEFORE scoring."""
    store = build_store(embeddings, chunks)
    return store.similarity_search(QUESTION, k=4), store.similarity_search(QUESTION, k=4, filter=lambda d: d.metadata["status"] == "현행")


def faiss_roundtrip(embeddings: Embeddings, chunks, directory: str) -> tuple[list, list]:
    """Save, reload, search again. FAISS filters are dicts and run AFTER the nearest-neighbour fetch (fetch_k)."""
    FAISS.from_documents(chunks, embeddings).save_local(directory, index_name="hanbit")
    # pickle is used for the docstore: load only files you wrote yourself.
    loaded = FAISS.load_local(directory, embeddings, index_name="hanbit", allow_dangerous_deserialization=True)
    plain = loaded.similarity_search(QUESTION, k=4)
    filtered = loaded.similarity_search(QUESTION, k=4, filter={"status": "현행"}, fetch_k=len(chunks))
    return plain, filtered


def main() -> None:
    embeddings = get_backends(wants_mock()).embeddings
    chunks = load_chunks()
    print(f"청크 {len(chunks)}개")
    plain, current_only = memory_filter(embeddings, chunks)
    show("InMemory 필터 없음 ", plain)
    show("InMemory status=현행", current_only)
    with tempfile.TemporaryDirectory() as directory:
        plain, filtered = faiss_roundtrip(embeddings, chunks, directory)
        print("FAISS 저장 파일 :", sorted(p.name for p in Path(directory).iterdir()))
        show("FAISS 불러온 뒤   ", plain)
        show("FAISS dict 필터   ", filtered)
    print("필터 전에는 폐기된 v1 이 상위에 섞이고, 필터 후에는 사라집니다. 필터는 '검색 전 제외'이지 '순위 보정'이 아닙니다.")


if __name__ == "__main__":
    run_main(main)
