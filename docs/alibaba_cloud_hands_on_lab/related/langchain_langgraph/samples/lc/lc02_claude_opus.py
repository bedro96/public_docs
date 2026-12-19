"""lc02 - Claude Opus 5.5 on Foundry through LangChain (Entra ID, Anthropic Messages API).

Purpose : show the one connection style that keeps Entra tokens fresh (common.opus()), prove the wire format
          against a mock transport, play a tool_use turn through create_agent, and switch Astra <-> Opus per call.
Run     : cd samples && . .venv/bin/activate && az login
          export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/      # part 3 (Astra, live)
          export ANTHROPIC_FOUNDRY_RESOURCE=<res>     # optional: part 4 sends ONE real request to that resource
          python lc/lc02_claude_opus.py
Expected: 1) header table  2) wire assertions OK + tool_use roundtrip  3) opus/astra answers  4) real DeploymentNotFound
Status  : Mock-tested (httpx2.MockTransport; no Opus 5.5 deployment exists in the test subscription).
          Part 3 Astra call = Live-tested.  Part 4 = real 404 (proves Entra auth + routing, not generation).

Responses API vs Messages API: Claude on Foundry exposes ONLY the Messages API (POST <res>/anthropic/v1/messages);
there is no /responses for Claude. Messages is stateless (resend the history; no previous_response_id/store), uses
tool_use/tool_result content blocks, and Opus 5.5 takes `output_config.effort` + adaptive thinking (never budget_tokens).
"""

import json
import os
import sys
from pathlib import Path

import httpx2  # anthropic>=2 is built on httpx2, so httpx.MockTransport is silently ignored
from azure.core.credentials import AccessToken
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import astra, opus  # noqa: E402

from langchain.agents import create_agent  # noqa: E402
from langchain.agents.middleware import ModelRequest, wrap_model_call  # noqa: E402
from langchain.tools import tool  # noqa: E402
from langchain_anthropic import ChatAnthropic  # noqa: E402

REAL_RESOURCE = os.environ.get("ANTHROPIC_FOUNDRY_RESOURCE")  # remembered for the optional live probe (part 4)
os.environ["ANTHROPIC_FOUNDRY_RESOURCE"] = "myres"  # deterministic host for the mock: myres.services.ai.azure.com


class FakeCred:  # stands in for DefaultAzureCredential: fixed token, records the requested scope
    scopes: tuple = ()

    def get_token(self, *scopes, **kw):
        FakeCred.scopes = scopes
        return AccessToken("ENTRA-TOKEN", 9_999_999_999)


@tool
def get_weather(city: str) -> str:
    """Current weather for a city."""
    return f"{city}: 21C, clear"


def msg(content: list, stop: str) -> dict:  # minimal valid /v1/messages response
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5", "content": content,
            "stop_reason": stop, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 5}}


def mock_client(model, replies: list, seen: list) -> None:
    """Swap the SDK's HTTP client for a scripted one; `seen` collects the raw requests."""
    def handler(req: httpx2.Request) -> httpx2.Response:
        seen.append(req)
        return httpx2.Response(200, json=replies[len(seen) - 1])

    c = model._client  # anthropic client (cached_property)
    c._client = httpx2.Client(base_url=c.base_url, transport=httpx2.MockTransport(handler))


# 1) which header does each style send?  (what matters: Entra tokens expire after ~1 h)
print("== 1) auth header per connection style")
URL = "https://myres.services.ai.azure.com/anthropic"
styles = {  # name -> (factory, does the token refresh per request?)
    "opus() Entra (RECOMMENDED)": (lambda: opus(credential=FakeCred(), reasoning_effort="high"), "yes"),
    "opus() API key": (lambda: opus(credential="KEY"), "n/a (static key)"),
    "ChatAnthropic(api_key=...)": (lambda: ChatAnthropic(model="claude-opus-5-5", base_url=URL, api_key="KEY"), "no"),
    "ChatAnthropic(default_headers=Bearer)": (lambda: ChatAnthropic(
        model="claude-opus-5-5", base_url=URL, api_key="x", default_headers={"Authorization": "Bearer STATIC"}), "no"),
}
for name, (make, refresh) in styles.items():
    seen: list = []
    m = make()
    mock_client(m, [msg([{"type": "text", "text": "ok"}], "end_turn")], seen)
    m.invoke("hi")
    h = {k: v[:20] for k, v in seen[0].headers.items() if k in ("authorization", "x-api-key", "api-key")}
    print(f"{name:<38} headers={h}  refreshes token: {refresh}")
