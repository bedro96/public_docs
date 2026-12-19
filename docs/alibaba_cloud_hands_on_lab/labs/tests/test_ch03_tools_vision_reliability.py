"""Chapter 03, part 3: tool calling, multimodal input, reliability, integration paths (all offline)."""
import base64
import itertools
import json
import random
import time
from pathlib import Path

import httpx
import openai
import pytest
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from PIL import Image

from ch0304_helpers import LABS, SETTINGS, error_response, fake_llm, llm_on, load_script, scripted_server
from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope

tools_mod = load_script("ch03_models/06_tool_calling.py")
vision = load_script("ch03_models/07_multimodal.py")
reliab = load_script("ch03_models/08_reliability.py")
paths = load_script("ch03_models/09_integration_paths.py")
structured = load_script("ch03_models/05_structured_output.py")


# ---------- 06: tool calling by hand ----------
def weather_then_answer(calls_first):
    def responder(body):
        if any(m["role"] == "tool" for m in body["messages"]):
            return {"content": "서울은 맑고 12도입니다. 15만원은 107.14 USD 입니다."}
        return {"tool_calls": calls_first}
    return responder


PARALLEL = [{"name": "get_weather", "arguments": {"city": "서울"}}, {"name": "krw_to_usd", "arguments": {"amount_krw": 150000}}]


def test_parallel_tool_calls_each_get_a_tool_message_with_the_same_id():
    llm, fake = fake_llm(weather_then_answer(PARALLEL), thinking=False)
    answer, messages = tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "서울 날씨와 15만원 환산")
    assert "107.14" in answer and [m.type for m in messages] == ["system", "human", "ai", "tool", "tool", "ai"]
    second = fake.chat_bodies()[1]["messages"]
    assert [m["role"] for m in second] == ["system", "user", "assistant", "tool", "tool"]
    assert [m["tool_call_id"] for m in second[3:]] == [c["id"] for c in second[2]["tool_calls"]]
    assert [m["content"] for m in second[3:]] == ["맑음, 12도", "107.14 USD"]


def test_tools_are_described_with_name_docstring_and_typed_arguments():
    llm, fake = fake_llm(weather_then_answer(PARALLEL))
    tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q")
    spec = {t["function"]["name"]: t["function"] for t in fake.chat_bodies()[0]["tools"]}
    assert spec["get_weather"]["description"] == "도시의 현재 날씨를 알려 줍니다."
    assert spec["krw_to_usd"]["parameters"]["properties"]["amount_krw"]["type"] == "number"
    assert spec["get_weather"]["parameters"]["properties"]["city"]["description"].startswith("도시 이름")


def test_required_is_downgraded_to_auto_and_named_choice_is_only_for_the_first_step():
    llm, fake = fake_llm(weather_then_answer([PARALLEL[0]]))
    llm.bind_tools(tools_mod.TOOLS, tool_choice="required").invoke("q")
    assert fake.chat_bodies()[0]["tool_choice"] == "auto"  # Qwen has no "required"
    tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q", first_choice="get_weather")
    first, second = fake.chat_bodies()[1:3]
    assert first["tool_choice"]["function"]["name"] == "get_weather" and second["tool_choice"] == "auto"


def test_forcing_a_tool_in_thinking_mode_is_refused_before_the_request():
    llm, fake = fake_llm(thinking=True)
    with pytest.raises(ValueError, match="사고 모드"):
        tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q", first_choice="get_weather")
    assert fake.chat_bodies() == []


def test_tool_errors_and_invented_tools_become_error_messages_the_model_can_read():
    calls = [{"name": "get_weather", "arguments": {"city": "달나라"}}, {"name": "delete_all", "arguments": {}}]
    llm, fake = fake_llm(weather_then_answer(calls))
    _, messages = tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q")
    tool_msgs = [m for m in messages if m.type == "tool"]
    assert [m.status for m in tool_msgs] == ["error", "error"]
    assert "지원하지 않는 도시" in tool_msgs[0].content and "알 수 없는 도구" in tool_msgs[1].content


def test_broken_argument_json_lands_in_invalid_tool_calls_and_is_answered():
    llm, fake = fake_llm(weather_then_answer([{"name": "get_weather", "arguments": '{"city": "서울"'}]))
    ai = llm.bind_tools(tools_mod.TOOLS).invoke("q")
    assert ai.tool_calls == [] and ai.invalid_tool_calls[0]["name"] == "get_weather"
    answer, messages = tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q")
    assert answer and [m.status for m in messages if m.type == "tool"] == ["error"]
    assert fake.chat_bodies()[-1]["messages"][-1]["role"] == "tool"


def test_loop_stops_when_the_model_never_finishes():
    llm, _ = fake_llm(lambda b: {"tool_calls": [PARALLEL[0]]})
    with pytest.raises(RuntimeError, match="3단계"):
        tools_mod.run_tool_loop(llm, tools_mod.TOOLS, "q", max_steps=3)


