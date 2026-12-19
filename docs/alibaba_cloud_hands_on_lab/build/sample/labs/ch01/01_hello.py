"""Hello Qwen: the smallest LangChain call (sample file for the build system, not real lab code)."""
from __future__ import annotations

import os
from dataclasses import dataclass

from langchain_openai import ChatOpenAI

BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"  # Singapore region


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str = "qwen-plus"
    temperature: float = 0.0


def load_settings() -> Settings:
    # 키는 코드에 쓰지 않고 환경변수에서만 읽는다.
    key = os.environ.get("DASHSCOPE_API_KEY", "")
    if not key:
        raise SystemExit("DASHSCOPE_API_KEY 환경변수를 먼저 설정하세요.")
    return Settings(api_key=key)


def make_llm(cfg: Settings) -> ChatOpenAI:
    return ChatOpenAI(model=cfg.model, base_url=BASE_URL, api_key=cfg.api_key, temperature=cfg.temperature)


def ask(llm, question: str) -> str:
    reply = llm.invoke([("system", "한국어로 짧게 답하세요."), ("human", question)])
    return f"{reply.content}".strip()


async def stream(llm, question: str) -> None:
    async for chunk in llm.astream(question):
        print(chunk.content, end="", flush=True)


def main() -> None:
    llm = make_llm(load_settings())
    print(ask(llm, "Qwen 이 뭐예요?"))


if __name__ == "__main__":
    main()
