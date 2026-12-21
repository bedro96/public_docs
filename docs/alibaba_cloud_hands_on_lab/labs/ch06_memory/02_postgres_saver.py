"""Chapter 06, step 2b (signature - not run here): the same thread memory on Postgres.

Needs a Postgres server and `uv pip install langgraph-checkpoint-postgres "psycopg[binary]"`. Nothing in the tests connects
to a database; the call names were checked against langgraph-checkpoint-postgres 3.3.0 only.
"""
from __future__ import annotations

import os

from langgraph.graph import END, START, MessagesState, StateGraph


def build(saver):
    g = StateGraph(MessagesState)
    g.add_node("echo", lambda state: {"messages": [("assistant", f"받았습니다: {state['messages'][-1].text}")]})
    g.add_edge(START, "echo")
    g.add_edge("echo", END)
    return g.compile(checkpointer=saver)


def main() -> None:
    uri = os.environ.get("POSTGRES_URI")  # shape only (USER, PASSWORD, HOST are placeholders): postgresql://USER:PASSWORD@HOST:5432/DBNAME
    if not uri:
        print("POSTGRES_URI 가 없습니다. 이 파일은 signature 예제입니다 (POSTGRES_URI is not set; this is a signature example).")
        return
    from langgraph.checkpoint.postgres import PostgresSaver

    with PostgresSaver.from_conn_string(uri) as saver:
        saver.setup()  # creates the checkpoint tables; safe to call on every start
        graph = build(saver)
        graph.invoke({"messages": [("user", "안녕하세요")]}, {"configurable": {"thread_id": "u1"}})
        print(graph.get_state({"configurable": {"thread_id": "u1"}}).values)
        saver.delete_thread("u1")
    # async servers: `async with AsyncPostgresSaver.from_conn_string(uri) as saver: await saver.setup()` (langgraph.checkpoint.postgres.aio)


if __name__ == "__main__":
    main()
