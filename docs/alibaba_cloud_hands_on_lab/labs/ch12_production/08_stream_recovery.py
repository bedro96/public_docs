"""Chapter 12 · 08 — streams that die half-way: detect an unfinished answer, continue it, and do not trust the join blindly."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import httpx
import openai
from langchain_core.messages import AIMessage, HumanMessage

BROKEN = (openai.APIError, httpx.TransportError)  # ReadError, RemoteProtocolError, ... surface as one of these mid-stream


@dataclass
class StreamOutcome:
    text: str
    complete: bool
    reason: str
    resumed: bool = False


def collect_stream(llm, messages, on_text: Callable[[str], None] | None = None) -> StreamOutcome:
    """Complete only if the last chunk carries finish_reason=stop. A cut connection can end the iterator silently
    (no [DONE], no error), so 'no exception' does not mean 'finished'."""
    parts: list[str] = []
    finish = None
    try:
        for chunk in llm.stream(messages):
            text = chunk.content if isinstance(chunk.content, str) else ""
            parts.append(text)
            finish = chunk.response_metadata.get("finish_reason") or finish
            if on_text and text:
                on_text(text)
    except BROKEN as exc:
        return StreamOutcome("".join(parts), False, f"interrupted: {type(exc).__name__}")
    text = "".join(parts)
    if finish == "stop":
        return StreamOutcome(text, True, "stop")
    return StreamOutcome(text, False, f"truncated: finish_reason={finish!r}")  # 'length' or None


def join_continuation(first: str, second: str, min_overlap: int = 6) -> tuple[str, bool]:
    """Glue a continuation onto the partial answer -> (text, trusted). A model asked to "continue" often restarts or repeats the last
    sentence, so an overlap of min_overlap+ characters is trimmed and a restart replaces the partial. A shorter overlap (2..min_overlap-1
    characters) is ambiguous: a repeat and a coincidence look the same, so the text is kept as is and NOT trusted. A repeat we cannot place also makes it untrusted."""
    lead, head = second.lstrip(), first.strip()
    if lead.startswith(head):
        # a restart replaces the partial; but a very short partial is also a plausible prefix of a genuine continuation, so we cannot tell
        return (lead, True) if len(head) >= min_overlap else (first + second, False)
    for k in range(min(len(first), len(second)), min_overlap - 1, -1):
        if first.endswith(second[:k]):
            return first + second[k:], True  # it repeated the tail of the partial
    if any(second[:k].strip() and first.endswith(second[:k]) for k in range(2, min_overlap)):
        return first + second, False  # "...ABC" + "ABC...": a duplicate, or just the same letters
    probe = lead[:min_overlap]
    return first + second, not (len(probe) >= min_overlap and probe in first)  # the same words occur earlier in the text: where it goes is unknown


def unseen_tail(shown: str, final: str) -> str:
    """What of `final` the reader has not been shown yet. A restart begins at the partial's stripped text, so compare against that."""
    return final[len(shown):] if final.startswith(shown) else final[len(shown.strip()):]


def stream_with_recovery(llm, messages, on_text=None, resume: bool = True) -> StreamOutcome:
    """One continuation attempt. You pay input tokens again, and nothing guarantees that only the missing tail is generated:
    the join is checked for overlap, but a gap cannot be detected. Treat the result as best effort; for JSON or code validate it, or retry from scratch.
    The continuation is buffered, not streamed live: its overlap with what the reader already saw has to be trimmed BEFORE anything is shown,
    so on_text receives the first part as it arrives and then only the new tail, and what it received adds up to the returned text."""
    first = collect_stream(llm, messages, on_text)
    if first.complete or not resume or not first.text.strip():
        return first
    cont = [*messages, AIMessage(first.text), HumanMessage("직전 답변이 중간에 끊겼습니다. 끊긴 지점부터 이어서, 반복 없이 마저 작성해 주세요.")]
    second = collect_stream(llm, cont)
    text, trusted = join_continuation(first.text, second.text)
    if on_text and (tail := unseen_tail(first.text, text)):
        on_text(tail)
    reason = second.reason if trusted else "continuation overlaps or repeats earlier text; join not trusted"
    return StreamOutcome(text, second.complete and trusted, reason, resumed=True)


def main() -> None:
    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        llm = get_chat_model("cheap", thinking=False, max_retries=0)
    except MissingApiKeyError as exc:
        print(exc)
        return
    out = stream_with_recovery(llm, [HumanMessage("달빛상점의 반품 정책을 두 문장으로 설명해 주세요.")], on_text=lambda t: print(t, end="", flush=True))
    print(f"\n완료={out.complete} 사유={out.reason} 이어쓰기={out.resumed}")


if __name__ == "__main__":
    main()
