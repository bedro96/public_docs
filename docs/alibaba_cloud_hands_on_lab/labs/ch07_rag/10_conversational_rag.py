"""Step 9 - conversational RAG: rewrite a follow-up ("그럼 반차는?") into a standalone question BEFORE retrieval.

Live with a key, or `--mock` (canned rewrite + extractive answer; it shows the data flow, not model quality).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, chat_kwargs, get_backends, load_chunks, run_main, wants_mock  # noqa: E402
from generation import build_messages  # noqa: E402
from hybrid import BM25, hybrid_search  # noqa: E402
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage  # noqa: E402
from qwenlab.models import get_chat_model  # noqa: E402

CONDENSE = ("[질문 재작성] 대화 기록을 보고 마지막 질문을 그것만 읽어도 뜻이 통하는 한 문장으로 다시 쓰세요. "
            "대명사·생략된 주어를 채우고, 새 정보는 추가하지 말고, 답은 하지 말고, 이미 독립적이면 그대로 두세요. 질문 문장만 출력하세요.")


def condense_question(llm, history: list[BaseMessage], question: str, max_turns: int = 3) -> str:
    """No history -> no LLM call (saves a round trip). Only the last few turns are sent: long history hurts the rewrite."""
    if not history:
        return question
    recent = history[-2 * max_turns:]
    return llm.invoke([SystemMessage(CONDENSE), *recent, HumanMessage(f"마지막 질문: {question}")]).content.strip()


def chat_turn(llm, search, history: list[BaseMessage], question: str) -> tuple[str, str, list[BaseMessage]]:
    """Returns (standalone question, answer, new history). Keep the user's ORIGINAL words in the history, not the rewrite."""
    standalone = condense_question(llm, history, question)
    docs = search(standalone)
    answer = llm.invoke(build_messages(standalone, docs, history=None)).content
    return standalone, answer, [*history, HumanMessage(question), AIMessage(answer)]


def mock_model(body: dict) -> dict:
    system = body["messages"][0]["content"]
    if "[질문 재작성]" in system:
        return {"content": "연차휴가를 반차(4시간) 단위로 사용할 수 있나요?"}
    return {"content": "[mock] 반차는 연 최대 10회까지 사용할 수 있습니다. [01_취업규칙_휴가.md §제3조]"}


def main() -> None:
    mock = wants_mock()
    backends = get_backends(mock)
    chunks = load_chunks()
    store, bm25 = build_store(backends.embeddings, chunks), BM25(chunks)
    search = lambda q: hybrid_search(store, bm25, q, k=4)  # noqa: E731
    kwargs, fake = chat_kwargs(mock, mock_model)
    llm = get_chat_model("chat", temperature=0.0, **kwargs)

    history: list[BaseMessage] = [HumanMessage("연차휴가는 며칠 전에 신청하나요?"),
                                  AIMessage("사용 희망일 3영업일 전까지 사내 포털에서 신청합니다. [01_취업규칙_휴가.md §제3조]")]
    follow_up = "그럼 반차는 1년에 몇 번까지 쓸 수 있어요?"
    standalone, answer, history = chat_turn(llm, search, history, follow_up)
    print(f"후속 질문 : {follow_up}\n재작성    : {standalone}\n답변      : {answer}\n기록 길이 : {len(history)} 메시지")
    plain = [d.metadata["chunk_id"] for d in search(follow_up)]
    print(f"\n재작성 없이 검색하면: {plain}\n재작성 후 검색하면 : {[d.metadata['chunk_id'] for d in search(standalone)]}")
    if fake:
        print(f"LLM 호출 {len(fake.chat_bodies())}번 (재작성 1 + 답변 1)")


if __name__ == "__main__":
    run_main(main)