print("scope requested by opus():", FakeCred.scopes)

# 2) tool_use turn through create_agent + assertions on the wire format
print("\n== 2) agent roundtrip over the mock (tool_use -> tool_result -> answer)")
seen = []
think = {"type": "thinking", "thinking": "Need the weather tool.", "signature": "sig-abc"}
use = {"type": "tool_use", "id": "toolu_1", "name": "get_weather", "input": {"city": "Seoul"}}
model = opus(credential=FakeCred(), reasoning_effort="high")
mock_client(model, [msg([think, use], "tool_use"), msg([{"type": "text", "text": "Seoul is 21C and clear."}], "end_turn")], seen)
out = create_agent(model, tools=[get_weather]).invoke({"messages": "Weather in Seoul?"})
r1, r2 = seen[0], seen[1]
b1, b2 = json.loads(r1.content), json.loads(r2.content)
assert str(r1.url) == "https://myres.services.ai.azure.com/anthropic/v1/messages", r1.url
assert r1.headers["authorization"] == "Bearer ENTRA-TOKEN" and r1.headers["anthropic-version"] == "2023-06-01"
assert b1["model"] == "claude-opus-5-5" and b1["tools"][0]["name"] == "get_weather"  # model = DEPLOYMENT name
assert b1["output_config"] == {"effort": "high"} and b1["thinking"]["type"] == "adaptive"
assert "budget_tokens" not in r1.content.decode(), "Opus 5.5 rejects budget_tokens with 400"
assert [c["type"] for c in b2["messages"][1]["content"]] == ["thinking", "tool_use"]  # thinking + signature echoed back
assert b2["messages"][2]["content"][0]["type"] == "tool_result" and b2["messages"][2]["content"][0]["tool_use_id"] == "toolu_1"
print("assertions OK: path /anthropic/v1/messages, Bearer, anthropic-version, model=deployment, effort, adaptive thinking")
print("request body 1:", {k: b1[k] for k in ("model", "max_tokens", "thinking", "output_config")})
print("messages:", [type(m).__name__ for m in out["messages"]], "->", out["messages"][-1].text)


# 3) provider switching: ONE agent, model chosen per call (Entra for both; no code path differs)
class Ctx(BaseModel):
    model: str = "astra"


@wrap_model_call
def pick_model(request: ModelRequest, handler):
    ctx = request.runtime.context
    chosen = model if ctx.model == "opus" else astra(reasoning={"effort": "low"})  # tools are bound AFTER the override
    return handler(request.override(model=chosen))


print("\n== 3) switch provider per call (wrap_model_call + context)")
seen.clear()
agent = create_agent(model, tools=[get_weather], middleware=[pick_model], context_schema=Ctx)
mock_client(model, [msg([use], "tool_use"), msg([{"type": "text", "text": "Opus says 21C."}], "end_turn")], seen)
print("opus :", agent.invoke({"messages": "Weather in Seoul?"}, context=Ctx(model="opus"))["messages"][-1].text)
if os.environ.get("FOUNDRY_OPENAI_BASE_URL"):
    print("astra:", agent.invoke({"messages": "Weather in Seoul?"}, context=Ctx(model="astra"))["messages"][-1].text)

# 4) real endpoint probe: no Opus deployment in the test subscription, so the expected result is a typed 404
print("\n== 4) one real request (auth + routing check only)")
if REAL_RESOURCE:
    os.environ["ANTHROPIC_FOUNDRY_RESOURCE"] = REAL_RESOURCE
    try:
        print(opus().invoke("ping").text)
    except Exception as e:  # DeploymentNotFound -> AnthropicModelNotFoundError (subclass of ModelNotFoundError)
        print(type(e).__name__, str(e)[:110])
else:
    print("SKIPPED (set ANTHROPIC_FOUNDRY_RESOURCE=<resource that hosts Claude>)")
