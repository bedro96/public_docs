"""Chapter 05 tests: the FastAPI backend (/chat, /chat/stream, abuse limits, session handling, static page)."""
import importlib.util
import json
import logging
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from qwenlab.fakes import ScriptedChatModel

CH05 = Path(__file__).resolve().parents[1] / "ch05_chatbot"
sys.path.insert(0, str(CH05))
import chat_core  # noqa: E402

spec = importlib.util.spec_from_file_location("ch05_web_api", CH05 / "05_web_api.py")
web = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = web
spec.loader.exec_module(web)

SECRET = b"k" * 32
IDS = web.SessionSigner(SECRET)
SID_A, SID_B = IDS.issue(), IDS.issue()  # ids the test app (same secret) accepts as server-issued


def knows_name(messages) -> str:
    return "민수님입니다." if any("민수" in m.text for m in messages if m.type == "human") else "모르겠습니다."


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def make_client(responder=knows_name, **kw):
    kw.setdefault("secret", SECRET)
    llm = ScriptedChatModel(responses=[responder], repeat_last=True)
    graph = chat_core.build_graph(lambda role, thinking: llm, checkpointer=InMemorySaver())
    return TestClient(web.create_app(graph, **kw)), graph


def parse_sse(text: str) -> list[tuple[str, dict]]:
    frames = [f for f in text.split("\n\n") if f.strip()]
    return [(f.split("\n")[0].removeprefix("event: "), json.loads(f.split("\n")[1].removeprefix("data: "))) for f in frames]


def test_chat_issues_a_session_id_and_the_same_id_continues_the_conversation():
    client, _ = make_client()
    first = client.post("/chat", json={"message": "저는 민수입니다."}).json()
    assert len(first["session_id"]) >= 16 and first["reply"] == "민수님입니다."
    again = client.post("/chat", json={"message": "제 이름은요?", "session_id": first["session_id"]}).json()
    assert again["reply"] == "민수님입니다." and again["session_id"] == first["session_id"]
    other = client.post("/chat", json={"message": "제 이름은요?"}).json()
    assert other["reply"] == "모르겠습니다." and other["session_id"] != first["session_id"]


def test_two_sessions_do_not_see_each_other_and_delete_erases_the_thread():
    client, graph = make_client()
    client.post("/chat", json={"message": "저는 민수입니다.", "session_id": SID_A})
    assert client.post("/chat", json={"message": "제 이름은요?", "session_id": SID_B}).json()["reply"] == "모르겠습니다."
    assert client.delete(f"/chat/{SID_A}").status_code == 204
    assert graph.get_state({"configurable": {"thread_id": SID_A}}).values == {}
    assert client.post("/chat", json={"message": "제 이름은요?", "session_id": SID_A}).json()["reply"] == "모르겠습니다."


@pytest.mark.parametrize("body", [
    {"message": ""}, {"message": "가" * 501}, {"message": "안녕", "session_id": "short"},
    {"message": "안녕", "session_id": "../../etc/passwd-aaaaaaaaaaaa"}, {"message": "안녕", "session_id": "a" * 65},
])
def test_invalid_input_is_rejected_before_the_model_runs(body):
    llm = ScriptedChatModel(responses=[])
    client = TestClient(web.create_app(chat_core.build_graph(lambda r, t: llm, checkpointer=InMemorySaver())))
    assert client.post("/chat", json=body).status_code == 422 and llm.calls == []


@pytest.mark.parametrize("route", ["/chat", "/chat/stream"])
def test_a_session_id_the_server_never_issued_is_refused_and_no_one_can_read_or_join_that_thread(route):
    client, graph = make_client()
    forged = "a" * 16  # well-formed, but chosen by the client
    for sid in (forged, "a" * 44, SID_A[:-1] + ("A" if SID_A[-1] != "A" else "B"), web.SessionSigner(b"x" * 32).issue()):
        res = client.post(route, json={"message": "저는 민수입니다.", "session_id": sid})
        assert res.status_code == 404 and "event:" not in res.text, sid
        assert graph.get_state({"configurable": {"thread_id": sid}}).values == {}


def test_two_clients_cannot_share_history_by_choosing_the_same_session_id():
    client, _ = make_client()
    forged = "a" * 16
    one = client.post("/chat", json={"message": "저는 민수입니다.", "session_id": forged})
    two = client.post("/chat", json={"message": "제 이름은요?", "session_id": forged})
    assert one.status_code == two.status_code == 404
    mine = client.post("/chat", json={"message": "저는 민수입니다."}).json()["session_id"]
    assert mine != forged and client.post("/chat", json={"message": "제 이름은요?"}).json()["reply"] == "모르겠습니다."


