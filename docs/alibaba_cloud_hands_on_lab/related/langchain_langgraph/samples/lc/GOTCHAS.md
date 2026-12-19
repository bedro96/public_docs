# Gotchas & version differences found while building samples/lc (lc01-lc04)

Date 2026-11-25 · langchain 1.5.2 · langgraph 1.2.24 · langchain-openai 1.8.5 · langchain-anthropic 1.7.12 ·
langchain-azure-ai 1.4.0 · openai 3.59.0 · anthropic 2.14.0 · Python 3.12.3.
Each item: **what surprised us -> what to do**. Tag = how it was established: `LIVE` (real Foundry call), `MOCK` (fake transport/model),
`SRC` (read in installed source/Learn, not exercised), so slide authors can phrase claims honestly.

## 1. Connecting models (lc01)

| # | Surprise | Do this | Tag |
|---|---|---|---|
| 1 | `init_chat_model("openai:<deployment>", base_url=..., api_key=...)` silently uses **Chat Completions** (content is a `str`, no reasoning blocks). | Pass `use_responses_api=True`, or build `ChatOpenAI(..., use_responses_api=True)` directly (`common.astra()`). | LIVE + MOCK |
| 2 | `reasoning={"effort": "none"}` and `"minimal"` -> **400 Unsupported value** on `gpt-6-astra`. Accepted: `low, medium, high, xhigh, max`. | Use `low` as the cheapest setting. | LIVE |
| 3 | `temperature=0` -> **400 Unsupported parameter** (`temperature=1` is accepted; the model profile says `temperature: False`). | Do not set temperature for Astra. | LIVE |
| 4 | `reasoning={"summary": "auto"\|"detailed"}` returned **no summary text** in the final runs (reasoning tokens > 0, summary list empty; lc01 B + a 4-call probe). An earlier exploratory session saw a summary on some `medium`/`xhigh` calls, so it is **unreliable**, not impossible. | Do not promise visible reasoning summaries in the deck; show `reasoning_tokens` instead. | LIVE |
| 5 | Responses API `msg.content` is a **list of blocks** (reasoning + text), not a string. | Use `msg.text` (property) for text; `msg.content_blocks` for the provider-neutral view. | LIVE |
| 6 | `output_version` changes block shape: `"responses/v1"` keeps `summary/content/encrypted_content` on the reasoning block, `"v1"` moves them into `extras`. | Pick one per app; read via `content_blocks`. | LIVE |
| 7 | `store=False` + `previous_response_id` -> **400 "Previous response ... not found"**. `store` defaults to true on Responses. | Keep `store=True` (default) if you chain with `previous_response_id`; or resend history. | LIVE |
| 8 | `use_previous_response_id=True` drops earlier messages from the **request payload** (only new input + `previous_response_id` are sent; payload shape = LIVE). It does **not** necessarily reduce **billed input tokens**: per OpenAI's conversation-state guide the earlier input tokens in the chain are still billed as input (prompt-caching discounts aside) - not measured in this repo. | Use it to shrink what the client sends / stores client-side, not as a cost lever: budget for the whole chain, compare `usage_metadata["input_tokens"]` across turns on your own resource before promising savings, and never mix with `store=False`. | LIVE (payload) / DOC (billing) |
| 9 | `AzureChatOpenAI` is **not deprecated** (no warning in source; LangChain docs: prefer `ChatOpenAI` + v1 URL, `AzureChatOpenAI` still supported for the api-version style). It works with `azure_endpoint=<root>`, `azure_deployment`, `api_version="2025-04-01-preview"`, `azure_ad_token_provider`. | New code: `ChatOpenAI` + v1 `base_url` (no api-version to maintain). Keep `AzureChatOpenAI` only for existing api-version-pinned code. | LIVE + SRC |
| 10 | `AzureChatOpenAI(azure_endpoint=..., azure_deployment=..., api_version="preview"\|"v1")` -> **404**; with `base_url=<.../openai/v1/>` + `model=` + `api_version="v1"` it works; `base_url` **without** `api_version` -> `ValidationError: Must provide api_version`. | Do not mix the two styles; style 4b exists only to show it works. | LIVE |
| 11 | `AzureChatOpenAI` sets `disabled_params={"parallel_tool_calls": None}` unless `model_name == "gpt-4o"` (confirmed on an Astra deployment). | If you need `parallel_tool_calls`, use `ChatOpenAI` or pass `disabled_params={}`. | SRC + LIVE (attribute value) |
| 12 | `langchain_azure_ai.AzureAIOpenAIApiChatModel(project_endpoint=https://<res>.services.ai.azure.com/api/projects/<p>, credential=DefaultAzureCredential(), model=...)` works live; it targets `<project>/openai/v1/` and defaults to the Responses API. `AzureAIChatCompletionsModel` is now only a shim to it; `init_chat_model("azure_ai:...")` maps to it, `"azure_openai:..."` to `AzureChatOpenAI`. | Use it when you want the **project** endpoint (project-scoped auth/telemetry); otherwise `ChatOpenAI` is simpler. | LIVE + SRC |
| 13 | Errors are now typed: `langchain_core.exceptions.ModelError` -> `ModelNotFoundError`, `ModelInvalidRequestError`, `ModelRateLimitError`, `ModelRefusalError`, ... Provider subclasses: `OpenAIInvalidRequestError`, `AnthropicModelNotFoundError`. | Catch the core base classes; stay provider-neutral. | LIVE |
| 14 | `FOUNDRY_PROJECT_ENDPOINT` is not in `samples/.env.example` (only needed for lc01 style 5). | Add it if style 5 stays in the deck. | - |

