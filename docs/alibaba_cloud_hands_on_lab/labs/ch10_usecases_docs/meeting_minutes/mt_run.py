"""Case 3 · summarise the sample meeting with real Qwen models (needs DASHSCOPE_API_KEY)."""
from __future__ import annotations

from mt_clean import load_meeting
from mt_graph import build_graph
from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


def main() -> None:
    try:
        fast, chat = get_chat_model("cheap"), get_chat_model("chat")
    except MissingApiKeyError as err:
        print(err)
        return
    meeting, transcript = load_meeting()
    out = build_graph(fast, chat).invoke({"meeting": meeting, "transcript": transcript})
    print(out["markdown"])
    print(out["plain"])


if __name__ == "__main__":
    main()
