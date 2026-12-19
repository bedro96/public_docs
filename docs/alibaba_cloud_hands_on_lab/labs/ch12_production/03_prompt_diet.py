"""Chapter 12 · 03 — prompt-size diet: dedupe the system prompt, trim history, truncate tool output, and measure it."""
from __future__ import annotations

import re
from pathlib import Path

from langchain_core.messages import AnyMessage, BaseMessage, SystemMessage, ToolMessage

HANGUL = re.compile(r"[\uac00-\ud7a3]")


def estimate_tokens(text: str) -> int:
    """Offline heuristic: ~0.87 tokens per Hangul char (one measured cl100k sample, R3 #22) + 1 token per 4 other chars.
    It is an estimate; the real number is usage_metadata.input_tokens after the call."""
    hangul = len(HANGUL.findall(text))
    return round(hangul * 0.87 + (len(text) - hangul) / 4)


def dedupe_lines(prompt: str) -> str:
    """Drop repeated non-blank lines but keep first occurrences and the blank-line layout. Order is preserved."""
    seen: set[str] = set()
    out: list[str] = []
    for line in prompt.splitlines():
        key = line.strip()
        if key and key in seen:
            continue
        seen.add(key)
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def trim_history(messages: list[AnyMessage], max_tokens: int) -> list[AnyMessage]:
    """Keep the system message and the newest turns that fit. Never leave a ToolMessage without its AIMessage."""
    system = [m for m in messages if isinstance(m, SystemMessage)][:1]
    budget = max_tokens - sum(estimate_tokens(str(m.content)) for m in system)
    kept: list[BaseMessage] = []
    for m in reversed([m for m in messages if not isinstance(m, SystemMessage)]):
        cost = estimate_tokens(str(m.content))
        if cost > budget:
            break
        kept.append(m)
        budget -= cost
    while kept and isinstance(kept[-1], ToolMessage):  # kept is newest-first, so [-1] is the oldest kept
        kept.pop()
    return system + kept[::-1]


def truncate_tool_output(text: str, max_chars: int = 600) -> str:
    if len(text) <= max_chars:
        return text
    head, tail = text[: max_chars * 2 // 3], text[-max_chars // 3:]
    return f"{head}\n…[{len(text) - len(head) - len(tail)}자 생략]…\n{tail}"


def measure(label: str, before: str, after: str) -> str:
    b, a = estimate_tokens(before), estimate_tokens(after)
    return f"{label:<14} {b:>5} → {a:>5} 토큰 ({(b - a) / b:.0%} 감소)"


def main() -> None:
    from langchain_core.messages import AIMessage, HumanMessage

    bloated = (Path(__file__).resolve().parents[1] / "data/ch12/bloated_prompt.txt").read_text("utf-8")
    slim = dedupe_lines(bloated)
    print(measure("system 중복 제거", bloated, slim))
    history = [SystemMessage(slim)] + [m for i in range(20) for m in (HumanMessage(f"질문 {i} " + "가" * 80), AIMessage(f"답변 {i} " + "나" * 80))]
    trimmed = trim_history(history, max_tokens=400)
    join = lambda ms: "\n".join(str(m.content) for m in ms)  # noqa: E731
    print(measure("history 자르기", join(history), join(trimmed)), f"({len(history)}→{len(trimmed)} 메시지)")
    tool_out = "\n".join(f"행 {i}: 상품 {i} 재고 {i * 3}" for i in range(300))
    print(measure("도구 출력 자르기", tool_out, truncate_tool_output(tool_out)))


if __name__ == "__main__":
    main()
