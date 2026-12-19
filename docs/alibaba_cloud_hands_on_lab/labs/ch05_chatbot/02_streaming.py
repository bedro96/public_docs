"""Chapter 05, step 3: print tokens as they arrive; show the reasoning separately when thinking is on."""
from __future__ import annotations

import sys

from langgraph.checkpoint.memory import InMemorySaver

from chat_core import build_graph, live_picker, render, stream_reply
from qwenlab.config import MissingApiKeyError


def main(argv: list[str] | None = None) -> None:
    thinking = "--think" in (sys.argv[1:] if argv is None else argv)
    try:
        pick = live_picker()
    except MissingApiKeyError as exc:
        print(exc)
        return
    graph = build_graph(pick, checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "demo", "thinking": thinking}}
    render(stream_reply(graph, "대출 기간을 연장하려면 어떻게 하나요?", config))


if __name__ == "__main__":
    main()
