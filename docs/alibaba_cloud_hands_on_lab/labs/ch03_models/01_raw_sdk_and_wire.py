"""Qwen through the plain OpenAI SDK, then the same call as a raw HTTP POST (what the SDK really sends)."""
from __future__ import annotations

import json
from collections.abc import Iterator

import httpx
from openai import OpenAI

from qwenlab.config import MissingApiKeyError, Settings, load_settings

SYSTEM = "당신은 친절한 한국어 도우미입니다. 항상 존댓말(합니다체)로 답합니다."
QUESTION = "서울을 처음 방문하는 외국인 친구에게 소개할 한국 음식 세 가지를 알려 주세요."


def build_messages(question: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]


def ask_with_sdk(client: OpenAI, model: str, question: str) -> str:
    # enable_thinking is a Qwen extension, so the SDK needs it in extra_body (it is merged into the JSON body).
    resp = client.chat.completions.create(
        model=model, messages=build_messages(question), temperature=0.3, extra_body={"enable_thinking": False}
    )
    return resp.choices[0].message.content


def ask_with_httpx(client: httpx.Client, base_url: str, api_key: str, model: str, question: str) -> dict:
    """The same request without any SDK: one POST, Bearer header, JSON body. Returns the parsed JSON response."""
    body = {"model": model, "messages": build_messages(question), "temperature": 0.3, "enable_thinking": False}
    resp = client.post(f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {api_key}"}, json=body)
    resp.raise_for_status()
    return resp.json()


def iter_sse_text(client: httpx.Client, base_url: str, api_key: str, model: str, question: str) -> Iterator[str]:
    """Server-sent events by hand: 'data: {json}' lines, a blank line between events, 'data: [DONE]' at the end."""
    body = {
        "model": model, "messages": build_messages(question), "stream": True,
        "stream_options": {"include_usage": True}, "enable_thinking": False,
    }
    with client.stream("POST", f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {api_key}"}, json=body) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line.startswith("data:"):
                continue
            payload = line.removeprefix("data:").strip()
            if payload == "[DONE]":
                return
            choices = json.loads(payload)["choices"]
            if choices and (text := choices[0]["delta"].get("content")):  # the last chunk has choices == []
                yield text


def main() -> None:
    try:
        s: Settings = load_settings()
        key = s.require_api_key()
    except MissingApiKeyError as e:
        print(e)
        return
    model = s.model_for("chat")
    print("1) OpenAI SDK:", ask_with_sdk(OpenAI(api_key=key, base_url=s.base_url), model, QUESTION))
    with httpx.Client(timeout=60) as http:
        raw = ask_with_httpx(http, s.base_url, key, model, QUESTION)
        print("2) raw HTTP :", raw["choices"][0]["message"]["content"], raw["usage"])
        print("3) SSE      :", "".join(iter_sse_text(http, s.base_url, key, model, QUESTION)))


if __name__ == "__main__":
    main()
