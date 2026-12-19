"""lg08 - The five canonical workflow patterns (Anthropic "Building effective agents" / LangGraph docs), each a tiny graph.

 1 prompt chaining  draft -> gate -> (shorten) -> polish        LLM   2 routing        classify -> one of N handlers   LLM
 3 parallelization  independent checks in ONE super-step -> vote  fake  4 orchestrator   plan -> Send(write) x N -> synth fake
 5 evaluator-optimizer  generate <-> evaluate until pass / max tries  fake

Agent vs workflow: pick a WORKFLOW (these graphs) when the steps are known in advance: predictable, cheaper, easy to test and cap.
Pick an AGENT (lg04: the LLM picks tools and when to stop) for open-ended paths; then add limits (recursion_limit, guards, HITL).
Start with the simplest pattern; add autonomy only where fixed code cannot express the task. The routing step in (2) is where a
Microsoft-Decision-1 `Choice` question (cheap, closed label set) can replace `with_structured_output`.

Run:      cd samples && . .venv/bin/activate && [export FOUNDRY_OPENAI_BASE_URL=...] python lg/lg08_workflow_patterns.py
Expected: one line per pattern (tagline, routed category + reply, parallel verdicts, 3 sections, evaluator tries=4).
Status:   (1)(2) Live-tested with gpt-6-astra when FOUNDRY_OPENAI_BASE_URL is set; (3)(4)(5) deterministic -> Mock-tested.
"""

import json
import operator
from typing import Annotated, Any, Literal, TypedDict

from _fakes import ScriptedChatModel, ai, get_llm
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send
from pydantic import BaseModel


# 1. prompt chaining ------------------------------------------------------------------------------
class Chain(TypedDict):
    topic: str
    text: str


def build_chain(llm: Any):
    def ask(prompt: str) -> str:
        return llm.invoke(prompt).text.strip()

    def gate(s: Chain) -> Literal["shorten", "polish"]:  # programmatic check between LLM calls
        return "shorten" if len(s["text"].split()) > 10 else "polish"

    b = StateGraph(Chain)
    b.add_node("draft", lambda s: {"text": ask(f"Write a one-sentence tagline for: {s['topic']}")})
    b.add_node("shorten", lambda s: {"text": ask(f"Shorten to at most 8 words: {s['text']}")})
    b.add_node("polish", lambda s: {"text": ask(f"Polish this tagline, return only the tagline: {s['text']}")})
    b.add_edge(START, "draft").add_conditional_edges("draft", gate).add_edge("shorten", "polish").add_edge("polish", END)
    return b.compile()


# 2. routing ----------------------------------------------------------------------------------------
class Ticket(TypedDict):
    text: str
    category: str
    reply: str


class Category(BaseModel):
    category: Literal["billing", "technical", "other"]


def build_routing(llm: Any):
    clf = llm.with_structured_output(Category)
    b = StateGraph(Ticket).add_node("classify", lambda s: {"category": clf.invoke(f"Classify the ticket: {s['text']}").category})
    for role in ("billing", "technical", "other"):  # one specialised handler per label
        b.add_node(role, lambda s, role=role: {"reply": llm.invoke(f"As a {role} specialist, reply in one sentence: {s['text']}").text})
        b.add_edge(role, END)
    b.add_edge(START, "classify").add_conditional_edges("classify", lambda s: s["category"], ["billing", "technical", "other"])
    return b.compile()


# 3. parallelization --------------------------------------------------------------------------------
class Guard(TypedDict):
    text: str
    flags: Annotated[list[str], operator.add]
    verdict: str


def build_parallel():
    checks = {"too_long": lambda t: len(t) > 40, "has_email": lambda t: "@" in t, "shouting": lambda t: t.isupper()}
    b = StateGraph(Guard).add_node("verdict", lambda s: {"verdict": "blocked" if s["flags"] else "ok"})
    for name, bad in checks.items():
        b.add_node(name, lambda s, name=name, bad=bad: {"flags": [name] if bad(s["text"]) else []}).add_edge(START, name)
    return b.add_edge(list(checks), "verdict").add_edge("verdict", END).compile()


