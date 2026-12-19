"""Chapter 05, steps 1-2: the smallest LangGraph chatbot, then two conversations that must not mix."""
from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

SYSTEM = (
    "당신은 '한빛 도서관' 이용 안내 챗봇입니다. 합니다체로 3문장 이내로 답하고, "
    "도서관 이용과 무관한 질문은 정중히 거절합니다."
)


def build_graph(llm: BaseChatModel, checkpointer=None):
    def chat(state: MessagesState) -> dict:
        # the system prompt is added per call, so it is never written into the saved history
        return {"messages": [llm.invoke([SystemMessage(SYSTEM), *state["messages"]])]}

    g = StateGraph(MessagesState)
    g.add_node("chat", chat)
    g.add_edge(START, "chat")
    g.add_edge("chat", END)
    return g.compile(checkpointer=checkpointer)


def ask(graph, text: str, thread_id: str | None = None) -> str:
    config = {"configurable": {"thread_id": thread_id}} if thread_id else None
    out = graph.invoke({"messages": [("user", text)]}, config)
    return out["messages"][-1].text


def main() -> None:
    try:
        llm = get_chat_model("chat")
    except MissingApiKeyError as exc:
        print(exc)
        return
    graph = build_graph(llm, InMemorySaver())
    print("[민수]", ask(graph, "저는 민수입니다. 대출은 몇 권까지 가능한가요?", "user-minsu"))
    print("[민수]", ask(graph, "제 이름이 뭐라고 했죠?", "user-minsu"))
    print("[지은]", ask(graph, "제 이름이 뭐라고 했죠?", "user-jieun"))


if __name__ == "__main__":
    main()
