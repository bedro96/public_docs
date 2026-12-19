"""Step 4 - embeddings with text-embedding-v4: the three configurations that decide whether it works at all.

Part 1 runs offline against FakeDashScope (it reproduces the 400s the real endpoint gives). Part 2 embeds with the
real model (needs DASHSCOPE_API_KEY) or, with --mock, with the fake one.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA_DIR, estimate_tokens, get_backends, run_main, wants_mock  # noqa: E402
from langchain_openai import OpenAIEmbeddings  # noqa: E402
from loaders import load_documents  # noqa: E402
from qwenlab.config import load_settings  # noqa: E402
from qwenlab.fakes import FakeDashScope  # noqa: E402
from qwenlab.models import get_embeddings  # noqa: E402

EMBED_PER_1M = 0.07  # USD, text-embedding-v4 (research/R2_facts.json)
SAMPLES = ["연차휴가는 며칠 전에 신청하나요?", "연차휴가는 사용 희망일 3영업일 전까지 신청한다.", "스마트 공기청정기 필터는 12개월마다 교체합니다."]


def try_config(name: str, **overrides) -> str:
    """Embed 23 short texts through FakeDashScope and report what happened. 23 = 10 + 10 + 3 -> three batches."""
    fake = FakeDashScope()
    client, async_client = fake.clients()
    settings = load_settings({"DASHSCOPE_API_KEY": "test-key"})
    kwargs = dict(model=settings.embed_model, api_key="test-key", base_url=settings.base_url, dimensions=1024,
                  http_client=client, http_async_client=async_client)
    try:
        if name == "good":
            emb = get_embeddings(settings, http_client=client, http_async_client=async_client)
        else:
            emb = OpenAIEmbeddings(**kwargs, **overrides)
        vectors = emb.embed_documents([f"문서 {i}" for i in range(23)])
        sizes = [len(r["json"]["input"]) for r in fake.requests]
        return f"OK  {len(vectors)}개 x {len(vectors[0])}차원, 요청 {len(sizes)}번 (배치 {sizes})"
    except Exception as exc:  # openai.BadRequestError
        return f"FAIL {type(exc).__name__}: {str(exc)[:110]}"


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5))


def main() -> None:
    print("1) 설정 3가지 (FakeDashScope, 키 불필요)")
    print("  기본값            :", try_config("default"))
    print("  ctx_length=False  :", try_config("no-ctx", check_embedding_ctx_length=False))
    print("  + chunk_size=10   :", try_config("good"), "<- qwenlab.models.get_embeddings()")

    mock = wants_mock()
    print(f"\n2) 임베딩 ({'mock: FakeDashScope' if mock else 'live: text-embedding-v4'})")
    emb = get_backends(mock).embeddings
    vectors = emb.embed_documents(SAMPLES[1:]) + [emb.embed_query(SAMPLES[0])]
    print(f"  차원 {len(vectors[0])}, 질문-문서 코사인: 연차 문장 {cosine(vectors[2], vectors[0]):.3f}, 공기청정기 문장 {cosine(vectors[2], vectors[1]):.3f}")
    tokens = estimate_tokens(sum(len(d.page_content) for d in load_documents(DATA_DIR)))
    print(f"  코퍼스 전체 색인 비용 ~ {tokens:,} 토큰 x ${EMBED_PER_1M}/1M = ${tokens * EMBED_PER_1M / 1e6:.5f}")
    print("  메모: text_type(query/document)·instruct 는 네이티브 DashScope API 전용입니다. OpenAI 호환 경로로는 보낼 수 없습니다.")


if __name__ == "__main__":
    run_main(main)
