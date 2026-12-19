"""Chapter 06, step 2: where a thread lives. InMemorySaver vs SqliteSaver, inspecting a thread, deleting it.

The graph has no model: an echo node is enough to show what a checkpointer stores, so this runs without a key.
"""
from __future__ import annotations

from pathlib import Path

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, MessagesState, StateGraph


def echo(state: MessagesState) -> dict:
    turns = sum(m.type == "human" for m in state["messages"])
    return {"messages": [AIMessage(f"{turns}번째 질문: {state['messages'][-1].text}")]}


def build(saver):
    g = StateGraph(MessagesState)
    g.add_node("echo", echo)
    g.add_edge(START, "echo")
    g.add_edge("echo", END)
    return g.compile(checkpointer=saver)


def cfg(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def chat(graph, thread_id: str, *texts: str) -> None:
    for text in texts:
        graph.invoke({"messages": [("user", text)]}, cfg(thread_id))


def history_sizes(graph, thread_id: str) -> list[int]:
    """Message count at every checkpoint, newest first: this is what get_state_history returns."""
    return [len(s.values.get("messages", [])) for s in graph.get_state_history(cfg(thread_id))]


def main(db: str = "ch06_demo.sqlite") -> None:
    memory = build(InMemorySaver())
    chat(memory, "u1", "안녕하세요", "내일 일정은요?")
    print("InMemorySaver  메시지:", len(memory.get_state(cfg("u1")).values["messages"]), "· 체크포인트별 메시지 수:", history_sizes(memory, "u1"))
    print("다른 프로세스(새 InMemorySaver):", build(InMemorySaver()).get_state(cfg("u1")).values or "비어 있음")

    path = Path(db)
    try:
        with SqliteSaver.from_conn_string(str(path)) as saver:
            chat(build(saver), "u1", "안녕하세요", "내일 일정은요?")
        with SqliteSaver.from_conn_string(str(path)) as saver:  # a second 'process' opens the same file
            graph = build(saver)
            print("SqliteSaver    다시 열어도:", len(graph.get_state(cfg("u1")).values["messages"]), "개 메시지")
            saver.delete_thread("u1")  # right to erasure: every checkpoint of the thread
            print("delete_thread 후:", graph.get_state(cfg("u1")).values or "비어 있음")
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
