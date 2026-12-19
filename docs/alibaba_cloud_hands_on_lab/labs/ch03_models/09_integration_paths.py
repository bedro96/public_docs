"""Three ways to reach Qwen from LangChain, compared on the pitfalls that matter: reasoning_content, usage, parameters.

Runs against FakeDashScope (no key, no network) unless you pass --live and have DASHSCOPE_API_KEY set.
"""
from __future__ import annotations

import sys
import warnings
from typing import Any

from langchain_openai import ChatOpenAI

from qwenlab.config import Settings, load_settings
from qwenlab.fakes import FakeDashScope
from qwenlab.models import get_chat_model

QUESTION = "17 × 23 은 얼마인가요?"


def build_paths(settings: Settings, **clients: Any) -> dict[str, Any]:
    """`clients` = http_client / http_async_client, only used to plug in the fake server."""
    key, url, model = settings.api_key or "test-key", settings.base_url, settings.model_for("chat")
    return {
        # DashScope's enable_thinking is not an OpenAI parameter: it must travel in extra_body.
        "ChatOpenAI": ChatOpenAI(model=model, api_key=key, base_url=url, extra_body={"enable_thinking": True}, streaming=True, **clients),
        "ChatOpenAI+usage": ChatOpenAI(model=model, api_key=key, base_url=url, extra_body={"enable_thinking": True}, streaming=True, stream_usage=True, **clients),
        "ChatQwen": get_chat_model("chat", thinking=True, settings=settings, **clients),
    }


def probe(llm) -> dict[str, Any]:
    """Stream once and look at what survived: the reasoning text and the token usage."""
    total = None
    for chunk in llm.stream(QUESTION):
        total = chunk if total is None else total + chunk
    return {
        "answer": total.content,
        "reasoning": bool(total.additional_kwargs.get("reasoning_content")),
        "usage": total.usage_metadata is not None,
    }


def wrong_kwarg_error(settings: Settings, **clients: Any) -> str:
    """The very common mistake: handing a DashScope option to ChatOpenAI as if it were its own field."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # ChatOpenAI also warns that the kwarg was moved to model_kwargs
            llm = ChatOpenAI(model=settings.model_for("chat"), api_key=settings.api_key or "test-key", base_url=settings.base_url, enable_thinking=True, **clients)
            llm.invoke(QUESTION)
    except TypeError as exc:  # the unknown kwarg is forwarded to openai's create(), which rejects it only at call time
        return str(exc)
    return "no error"


def tongyi_facts() -> dict[str, Any]:
    """ChatTongyi (langchain-community) talks to the native DashScope SDK. Facts read from the class, no network."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # langchain-community announces its sunset on import
        from langchain_community.chat_models import ChatTongyi

    fields = ChatTongyi.model_fields
    return {
        "has_base_url": "base_url" in fields,
        "has_temperature": "temperature" in fields,
        "default_top_p": fields["top_p"].default,
        "default_streaming": fields["streaming"].default,
    }


def compare(settings: Settings, **clients: Any) -> list[tuple[str, dict[str, Any]]]:
    return [(name, probe(llm)) for name, llm in build_paths(settings, **clients).items()]


def main() -> None:
    live = "--live" in sys.argv
    if live:
        settings, clients, fake = load_settings(), {}, None
        settings.require_api_key()
    else:
        fake = FakeDashScope(responder=lambda b: {"content": "391 입니다.", "reasoning": "17x23=391"} if b.get("enable_thinking") else {"content": "391"})
        c, ac = fake.clients()
        settings, clients = load_settings({"DASHSCOPE_API_KEY": "test-key"}), {"http_client": c, "http_async_client": ac}
        print("(FakeDashScope 로 비교합니다. 실제 서버로 보려면 --live)")
    for name, result in compare(settings, **clients):
        print(f"{name:<18} reasoning_content={result['reasoning']!s:<5} usage_metadata={result['usage']}")
    print("ChatOpenAI(enable_thinking=True) →", wrong_kwarg_error(settings, **clients)[:90])
    print("ChatTongyi →", tongyi_facts())


if __name__ == "__main__":
    main()
