"""Step 13 - production notes you can run offline: incremental re-indexing by content hash, document-level access control, PII masking.

Uses qwenlab's FakeEmbeddings (counting how many chunks get embedded), so no key is needed. The indexing logic lives in index_sync.py.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chunking import split_documents  # noqa: E402
from common import DATA_DIR, estimate_tokens  # noqa: E402
from index_sync import RagIndex  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from loaders import load_documents  # noqa: E402
from qwenlab.fakes import FakeEmbeddings  # noqa: E402

PII = [(re.compile(r"\b\d{6}-[1-4]\d{6}\b"), "[주민번호]"), (re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b"), "[전화번호]"),
       (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[이메일]")]


class CountingEmbeddings(FakeEmbeddings):
    texts_embedded: int = 0

    def embed_documents(self, texts):
        self.texts_embedded += len(texts)
        return super().embed_documents(texts)


def mask_pii(text: str) -> str:
    for pattern, label in PII:
        text = pattern.sub(label, text)
    return text


def sources(hits: list[Document]) -> list[str]:
    return [h.metadata["source"] for h in hits]


def main() -> None:
    emb = CountingEmbeddings(dim=256)
    chunks = split_documents(load_documents(DATA_DIR), 400, 60)
    index = RagIndex(emb)
    index.sync(chunks)
    print(f"1) 첫 색인: {emb.texts_embedded}개 임베딩 (청크 {len(chunks)}개)")

    edited = [Document(page_content=c.page_content.replace("7영업일", "5영업일"), metadata=c.metadata) if c.metadata["source"].startswith("02") else c
              for c in chunks if not c.metadata["source"].startswith("09")]  # 02 edited, 09 deleted
    before = emb.texts_embedded
    plan = index.sync(edited)
    print(f"2) 02 수정 + 09 삭제 후: add={len(plan['add'])} update={len(plan['update'])} delete={len(plan['delete'])}, 새로 임베딩한 청크 {emb.texts_embedded - before}개")
    print(f"   전체를 다시 색인했다면 {len(edited)}개 / 토큰 ~{estimate_tokens(sum(len(c.page_content) for c in edited)):,}")

    question = "인사평가 등급별 비율은 어떻게 되나요?"
    for roles in ({"all"}, {"all", "manager"}):
        print(f"3) 권한 {sorted(roles)} -> 벡터 {sources(index.search(question, roles)['vector'])}")
    print("   같은 권한 ['all'] 의 BM25 도 같은 필터:", sources(index.search(question, {"all"})["bm25"]))

    travel = "출장 숙박비 한도는 얼마인가요?"
    staff = lambda: {name: sources(hits) for name, hits in index.search(travel, {"all"}).items()}  # noqa: E731
    print("4) 02 를 관리자 전용으로 바꾸기 전, 일반 직원 검색:", staff())
    revoked = [Document(page_content=c.page_content, metadata={**c.metadata, "access": "manager"}) if c.metadata["source"].startswith("02") else c for c in edited]
    plan = index.sync(revoked)  # same text, new `access`: only the metadata changed
    print(f"   권한만 바뀐 청크 update={len(plan['update'])}개를 반영한 뒤:", staff())

    print("5) PII 마스킹:", mask_pii("담당자 김철수(010-1234-5678, kim@hanbit.example), 주민번호 900101-1234567"))


if __name__ == "__main__":
    main()
