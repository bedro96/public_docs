"""Chapter 12 · 16-17 tests: the FastAPI service (probes, timeout, load shedding, drain, budget, PII guard)."""
from __future__ import annotations

import asyncio
import json

import httpx
import openai
import pytest
from ch12_helpers import FlakyDashScope, ai, load
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatResult

from qwenlab.fakes import ScriptedChatModel
from qwenlab.models import get_chat_model

core = load("16_service_core")
svc = load("17_service")
FAST = core.retry.RetryPolicy(max_attempts=3, base=0.001, cap=0.005, max_total_wait=1)


class SlowLLM(BaseChatModel):
    delay: float = 0.3

    @property
    def _llm_type(self) -> str:
        return "slow"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise NotImplementedError

    async def _agenerate(self, messages, stop=None, run_manager=None, **kwargs):
        await asyncio.sleep(self.delay)
        return ChatResult(generations=[ChatGeneration(message=ai("느린 답변", 50, 10))])


class Client:
    """Runs the app's lifespan and talks to it in-process."""

    def __init__(self, app):
        self.app, self.cm = app, app.router.lifespan_context(app)

    async def __aenter__(self):
        await self.cm.__aenter__()
        self.http = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://svc")
        return self

    async def __aexit__(self, *exc):
        await self.http.aclose()
        await self.cm.__aexit__(None, None, None)

    def chat(self, question: str = "반품 기간이 어떻게 되나요?", **kw):
        return self.http.post("/v1/chat", json={"question": question, "user_id": "u1"}, **kw)


@pytest.fixture
def cfg(tmp_path):
    def make(**kw):
        return core.Config(audit_path=tmp_path / "audit.jsonl", audit_secret=b"k" * 32, **kw)
    return make


async def test_probes_and_trace_header(cfg):
    async with Client(svc.create_app(ScriptedChatModel(responses=[ai("ok")]), cfg())) as c:
        assert (await c.http.get("/healthz")).json() == {"status": "ok"}
        ready = await c.http.get("/readyz")
        assert ready.status_code == 200 and ready.json()["ready"] is True
        assert (await c.http.get("/healthz", headers={"x-request-id": "req-42"})).headers["x-request-id"] == "req-42"
        hostile = (await c.http.get("/healthz", headers={"x-request-id": "a b\nc"})).headers["x-request-id"]
        assert hostile != "a b\nc" and len(hostile) == 16


async def test_happy_path_returns_answer_cost_and_trace(cfg):
    llm = ScriptedChatModel(responses=[ai("수령 후 7일 이내입니다.", 400, 20)])
    async with Client(svc.create_app(llm, cfg())) as c:
        r = await c.chat(headers={"x-request-id": "t-1"})
    body = r.json()
    assert r.status_code == 200 and body["answer"].startswith("수령") and body["trace_id"] == "t-1" and body["usd"] > 0
    assert llm.calls[0][0].content == core.SYSTEM  # the system prompt is ours, the user text is only the human message


async def test_pii_is_blocked_or_masked_before_the_model_and_audited_without_raw_text(cfg, tmp_path):
    llm = ScriptedChatModel(responses=[lambda m: ai(f"확인했습니다: {m[-1].content}")])
    async with Client(svc.create_app(llm, cfg())) as c:
        blocked = await c.chat("주민번호 900101-2345670 고객 조회")
        masked = await c.chat("010-1234-5678 로 전화 주세요")
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "pii_blocked"
    assert len(llm.calls) == 1 and "010-1234-5678" not in str(llm.calls[0][-1].content)  # masked on the way out
    assert "010-1234-5678" in masked.json()["answer"]  # restored on the way back
    audit = (tmp_path / "audit.jsonl").read_text("utf-8")
    assert "900101" not in audit and "1234-5678" not in audit and len(audit.splitlines()) == 2


async def test_budget_exceeded_is_429(cfg):
    llm = ScriptedChatModel(responses=[ai("긴 답변", 100_000, 50_000)])
    async with Client(svc.create_app(llm, cfg(budget_usd=0.001))) as c:
        r = await c.chat()
    assert r.status_code == 429 and r.json()["error"]["code"] == "budget_exceeded"


