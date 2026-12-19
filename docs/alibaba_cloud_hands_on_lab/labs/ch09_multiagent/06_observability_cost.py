"""Observability and cost accounting: which node, which model, how many tokens, how many dollars - from callbacks, not from node code."""
import importlib.util
import sys
from pathlib import Path

from usage_trace import UsageTrace

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model


def load_sibling(filename: str):
    """Numbered scripts cannot be imported with `import`; load the one we want by path."""
    path = Path(__file__).with_name(filename)
    name = "lab_" + path.stem
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run_with_trace(planner, researcher, writer, critic) -> tuple[dict, UsageTrace]:
    team = load_sibling("05_research_team.py")
    trace = UsageTrace()
    out = team.build_graph(planner, researcher, writer, critic).invoke(
        {"topic": "스마트 팩토리 1단계의 효과와 비용", "findings": [], "revisions": 0}, {"callbacks": [trace]}
    )
    return out, trace


def demo(planner, researcher, writer, critic) -> None:
    out, trace = run_with_trace(planner, researcher, writer, critic)
    print(trace.table())
    total = trace.total_cost or 1.0
    print("\nper agent (node):")
    for node, cost in sorted(trace.by_node().items(), key=lambda kv: -kv[1]):
        print(f"  {node:<12} ${cost:.6f}  {cost / total:6.1%}")
    print(f"\nreport written {out['revisions']} time(s); every extra revision adds one writer call and one critic call to this table")


def main() -> None:
    try:
        planner = get_chat_model("reasoning", thinking=True, thinking_budget=2048)
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    team = load_sibling("05_research_team.py")
    demo(planner, get_chat_model("cheap"), get_chat_model("chat"), get_structured_model(team.Critique, "cheap"))


if __name__ == "__main__":
    main()
