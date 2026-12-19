"""Chapter 05 shared core: persona, token budget, one-node LangGraph chatbot, streaming helper.

Scripts 02-06 import this module (it sits in the same folder, so `python 02_streaming.py` finds it).
"""
from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterable, Iterator
from functools import lru_cache
from typing import Any, TextIO

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, RemoveMessage, SystemMessage, trim_messages
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, MessagesState, StateGraph

from qwenlab.config import load_settings
from qwenlab.models import get_chat_model

ModelPicker = Callable[[str, bool], BaseChatModel]  # (role, thinking) -> chat model

PERSONA = """당신은 '한빛 도서관'의 이용 안내 챗봇 '한빛이'입니다.

[말투]
- 항상 합니다체(존댓말)로 답합니다. 반말과 이모지는 쓰지 않습니다.

[답변 길이]
- 기본은 3문장 이하, 300자 이내입니다. 절차는 번호 목록(최대 5개)으로 씁니다.

[범위]
- 도서 대출·반납·예약, 열람실, 운영 시간, 회원증 안내만 답합니다.
- 의료·법률·투자 조언 등 범위 밖 질문은 "그 부분은 도와드리기 어렵습니다. 대출·열람 관련 질문을 해 주세요."처럼 정중히 거절합니다.
- 모르는 내용은 추측하지 않고 "정확한 내용은 도서관 대표번호로 확인해 주세요."라고 안내합니다.

[안내 자료 - 가상의 정보]
- 운영: 평일 09:00-21:00, 토요일 09:00-17:00, 일요일·공휴일 휴관
- 대출: 1인 5권, 14일, 1회 7일 연장
- 연체: 연체 1일당 대출 정지 1일
"""

TOO_LONG_REPLY = "메시지가 너무 깁니다. {limit}자 이내로 줄여서 다시 보내 주세요."


def _char_cost(ch: str) -> int:
    if ch < "\x80" or "\uac00" <= ch <= "\ud7a3":
        return 1  # ASCII and Hangul syllables: cl100k measured 0.2-0.94 tokens/char (rare syllables can reach 3)
    return max(2, -(-len(ch.encode("utf-8", "surrogatepass")) * 3 // 4))  # emoji, jamo, hanja: ~0.75 token per UTF-8 byte


def approx_tokens(messages: list[BaseMessage]) -> int:
    """Deliberately pessimistic count: 1 token per ASCII character or Hangul syllable, 0.75 per UTF-8 byte (at least 2)
    for every other character, plus 4 per message. The factors were measured against tiktoken cl100k (not the Qwen
    tokenizer, which we did not measure): 300 emoji cost 2 tokens each there, which a flat 1-per-char count misses.
    The `usage` field of a real response is the only exact number."""
    return sum(sum(map(_char_cost, m.text)) + 4 for m in messages)


_PII = [  # order matters: the longest, most specific patterns first
    (re.compile(r"(?<!\d)\d{6}-?[1-4]\d{6}(?!\d)"), "[주민번호]"),
    (re.compile(r"(?<!\d)\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}(?!\d)"), "[카드번호]"),
    (re.compile(r"(?<!\d)01[016789][- ]?\d{3,4}[- ]?\d{4}(?!\d)"), "[전화번호]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[이메일]"),
]


def mask_pii(text: str) -> str:
    for pattern, label in _PII:
        text = pattern.sub(label, text)
    return text


def build_graph(pick: ModelPicker, *, persona: str = PERSONA, max_tokens: int = 3000,
                max_input_chars: int = 2000, checkpointer: Any = None):
    """START -> guard -> chat -> END. The persona is added per call and never stored in the state."""

    def guard(state: MessagesState) -> dict:
        last = state["messages"][-1]
        if len(last.text) <= max_input_chars:
            return {}
        # drop the oversized message from the checkpoint too, otherwise it is re-read on every later turn
        return {"messages": [RemoveMessage(id=last.id), AIMessage(TOO_LONG_REPLY.format(limit=max_input_chars))]}

    def after_guard(state: MessagesState) -> str:
        return END if isinstance(state["messages"][-1], AIMessage) else "chat"

    def chat(state: MessagesState, config: RunnableConfig) -> dict:
        cfg = config.get("configurable", {})
        llm = pick(cfg.get("role", "chat"), bool(cfg.get("thinking", False)))
        window = trim_messages(state["messages"], max_tokens=max_tokens, token_counter=approx_tokens,
                               strategy="last", start_on="human")
        reply = llm.invoke([SystemMessage(persona), *window])
        # keep the answer, drop reasoning_content: it is shown to the user but is not replayed or stored
        return {"messages": [reply.model_copy(update={"additional_kwargs": {}})]}

    g = StateGraph(MessagesState)
    g.add_node("guard", guard)
    g.add_node("chat", chat)
    g.add_edge(START, "guard")
    g.add_conditional_edges("guard", after_guard, ["chat", END])
    g.add_edge("chat", END)
    return g.compile(checkpointer=checkpointer)


def stream_reply(graph, text: str, config: dict) -> Iterator[tuple[str, str]]:
    """Run one user turn and yield ("reasoning" | "answer", piece) as tokens arrive."""
    for chunk, meta in graph.stream({"messages": [("user", text)]}, config, stream_mode="messages"):
        if meta.get("langgraph_node") not in ("chat", "guard") or not isinstance(chunk, AIMessage):
            continue
        if reasoning := chunk.additional_kwargs.get("reasoning_content"):
            yield "reasoning", reasoning
        if chunk.text:
            yield "answer", chunk.text


def render(pieces: Iterable[tuple[str, str]], out: TextIO = sys.stdout) -> str:
    """Write each kind under its own header as the pieces arrive; return the answer text only."""
    labels = {"reasoning": "[생각] ", "answer": "[답변] "}
    section, answer = None, []
    for kind, piece in pieces:
        if kind != section:
            out.write(("\n" if section else "") + labels[kind])
            section = kind
        out.write(piece)
        out.flush()
        if kind == "answer":
            answer.append(piece)
    out.write("\n")
    return "".join(answer)


def live_picker(**model_kwargs: Any) -> ModelPicker:
    """Real Qwen models, one cached instance per (role, thinking). Raises MissingApiKeyError without a key.
    streaming=True makes the same instance work for both invoke() and token streaming."""
    settings = model_kwargs.pop("settings", None) or load_settings()
    if model_kwargs.get("http_client") is None:
        settings.require_api_key()

    @lru_cache
    def pick(role: str, thinking: bool) -> BaseChatModel:
        return get_chat_model(role, thinking=thinking, streaming=True, settings=settings, **model_kwargs)

    return pick