def test_a_session_issued_by_one_server_secret_is_not_valid_on_another():
    first, _ = make_client(secret=b"1" * 32)
    sid = first.post("/chat", json={"message": "저는 민수입니다."}).json()["session_id"]
    second, _ = make_client(secret=b"2" * 32)
    assert second.post("/chat", json={"message": "제 이름은요?", "session_id": sid}).status_code == 404


def test_delete_refuses_ids_the_server_never_issued():
    client, graph = make_client()
    client.post("/chat", json={"message": "저는 민수입니다.", "session_id": SID_A})
    assert client.delete("/chat/" + "a" * 16).status_code == 404
    assert graph.get_state({"configurable": {"thread_id": SID_A}}).values != {}


def test_delete_with_a_malformed_session_id_is_rejected():
    client, _ = make_client()
    assert client.delete("/chat/short").status_code == 422


def test_per_session_rate_limit_returns_429_with_retry_after_and_recovers_with_time():
    clock = Clock()
    client, _ = make_client(session_limit=(2, 60.0), clock=clock)
    send = lambda sid=SID_A: client.post("/chat", json={"message": "안녕", "session_id": sid})  # noqa: E731
    assert [send().status_code, send().status_code, send().status_code] == [200, 200, 429]
    assert send().headers["retry-after"] == "60" and send(SID_B).status_code == 200
    clock.now = 61.0
    assert send().status_code == 200


def test_per_ip_limit_stops_a_client_that_asks_for_new_sessions_over_and_over():
    client, _ = make_client(session_limit=(100, 60.0), ip_limit=(3, 60.0), clock=Clock())
    codes = [client.post("/chat", json={"message": "안녕"}).status_code for i in range(5)]  # a new session every time
    assert codes == [200, 200, 200, 429, 429]


def test_a_two_megabyte_body_is_refused_with_413_before_the_model_or_the_json_parser_sees_it():
    llm = ScriptedChatModel(responses=[])
    client = TestClient(web.create_app(chat_core.build_graph(lambda r, t: llm, checkpointer=InMemorySaver())))
    padded = json.dumps({"message": "안녕", "extra": "x" * 2_000_000})
    res = client.post("/chat", content=padded, headers={"content-type": "application/json"})
    assert res.status_code == 413 and res.json()["detail"] == web.TOO_BIG and llm.calls == []
    assert client.post("/chat/stream", content=padded, headers={"content-type": "application/json"}).status_code == 413


def test_a_declared_oversized_body_is_refused_without_reading_a_single_byte_of_it():
    import asyncio

    reached, sent = [], []

    async def inner(scope, receive, send):
        reached.append(True)

    async def receive():
        raise AssertionError("the body must not be read")

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "headers": [(b"content-length", b"2000000")]}
    asyncio.run(web.BodyLimit(inner, max_bytes=8192)(scope, receive, send))
    assert reached == [] and sent[0]["status"] == 413


def test_a_chunked_body_without_content_length_is_cut_off_while_streaming():
    client, _ = make_client()
    chunks = iter([b'{"message": "hi", "extra": "', *([b"x" * 4096] * 600), b'"}'])  # a generator body is sent chunked
    res = client.post("/chat", content=chunks, headers={"content-type": "application/json"})
    assert res.status_code == 413


def test_a_body_at_the_message_limit_still_passes_even_when_every_character_is_escaped():
    client, _ = make_client()
    worst = json.dumps({"message": "😀" * 500}, ensure_ascii=True)  # 12 bytes per character on the wire
    assert len(worst) > 6000
    res = client.post("/chat", content=worst, headers={"content-type": "application/json"})
    assert res.status_code == 200


def test_model_failure_returns_502_without_leaking_the_error_text():
    def boom(messages):
        raise RuntimeError("secret-internal-detail sk-test")

    client, _ = make_client(boom)
    res = client.post("/chat", json={"message": "안녕"})
    assert res.status_code == 502 and "secret" not in res.text and res.json()["detail"] == web.FAILED


def test_stream_emits_session_tokens_and_done_in_order():
    client, _ = make_client(lambda m: "평일 아홉 시부터 운영합니다.")
    res = client.post("/chat/stream", json={"message": "운영 시간은요?", "session_id": SID_A})
    assert res.headers["content-type"].startswith("text/event-stream") and res.headers["cache-control"] == "no-cache"
    events = parse_sse(res.text)
    assert events[0] == ("session", {"session_id": SID_A}) and events[-1] == ("done", {})
    tokens = [d["text"] for e, d in events if e == "token"]
    assert len(tokens) > 3 and "".join(tokens) == "평일 아홉 시부터 운영합니다."


def test_stream_failure_is_an_error_event_with_a_generic_message_and_no_done():
    def boom(messages):
        raise RuntimeError("secret-internal-detail")

    client, _ = make_client(boom)
    events = parse_sse(client.post("/chat/stream", json={"message": "안녕"}).text)
    assert [e for e, _ in events] == ["session", "error"] and "secret" not in json.dumps(events, ensure_ascii=False)


