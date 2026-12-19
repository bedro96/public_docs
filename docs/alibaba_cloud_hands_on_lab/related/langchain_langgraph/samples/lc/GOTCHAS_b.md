# GOTCHAS_b.md — surprises, renames, deprecations (author C1b: lc05–lc09)

Versions: `langchain 1.5.2`, `langgraph 1.2.24`, `langchain-openai 1.8.5`, `langchain-azure-ai 1.4.0`, `langchain-mcp-adapters 0.3.2`, `mcp 1.30.0`,
`langchain-tavily 0.2.18`, `ddgs 9.16.1`, `opentelemetry-sdk 1.45.2`. Date 2026-11-25. "Observed" = seen in a live/offline run here;
"Source" = read in the installed package; "Learn" = Microsoft Learn page. Unverified statements carry `[검증 필요]`.

## Shared-environment incident (read first)

* **`mcp` flipped to 2.3.0 for about a minute, then back to 1.30.0 — not by me.** Observed: at 10:40 `pip list` showed `mcp 2.3.0`, `pip check` said `langchain-mcp-adapters 0.3.2 has requirement mcp<2.0.0,>=1.24.0, but you have mcp 2.3.0`, `import langchain_mcp_adapters.client`
  failed (`ImportError: cannot import name 'RequestContext' from 'mcp.shared.context'`) and `from mcp.server.fastmcp import FastMCP` failed
  (`This is mcp 2.x, where FastMCP was renamed to MCPServer`). At 10:41 someone else restored `mcp 1.30.0` (dist-info ctime). My only related command in
  between was `pip install --dry-run` (changes nothing). Nothing else under `samples/` imports `mcp`, so the culprit is an unpinned `pip install` by another
  agent. Mitigation: `mcp==1.30.0` is now pinned in `requirements.txt` (with the reason) and `test_mcp_sdk_is_the_1x_line_...` fails with the fix command if it drifts.
  Anyone who wants mcp 2.x must wait for a `langchain-mcp-adapters` release that supports it `[검증 필요: not released as of 0.3.2]`.
* Current state (re-checked at the end of my run): `mcp 1.30.0`, `langchain-mcp-adapters 0.3.2`, `pip check` → "No broken requirements found."

## lc05 — web search

1. **Both built-in tool types are accepted by the Foundry v1 endpoint** (observed, gpt-6-astra and gpt-5.4): `{"type":"web_search"}` and `{"type":"web_search_preview"}`.
   Learn: `web_search` is recommended, the preview type is supported but "not recommended, has limitations" → use `web_search`.
2. **Data boundary and billing (Learn).** Direct Responses `web_search` is powered by **Web IQ** (Bing based); data may leave the Azure compliance boundary — tell
   regulated customers. Billing is by `tool_usage.web_search.num_requests`, not by the number of `web_search_call` items. Observed: `tool_usage` does **not** appear in
   LangChain's `response_metadata` keys `[검증 필요: whether it can be read from the raw response]`.
3. **Two different citation shapes.** `msg.content_blocks` → text block with `annotations[type="citation"]`; raw `msg.content` → `url_citation`. `msg.text` is the plain string.
   The same URL is cited several times → de-duplicate. Consulted-but-uncited URLs exist only in raw `web_search_call.action.sources` blocks and only if you pass
   `include=["web_search_call.action.sources"]` (they are not in `content_blocks`).
4. `langchain_azure_ai.tools.builtin.WebSearchTool` (and CodeInterpreterTool, FileSearchTool, ImageGenerationTool, McpTool) is a `dict` subclass that emits an
   `ExperimentalWarning`. A plain dict is equivalent and warning-free → preferred. Dict built-in tools and `@tool` functions mix in one `create_agent(tools=[...])` (observed).
5. `filters={"allowed_domains": [...]}`, `user_location`, `search_context_size` all worked live as extra keys of the tool dict.
6. **ddgs is flaky from a datacenter IP** (observed): `DDGSException("No results found.")` for many queries/backends, and sponsored `bing.com/aclick` links come first.
   **An exception inside a tool crashes the whole agent run** — `ToolNode` re-raises anything that is not a tool-invocation error (offline test proves it is avoided).
   The tool therefore retries with backoff, filters ads and returns `SEARCH_ERROR ...` text so the model reformulates. Do not use ddgs as a production dependency; it is a free demo option.
7. **Tavily cannot be mocked with `httpx.MockTransport`:** `langchain_tavily` 0.2.18 uses `requests`/`aiohttp`. Mock via a local `http.server` and
   `TavilySearch(tavily_api_key=..., api_base_url="http://127.0.0.1:<port>")` (endpoint `/search`, header `Authorization: Bearer <key>`). Without a key it fails fast. Live Tavily was **not** run.
