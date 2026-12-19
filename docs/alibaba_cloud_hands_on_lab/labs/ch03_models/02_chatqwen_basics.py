"""ChatQwen basics: invoke, role messages, stream, async and batch with a concurrency limit."""
from __future__ import annotations

import asyncio
from collections.abc import Iterator

from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

# The register (honorific level) must be stated explicitly; the model will not guess it for you.
PERSONA = (
    "당신은 '한빛전자' 고객센터 상담원입니다. 반드시 존댓말(합니다체)로 답하고, 반말과 이모티콘은 쓰지 않습니다. "
    "답변은 세 문장 이내로 간결하게 합니다."
)


def build_history(question: str) -> list[BaseMessage]:
    """system -> human -> ai -> human: the model is stateless, so past turns are replayed on every call."""
    return [
        SystemMessage(PERSONA),
        HumanMessage("노트북 보증 기간이 어떻게 되나요?"),
        AIMessage("구매일로부터 1년입니다. 배터리는 6개월 보증이 적용됩니다."),
        HumanMessage(question),
    ]


def ask(llm, question: str) -> AIMessage:
    return llm.invoke(build_history(question))


def stream_answer(llm, question: str) -> Iterator[str]:
    for chunk in llm.stream(build_history(question)):
        if chunk.content:
            yield chunk.content


def stream_with_usage(llm, question: str) -> tuple[str, dict | None]:
    """Chunks add up with `+`. The usage sits on one empty chunk of its own (not necessarily the last), so summing is the easy way to read it."""
    total: AIMessageChunk | None = None
    for chunk in llm.stream(build_history(question)):
        total = chunk if total is None else total + chunk
    assert total is not None
    return total.content, total.usage_metadata


async def ask_many(llm, questions: list[str]) -> list[str]:
    """Async: the event loop overlaps the waiting time of independent calls."""
    replies = await asyncio.gather(*(llm.ainvoke(build_history(q)) for q in questions))
    return [r.content for r in replies]


async def astream_answer(llm, question: str) -> str:
    return "".join([c.content async for c in llm.astream(build_history(question))])


def translate_batch(llm, texts: list[str], max_concurrency: int = 2) -> list[str]:
    """batch() runs in a thread pool; max_concurrency keeps you below the account's RPM/TPM limits."""
    prompts = [[SystemMessage("다음 한국어 문장을 영어로 번역하세요. 번역문만 출력합니다."), HumanMessage(t)] for t in texts]
    return [m.content for m in llm.batch(prompts, config={"max_concurrency": max_concurrency})]


def main() -> None:
    try:
        llm = get_chat_model("chat")
    except MissingApiKeyError as e:
        print(e)
        return
    print("invoke :", ask(llm, "그럼 수리 기간은 보통 얼마나 걸리나요?").content)
    print("stream :", end=" ")
    for piece in stream_answer(llm, "택배로 보내도 되나요?"):
        print(piece, end="", flush=True)
    _, usage = stream_with_usage(llm, "택배로 보내도 되나요?")
    print(f"\nusage  : {usage}")
    print("async  :", asyncio.run(ask_many(llm, ["영업시간이 어떻게 되나요?", "주말에도 문의할 수 있나요?"])))
    print("astream:", asyncio.run(astream_answer(llm, "방문 수리도 가능한가요?")))
    print("batch  :", translate_batch(llm, ["안녕하세요.", "감사합니다.", "내일 뵙겠습니다."]))


if __name__ == "__main__":
    main()