def test_stream_is_rate_limited_before_any_event_is_sent():
    client, _ = make_client(session_limit=(1, 60.0), clock=Clock())
    ok = client.post("/chat/stream", json={"message": "안녕", "session_id": SID_A})
    blocked = client.post("/chat/stream", json={"message": "안녕", "session_id": SID_A})
    assert ok.status_code == 200 and blocked.status_code == 429 and "event:" not in blocked.text


def test_logs_carry_a_session_prefix_and_a_length_but_never_the_message():
    client, _ = make_client()
    records: list[logging.LogRecord] = []

    class Grab(logging.Handler):
        def emit(self, record):
            records.append(record)

    web.log.addHandler(grab := Grab())
    web.log.setLevel(logging.INFO)
    try:
        client.post("/chat", json={"message": "내 번호는 010-1234-5678", "session_id": SID_A})
    finally:
        web.log.removeHandler(grab)
    text = " ".join(r.getMessage() for r in records)
    assert f"sid={SID_A[:6]}" in text and "chars=" in text and "010" not in text and SID_A not in text


def test_cors_headers_only_appear_when_origins_are_configured():
    plain, _ = make_client()
    cors, _ = make_client(allow_origins=["https://example.com"])
    headers = {"Origin": "https://example.com", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in plain.options("/chat", headers=headers).headers
    allowed = cors.options("/chat", headers={**headers, "Access-Control-Request-Headers": "content-type"})
    assert allowed.headers["access-control-allow-origin"] == "https://example.com"
    evil = cors.options("/chat", headers={**headers, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_index_serves_the_static_page_which_uses_textcontent_and_the_stream_endpoint():
    client, _ = make_client()
    res = client.get("/")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/html")
    assert "/chat/stream" in res.text and "textContent" in res.text and "innerHTML" not in res.text


PAGE_HARNESS = r"""
const els = {};
const el = (id) => els[id] ??= {id, value: "", disabled: false, textContent: "", className: "", children: [], listeners: {},
  addEventListener(t, f) { this.listeners[t] = f; }, append(c) { this.children.push(c); }, before() {}, focus() {}, scrollTop: 0, scrollHeight: 0};
const store = new Map(Object.entries(JSON.parse(process.env.SESSION || "{}")));
globalThis.document = {getElementById: el, createElement: () => ({textContent: "", className: "", before() {}})};
globalThis.sessionStorage = {getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: (k) => store.delete(k)};
let release, calls = [];
globalThis.fetch = (url, init) => {
  calls.push(JSON.parse(init.body));
  const status = Number(process.env.STATUS);
  const frames = 'event: session\ndata: {"session_id": "S1"}\n\nevent: token\ndata: {"text": "ok"}\n\nevent: done\ndata: {}\n\n';
  const body = new ReadableStream({start(c) { c.enqueue(new TextEncoder().encode(frames)); c.close(); }});
  return new Promise((res) => { release = () => res({ok: status === 200, status, body}); });
};
for (const id of ["f", "m", "b", "t", "log"]) el(id);
(0, eval)(process.env.SCRIPT);
const submit = () => els.f.listeners.submit({preventDefault() {}});
(async () => {
  els.m.value = "첫 번째"; const first = submit();
  const during = {disabled: els.m.disabled, button: els.b.disabled};
  els.m.value = "두 번째"; const second = submit();  // a second send while the first has no session id yet
  release(); await first; await second;
  console.log(JSON.stringify({calls: calls.length, during, after: {disabled: els.m.disabled, button: els.b.disabled},
    sid: sessionStorage.getItem("sid"), sentSid: calls[0].session_id}));
})();
"""


def run_page(status: int, session: dict | None = None) -> dict:
    html = (CH05 / "static" / "chat.html").read_text(encoding="utf-8")
    script = re.search(r"<script>(.*)</script>", html, re.S).group(1)
    env = {"SCRIPT": script, "STATUS": str(status), "SESSION": json.dumps(session or {}), "PATH": "/usr/bin:/bin:/usr/local/bin"}
    out = subprocess.run(["node", "-e", PAGE_HARNESS], env=env, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page script")
def test_page_sends_one_request_at_a_time_and_locks_the_input_until_the_session_id_arrives():
    seen = run_page(200)
    assert seen["calls"] == 1 and seen["during"] == {"disabled": True, "button": True}
    assert seen["after"] == {"disabled": False, "button": False} and seen["sid"] == "S1" and seen["sentSid"] is None


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the page script")
def test_page_forgets_a_session_the_server_rejects_with_404():
    seen = run_page(404, {"sid": "stale"})
    assert seen["sentSid"] == "stale" and seen["sid"] is None and seen["after"]["disabled"] is False


def test_main_without_key_prints_hint(capsys):
    web.main()
    assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