8. **Grounding with Bing is not reachable from a plain `/openai/v1` resource.** Learn: only via a Foundry toolbox (MCP) or the Agent-Service `bing_grounding` tool + a project
   connection. LangChain path: `langchain_azure_ai.tools.AzureAIProjectToolbox(toolbox_name=..., project_endpoint=...)` → `await get_tools()`; needs `langchain-mcp-adapters`, `az login`,
   Entra scope `https://ai.azure.com/.default`, and sends `Foundry-Features: Toolboxes=V1Preview` (preview). **Signature-only.** `AzureAIProjectToolbox` is a pydantic model (check `model_fields`, not `__init__`).
9. Claude on Foundry: whether Anthropic's own web-search server tool works through Foundry `[검증 필요]` (Opus 5.5 is not deployed here; not tested).

## lc06 — RAG

1. **`langchain.retrievers` no longer exists in 1.x.** `EnsembleRetriever`, `ContextualCompressionRetriever`, `CrossEncoderReranker`, `create_retrieval_chain` live in `langchain_classic`.
   `create_retriever_tool` is still in `langchain_core.tools`.
2. **`langchain-community` is being sunset:** importing `langchain_community.document_loaders` (also FAISS, BM25Retriever) emits a `DeprecationWarning` pointing at
   langchain-community issue #674. Still works in 0.4.2; for new code prefer standalone packages (`langchain-text-splitters`, `langchain_azure_ai.vectorstores`, ...).
3. **`InMemoryVectorStore` + `search_type="similarity_score_threshold"` raises `NotImplementedError`** (no relevance_score_fn). Threshold the cosine score by hand: on-topic 0.5–0.67,
   off-topic ≈0.04 with text-embedding-3-large (corpus-specific; re-tune per corpus). **FAISS** default scores are L2-derived: good hits ≈0.3 → threshold 0.25 works, 0.5 returns nothing and logs "No relevant docs".
4. **BM25's whitespace tokenizer fails on Korean particles** (`필터를`≠`필터`). Pass `preprocess_func` that adds char-bigrams (verified: "필터 교체" → the Korean filter doc). `BM25Retriever` needs `rank_bm25`.
5. Chunk ↔ answer provenance: `@tool(response_format="content_and_artifact")` returns `(text, docs)`; the Documents ride in `ToolMessage.artifact`. Hallucinated `[9]`-style markers must be range-checked (`cited_sources`).
6. **Substring evals are brittle across languages/format** (`"24 months"` missed `**24-month warranty**`; the first run was 5/6 for this reason alone). Use language-invariant tokens (`"24"`, `"39,000"`).
7. **Azure AI Search, two classes with very different quality** (Source):
   * `langchain_azure_ai.vectorstores.AzureSearch` — current: vector/hybrid/semantic_hybrid (+ `*_score_threshold`), `azure_credential=` (Entra), `vector_search_dimensions=3072`.
     `__init__` calls `embed_query("Text")` unless `vector_search_dimensions` is set; `__del__` calls `client.close()` (a fake client needs `close()`).
   * `langchain_azure_ai.retrievers.AzureAISearchRetriever` — legacy: REST via `requests.get`, keyword-only, default `api_version="2023-11-01"` (outdated), URL built from `service_name`. Avoid for new work.
   Mocking recipe: monkeypatch `langchain_azure_ai.vectorstores.azuresearch._get_search_client` → fake whose `.search(**kw)` returns rows `{id, content, content_vector, metadata (JSON str), "@search.score"}`;
   hybrid sends `search_text=<query>` + one `VectorizedQuery(fields="content_vector", k_nearest_neighbors=k)`. A real Search service was **not** called.
   Rerank: `search_type="semantic_hybrid"` (Azure semantic ranker) or `CrossEncoderReranker` in `langchain_classic`.
8. `check_embedding_ctx_length=False` is required for Azure deployment names (already set in `common.embeddings()`); `StrOutputParser` handles Astra's list-of-blocks content fine.

## lc07 — memory

1. `SqliteSaver.from_conn_string(path)` is a **context manager**; build the agent inside the `with`. Needs `langgraph-checkpoint-sqlite` (already pinned). Postgres variant not installed → note only.
2. **`SummarizationMiddleware` API changed:** use `trigger=("messages", N)` / `("tokens", N)` / `("fraction", f)` (or a `TriggerClause` dict = AND, list = OR) and `keep=(...)`.
   The old `max_tokens_before_summary` / `messages_to_keep` still work but raise `DeprecationWarning`. `model` can be a model object or string; `summarizer=` (model, Runnable or sync/async function) replaces the model that *writes* the summary — `model` is then used only for its profile/token counting.
   After summarising, the checkpointed history starts with a `HumanMessage` "Here is a summary of the conversation to date: ## SESSION INTENT ..." (observed) — your UI should not render it as a user message.
