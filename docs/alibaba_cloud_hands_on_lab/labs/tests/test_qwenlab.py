"""qwenlab shared module tests: config resolution, model factories against FakeDashScope, fakes."""
import json

import pytest
from pydantic import BaseModel

from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.fakes import FakeDashScope, FakeEmbeddings, ScriptedChatModel, tool_call_message
from qwenlab.models import get_chat_model, get_embeddings, get_reranker, get_structured_model


def test_settings_default_and_overrides():
    s = load_settings({})
    assert s.base_url == "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    assert s.api_key is None and s.model_for("chat") == "qwen3.7-plus"
    assert s.rerank_base_url.endswith("/compatible-api/v1")
    w = load_settings({"DASHSCOPE_WORKSPACE_ID": "ws123", "QWEN_CHAT_MODEL": "qwen-plus"})
    assert w.base_url == "https://ws123.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
    assert w.model_for("chat") == "qwen-plus"
    assert load_settings({"DASHSCOPE_BASE_URL": "http://x/compatible-mode/v1/"}).base_url == "http://x/compatible-mode/v1"
    with pytest.raises(ValueError):
        load_settings({"QWEN_REGION": "mars"})


def test_us_region_requires_workspace_or_base_url():
    with pytest.raises(ValueError) as e:
        load_settings({"QWEN_REGION": "us"})
    assert "DASHSCOPE_WORKSPACE_ID" in str(e.value) and "DASHSCOPE_BASE_URL" in str(e.value)
    assert "워크스페이스" in str(e.value) and "has no documented shared domain" in str(e.value)
    us = load_settings({"QWEN_REGION": "US", "DASHSCOPE_WORKSPACE_ID": "ws9"})
    assert us.base_url == "https://ws9.us-east-1.maas.aliyuncs.com/compatible-mode/v1"
    assert us.rerank_base_url == "https://ws9.us-east-1.maas.aliyuncs.com/compatible-api/v1"
    explicit = load_settings({"QWEN_REGION": "us", "DASHSCOPE_BASE_URL": "http://x/compatible-mode/v1"})
    assert explicit.base_url == "http://x/compatible-mode/v1"


def test_missing_key_message_is_bilingual_and_actionable():
    with pytest.raises(MissingApiKeyError) as e:
        get_chat_model(settings=load_settings({}))
    assert "DASHSCOPE_API_KEY" in str(e.value) and "챕터 02" in str(e.value)


def test_chat_model_request_shape():
    fake = FakeDashScope(responder=lambda b: {"content": "안녕하세요"})
    c, ac = fake.clients()
    llm = get_chat_model(settings=load_settings({"DASHSCOPE_API_KEY": "test-key"}), http_client=c, http_async_client=ac)
    assert llm.invoke("hi").content == "안녕하세요"
    req = fake.requests[-1]
    assert req["path"] == "/compatible-mode/v1/chat/completions"
    assert req["headers"]["authorization"] == "Bearer test-key"
    body = req["json"]
    assert body["model"] == "qwen3.7-plus" and body["enable_thinking"] is False and body["stream"] is False


def test_thinking_streams_and_keeps_reasoning():
    fake = FakeDashScope(responder=lambda b: {"content": "정답은 42", "reasoning": "먼저 생각해 보면"})
    c, ac = fake.clients()
    llm = get_chat_model("reasoning", thinking=True, thinking_budget=256, settings=load_settings({"DASHSCOPE_API_KEY": "test-key"}), http_client=c, http_async_client=ac)
    msg = llm.invoke("질문")
    body = fake.chat_bodies()[-1]
    assert body["stream"] is True and body["enable_thinking"] is True and body["thinking_budget"] == 256
    assert msg.content.strip() == "정답은 42"
    assert "생각해" in msg.additional_kwargs["reasoning_content"]


