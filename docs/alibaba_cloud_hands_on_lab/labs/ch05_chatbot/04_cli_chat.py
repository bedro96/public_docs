"""Chapter 05, step 5: a terminal chat loop. Commands: /new, /think, /model cheap|chat|reasoning, /quit."""
from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import TextIO

from langgraph.checkpoint.memory import InMemorySaver

from chat_core import build_graph, live_picker, render, stream_reply
from qwenlab.config import MissingApiKeyError

ROLES = ("cheap", "chat", "reasoning")
HELP = "명령: /new 새 대화 · /think 사고 모드 켜기/끄기 · /model cheap|chat|reasoning · /quit 종료"


@dataclass
class ChatState:
    conversation: int = 1
    role: str = "chat"
    thinking: bool = False


def handle_command(line: str, st: ChatState, out: TextIO) -> bool:
    """Apply one slash command. Returns False when the loop should end."""
    cmd, _, arg = line.partition(" ")
    if cmd == "/quit":
        return False
    if cmd == "/new":
        st.conversation += 1  # a new thread_id: the old thread stays in the checkpointer but is no longer read
        out.write("새 대화를 시작합니다.\n")
    elif cmd == "/think":
        st.thinking = not st.thinking
        out.write(f"사고 모드: {'켬' if st.thinking else '끔'}\n")
    elif cmd == "/model" and arg.strip() in ROLES:
        st.role = arg.strip()
        out.write(f"모델 역할: {st.role}\n")
    else:
        out.write(HELP + "\n")
    return True


def run_chat(graph, read: Callable[[str], str] = input, out: TextIO = sys.stdout) -> ChatState:
    st = ChatState()
    out.write(HELP + "\n")
    while True:
        try:
            line = read("나> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line.startswith("/"):
            if not handle_command(line, st, out):
                break
            continue
        config = {"configurable": {"thread_id": f"cli-{st.conversation}", "role": st.role, "thinking": st.thinking}}
        render(stream_reply(graph, line, config), out)
    return st


def main() -> None:
    try:
        pick = live_picker()
    except MissingApiKeyError as exc:
        print(exc)
        return
    run_chat(build_graph(pick, checkpointer=InMemorySaver()))


if __name__ == "__main__":
    main()
