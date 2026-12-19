"""Persistence: SqliteSaver checkpoints, crash recovery in a 'new process', history, replay and fork (time travel)."""
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from typing import TypedDict

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

CFG = {"configurable": {"thread_id": "report-1"}}


class CallCounter(BaseCallbackHandler):
    """Counts model calls. A real ChatQwen has no `.calls` list (only the test fakes do), so count them with a callback."""

    def __init__(self) -> None:
        self.runs: list = []

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self.runs.append(run_id)  # list.append is atomic, so parallel branches cannot lose a count


class State(TypedDict):
    topic: str
    outline: str
    draft: str
    final: str


def build_graph(llm, saver, fault: dict):
    def outline(state: State) -> dict:
        return {"outline": llm.invoke(f"'{state['topic']}' 보고서의 개요를 세 줄로 쓰세요.").content}

    def draft(state: State) -> dict:
        return {"draft": llm.invoke(f"다음 개요로 짧은 초안을 쓰세요:\n{state['outline']}").content}

    def polish(state: State) -> dict:
        if fault.pop("crash", False):  # stands in for a killed process / deploy / OOM
            raise RuntimeError("프로세스가 중간에 종료되었습니다")
        return {"final": state["draft"].strip() + " (검수 완료)"}

    g = StateGraph(State)
    for node in (outline, draft, polish):
        g.add_node(node.__name__, node)
    g.add_edge(START, "outline")
    g.add_edge("outline", "draft")
    g.add_edge("draft", "polish")
    g.add_edge("polish", END)
    return g.compile(checkpointer=saver)


def crash_and_recover(llm, db_path: Path) -> dict:
    fault, counter = {"crash": True}, CallCounter()
    cfg = {**CFG, "callbacks": [counter]}
    with closing(sqlite3.connect(db_path, check_same_thread=False)) as conn:
        try:
            build_graph(llm, SqliteSaver(conn), fault).invoke({"topic": "사내 AI 도입"}, cfg)
        except RuntimeError as exc:
            print("run 1 failed:", exc)
    with closing(sqlite3.connect(db_path, check_same_thread=False)) as conn:  # new connection + new graph object = new process
        app = build_graph(llm, SqliteSaver(conn), fault)
        print("pending node:", app.get_state(CFG).next, "| llm calls so far:", len(counter.runs))
        result = app.invoke(None, cfg)  # None = continue from the last checkpoint, do not start over
        print("run 2 done:", result["final"], "| llm calls:", len(counter.runs))
    return result


def time_travel(llm, db_path: Path) -> None:
    with closing(sqlite3.connect(db_path, check_same_thread=False)) as conn:
        app = build_graph(llm, SqliteSaver(conn), {})
        history = list(app.get_state_history(CFG))  # newest first
        for snap in history:
            print(f"step={snap.metadata['step']:>2} next={snap.next} keys={[k for k, v in snap.values.items() if v]}")
        before_draft = next(s for s in history if s.next == ("draft",))
        fork = app.update_state(before_draft.config, {"outline": "1. 배경 2. 위험 3. 일정"})  # edit the past -> a new branch
        print("fork:", app.invoke(None, fork)["final"])
        print("old branch kept:", history[0].values["final"])  # a fork adds checkpoints to the thread; nothing is overwritten
        print("checkpoints in thread:", len(list(app.get_state_history(CFG))))


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "checkpoints.sqlite"
        crash_and_recover(llm, db)
        time_travel(llm, db)


if __name__ == "__main__":
    main()