# ---------- 07: multimodal ----------
def test_receipt_image_is_small_readable_and_committed():
    committed = LABS / "data" / "ch03" / "receipt.png"
    assert committed.exists() and committed.stat().st_size < 100_000
    with Image.open(committed) as img:
        assert img.width >= 400 and img.height >= 400  # large enough for OCR, far below the 10 MB limit


def test_render_receipt_writes_a_png(tmp_path):
    if not any(Path(f).exists() for f in vision.FONTS):
        pytest.skip("no Korean font installed")
    out = vision.render_receipt(tmp_path / "r" / "receipt.png")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and out.stat().st_size < 100_000


def test_render_receipt_without_fonts_explains_what_to_do(tmp_path, monkeypatch):
    monkeypatch.setattr(vision, "FONTS", ["/nonexistent/font.ttf"])
    with pytest.raises(FileNotFoundError, match="FONTS"):
        vision.render_receipt(tmp_path / "x.png")


def test_image_block_is_a_base64_data_uri():
    block = vision.image_block(LABS / "data" / "ch03" / "receipt.png")
    assert block["type"] == "image_url"
    prefix, data = block["image_url"]["url"].split(",", 1)
    assert prefix == "data:image/png;base64" and base64.b64decode(data)[:4] == b"\x89PNG"


def test_image_and_text_reach_the_server_as_one_content_list():
    llm, fake = fake_llm(lambda b: {"content": "사과입니다"}, role="vision")
    path = LABS / "data" / "ch03" / "receipt.png"
    assert vision.ask_about_image(llm, path, "가장 비싼 품목은?") == "사과입니다"
    body = fake.chat_bodies()[0]
    content = body["messages"][0]["content"]
    assert [c["type"] for c in content] == ["image_url", "text"] and body["model"] == "qwen3.7-plus"
    assert content[1]["text"] == "가장 비싼 품목은?"


def test_langchain_v1_image_blocks_are_converted_to_image_url():
    llm, fake = fake_llm(role="vision")
    b64 = base64.b64encode((LABS / "data" / "ch03" / "receipt.png").read_bytes()).decode()
    llm.invoke([HumanMessage(content=[{"type": "image", "base64": b64, "mime_type": "image/png"}, {"type": "text", "text": "설명"}])])
    part = fake.chat_bodies()[0]["messages"][0]["content"][0]
    assert part["type"] == "image_url" and part["image_url"]["url"].startswith("data:image/png;base64,")


def test_ocr_uses_the_ocr_model_and_the_total_is_parsed_not_trusted():
    llm, fake = fake_llm(lambda b: {"content": "한강마트 합정점\n합계 12,300원"}, role="ocr", temperature=0.0)
    out = vision.ocr_receipt(llm, LABS / "data" / "ch03" / "receipt.png")
    assert out["total"] == 12300
    body = fake.chat_bodies()[0]
    assert body["model"] == "qwen-vl-ocr" and body["temperature"] == 0.0
    assert vision.parse_total("합계 12.300원") is None and vision.parse_total("사과 6,000원") is None


# ---------- 08: reliability ----------
def status_error(status, code, headers=None):
    return lambda request: error_response(status, code, "msg", headers)


@pytest.mark.parametrize(
    "status, code, retryable",
    [(400, "InvalidParameter", False), (400, "data_inspection_failed", False), (401, "invalid_api_key", False),
     (403, "Arrearage", False), (404, "model_not_found", False), (429, "Throttling.RateQuota", True),
     (429, "Throttling.AllocationQuota", True), (429, "Throttling.Concurrency", True), (500, "InternalError", True), (503, "ServiceUnavailable", True)],
)
def test_error_table(status, code, retryable):
    llm = llm_on(status_error(status, code), max_retries=0)
    with pytest.raises(openai.APIStatusError) as e:
        llm.invoke("q")
    assert (e.value.status_code, e.value.code) == (status, code)
    diag = reliab.classify_error(e.value)
    assert diag.retryable is retryable and diag.status == status and diag.advice


def test_timeout_and_connection_errors_are_retryable_diagnoses():
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    def down(request):
        raise httpx.ConnectError("down", request=request)

    for handler, code in ((slow, "timeout"), (down, "connection")):
        with pytest.raises(openai.APIConnectionError) as e:
            llm_on(handler, max_retries=0).invoke("q")
        diag = reliab.classify_error(e.value)
        assert diag.code == code and diag.retryable
    assert not reliab.classify_error(ValueError("x")).retryable


def test_sdk_retries_429_but_never_401_or_400():
    counts = {}

    def server(status, code):
        def handler(request):
            counts[code] = counts.get(code, 0) + 1
            return error_response(status, code, "m", {"retry-after-ms": "5"})
        return handler

    for status, code in ((429, "Throttling.RateQuota"), (401, "invalid_api_key"), (400, "InvalidParameter")):
        with pytest.raises(openai.APIStatusError):
            llm_on(server(status, code), max_retries=2).invoke("q")
    assert counts == {"Throttling.RateQuota": 3, "invalid_api_key": 1, "InvalidParameter": 1}


