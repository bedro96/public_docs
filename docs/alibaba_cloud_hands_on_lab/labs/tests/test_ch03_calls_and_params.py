"""Chapter 03, part 1: raw SDK / wire format, ChatQwen basics, generation parameters (all offline)."""
import asyncio
import json
import threading
import time

import httpx
import pytest
from openai import OpenAI

from ch0304_helpers import SETTINGS, fake_llm, llm_on, load_script, scripted_server
from qwenlab.fakes import FakeDashScope

raw = load_script("ch03_models/01_raw_sdk_and_wire.py")
basics = load_script("ch03_models/02_chatqwen_basics.py")
params = load_script("ch03_models/03_generation_params.py")


# ---------- 01: the wire format ----------
def test_sdk_and_plain_http_send_the_same_body():
    fake = FakeDashScope(responder=lambda b: {"content": "비빔밥, 불고기, 김치찌개"})
    c, _ = fake.clients()
    sdk = OpenAI(api_key="test-key", base_url=SETTINGS.base_url, http_client=c)
    assert raw.ask_with_sdk(sdk, "qwen3.7-plus", raw.QUESTION) == "비빔밥, 불고기, 김치찌개"
    data = raw.ask_with_httpx(c, SETTINGS.base_url, "test-key", "qwen3.7-plus", raw.QUESTION)
    assert data["choices"][0]["message"]["content"] == "비빔밥, 불고기, 김치찌개"
    sdk_body, http_body = fake.chat_bodies()
    assert sdk_body == http_body  # extra_body is merged at the top level, exactly like writing the JSON by hand
    assert http_body["enable_thinking"] is False and http_body["messages"][0]["role"] == "system"
    assert fake.requests[0]["headers"]["authorization"] == "Bearer test-key"
    assert fake.requests[1]["path"] == "/compatible-mode/v1/chat/completions"


def test_manual_sse_parsing_ignores_the_usage_chunk():
    fake = FakeDashScope(responder=lambda b: {"content": "안녕하세요 반갑습니다"})
    c, _ = fake.clients()
    assert "".join(raw.iter_sse_text(c, SETTINGS.base_url, "test-key", "m", "hi")) == "안녕하세요 반갑습니다"
    body = fake.chat_bodies()[0]
    assert body["stream"] is True and body["stream_options"] == {"include_usage": True}


def test_wrong_key_is_a_401_with_a_readable_body():
    c, _ = FakeDashScope(api_key="right").clients()
    with pytest.raises(httpx.HTTPStatusError) as e:
        raw.ask_with_httpx(c, SETTINGS.base_url, "wrong", "m", "hi")
    assert e.value.response.status_code == 401


