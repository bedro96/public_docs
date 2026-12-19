"""Generation parameters: temperature, top_p, top_k, max_tokens, seed, stop, and how to notice a truncated answer."""
from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

# Starting points from the model docs (research/R2_facts.json): non-thinking T=0.7 / top_p=0.8 / top_k=20.
PRESETS: dict[str, dict[str, Any]] = {
    "정확·재현": {"temperature": 0.0, "seed": 42},
    "기본": {"temperature": 0.7},
    "다양한 표현": {"temperature": None, "top_p": 0.95, "extra_body": {"top_k": 20}},
    "짧게": {"temperature": 0.3, "max_tokens": 60},
    "한 줄만": {"temperature": 0.3, "stop": ["\n"]},
}


def sampling_kwargs(temperature: float | None = None, top_p: float | None = None) -> dict[str, float | None]:
    """The docs advise setting temperature OR top_p. get_chat_model always sends a temperature, so None disables it."""
    if temperature is not None and top_p is not None:
        raise ValueError("temperature 와 top_p 는 둘 중 하나만 조정하세요 (set one of them, not both).")
    return {"temperature": temperature, "top_p": top_p} if top_p is not None else {"temperature": temperature}


def make_model(preset: str, **overrides: Any):
    return get_chat_model("chat", **{**PRESETS[preset], **overrides})


def is_truncated(msg: AIMessage) -> bool:
    return msg.response_metadata.get("finish_reason") == "length"


def ask_until_complete(llm, prompt: str, first_limit: int = 60, factor: int = 4, attempts: int = 2) -> AIMessage:
    """max_tokens cuts the answer mid-sentence and still returns 200. Check finish_reason, then retry with more room."""
    limit = first_limit
    for _ in range(attempts):
        msg = llm.invoke(prompt, max_tokens=limit)  # per-call kwargs override the constructor value
        if not is_truncated(msg):
            return msg
        limit *= factor
    return msg


def main() -> None:
    prompt = "한국의 사계절을 각각 한 문장으로 설명해 주세요."
    try:
        for name in PRESETS:
            msg = make_model(name).invoke(prompt)
            print(f"[{name}] finish={msg.response_metadata.get('finish_reason')} → {msg.content!r}")
        print("[top_p]", make_model("기본", **sampling_kwargs(top_p=0.9)).invoke(prompt).content)
        print("[재시도]", ask_until_complete(make_model("기본"), prompt).content)
    except MissingApiKeyError as e:
        print(e)


if __name__ == "__main__":
    main()
