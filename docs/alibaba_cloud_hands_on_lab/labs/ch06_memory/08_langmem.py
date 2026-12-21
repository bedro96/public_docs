"""Chapter 06, step 7: langmem's ready-made memory tools on the same Store. Optional: langmem is not in requirements.txt."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain_core.embeddings import Embeddings
from langgraph.store.memory import InMemoryStore

from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.models import get_chat_model, get_embeddings

SYSTEM = "당신은 개인 비서 '단비'입니다. 합니다체로 짧게 답합니다. 기억할 사실은 manage_memory 로 저장하고, 필요하면 search_memory 로 찾습니다."


def langmem_store(embed: Embeddings, dims: int) -> InMemoryStore:
    return InMemoryStore(index={"embed": embed, "dims": dims, "fields": ["content"]})  # langmem stores {"content": ...}


def build_agent(llm, store):
    from langmem import create_manage_memory_tool, create_search_memory_tool  # imported late: optional dependency

    namespace = ("memories", "{user_id}")  # filled from config["configurable"]["user_id"], never from model arguments
    tools = [create_manage_memory_tool(namespace=namespace), create_search_memory_tool(namespace=namespace)]
    return create_agent(llm, tools, system_prompt=SYSTEM, store=store)


def main() -> None:
    try:
        import langmem  # noqa: F401
    except ImportError:
        print("langmem 이 설치돼 있지 않습니다. 선택 사항입니다: uv pip install langmem (langmem is not installed; it is optional).")
        return
    try:
        agent = build_agent(get_chat_model("chat"), langmem_store(get_embeddings(), load_settings().embed_dimensions))
    except MissingApiKeyError as exc:
        print(exc)
        return
    for thread, text in [("s1", "저는 채식을 해요. 기억해 주세요."), ("s2", "저한테 맞는 점심 메뉴를 추천해 주세요.")]:
        config = {"configurable": {"user_id": "minsu", "thread_id": thread}}
        print(f"[{thread}]", agent.invoke({"messages": [("user", text)]}, config)["messages"][-1].text)


if __name__ == "__main__":
    main()
