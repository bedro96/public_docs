"""Chapter 12 · 13 — observability: JSON logs with trace ids, OpenTelemetry spans per graph node / model call, and LangSmith wiring."""
from __future__ import annotations

import contextvars
import json
import logging
import sys
import time
import uuid
import warnings
from contextlib import contextmanager

from langchain_core.callbacks import BaseCallbackHandler
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor, SpanExporter

trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="-")
SAFE_FIELDS = {"event", "model", "node", "latency_ms", "input_tokens", "output_tokens", "finish_reason", "error_type", "status", "usd"}  # never prompt text


@contextmanager
def new_trace(trace_id: str | None = None):
    token = trace_id_var.set(trace_id or uuid.uuid4().hex[:16])
    try:
        yield trace_id_var.get()
    finally:
        trace_id_var.reset(token)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"), "level": record.levelname, "trace_id": trace_id_var.get(), "msg": record.getMessage()}
        entry.update({k: v for k, v in record.__dict__.items() if k in SAFE_FIELDS})  # an allow-list, so a stray `extra={"prompt": ...}` is dropped
        return json.dumps(entry, ensure_ascii=False)


class ObservabilityCallback(BaseCallbackHandler):
    """One structured log line and one span per model call, nested under graph-node spans. Token counts and timings, never the text."""
    raise_error = False  # telemetry must never break a user request

    def __init__(self, tracer: trace.Tracer | None = None, logger: logging.Logger | None = None):
        if tracer is None and not isinstance(trace.get_tracer_provider(), TracerProvider):
            warnings.warn("no OpenTelemetry TracerProvider is configured: spans will be dropped. Call setup_tracing() at start-up.", stacklevel=2)
        self.tracer, self.log = tracer or trace.get_tracer("qwen-lab"), logger or logging.getLogger("qwen.obs")
        self.spans, self.parents, self.started = {}, {}, {}

    def _start(self, run_id, name: str, attrs: dict):
        parent = self.parents.get(run_id)
        while parent is not None and parent not in self.spans:  # skip runs without a span, e.g. LangGraph's inner callable
            parent = self.parents.get(parent)
        ctx = trace.set_span_in_context(self.spans[parent]) if parent else None
        self.spans[run_id] = self.tracer.start_span(name, context=ctx, attributes=attrs)

    def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, metadata=None, **kwargs):
        self.parents[run_id] = parent_run_id
        node = (metadata or {}).get("langgraph_node")
        if node and kwargs.get("name") == node:
            self._start(run_id, f"graph.node {node}", {"graph.node": node})

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        self.parents.pop(run_id, None)
        if span := self.spans.pop(run_id, None):
            span.end()

    on_chain_error = lambda self, error, *, run_id, **kwargs: self.on_chain_end(None, run_id=run_id)  # noqa: E731

    def on_chat_model_start(self, serialized, messages, *, run_id, parent_run_id=None, metadata=None, **kwargs):
        meta = metadata or {}
        self.parents[run_id] = parent_run_id
        self.started[run_id] = (time.perf_counter(), meta.get("ls_model_name"), meta.get("langgraph_node"))
        self._start(run_id, f"chat {meta.get('ls_model_name')}", {"gen_ai.operation.name": "chat", "gen_ai.request.model": str(meta.get("ls_model_name"))})

    def _finish(self, run_id, model_hint=None, **fields):
        t0, model, node = self.started.pop(run_id, (time.perf_counter(), None, None))
        fields.update(event="llm_call", model=model or model_hint, node=node, latency_ms=round((time.perf_counter() - t0) * 1000, 1))
        self.parents.pop(run_id, None)
        if span := self.spans.pop(run_id, None):
            span.set_attributes({a: fields[k] for k, a in (("input_tokens", "gen_ai.usage.input_tokens"), ("output_tokens", "gen_ai.usage.output_tokens")) if fields.get(k) is not None})
            if fields["status"] == "error":
                span.set_status(trace.Status(trace.StatusCode.ERROR, fields["error_type"]))
            span.end()
        self.log.info("llm_call", extra=fields)

    def on_llm_end(self, response, *, run_id, **kwargs):
        msg = response.generations[0][0].message
        use = getattr(msg, "usage_metadata", None) or {}
        self._finish(run_id, msg.response_metadata.get("model_name"), status="ok", input_tokens=use.get("input_tokens"),
                     output_tokens=use.get("output_tokens"), finish_reason=msg.response_metadata.get("finish_reason"))

    def on_llm_error(self, error, *, run_id, **kwargs):
        self._finish(run_id, status="error", error_type=type(error).__name__)


def setup_tracing(exporter: SpanExporter | None = None, *, set_global: bool = True, batch: bool = False) -> TracerProvider:
    """Without a TracerProvider the OpenTelemetry API hands out a no-op tracer: start_span() works and records nothing, with no error.
    So a provider (the SDK) and an exporter have to be wired once at start-up. Default exporter: the console. In production use an OTLP exporter
    (package opentelemetry-exporter-otlp, endpoint from OTEL_EXPORTER_OTLP_ENDPOINT; not installed in this lab) behind a BatchSpanProcessor.
    Tests pass an InMemorySpanExporter and set_global=False, then take the tracer from the returned provider."""
    provider = TracerProvider()
    processor = BatchSpanProcessor if batch else SimpleSpanProcessor
    provider.add_span_processor(processor(exporter or ConsoleSpanExporter()))
    if set_global:
        trace.set_tracer_provider(provider)  # OpenTelemetry allows this once per process; a second call is ignored with a warning
    return provider


def setup_json_logging(stream=None, level: int = logging.INFO) -> logging.Logger:
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    log = logging.getLogger("qwen.obs")
    log.handlers, log.level = [handler], level
    return log


def langsmith_env(project: str, *, hide_text: bool = True, endpoint: str | None = None) -> dict[str, str]:
    """signature: LangSmith env vars (names from its docs, not exercised here; the key comes from the secret store).
    LangSmith is a second company receiving your traces, hence a second cross-border transfer: hide inputs/outputs by default."""
    env = {"LANGSMITH_TRACING": "true", "LANGSMITH_PROJECT": project, **({"LANGSMITH_ENDPOINT": endpoint} if endpoint else {})}
    return env | ({"LANGSMITH_HIDE_INPUTS": "true", "LANGSMITH_HIDE_OUTPUTS": "true"} if hide_text else {})


def main() -> None:
    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        llm = get_chat_model("cheap", thinking=False)
    except MissingApiKeyError as exc:
        return print(exc)
    provider = setup_tracing()
    with new_trace():
        llm.invoke("한 문장으로 인사해 주세요.", config={"callbacks": [ObservabilityCallback(provider.get_tracer("qwen-lab"), setup_json_logging(sys.stdout))]})
    provider.shutdown()


if __name__ == "__main__":
    main()