async def test_timeout_is_504_and_inflight_returns_to_zero(cfg):
    async with Client(svc.create_app(SlowLLM(delay=1.0), cfg(timeout_s=0.05))) as c:
        r = await c.chat()
        assert r.status_code == 504 and r.json()["error"]["code"] == "upstream_timeout"
        assert (await c.http.get("/readyz")).json()["inflight"] == 0


async def test_load_shedding_returns_503_with_retry_after(cfg):
    async with Client(svc.create_app(SlowLLM(delay=0.3), cfg(max_concurrency=1, queue_wait_s=0.05))) as c:
        first, second = await asyncio.gather(c.chat(), c.chat())
    codes = sorted(r.status_code for r in (first, second))
    shed = first if first.status_code == 503 else second
    assert codes == [200, 503] and shed.headers["retry-after"] == "2" and shed.json()["error"]["code"] == "overloaded"


async def test_not_ready_without_api_key_but_still_alive(cfg, monkeypatch):
    monkeypatch.delenv("DASHSCOPE_API_KEY", raising=False)
    async with Client(svc.create_app(None, cfg())) as c:
        assert (await c.http.get("/healthz")).status_code == 200
        ready = await c.http.get("/readyz")
        assert ready.status_code == 503 and ready.json()["reason"] == "MissingApiKeyError"
        r = await c.chat()
        assert r.status_code == 503 and r.json()["error"]["code"] == "not_ready"


async def test_graceful_drain_finishes_inflight_requests(cfg):
    app = svc.create_app(SlowLLM(delay=0.3), cfg(drain_s=5))
    c = Client(app)
    await c.__aenter__()
    pending = asyncio.create_task(c.chat())
    await asyncio.sleep(0.05)
    shutdown = asyncio.create_task(c.cm.__aexit__(None, None, None))  # SIGTERM equivalent
    await asyncio.sleep(0.05)
    assert app.state.ready is False and not shutdown.done()  # readiness flipped, drain is waiting
    assert (await pending).status_code == 200
    await shutdown
    await c.http.aclose()


async def test_wire_level_retry_then_success_and_auth_failure(cfg):
    flaky = FlakyDashScope([429], retry_after="0")
    http, ahttp = flaky.clients()
    llm = get_chat_model("chat", thinking=False, http_client=http, http_async_client=ahttp, max_retries=0)
    async with Client(svc.create_app(llm, cfg(), FAST)) as c:
        assert (await c.chat()).status_code == 200
    assert flaky.attempts == 2

    for script, status, code in (([401], 502, "upstream_auth"), ([429, 429, 429], 503, "upstream_unavailable")):
        flaky = FlakyDashScope(script)
        http, ahttp = flaky.clients()
        llm = get_chat_model("chat", thinking=False, http_client=http, http_async_client=ahttp, max_retries=0)
        async with Client(svc.create_app(llm, cfg(), FAST)) as c:
            r = await c.chat()
        assert (r.status_code, r.json()["error"]["code"]) == (status, code)
        assert flaky.attempts == (1 if status == 502 else 3)  # a 401 is never retried


def test_map_error_covers_the_sdk_exceptions():
    req = httpx.Request("POST", "https://x")
    assert core.map_error(openai.APITimeoutError(request=req))[0] == 504
    assert core.map_error(openai.APIConnectionError(request=req))[0] == 503
    assert core.map_error(ValueError("boom")) == (500, "internal", None)
    assert core.map_error(core.usage.BudgetExceeded(1.0, 0.5))[0] == 429


def test_config_from_env_reads_overrides_and_generates_a_secret_when_missing():
    cfg = core.Config.from_env({"MAX_CONCURRENCY": "3", "REQUEST_BUDGET_USD": "0.5", "QWEN_ROLE": "cheap"})
    assert (cfg.max_concurrency, cfg.budget_usd, cfg.role) == (3, 0.5, "cheap") and len(cfg.audit_secret) == 32
    assert json.dumps(core.Config.from_env({"AUDIT_HMAC_KEY": "abc"}).audit_secret.decode()) == '"abc"'
