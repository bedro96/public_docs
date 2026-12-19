"""lc07 - Memory the 2026 way (LangChain 1.5.2 / LangGraph 1.2.24) on Foundry gpt-6-astra.

Run:     cd samples && . .venv/bin/activate && python lc/lc07_memory.py
Status:  Live-tested (Astra + text-embedding-3-large) for sections 1-4; Foundry memory (5) = Signature-only.
Expected output: thread A remembers "Minji", thread B does not; SQLite survives a "restart";
  history is summarised to a short list; user u1 is recalled in a NEW thread but u2 is not;
  previous_response_id recalls "Nabi" with no local history.

Which memory do I pick?
| Need                       | Tool                                      | Scope / where it lives          |
|----------------------------|-------------------------------------------|---------------------------------|
| Chat continuity            | checkpointer (InMemorySaver/SqliteSaver)  | one thread_id, full state       |
| Long chats, token budget   | SummarizationMiddleware / trim_messages   | inside the thread               |
| Facts across threads/users | LangGraph Store (+ semantic index)        | namespace, e.g. ("memories", u) |
| No local storage at all    | Responses API previous_response_id        | server side (Foundry)           |
| Managed, extracted facts   | langchain_azure_ai AzureAIMemoryMiddleware| Foundry memory store            |
Production: swap in langgraph-checkpoint-postgres / PostgresStore (not installed here, Signature-only).
"""

import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable

from common import astra, embeddings  # noqa: E402
from langchain.agents import create_agent  # noqa: E402
from langchain.agents.middleware import SummarizationMiddleware  # noqa: E402
from langchain.tools import ToolRuntime, tool  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage, trim_messages  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.checkpoint.sqlite import SqliteSaver  # noqa: E402
from langgraph.store.memory import InMemoryStore  # noqa: E402


def ask(agent, text: str, thread: str, **kw) -> str:
    """One turn on a thread; the checkpointer loads/saves the history by thread_id."""
    out = agent.invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread}}, **kw)
    return out["messages"][-1].text


# 1) Short-term memory = checkpointer + thread_id
def short_term(model) -> tuple[str, str]:
    agent = create_agent(model, tools=[], checkpointer=InMemorySaver(), system_prompt="Be brief.")
    ask(agent, "Hi, my name is Minji.", "A")
    return ask(agent, "What is my name?", "A"), ask(agent, "What is my name?", "B")


def sqlite_restart(model, db: str) -> str:
    """Persist to SQLite, rebuild the agent ("process restart"), and keep going on the same thread."""
    with SqliteSaver.from_conn_string(db) as saver:  # context manager closes the connection
        ask(create_agent(model, tools=[], checkpointer=saver), "My favourite colour is teal.", "S")
    with SqliteSaver.from_conn_string(db) as saver:
        return ask(create_agent(model, tools=[], checkpointer=saver), "What is my favourite colour?", "S")


# 2) Long history: summarise (middleware) or trim (pure function)
def summarizing_agent(model):
    mw = SummarizationMiddleware(model=model, trigger=("messages", 6), keep=("messages", 2))
    return create_agent(model, tools=[], checkpointer=InMemorySaver(), middleware=[mw])


def trim_history(messages: list, max_tokens: int = 120) -> list:
    """Keep the newest messages that fit; start on a human turn so the history stays valid."""
    return trim_messages(messages, max_tokens=max_tokens, token_counter="approximate", strategy="last", start_on="human")


# 3) Long-term memory = Store (namespaced, semantic search) used from tools via ToolRuntime
@dataclass
class Ctx:
    user_id: str  # passed per call with context=Ctx(...), not stored in messages


def make_store(emb=None) -> InMemoryStore:
    return InMemoryStore(index={"embed": emb or embeddings(), "dims": 3072, "fields": ["text"]})


@tool
def save_memory(fact: str, runtime: ToolRuntime[Ctx]) -> str:
    """Save one durable fact about the user (preference, location, ...)."""
    runtime.store.put(("memories", runtime.context.user_id), str(uuid.uuid4()), {"text": fact})
    return "saved"


@tool
def recall_memory(query: str, runtime: ToolRuntime[Ctx]) -> str:
    """Semantic search over the saved facts of the current user."""
    hits = runtime.store.search(("memories", runtime.context.user_id), query=query, limit=3)
    return "\n".join(h.value["text"] for h in hits) or "no memories"


def long_term_agent(model, store):
    prompt = "Save durable user facts with save_memory. For personal requests call recall_memory first."
    return create_agent(model, tools=[save_memory, recall_memory], store=store, context_schema=Ctx,
                        checkpointer=InMemorySaver(), system_prompt=prompt)


# 4) Server-side state: the Responses API keeps the conversation; we only send the previous id
def responses_state(model) -> str:
    first = model.invoke("Remember: my cat is called Nabi. Reply OK.")
    return model.invoke("What is my cat called?", previous_response_id=first.response_metadata["id"]).text


def main() -> None:
    model = astra()
    a, b = short_term(model)
    print(f"[1] thread A: {a}\n    thread B: {b}")
    print("[1] sqlite after restart:", sqlite_restart(model, str(Path(tempfile.mkdtemp()) / "mem.sqlite")))

    agent, thread = summarizing_agent(model), "sum"
    for q in ["My name is Minji, I work at Contoso Korea.", "I plan a Jeju trip in May.", "I prefer window seats.",
              "Budget is 500,000 KRW.", "Who am I and what am I planning? One sentence."]:
        out = ask(agent, q, thread)
    first = agent.get_state({"configurable": {"thread_id": thread}}).values["messages"][0]
    print("[2] summary starts:", first.text[:60].replace("\n", " "), "\n    answer:", out)
    demo = [HumanMessage("q%d %s" % (i, "x" * 90)) if i % 2 == 0 else AIMessage("a%d %s" % (i, "y" * 90)) for i in range(10)]
    print("[2] trim_messages:", len(demo), "->", len(trim_history(demo)))

    ltm = long_term_agent(model, make_store())
    ask(ltm, "I'm vegetarian and live in Busan. Please remember.", "t1", context=Ctx("u1"))
    print("[3] u1 / new thread:", ask(ltm, "Suggest tonight's dinner in one line.", "t2", context=Ctx("u1")))
    print("[3] u2 / new thread:", ask(ltm, "Suggest tonight's dinner in one line.", "t3", context=Ctx("u2")))
    print("[4] previous_response_id:", responses_state(model))


if __name__ == "__main__":
    main()
