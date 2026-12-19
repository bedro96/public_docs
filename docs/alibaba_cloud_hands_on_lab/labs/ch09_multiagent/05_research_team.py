"""Research-report team: planner (thinking) -> parallel researchers (cheap, search_docs) -> writer -> critic loop -> report with sources."""
import operator
import re
from pathlib import Path
from typing import Annotated, TypedDict

from langchain.agents import create_agent
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model

CORPUS = Path(__file__).resolve().parents[1] / "data" / "ch09" / "corpus"
SOURCE = re.compile(r"\[(\d\d_\w+\.md)\]")


class Critique(BaseModel):
    ok: bool
    feedback: str = ""


class ResearchState(TypedDict):
    topic: str
    questions: list[str]
    findings: Annotated[list[dict], operator.add]  # one entry per researcher; the reducer joins the parallel branches
    reasoning_log: list[str]  # planner thinking, kept out of every later prompt
    report: str
    critique: dict
    revisions: int


def bigrams(text: str) -> set[str]:
    t = re.sub(r"\s+", "", text)
    return {t[i : i + 2] for i in range(len(t) - 1)}


def search(query: str, k: int = 2) -> list[tuple[str, str]]:
    """Character-bigram overlap: crude but works for Korean without a tokenizer or an embedding call."""
    q = bigrams(query)
    scored = [(len(q & bigrams(p.read_text(encoding="utf-8"))), p) for p in sorted(CORPUS.glob("*.md"))]
    return [(p.name, p.read_text(encoding="utf-8").strip()) for score, p in sorted(scored, key=lambda x: -x[0])[:k] if score > 0]


@tool
def search_docs(query: str) -> str:
    """사내 문서 모음에서 질문과 가장 관련 있는 문서 두 건을 찾는다. 각 결과는 [파일명] 으로 시작한다."""
    return "\n\n".join(f"[{name}] {text}" for name, text in search(query)) or "관련 문서가 없습니다."


def parse_questions(text: str, limit: int = 3) -> list[str]:
    lines = [re.sub(r"^\s*(\d+[.)]|[-*])\s*", "", ln).strip() for ln in text.splitlines() if re.match(r"^\s*(\d+[.)]|[-*])\s", ln)]
    return lines[:limit] or [text.strip()]


def check_sources(report: str) -> list[str]:
    """Names cited in the report that are not real files: the cheapest hallucination check there is."""
    return [name for name in set(re.findall(r"(\d\d_\w+\.md)", report)) if not (CORPUS / name).exists()]


def build_graph(planner, researcher, writer, critic, max_revisions: int = 2):
    agent = create_agent(researcher, tools=[search_docs], system_prompt="질문마다 search_docs 로 근거를 찾고, 찾은 사실만 한두 문장으로 답합니다. 문서에 없으면 없다고 답합니다.")

    def plan(state: ResearchState) -> dict:
        reply = planner.invoke([SystemMessage("주제를 조사할 하위 질문을 번호 목록으로 최대 3개 쓰세요."), ("user", state["topic"])])
        return {"questions": parse_questions(reply.content), "reasoning_log": [reply.additional_kwargs.get("reasoning_content", "")]}

    def fan_out(state: ResearchState) -> list[Send]:
        return [Send("researcher", {"question": q}) for q in state["questions"]]

    def research(payload: dict) -> dict:
        result = agent.invoke({"messages": [("user", payload["question"])]}, config={"metadata": {"agent": "researcher"}})
        sources = sorted({s for m in result["messages"] if isinstance(m, ToolMessage) for s in SOURCE.findall(str(m.content))})
        return {"findings": [{"q": payload["question"], "answer": result["messages"][-1].content, "sources": sources}]}

    def write(state: ResearchState) -> dict:
        notes = "\n".join(f"- {f['q']} -> {f['answer']} (출처: {', '.join(f['sources']) or '없음'})" for f in state["findings"])
        feedback = state.get("critique", {}).get("feedback", "")
        ask = f"주제: {state['topic']}\n조사 결과:\n{notes}\n" + (f"검토 의견을 반영해 고쳐 쓰세요: {feedback}\n" if feedback else "")
        reply = writer.invoke([SystemMessage("조사 결과만 사용해 한국어 존댓말 보고서를 쓰고, 문장마다 (출처: 파일명) 을 붙이세요."), ("user", ask)])
        return {"report": reply.content, "revisions": state.get("revisions", 0) + 1}

    def review(state: ResearchState) -> dict:
        verdict = critic.invoke([SystemMessage("보고서가 조사 결과에 근거하고 출처가 모두 있는지 검토하세요."), ("user", state["report"])])
        return {"critique": verdict.model_dump()}

    def after_review(state: ResearchState) -> str:
        done = state["critique"]["ok"] or state["revisions"] > max_revisions  # 1 first draft + at most max_revisions rewrites
        return END if done else "writer"

    g = StateGraph(ResearchState)
    g.add_node("planner", plan)
    g.add_node("researcher", research)
    g.add_node("writer", write)
    g.add_node("critic", review)
    g.add_edge(START, "planner")
    g.add_conditional_edges("planner", fan_out, ["researcher"])
    g.add_edge("researcher", "writer")
    g.add_edge("writer", "critic")
    g.add_conditional_edges("critic", after_review, ["writer", END])
    return g.compile()


def demo(planner, researcher, writer, critic, config: dict | None = None) -> dict:
    out = build_graph(planner, researcher, writer, critic).invoke({"topic": "스마트 팩토리 1단계의 효과와 비용", "findings": [], "revisions": 0}, config)
    print("questions:", out["questions"])
    for f in out["findings"]:
        print(f"- {f['q']} -> {f['sources']}")
    print(f"--- report (writes: {out['revisions']}, critic ok: {out['critique']['ok']})\n{out['report']}")
    print("unknown sources:", check_sources(out["report"]) or "none")
    return out


def main() -> None:
    try:
        planner = get_chat_model("reasoning", thinking=True, thinking_budget=2048)
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(planner, get_chat_model("cheap"), get_chat_model("chat"), get_structured_model(Critique, "cheap"))


if __name__ == "__main__":
    main()
