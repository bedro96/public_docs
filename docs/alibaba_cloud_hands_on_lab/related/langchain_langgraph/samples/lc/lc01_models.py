"""lc01 - Connect GPT-6 Astra to LangChain: every sensible way, and which one to pick.

Purpose : same Foundry deployment, 6 connection styles (ping each), then the Responses-API features that matter.
Run     : cd samples && . .venv/bin/activate && az login   # Entra ID, no key needed
          export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
          export FOUNDRY_PROJECT_ENDPOINT=https://<res>.services.ai.azure.com/api/projects/<project>   # style 5 (optional)
          python lc/lc01_models.py
Expected: A) one OK line per style  B) effort sweep + output_version shapes  C) previous_response_id memory
          D) streaming chunks + usage.  (Real output: lc/OUTPUTS.md)
Status  : Live-tested (Entra ID, eus2 resource, 2026-11-25).  Style 5 is Live only if FOUNDRY_PROJECT_ENDPOINT is set.
"""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable
from common import astra, env, token_provider  # noqa: E402

from langchain.chat_models import init_chat_model  # noqa: E402
from langchain_openai import AzureChatOpenAI, ChatOpenAI  # noqa: E402

BASE, DEPLOY = env("FOUNDRY_OPENAI_BASE_URL"), env("ASTRA_DEPLOYMENT", "gpt-6-astra")
ROOT = BASE.split("/openai/")[0] + "/"  # https://<res>.openai.azure.com/  (legacy AzureChatOpenAI wants the root)
TP = token_provider()  # callable -> fresh Entra token per request.  API-key alternative: api_key=os.environ["FOUNDRY_API_KEY"]


def ping(label: str, make) -> None:
    t = time.time()
    try:
        m = make()
        msg = m.invoke("Reply with exactly one word: pong")
        kind = "str" if isinstance(msg.content, str) else "blocks:" + "+".join(b["type"] for b in msg.content)
        print(f"{label:<54} OK   text={msg.text!r:<7} content={kind:<22} {time.time() - t:4.1f}s")
    except Exception as e:  # keep going: a failing style is a result too
        print(f"{label:<54} FAIL {type(e).__name__}: {str(e)[:70]}")


print("== A) connection styles")
ping("1 ChatOpenAI v1 + Responses API   [RECOMMENDED]", lambda: ChatOpenAI(
    model=DEPLOY, base_url=BASE, api_key=TP, use_responses_api=True))
ping("2 ChatOpenAI v1 + Chat Completions", lambda: ChatOpenAI(
    model=DEPLOY, base_url=BASE, api_key=TP, use_responses_api=False))  # choose when a gateway/tool only speaks /chat/completions
ping("3 init_chat_model('openai:<deployment>')", lambda: init_chat_model(
    f"openai:{DEPLOY}", base_url=BASE, api_key=TP))  # default = Chat Completions! add use_responses_api=True for Responses
ping("3b init_chat_model(..., use_responses_api=True)", lambda: init_chat_model(
    f"openai:{DEPLOY}", base_url=BASE, api_key=TP, use_responses_api=True))
ping("4a AzureChatOpenAI legacy (api_version=2025-04-01-preview)", lambda: AzureChatOpenAI(
    azure_endpoint=ROOT, azure_deployment=DEPLOY, api_version="2025-04-01-preview", azure_ad_token_provider=TP))
ping("4b AzureChatOpenAI + v1 base_url (api_version='v1')", lambda: AzureChatOpenAI(
    base_url=BASE, model=DEPLOY, api_version="v1", azure_ad_token_provider=TP, use_responses_api=True))  # works, but pointless vs 1
if os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):  # project endpoint = https://<res>.services.ai.azure.com/api/projects/<p>
    from azure.identity import DefaultAzureCredential
    from langchain_azure_ai.chat_models import AzureAIOpenAIApiChatModel
    ping("5 langchain_azure_ai AzureAIOpenAIApiChatModel (project)", lambda: AzureAIOpenAIApiChatModel(
        project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential(), model=DEPLOY))
else:
    print("5 AzureAIOpenAIApiChatModel(project_endpoint=...)      SKIPPED (set FOUNDRY_PROJECT_ENDPOINT)")

print("\n== B) reasoning effort (Responses API; Astra accepts low|medium|high|xhigh|max, not none/minimal)")
Q = "A bat and ball cost $1.10; the bat costs $1.00 more than the ball. 7 balls + 3 bats cost? Number only."
for effort in ("none", "low", "high"):
    try:
        msg = astra(reasoning={"effort": effort, "summary": "auto"}).invoke(Q)
        summ = [s["text"][:50] for b in msg.content_blocks if b["type"] == "reasoning" for s in b.get("summary", [])]
        print(f"effort={effort:<5} text={msg.text!r} reasoning_tokens={msg.usage_metadata['output_token_details']['reasoning']}"
              f" blocks={[b['type'] for b in msg.content_blocks]} summary={summ}")
    except Exception as e:
        print(f"effort={effort:<5} FAIL {type(e).__name__}: {str(e)[:100]}")
kw = {"reasoning": {"effort": "medium", "summary": "auto"}}  # summary="auto": the service often returns none (see GOTCHAS)
for ov in ("responses/v1", "v1"):  # output_version decides how raw Responses items land in msg.content
    print(f"output_version={ov!r:<14}", [(b["type"], sorted(b)) for b in astra(output_version=ov, **kw).invoke(Q).content])
print("msg.content_blocks = provider-neutral view (use it instead of parsing msg.content)")

print("\n== C) server-side conversation state (store=True is the Responses default)")
m = astra(reasoning={"effort": "low"})
first = m.invoke("My name is Dana. Remember it.")
print("turn 1 id:", first.response_metadata["id"][:22], "...")
print("turn 2 (previous_response_id):", m.invoke("What is my name?", previous_response_id=first.response_metadata["id"]).text)
try:
    stateless = astra(store=False, reasoning={"effort": "low"})  # nothing kept server-side -> chaining must fail
    stateless.invoke("What is my name?", previous_response_id=stateless.invoke("hi").response_metadata["id"])
except Exception as e:
    print("store=False + previous_response_id ->", type(e).__name__, str(e)[:75])

print("\n== D) streaming + token usage")
full, n, t0, ttft = None, 0, time.time(), None
for chunk in astra(reasoning={"effort": "low"}).stream("Count from 1 to 5, comma separated."):
    ttft = ttft or time.time() - t0
    n += 1
    full = chunk if full is None else full + chunk  # chunks are additive
print(f"chunks={n} first_chunk={ttft:.1f}s text={full.text!r}\nusage={full.usage_metadata}")
