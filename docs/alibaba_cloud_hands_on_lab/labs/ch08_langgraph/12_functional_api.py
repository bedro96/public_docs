"""Functional API: @task / @entrypoint - the same ideas as StateGraph written as plain Python, with durable tasks."""
from langchain_core.callbacks import BaseCallbackHandler
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.func import entrypoint, task

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

CFG = {"configurable": {"thread_id": "func-1"}}


class CallCounter(BaseCallbackHandler):
    def __init__(self) -> None:
        self.runs: list = []

    def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self.runs.append(run_id)  # list.append is atomic: the three summarize tasks run in parallel threads


def build_workflow(llm, checkpointer=None, fault: dict | None = None):
    fault = fault if fault is not None else {}

    @task
    def summarize(doc: str) -> str:
        return llm.invoke(f"한 문장으로 요약하세요: {doc}").content

    @task
    def merge(summaries: list[str]) -> str:
        if fault.pop("crash", False):
            raise RuntimeError("merge 단계에서 장애 발생")
        return llm.invoke("요약들을 한 문단으로 합치세요:\n" + "\n".join(summaries)).content

    @entrypoint(checkpointer=checkpointer)
    def workflow(docs: list[str]) -> str:
        futures = [summarize(d) for d in docs]  # calling a task returns a future, so these run in parallel
        return merge([f.result() for f in futures]).result()  # ordinary Python: loops, if, try/except

    return workflow


def demo(llm) -> None:
    docs = ["회의록: 예산 승인", "회의록: 일정 지연", "회의록: 신규 채용"]
    counter = CallCounter()  # ChatQwen has no `.calls` list (only the test fakes do), so count model calls with a callback
    cfg = {**CFG, "callbacks": [counter]}
    wf = build_workflow(llm)
    print("no checkpointer:", wf.invoke(docs, {"callbacks": [counter]}), "| model calls:", len(counter.runs))

    fault = {"crash": True}
    wf = build_workflow(llm, InMemorySaver(), fault)
    before = len(counter.runs)
    try:
        wf.invoke(docs, cfg)
    except RuntimeError as exc:
        print("run 1 failed:", exc, "| summarize calls:", len(counter.runs) - before)
    before = len(counter.runs)
    print("run 2:", wf.invoke(None, cfg), "| new model calls:", len(counter.runs) - before)  # None = resume: the 3 summarize results were saved, only merge runs again


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