3. `trim_messages` needs `token_counter` (`"approximate"` works), `strategy="last"`, `start_on="human"` to avoid starting on an orphan AI/tool message. It does **not** modify the checkpoint — it is a pure function.
4. **Store + tools:** `ToolRuntime` is imported from `langchain.tools`; fields `state, context, config, stream_writer, tool_call_id, store, tools, execution_info, server_info`.
   `create_agent(..., store=store, context_schema=Ctx)` and pass `context=Ctx(user_id)` per call. `InMemoryStore(index={"embed", "dims", "fields"})`: without `fields` the **whole JSON value** is embedded; set `"fields": ["text"]`.
   `dims` must equal the model (text-embedding-3-large = 3072). InMemoryStore is lost on restart (use a Postgres store in prod — not run here).
5. **`previous_response_id`:** passing it as an invoke kwarg works (`model.invoke(text, previous_response_id=prev.response_metadata["id"])`), and `astra(use_previous_response_id=True)` also recalled across calls (observed).
   Trade-off: state lives server-side (Foundry/Responses), so you cannot trim/inspect it locally and it needs `store=true` (default) `[검증 필요: retention period]`.
6. Managed alternative exists (**Signature-only**): `langchain_azure_ai.agents.middleware.AzureAIMemoryMiddleware(store_name, scope, *, update_every_n_turns, roles, project_endpoint, credential)` +
   `AzureAIMemoryRetrieverTool`/`AzureAIMemoryRetriever`. Per its docstring (Source): with a checkpointer each thread sends only its new messages, even after earlier ones are summarised; summaries added by `SummarizationMiddleware` are not sent;
   `roles` defaults to `("user",)` (add `"assistant"` explicitly); you must create the Foundry memory store beforehand — the class does not.

## lc08 — middleware, streaming, MCP

1. **The shipped middleware list is bigger than the brief assumed** (introspected): AutoMode, ContextEditing, FilesystemFileSearch, HumanInTheLoop, LLMToolSelector, ModelCallLimit, ModelFallback,
   ModelRefusal, ModelRetry, ModelRouter, PII, ProviderToolSearch, ShellTool, Summarization, TodoList, ToolCallLimit, ToolError, ToolRetry. Not matching `*Middleware`: `LLMToolEmulator`, `ClearToolUsesEdit`
   (an edit for `ContextEditingMiddleware`), `TracePolicy`/`configure_trace_policy`. Decorators: `before_agent/before_model/after_model/after_agent/wrap_model_call/wrap_tool_call/dynamic_prompt/hook_config`.
2. **HITL:** needs a checkpointer; the pause appears as `result["__interrupt__"][0].value` (`action_requests`, `review_configs`); resume with `Command(resume={"decisions":[{"type":"approve|edit|reject", ...}]})`.
   An `edit` decision makes the middleware prepend its `edit_notice` to the ToolMessage ("Note: a human reviewer replaced this tool call ... Executed instead: refund with arguments {...}") — assertions on the raw tool text must expect that prefix.
3. **Limits:** `ToolCallLimitMiddleware` default `exit_behavior="continue"` → extra calls get a ToolMessage "Tool call limit exceeded. Do not make additional tool calls." and the run goes on (observed: the blocked messages came *before* the executed one in the list);
   `ModelCallLimitMiddleware` default `exit_behavior="end"` (or `"error"`).
4. **Fallback:** `ModelFallbackMiddleware(first, *more)` handled a 404 from a non-existent deployment (observed live). Give the primary `max_retries=0` or the SDK retries first.
5. **PII:** types `email, credit_card, ip, mac_address, url` (+ custom detector); strategies `block|redact|mask|hash`. Redaction happens **before** the model call and the redacted text is what the checkpoint stores.
   `apply_to_output` and `apply_to_tool_results` default to False. `block` raises `PIIDetectionError`.
6. **Streaming:** with a list of modes `agent.stream(..., stream_mode=["messages","updates","custom","values"])` yields `(mode, chunk)` tuples; `version="v2"` yields dicts `{type, ns, data}`.
   `custom` events come from `runtime.stream_writer(...)` inside a tool (`ToolRuntime`) — nothing is emitted otherwise. Counts observed: values 4, messages 21 (token chunks), updates 3, custom 1.
