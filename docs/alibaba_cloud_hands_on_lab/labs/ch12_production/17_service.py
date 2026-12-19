"""Chapter 12 · 17 — the FastAPI app: probes, timeout, load shedding, SIGTERM drain, per-request budget, PII guard."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import signal
import threading
import time
from contextlib import asynccontextmanager
from importlib import import_module

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from langchain_core.messages import HumanMessage, SystemMessage

core, obs, guard = (import_module(n) for n in ("16_service_core", "13_observability", "12_presend_guard"))
log = logging.getLogger("qwen.service")


def install_drain_hook(app: FastAPI, delay_s: float):
    """Uvicorn closes its listening sockets BEFORE the lifespan shutdown runs, so flipping readiness there is too late: from then on new
    connections are refused, not routed away. So wrap SIGTERM: flip /readyz to 503 at once, keep serving for `delay_s` (long enough for the load
    balancer's probes to notice; requests that were routed here before it noticed must still succeed, so only readiness changes, `accepting`
    stays True), then hand the signal to uvicorn, which stops listening and waits for in-flight requests.
    Returns a function that restores the previous handler. Only the main thread can install handlers (a TestClient thread cannot)."""
    if threading.current_thread() is not threading.main_thread():
        return lambda: None
    loop, previous = asyncio.get_running_loop(), signal.getsignal(signal.SIGTERM)

    def on_term(signum, frame):
        if callable(previous):
            if app.state.reason == "draining":  # second signal: the operator is impatient, skip the rest of the delay
                return previous(signum, frame)
            app.state.ready, app.state.reason = False, "draining"
            loop.call_soon_threadsafe(loop.call_later, delay_s, previous, signum, frame)
        else:  # default / ignored disposition: nothing to hand over to
            app.state.ready, app.state.reason = False, "draining"

    signal.signal(signal.SIGTERM, on_term)
    return lambda: signal.signal(signal.SIGTERM, previous)


def create_app(llm=None, config: core.Config | None = None, policy=core.retry.RetryPolicy(), tracer_provider=None) -> FastAPI:
    cfg = config or core.Config.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        st = app.state
        st.sem, st.inflight, st.reason, st.accepting = asyncio.Semaphore(cfg.max_concurrency), 0, None, False  # accepting: may take new chat requests
        st.tracer = tracer_provider.get_tracer("qwen-lab") if tracer_provider else obs.trace.get_tracer("qwen-lab")
        restore_signal = install_drain_hook(app, cfg.drain_delay_s)
        st.guard, st.audit = guard.PreSendGuard(), guard.AuditLog(cfg.audit_path, cfg.audit_secret)
        try:
            from qwenlab.models import get_chat_model

            model = llm or get_chat_model(cfg.role, thinking=False, max_retries=0, timeout=cfg.timeout_s, max_tokens=cfg.max_output_tokens)
            st.graph, st.ready, st.accepting = core.build_service_graph(model, policy), True, True
        except Exception as exc:  # noqa: BLE001 - e.g. MissingApiKeyError: stay alive (liveness) but report not ready
            st.ready, st.reason = False, type(exc).__name__
        yield
        st.ready = st.accepting = False  # uvicorn has stopped listening by now; this also covers a shutdown without the signal
        restore_signal()
        deadline = time.monotonic() + cfg.drain_s
        while st.inflight and time.monotonic() < deadline:
            await asyncio.sleep(0.05)

    app = FastAPI(title="qwen-lab service", lifespan=lifespan)

    @app.middleware("http")
    async def trace(request: Request, call_next):
        wanted = request.headers.get("x-request-id", "")
        with obs.new_trace(wanted if re.fullmatch(r"[A-Za-z0-9-]{1,64}", wanted) else None) as tid:  # never echo arbitrary header text into logs
            response = await call_next(request)
        response.headers["x-request-id"] = tid
        return response

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        st = app.state
        return JSONResponse({"ready": st.ready, "inflight": st.inflight, "reason": st.reason}, 200 if st.ready else 503)

    @app.post("/v1/chat")
    async def chat(body: core.ChatIn):
        st, tid = app.state, obs.trace_id_var.get()
        if not st.accepting:  # not `st.ready`: a draining instance still serves requests that were routed to it before the load balancer noticed
            return core.fail(503, "not_ready", tid, retry_after=5)
        decision = st.guard.check(body.question)
        st.audit.write(request_id=tid, user_id=body.user_id, model=cfg.role, region="singapore", decision=decision, original=body.question)
        if decision.action == "block":
            return core.fail(422, "pii_blocked", tid, kinds=sorted(decision.kinds))
        try:
            await asyncio.wait_for(st.sem.acquire(), cfg.queue_wait_s)  # shed load instead of queueing without limit
        except asyncio.TimeoutError:
            return core.fail(503, "overloaded", tid, retry_after=2)
        st.inflight += 1
        tracker = core.usage.UsageTracker(budget_usd=cfg.budget_usd, default_max_tokens=cfg.max_output_tokens)
        try:
            out = await asyncio.wait_for(st.graph.ainvoke({"messages": [SystemMessage(core.SYSTEM), HumanMessage(decision.text)]},
                                         config={"callbacks": [tracker, obs.ObservabilityCallback(st.tracer)]}), cfg.timeout_s)
            text = guard.pii.restore(str(out["messages"][-1].content), decision.mapping)
            return {"answer": text, "usd": round(tracker.spent, 6), "trace_id": tid}
        except Exception as exc:  # noqa: BLE001
            status, code, retry_after = core.map_error(exc)
            log.error("request failed", extra={"event": "request_error", "error_type": type(exc).__name__, "status": status})  # type only: messages may quote user text
            return core.fail(status, code, tid, retry_after)
        finally:
            st.inflight -= 1
            st.sem.release()

    return app


app = create_app()


def main() -> None:
    import uvicorn
    from qwenlab.config import MissingApiKeyError, load_settings

    try:
        load_settings().require_api_key()
    except MissingApiKeyError as exc:
        return print(exc)
    obs.setup_json_logging()
    if os.getenv("OTEL_TRACES_EXPORTER") == "console":
        obs.setup_tracing()  # without a provider spans are silently dropped; production: an OTLP exporter instead of the console
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", 8000)), timeout_graceful_shutdown=int(core.Config.from_env().drain_s))


if __name__ == "__main__":
    main()