def test_structured_model_is_separate_instance_and_parses():
    class Person(BaseModel):
        name: str
        age: int

    fake = FakeDashScope(responder=lambda b: {"tool_calls": [{"name": "Person", "arguments": {"name": "민수", "age": 7}}]})
    c, ac = fake.clients()
    st = get_structured_model(Person, settings=load_settings({"DASHSCOPE_API_KEY": "test-key"}), http_client=c, http_async_client=ac)
    assert st.invoke("민수는 7살") == Person(name="민수", age=7)
    body = fake.chat_bodies()[-1]
    assert body["tool_choice"]["function"]["name"] == "Person"


def test_embeddings_batching_respects_limit_of_10():
    fake = FakeDashScope()
    c, ac = fake.clients()
    emb = get_embeddings(load_settings({"DASHSCOPE_API_KEY": "test-key"}), http_client=c, http_async_client=ac)
    vecs = emb.embed_documents([f"문장 {i}" for i in range(23)])
    assert len(vecs) == 23 and len(vecs[0]) == 1024
    posts = [r for r in fake.requests if r["path"].endswith("/embeddings")]
    assert [len(p["json"]["input"]) for p in posts] == [10, 10, 3]
    assert all(isinstance(x, str) for p in posts for x in p["json"]["input"])  # not token ids


def test_embeddings_default_config_would_fail_like_the_real_api():
    """Documents WHY check_embedding_ctx_length=False matters: the default sends token ids and gets a 400."""
    from langchain_openai import OpenAIEmbeddings

    fake = FakeDashScope()
    c, ac = fake.clients()
    bad = OpenAIEmbeddings(model="text-embedding-v4", api_key="test-key", base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1", http_client=c, http_async_client=ac)
    with pytest.raises(Exception) as e:
        bad.embed_documents(["안녕"])
    assert "400" in str(e.value) or "neither str" in str(e.value)


def test_reranker_orders_by_relevance_and_hits_compatible_api():
    fake = FakeDashScope()
    c, _ = fake.clients()
    rr = get_reranker(load_settings({"DASHSCOPE_API_KEY": "test-key"}), top_n=2, http_client=c)
    ranked = rr.rerank("서울 날씨", ["부산 맛집 추천", "오늘 서울 날씨는 맑음", "주식 시장 동향"])
    assert ranked[0][0] == 1 and len(ranked) == 2
    assert fake.requests[-1]["path"] == "/compatible-api/v1/reranks"
    assert fake.requests[-1]["json"]["model"] == "qwen3-rerank"


def test_wrong_key_gives_401():
    fake = FakeDashScope(api_key="right")
    c, ac = fake.clients()
    llm = get_chat_model(settings=load_settings({"DASHSCOPE_API_KEY": "wrong"}), http_client=c, http_async_client=ac, max_retries=0)
    with pytest.raises(Exception) as e:
        llm.invoke("hi")
    assert "401" in str(e.value) or "Incorrect API key" in str(e.value)


def test_scripted_chat_model_and_tools():
    m = ScriptedChatModel(responses=[tool_call_message("add", {"a": 1, "b": 2}), "3 입니다"])
    first = m.bind_tools([]).invoke("1+2?")
    assert first.tool_calls[0]["name"] == "add"
    assert m.invoke("계속").content == "3 입니다"
    assert len(m.calls) == 2
    with pytest.raises(IndexError):
        m.invoke("더")
    chunks = list(ScriptedChatModel(responses=["하나 둘 셋"]).stream("x"))
    assert "".join(c.content for c in chunks) == "하나 둘 셋"


def test_scripted_structured_output():
    class Out(BaseModel):
        label: str

    m = ScriptedChatModel(responses=[{"label": "환불"}])
    assert m.with_structured_output(Out).invoke("x") == Out(label="환불")


def test_fake_embeddings_prefer_similar_text():
    e = FakeEmbeddings()
    q = e.embed_query("연차휴가 신청 방법")
    close = e.embed_documents(["연차휴가는 사내 포털에서 신청합니다"])[0]
    far = e.embed_documents(["주차장 이용 시간 안내"])[0]
    dot = lambda a, b: sum(x * y for x, y in zip(a, b))
    assert dot(q, close) > dot(q, far)
    assert json.dumps(q)  # plain floats