7. **MCP (`langchain-mcp-adapters` 0.3.2):** `MultiServerMCPClient({...}).get_tools()` is async; tools are `StructuredTool`s. Observed: the server log showed a new `ListToolsRequest` per call, i.e. a fresh stdio session (a new server process) is
   created for each tool call — in the adapter source `execute_tool` does "optional session creation" when the tool was built from a `connection` rather than a `session`. For stateful servers or lower latency hold one session
   with `async with client.session("demo")` and `load_mcp_tools(session)` `[검증 필요: not run here]`. **ToolMessage content is a list of content blocks** (`[{'type':'text','text':...}]`) and the raw result is in
   `artifact["structured_content"]` — use `.text`, not `.content ==`. The FastMCP server logs "Processing request of type ..." to stderr; never `print()` in a stdio server (stdout is the protocol).
   Import path in mcp 1.x: `from mcp.server.fastmcp import FastMCP` (renamed in 2.x — see incident above).
8. `astra(**kwargs)` overrides defaults, which made the bogus-deployment fallback demo one line: `astra(model="no-such-deployment", max_retries=0)`.

## lc09 — observability

1. **`AzureAIOpenTelemetryTracer` import needs the extra:** `pip install 'langchain-azure-ai[opentelemetry]'` (azure-monitor-opentelemetry, opentelemetry-sdk, semantic-conventions-ai). Without it the lazy `__getattr__` raises an `ImportError` that names the extra.
2. **Content recording is ON by default** (`enable_content_recording=True`; Learn confirms): prompts and tool arguments land in Application Insights. Set `False` in production (offline test proves the text is absent from span attributes).
3. **One global TracerProvider per process** — OTel refuses to override it. For tests/demos use `auto_configure_azure_monitor=False` and install your own provider + `InMemorySpanExporter` once (`memory_exporter()` is idempotent).
   With the default (`auto_configure_azure_monitor=None` → on unless `OTEL_AUTO_CONFIGURE_AZURE_MONITOR` says off) the tracer calls `configure_azure_monitor(connection_string)` itself.
4. Connection: `connection_string=` or `APPLICATION_INSIGHTS_CONNECTION_STRING`, or `project_endpoint=` + Entra `credential` so the tracer resolves App Insights from the Foundry project (Learn). **Signature-only** — ingestion into Azure Monitor was not run.
   Portal: Application Insights → Investigate → **Agents (Preview)**; Foundry: register an *external agent* with the OTel agent ID = `agent_id` (Learn; "custom agents" can no longer be added).
5. Spans follow GenAI semconv (observed): `chat <model>`, `execute_tool <tool>`, `invoke_agent <name>`; `invoke_agent` carries `gen_ai.agent.id` and summed token usage. The Learn example uses `create_agent(model="azure_ai:gpt-5.2")`; the tracer also works with our `ChatOpenAI(use_responses_api=True)` (observed).
6. `enable_auto_tracing()` / `disable_auto_tracing()` inject the tracer into every callback manager (no `callbacks=` needed) but are **preview** (`ExperimentalWarning`) and add extra `invoke_agent model/tools` node spans.
7. **LangSmith is env-var only** (`LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`) — and **langsmith memoises env reads (`utils.get_env_var` is an `lru_cache`)**: setting the variables after the first LangChain call has no effect (observed `tracing_is_enabled()` stayed False until `get_env_var.cache_clear()`).
   Set them before the process starts. No key was available → upload **not** run. Key-free preview: `langchain_core.tracers.context.collect_runs()` returned a *flat* list of runs (parent None, same trace_id) for a `create_agent` graph, not a nested tree.

## Housekeeping

* Script lengths (module docstring included): lc05 129, lc06 142, lc07 129, lc08 142, lc09 125 lines — above the "~120" guide because of the Live/Mock/Signature docstrings and the number of topics; `mcp_demo_server.py` 29.
* Every script starts with `sys.path.insert(0, parents[1])` so `from common import ...` works for `python lc/xxx.py` and for test imports (no `__init__.py`/conftest in `lc/`). Tests import `from lc import lc05_web_search` (namespace package; `samples/` is on `pythonpath` via `pytest.ini`).
* Default `ruff check` is clean; `ruff --select I` would flag import ordering in lc06–lc09 and the tests (same as the sibling tests, which use `# noqa: E402`). `ruff format` was not applied (siblings use ~140-col lines).
* Live-test convention follows the sibling file: `@pytest.mark.live` (declared in `pytest.ini`) and skipped unless `FOUNDRY_OPENAI_BASE_URL` is set. ddgs is deliberately not live-tested (flaky).