# ---------- 02: ChatQwen basics ----------
def test_history_keeps_roles_and_the_honorific_persona():
    llm, fake = fake_llm(lambda b: {"content": "네, 가능합니다."})
    assert basics.ask(llm, "수리 기간은요?").content == "네, 가능합니다."
    roles = [m["role"] for m in fake.chat_bodies()[0]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert "존댓말" in fake.chat_bodies()[0]["messages"][0]["content"]


def test_stream_chunks_add_up_and_the_sum_carries_the_usage():
    llm, fake = fake_llm(lambda b: {"content": "하나 둘 셋"})
    assert "".join(basics.stream_answer(llm, "q")) == "하나 둘 셋"
    text, usage = basics.stream_with_usage(llm, "q")
    assert text == "하나 둘 셋"
    assert usage["total_tokens"] == 20
    assert fake.chat_bodies()[-1]["stream_options"] == {"include_usage": True}


def test_usage_rides_on_one_empty_chunk_of_its_own_not_only_on_the_sum():
    llm, _ = fake_llm(lambda b: {"content": "하나 둘 셋"})
    chunks = list(llm.stream(basics.build_history("q")))
    carrying = [c for c in chunks if c.usage_metadata]
    assert len(carrying) == 1 and carrying[0].content == "" and carrying[0].usage_metadata["total_tokens"] == 20
    assert chunks[-1].usage_metadata is None and chunks.index(carrying[0]) < len(chunks) - 1  # not the last chunk
    assert all(c.usage_metadata is None for c in chunks if c.content)


def test_async_invoke_and_astream():
    llm, fake = fake_llm(lambda b: {"content": "확인했습니다"})
    assert asyncio.run(basics.ask_many(llm, ["a", "b", "c"])) == ["확인했습니다"] * 3
    assert asyncio.run(basics.astream_answer(llm, "q")) == "확인했습니다"
    assert len(fake.chat_bodies()) == 4


def _concurrency_probe():
    lock, state = threading.Lock(), {"now": 0, "max": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        with lock:
            state["now"] += 1
            state["max"] = max(state["max"], state["now"])
        time.sleep(0.05)
        with lock:
            state["now"] -= 1
        return scripted_server("translated")(request)

    return handler, state


def test_batch_respects_max_concurrency():
    handler, state = _concurrency_probe()
    llm = llm_on(handler)
    assert basics.translate_batch(llm, ["a", "b", "c", "d", "e", "f"], max_concurrency=2) == ["translated"] * 6
    assert state["max"] <= 2
    handler, state = _concurrency_probe()
    llm_on(handler).batch(["a"] * 6)  # no limit: the default thread pool sends them together
    assert state["max"] > 2


# ---------- 03: generation parameters ----------
def test_parameters_reach_the_request_body_top_level():
    llm, fake = fake_llm(lambda b: {"content": "ok"}, temperature=0.0, top_p=None, seed=42, stop=["\n"], max_tokens=50)
    llm.invoke("hi")
    body = fake.chat_bodies()[0]
    assert (body["temperature"], body["seed"], body["stop"], body["max_tokens"]) == (0.0, 42, ["\n"], 50)


def test_temperature_none_is_omitted_and_top_k_rides_in_extra_body():
    fake = FakeDashScope()
    c, ac = fake.clients()
    llm = params.get_chat_model("chat", settings=SETTINGS, http_client=c, http_async_client=ac, **params.sampling_kwargs(top_p=0.9), extra_body={"top_k": 20})
    llm.invoke("hi")
    body = fake.chat_bodies()[0]
    assert "temperature" not in body and body["top_p"] == 0.9
    assert body["top_k"] == 20 and body["enable_thinking"] is False  # extra_body is merged with enable_thinking


def test_sampling_kwargs_refuses_both_knobs():
    with pytest.raises(ValueError):
        params.sampling_kwargs(temperature=0.5, top_p=0.9)
    assert params.sampling_kwargs(temperature=0.2) == {"temperature": 0.2}


def test_per_call_kwargs_override_constructor_values():
    llm, fake = fake_llm(lambda b: {"content": "ok"}, max_tokens=500)
    llm.invoke("hi", max_tokens=10, stop=["\n"], seed=1)
    body = fake.chat_bodies()[0]
    assert (body["max_tokens"], body["stop"], body["seed"]) == (10, ["\n"], 1)


def test_truncation_is_detected_and_retried_with_more_room():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        limit = json.loads(request.content)["max_tokens"]
        calls.append(limit)
        return scripted_server("잘린 답" if limit < 200 else "완성된 답변입니다.", finish="length" if limit < 200 else "stop")(request)

    llm = llm_on(handler)
    first = llm.invoke("q", max_tokens=60)
    assert params.is_truncated(first) and first.response_metadata["finish_reason"] == "length"
    calls.clear()
    done = params.ask_until_complete(llm, "q", first_limit=60, factor=4)
    assert calls == [60, 240] and done.content == "완성된 답변입니다." and not params.is_truncated(done)


def test_presets_build_models_that_send_what_they_say():
    fake = FakeDashScope()
    c, ac = fake.clients()
    for name in params.PRESETS:
        params.make_model(name, settings=SETTINGS, http_client=c, http_async_client=ac).invoke("hi")
    bodies = dict(zip(params.PRESETS, fake.chat_bodies()))
    assert bodies["정확·재현"]["seed"] == 42 and bodies["정확·재현"]["temperature"] == 0.0
    assert "temperature" not in bodies["다양한 표현"] and bodies["다양한 표현"]["top_p"] == 0.95
    assert bodies["짧게"]["max_tokens"] == 60 and bodies["한 줄만"]["stop"] == ["\n"]


def test_scripts_without_a_key_print_a_hint_and_exit_cleanly(capsys):
    for module in (raw, basics, params):
        module.main()
        assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
