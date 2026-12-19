"""Step 8 - grounded answers: Korean prompt, [파일명 §조항] citations, quote mode, structured citations + a code check.

Live with a key, or `--mock`: the embeddings and the model are FakeDashScope. The mock model does not read the
question, it copies the best sentence of the FIRST document in the prompt - it proves the wiring, not the answer quality.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, chat_kwargs, get_backends, load_chunks, run_main, wants_mock  # noqa: E402
from generation import Citation, GroundedAnswer, answer_question, answer_structured, build_messages, verify_citations  # noqa: E402
from hybrid import BM25, hybrid_search  # noqa: E402
from qwenlab.models import get_chat_model, get_structured_model  # noqa: E402

QUESTION = "연차휴가는 며칠 전에 신청해야 하나요?"


def first_doc(body: dict) -> tuple[str, str]:
    """(id, first sentence) of the first <문서> block in the request the mock model received."""
    user = body["messages"][-1]["content"]
    doc_id, text = re.search(r'<문서 id="([^"]+)"[^>]*>\n(.*?)\n</문서>', user, re.S).groups()
    sentence = next(s for s in re.split(r"(?<=[.!?])\s+|\n", text.split("\n", 1)[-1]) if s.strip())
    return doc_id, sentence.strip()


def mock_model(body: dict) -> dict:
    doc_id, sentence = first_doc(body)
    if body.get("tools"):  # structured output arrives as a forced tool call
        args = {"answerable": True, "answer": f"{sentence} {doc_id}", "citations": [{"doc_id": doc_id, "quote": sentence}]}
        return {"tool_calls": [{"name": body["tools"][0]["function"]["name"], "arguments": args}]}
    quote = f'\n근거 인용: {doc_id} "{sentence}"' if "근거 인용" in body["messages"][0]["content"] else ""
    return {"content": f"[mock] {sentence} {doc_id}{quote}"}


def main() -> None:
    mock = wants_mock()
    backends = get_backends(mock)
    chunks = load_chunks()
    store, bm25 = build_store(backends.embeddings, chunks), BM25(chunks)
    docs = hybrid_search(store, bm25, QUESTION, k=4)
    print("검색된 청크:", [d.metadata["chunk_id"] for d in docs])

    kwargs, fake = chat_kwargs(mock, mock_model)
    llm = get_chat_model("chat", temperature=0.0, **kwargs)
    print("\n[1] 기본 답변\n" + answer_question(llm, QUESTION, docs))
    print("\n[2] 원문 인용 모드\n" + answer_question(llm, QUESTION, docs, quote=True))

    result = answer_structured(get_structured_model(GroundedAnswer, **kwargs), QUESTION, docs)
    print("\n[3] 구조화 답변:", result.model_dump())
    print("    코드 검증:", verify_citations(result, docs) or "문제 없음")
    forged = GroundedAnswer(answerable=True, answer="연차는 30일입니다.", citations=[
        Citation(doc_id="[99_없는문서.md §제1조]", quote="연차는 30일이다."),
        Citation(doc_id="[01_취업규칙_휴가.md §제2조]", quote="연차는 30일을 줄 수 있다.")])
    print("    위조 인용 검증:", verify_citations(forged, docs))
    if fake:
        body = fake.chat_bodies()[0]
        print(f"\n요청 확인: model={body['model']} enable_thinking={body.get('enable_thinking')} messages={[m['role'] for m in body['messages']]}")
    print("프롬프트 길이(system):", len(build_messages(QUESTION, docs)[0].content), "자")


if __name__ == "__main__":
    run_main(main)
