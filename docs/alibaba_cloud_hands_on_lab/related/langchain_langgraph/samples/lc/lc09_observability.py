"""lc09 - Observability for LangChain agents on Foundry: LangSmith (env vars) and OpenTelemetry / Azure Monitor.

Run:     cd samples && . .venv/bin/activate && python lc/lc09_observability.py
Needs:   pip install 'langchain-azure-ai[opentelemetry]'   (the tracer import fails without this extra)
Status:  OTel tracer + collect_runs = Live-tested on Astra with an in-memory exporter (no Azure Monitor call).
         LangSmith upload = Signature-only (needs LANGSMITH_API_KEY). Azure Monitor sink = Signature-only (needs
         APPLICATION_INSIGHTS_CONNECTION_STRING or a project endpoint). Offline checks: tests/lc/.
Expected output: LangSmith run names; GenAI spans (chat / execute_tool / invoke_agent) with token counts
         via (1) callbacks=[tracer] and (2) enable_auto_tracing() with no callbacks.

Choose: LangSmith = best LangChain-native trace UI + evals (SaaS, API key); AzureAIOpenTelemetryTracer = GenAI
semantic-convention spans into Application Insights ("Agents (Preview)" blade) and Foundry Control Plane.
Learn: https://learn.microsoft.com/azure/foundry/how-to/develop/langchain-traces
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable

from common import astra  # noqa: E402
from langchain.agents import create_agent  # noqa: E402
from langchain.tools import tool  # noqa: E402
from langchain_core.tracers.context import collect_runs  # noqa: E402
from opentelemetry import trace  # noqa: E402
from opentelemetry.sdk.trace import TracerProvider  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

EXPORTER = InMemorySpanExporter()  # test sink; production uses the Azure Monitor exporter instead
_READY = False


@tool
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


# --- LangSmith: pure env-var tracing, no code change in the agent (Signature-only) ---------------------
def langsmith_env(project: str = "lc-demo", api_key: str = "<lsv2_...>") -> dict[str, str]:
    """Set these before the first LangChain call (langsmith caches env reads; see GOTCHAS_b.md)."""
    return {"LANGSMITH_TRACING": "true", "LANGSMITH_API_KEY": api_key, "LANGSMITH_PROJECT": project}


def run_tree_names(agent, question: str) -> list[str]:
    """Key-free LangSmith view: collect_runs() captures the runs LangSmith would receive (flat list, one trace_id)."""
    with collect_runs() as cb:
        agent.invoke({"messages": [("user", question)]})

    def walk(run, depth=0):
        yield f"{'  ' * depth}{run.run_type}:{run.name}"
        for child in run.child_runs or []:
            yield from walk(child, depth + 1)

    return [line for root in cb.traced_runs for line in walk(root)]


# --- OpenTelemetry GenAI spans via langchain-azure-ai ----------------------------------------------------
def memory_exporter() -> InMemorySpanExporter:
    """Install ONE global TracerProvider per process (OTel refuses to override it) and reuse it."""
    global _READY
    if not _READY:
        provider = trace.get_tracer_provider()
        if not isinstance(provider, TracerProvider):  # still the no-op proxy -> install the SDK provider
            provider = TracerProvider()
            trace.set_tracer_provider(provider)
        provider.add_span_processor(SimpleSpanProcessor(EXPORTER))
        _READY = True
    EXPORTER.clear()
    return EXPORTER


def local_tracer(agent_id: str = "demo-bot"):
    from langchain_azure_ai.callbacks.tracers import AzureAIOpenTelemetryTracer

    # auto_configure_azure_monitor=False: do NOT call configure_azure_monitor(); we own the TracerProvider
    return AzureAIOpenTelemetryTracer(name="lc09-demo", agent_id=agent_id, auto_configure_azure_monitor=False)


def azure_monitor_tracer():
    """Signature-only: ship spans to Application Insights (connection string or via the Foundry project)."""
    from azure.identity import DefaultAzureCredential
    from langchain_azure_ai.callbacks.tracers import AzureAIOpenTelemetryTracer

    return AzureAIOpenTelemetryTracer(
        connection_string=os.environ.get("APPLICATION_INSIGHTS_CONNECTION_STRING"),
        project_endpoint=os.environ.get("FOUNDRY_PROJECT_ENDPOINT"),  # resolves App Insights if no connection string
        credential=DefaultAzureCredential(), agent_id="support-bot", name="lc-agent",
        enable_content_recording=False,  # keep prompts/tool args out of traces in production
        trace_all_langgraph_nodes=True)


def span_summary(exporter: InMemorySpanExporter) -> list[tuple]:
    """(span name, operation, input tokens, output tokens) for each finished span."""
    return [(s.name, s.attributes.get("gen_ai.operation.name"), s.attributes.get("gen_ai.usage.input_tokens"),
             s.attributes.get("gen_ai.usage.output_tokens")) for s in exporter.get_finished_spans()]


def main() -> None:
    from langchain_azure_ai.callbacks.tracers import disable_auto_tracing, enable_auto_tracing

    model, question = astra(), "What is 2+3? Use the add tool."
    agent = create_agent(model, tools=[add])
    print("[1] LangSmith env (Signature-only):", {k: ("***" if "KEY" in k else v) for k, v in langsmith_env().items()})
    print("[1] runs LangSmith would receive:\n    " + "\n    ".join(run_tree_names(agent, question)))

    exporter = memory_exporter()
    traced = agent.with_config({"callbacks": [local_tracer()]})  # explicit: pass the tracer as a callback
    print("[2] answer:", traced.invoke({"messages": [("user", question)]})["messages"][-1].text)
    for row in span_summary(exporter):
        print("    span", row)

    exporter.clear()
    enable_auto_tracing(auto_configure_azure_monitor=False)  # implicit: every callback manager gets the tracer
    try:
        agent.invoke({"messages": [("user", question)]})
    finally:
        disable_auto_tracing()
    print("[3] auto-tracing spans:", [row[0] for row in span_summary(exporter)])


if __name__ == "__main__":
    main()