def test_sdk_retry_recovers_from_a_transient_429():
    attempts = itertools.count(1)

    def handler(request):
        if next(attempts) == 1:
            return error_response(429, "Throttling.BurstRate", "m", {"retry-after-ms": "5"})
        return scripted_server("복구됨")(request)

    assert llm_on(handler, max_retries=2).invoke("q").content == "복구됨"


def test_backoff_sleeps_grow_and_only_retryable_errors_are_retried():
    sleeps, calls = [], itertools.count(1)

    def flaky():
        if next(calls) < 4:
            raise openai.RateLimitError("slow down", response=httpx.Response(429, request=httpx.Request("POST", "http://x")), body=None)
        return "ok"

    assert reliab.call_with_backoff(flaky, attempts=4, base=1.0, sleep=sleeps.append, rng=random.Random(1)) == "ok"
    assert len(sleeps) == 3 and all(0 <= s <= cap for s, cap in zip(sleeps, (1, 2, 4)))

    sleeps.clear()
    with pytest.raises(ValueError):
        reliab.call_with_backoff(lambda: (_ for _ in ()).throw(ValueError("bad")), sleep=sleeps.append)
    assert sleeps == []


def test_backoff_gives_up_after_the_last_attempt():
    n = itertools.count(1)

    def always():
        next(n)
        raise openai.InternalServerError("down", response=httpx.Response(503, request=httpx.Request("POST", "http://x")), body=None)

    with pytest.raises(openai.InternalServerError):
        reliab.call_with_backoff(always, attempts=3, sleep=lambda s: None)
    assert next(n) == 4


def test_fallback_switches_to_the_cheap_model_on_overload_only():
    primary = llm_on(status_error(503, "ServiceUnavailable"), role="reasoning", max_retries=0)
    fake = FakeDashScope(responder=lambda b: {"content": "저렴한 모델의 답"})
    c, ac = fake.clients()
    cheap = llm_on(fake, role="cheap")
    assert reliab.with_fallback(primary, cheap).invoke("q").content == "저렴한 모델의 답"
    assert fake.chat_bodies()[0]["model"] == "qwen3.8-flash"

    bad_key = llm_on(status_error(401, "invalid_api_key"), role="reasoning", max_retries=0)
    spare = FakeDashScope()
    with pytest.raises(openai.AuthenticationError):
        reliab.with_fallback(bad_key, llm_on(spare, role="cheap")).invoke("q")
    assert spare.chat_bodies() == []  # a 401 would fail on the cheap model too: it must surface, not be hidden


def test_scripts_without_a_key_print_a_hint(capsys):
    for module in (tools_mod, vision, reliab):
        module.main()
        assert "DASHSCOPE_API_KEY" in capsys.readouterr().out


# ---------- 09: ChatOpenAI vs ChatQwen vs ChatTongyi ----------
def thinking_fake():
    fake = FakeDashScope(responder=lambda b: {"content": "391 입니다.", "reasoning": "17x23=391"} if b.get("enable_thinking") else {"content": "391"})
    c, ac = fake.clients()
    return fake, {"http_client": c, "http_async_client": ac}


def test_only_chatqwen_keeps_reasoning_and_default_usage():
    fake, clients = thinking_fake()
    result = dict(paths.compare(SETTINGS, **clients))
    assert result["ChatOpenAI"]["reasoning"] is False and result["ChatOpenAI"]["usage"] is False
    assert result["ChatOpenAI+usage"]["reasoning"] is False and result["ChatOpenAI+usage"]["usage"] is True
    assert result["ChatQwen"] == {"answer": "391 입니다.", "reasoning": True, "usage": True}
    bodies = fake.chat_bodies()
    assert all(b["enable_thinking"] is True for b in bodies)  # extra_body reaches the top level of the JSON body
    assert "stream_options" not in bodies[0] and bodies[1]["stream_options"] == {"include_usage": True}


def test_enable_thinking_as_a_chatopenai_field_fails_at_call_time():
    _, clients = thinking_fake()
    assert "enable_thinking" in paths.wrong_kwarg_error(SETTINGS, **clients)


def test_chatopenai_default_structured_output_sends_strict_json_schema():
    fake = FakeDashScope(responder=lambda b: {"content": json.dumps({"category": "결제", "urgency": 2, "summary": "s", "customer_name": None})})
    c, ac = fake.clients()
    llm = ChatOpenAI(model="qwen3.7-plus", api_key="test-key", base_url=SETTINGS.base_url, http_client=c, http_async_client=ac)
    llm.with_structured_output(structured.Ticket).invoke("q")
    fmt = fake.chat_bodies()[0]["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True


def test_chattongyi_signature_facts():
    facts = paths.tongyi_facts()
    assert facts == {"has_base_url": False, "has_temperature": False, "default_top_p": 0.8, "default_streaming": False}


def test_integration_script_runs_offline_by_default(capsys, monkeypatch):
    monkeypatch.setattr("sys.argv", ["09_integration_paths.py"])
    paths.main()
    out = capsys.readouterr().out
    assert "FakeDashScope" in out and "ChatQwen" in out and "reasoning_content=True" in out