# 4. orchestrator-worker ----------------------------------------------------------------------------
class Report(TypedDict):
    topic: str
    sections: list[str]
    parts: Annotated[list[tuple[int, str]], operator.add]
    report: str


def build_orchestrator():
    def fan(s: Report) -> list[Send]:  # one worker task per planned section
        return [Send("write", {"i": i, "name": n, "topic": s["topic"]}) for i, n in enumerate(s["sections"])]

    b = StateGraph(Report)
    b.add_node("plan", lambda s: {"sections": ["intro", "body", "outro"]})  # a real orchestrator asks an LLM for the plan
    b.add_node("write", lambda s: {"parts": [(s["i"], f"## {s['name']}: about {s['topic']}")]})  # s = the Send payload
    b.add_node("synth", lambda s: {"report": "\n".join(t for _, t in sorted(s["parts"]))})  # sort: arrival order is no contract
    b.add_edge(START, "plan").add_conditional_edges("plan", fan, ["write"]).add_edge("write", "synth").add_edge("synth", END)
    return b.compile()


# 5. evaluator-optimizer ----------------------------------------------------------------------------
REQUIRED = ["state", "nodes", "edges"]


class Loop(TypedDict):
    draft: str
    missing: list[str]
    tries: int


def build_evaluator(max_tries: int = 5):
    def again(s: Loop) -> Literal["generate", "__end__"]:
        return "generate" if s["missing"] and s["tries"] < max_tries else END

    b = StateGraph(Loop)  # the generator would be an LLM call that receives the feedback; here it appends the first missing word
    b.add_node("generate", lambda s: {"draft": f"{s['draft']} {s['missing'][0]}".strip() if s["missing"] else "LangGraph:", "tries": s["tries"] + 1})
    b.add_node("evaluate", lambda s: {"missing": [w for w in REQUIRED if w not in s["draft"]]})  # feedback = what is missing
    b.add_edge(START, "generate").add_edge("generate", "evaluate").add_conditional_edges("evaluate", again)
    return b.compile()


def mock_responder(msgs):
    p = msgs[-1].text
    if p.startswith("Classify"):
        return ai(json.dumps({"category": "billing" if "invoice" in p else "technical"}))
    if p.startswith("Write a one-sentence tagline"):
        return ai("Graphs that remember, branch, recover and keep going after every single failure")  # 12 words -> 'shorten'
    if p.startswith("Shorten"):
        return ai("Graphs that remember and recover")
    return ai(p.split(": ", 1)[1] + "!") if p.startswith("Polish") else ai("Billing team will refund it." if "invoice" in p else "On it.")


def graphs() -> dict:
    llm = ScriptedChatModel(responder=mock_responder)
    return {"lg08_chain": build_chain(llm), "lg08_routing": build_routing(llm), "lg08_parallel": build_parallel(),
            "lg08_orchestrator": build_orchestrator(), "lg08_evaluator": build_evaluator()}


if __name__ == "__main__":
    llm, label = get_llm(mock_responder)
    print("run mode:", label)
    print("1 chain       :", build_chain(llm).invoke({"topic": "a resilient workflow engine"})["text"])
    out = build_routing(llm).invoke({"text": "I was charged twice on my invoice"})
    print("2 routing     :", out["category"], "->", out["reply"])
    for t in ("hello", "MAIL ME AT X@Y.COM NOW"):
        print("3 parallel    :", repr(t), "->", build_parallel().invoke({"text": t, "flags": []}))
    print("4 orchestrator:", build_orchestrator().invoke({"topic": "LangGraph", "parts": []})["report"].replace("\n", " | "))
    print("5 evaluator   :", build_evaluator().invoke({"draft": "", "missing": [], "tries": 0}))
