"""Chapter 06, step 5c: automatic extraction after every turn (memory_graph.py), then recall in a brand-new thread."""
from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver

from memory_core import Facts, list_memories, make_store
from memory_graph import build_graph, say
from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.models import get_chat_model, get_embeddings, get_structured_model


def main() -> None:
    try:
        llm, extractor = get_chat_model("chat"), get_structured_model(Facts, "cheap")
        store = make_store(get_embeddings(), load_settings().embed_dimensions)
    except MissingApiKeyError as exc:
        print(exc)
        return
    graph = build_graph(llm, extractor, store=store, checkpointer=InMemorySaver())
    print("[1회차]", say(graph, "minsu", "session-1", "저는 채식을 하고 부산에 살아요."))
    print("저장된 기억:", [m.value["text"] for m in list_memories(store, "minsu")])
    print("[2회차 - 새 스레드]", say(graph, "minsu", "session-2", "점심 메뉴 추천해 주세요."))
    print("[다른 사용자]", say(graph, "jieun", "session-3", "점심 메뉴 추천해 주세요."))


if __name__ == "__main__":
    main()