## 2. Claude Opus 5.5 (lc02)

| # | Surprise | Do this | Tag |
|---|---|---|---|
| 15 | **openai 3.x and anthropic 2.x are built on `httpx2`**, not `httpx`. `httpx.MockTransport` does not intercept SDK calls; older samples (e.g. `claude-on-foundry/samples/tests`) written for `httpx` need porting. | `import httpx2` and use `httpx2.MockTransport` / `httpx2.Client` / `httpx2.Response`. | MOCK |
| 16 | `anthropic>=2` `Anthropic(api_key=K)` sends `Authorization: Bearer K` (not `x-api-key`). Learn documents `x-api-key` for Foundry API keys. | Via `AzureAIAnthropicChatModel` (-> `AnthropicFoundry`) the key goes out as `x-api-key` (+ `api-key`); Entra as `Authorization: Bearer`. Whether Foundry also accepts Bearer+key from plain `ChatAnthropic` is **not verified**. | MOCK |
| 17 | Plain `ChatAnthropic` only takes a **static** `api_key` / `default_headers`; no token callable, no `http_client` param. An Entra bearer pasted into `default_headers` expires after ~1 h. | Use `common.opus()` = `AzureAIAnthropicChatModel(endpoint=..., credential=DefaultAzureCredential())` - token provider runs per request, scope `https://ai.azure.com/.default`. | MOCK + SRC |
| 18 | `init_chat_model` has **no Foundry-Claude provider**: `"anthropic:..."` builds plain `ChatAnthropic` (static key); `"azure_ai:..."` is the OpenAI-compatible class. | Instantiate `opus()` yourself and pass the model object (or switch models with middleware, see #23). | SRC |
| 19 | Opus 5.5 thinking rules (Learn): omit `thinking` (adaptive is always on); `{"type":"enabled","budget_tokens":N}` -> 400. LangChain: `reasoning_effort="high"` -> `output_config={"effort":"high"}` **and** auto-adds `thinking={"type":"adaptive","display":"summarized"}`. `xhigh`/`max` with explicitly disabled thinking is rejected client-side. | Never send `budget_tokens` for Opus 5.5; tune with `reasoning_effort` (`low..max`, default `medium`). | MOCK + SRC (Learn) |
| 20 | Claude on Foundry has **only the Messages API** (`POST <res>/anthropic/v1/messages`, `anthropic-version: 2023-06-01`, `model` = deployment name). No `/responses`, hence no `previous_response_id` / `store` / `use_responses_api` - history is resent every turn; `thinking` blocks with `signature` must be echoed back on the tool turn (LangChain does it; asserted in tests). | Treat Claude as stateless; keep message history in a checkpointer. | MOCK + SRC (Learn) |
| 21 | **No Opus 5.5 deployment exists** in the test subscription. A real call returns `404 DeploymentNotFound` -> `AnthropicModelNotFoundError`. That proves Entra auth + routing only. | Label everything Opus as **Mock-tested**; re-run lc02 part 4 / a live test once a deployment exists. | LIVE (404 only) |
| 22 | The mutual-exclusion gotcha (`base_url` vs `resource` in `AnthropicFoundry`) from `claude-on-foundry` samples was **not reproduced**: env `ANTHROPIC_FOUNDRY_RESOURCE` does not clash because `common.opus()` always passes `endpoint`. | Keep passing one explicit endpoint. | MOCK |
| 23 | Per-call provider switch: `@wrap_model_call` + `handler(request.override(model=other))` works; the framework binds tools **after** the override, so the same tool list serves Astra and Opus. `context_schema` carries the choice. | Prefer this over `init_chat_model(configurable_fields=...)`, which can only build the plain `ChatAnthropic` for Claude (see #18). | LIVE (Astra) + MOCK (Opus) |

## 3. Structured output (lc03)

| # | Surprise | Do this | Tag |
|---|---|---|---|
| 24 | `with_structured_output(method="json_mode")` guarantees only valid JSON, **not your schema** -> `OutputParserException` (model invented `category="billing_and_technical_support"`). | Use `json_schema` (default) or `function_calling`. | LIVE |
| 25 | `with_structured_output(method="json_schema")` behaved as strict: `Field(max_length=80)` was honored (summary cut at exactly 80 chars mid-sentence in one run; in another run padded with `\ufeff`). | Keep text limits in prompts/descriptions; do not rely on `maxLength` for quality. | LIVE |
| 26 | `create_agent(response_format=Schema)` = **AutoStrategy**: ProviderStrategy if the model profile says `structured_output=True` (true for `gpt-6-astra`), else ToolStrategy. An unknown deployment name -> `profile is None` -> ToolStrategy fallback. | Pin the strategy explicitly when you rename deployments. | LIVE + SRC |
| 27 | `ProviderStrategy` (non-strict) + a constraint the model breaks (`max_length`, or a pydantic validator) -> **`StructuredOutputValidationError`, no retry** (2/2 runs). `strict=True` fixes schema-level constraints (2/2 OK) but not Python validators. | Use `ToolStrategy` when validators can fail: `handle_errors=True` (default) feeds the error back as a `ToolMessage` and retries (seen live: attempt 1 rejected, attempt 2 signed). | LIVE |
| 28 | `ToolStrategy` leaves an extra `ToolMessage("Returning structured response: ...")` in `messages`; dict schemas are not validated. | Read `result["structured_response"]`, not the last message. | LIVE |
| 29 | Refusals / content-filter surface as `OpenAIRefusalError` (subclass of `ModelRefusalError`); `ModelRefusalMiddleware` exists in `langchain.agents.middleware`. Could not be triggered on demand. | Catch `ModelRefusalError` around calls. | SRC (Signature-only) |

## 4. Tools & agents (lc04)

| # | Surprise | Do this | Tag |
|---|---|---|---|
| 30 | `langgraph.prebuilt.create_react_agent` emits `LangGraphDeprecatedSinceV10` ("moved to `langchain.agents`"). | Use `from langchain.agents import create_agent`. | LIVE |
| 31 | One AIMessage carried **4 parallel tool calls**; the ToolNode ran them as 4 separate `tools` updates; the Responses round trip (reasoning items) worked without `previous_response_id`. | Nothing - just do not assume one tool per turn. | LIVE |
| 32 | `@tool(...)` has **no `handle_tool_error` kwarg** (`TypeError`). It is a `BaseTool` field. | `my_tool.handle_tool_error = True` (or str/callable) after decoration, then `raise ToolException(...)`. | LIVE |
| 33 | The default ToolNode converts only **argument-validation** errors to an error `ToolMessage` ("Error invoking tool 'kb_lookup' ... Input should be 'refund' or 'shipping'"). Any other exception raised inside a tool (e.g. `ZeroDivisionError`) **propagates and aborts the run**. | Add `ToolErrorMiddleware(on_error)` (return text -> `ToolMessage(status="error")`; return `None` -> propagate), optionally with `ToolRetryMiddleware`. | LIVE + MOCK |
| 34 | `ToolRuntime[Ctx]` parameter works together with `@tool(args_schema=...)`: it is injected and hidden from the model schema; values come from `agent.invoke(..., context=Ctx(...))` (needs `create_agent(context_schema=Ctx)`). | Use `context` for read-only run data (user, units), not for state. | LIVE |
| 35 | `agent.stream(..., stream_mode=["updates","messages"])` yields `(mode, data)` tuples: `messages` -> `(AIMessageChunk, metadata)`, `updates` -> `{node: state_update}`. 43 message chunks + node order `model, tools x4, model` in our run. | Unpack the tuple; `version="v2"` gives typed `{type, ns, data}` parts. | LIVE |
| 36 | `agent.get_graph().draw_ascii()` needs the optional `grandalf` package (not in requirements). | Use `draw_mermaid()` or add `grandalf`. | LIVE (ImportError seen) |
| 37 | `ModelRouterMiddleware` (beta, decision-model-driven `Choice` router built on `langchain_core.decisions`) exists in `langchain.agents.middleware`. | Relevant to the Microsoft-Decision-1 section; not exercised here. | SRC |

## 5. Test infrastructure

- `samples/pytest.ini` already existed (created by another author) with the `live` marker; left untouched. Our live tests are gated on `FOUNDRY_OPENAI_BASE_URL` (+ `az login`) via `@pytest.mark.live` + `skipif`.
- `tests/lc/test_lc_offline.py` inserts `samples/` into `sys.path`, so it also runs from other working directories (verified from the parent folder with `-c samples/pytest.ini`).
- lc02 runs top-level code on import (it is a demo script), therefore its mock helpers are re-implemented in the test file; lc03/lc04 are importable (`main()` guard) and the tests use their real `Ticket/Reply/build_agent/tools`.
- First live call per process costs 3-10 s (Entra token acquisition); later calls ~1-3 s.
