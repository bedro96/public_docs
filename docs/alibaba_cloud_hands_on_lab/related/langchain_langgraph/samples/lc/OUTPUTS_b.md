# OUTPUTS_b.md — real captured outputs (author C1b: lc05–lc09)

Captured 2026-11-25 on the shared venv (`langchain 1.5.2`, `langgraph 1.2.24`, `langchain-openai 1.8.5`, `langchain-azure-ai 1.4.0`,
`langchain-mcp-adapters 0.3.2`, `mcp 1.30.0`). Live = Entra (`az login`) against `https://eus2-project-kuko.openai.azure.com/openai/v1/`
(`gpt-6-astra`, `gpt-5.4`, `text-embedding-3-large`). Nothing here is hand-written: every block is copy-pasted from a run.
Command prefix for every script: `cd samples && . .venv/bin/activate && export FOUNDRY_OPENAI_BASE_URL=https://eus2-project-kuko.openai.azure.com/openai/v1/`

| Script | Status | What is live / mock / signature-only |
|---|---|---|
| `lc/lc05_web_search.py` | Live-tested + Mock-tested + Signature-only | (a) built-in tool, (b) ddgs, (e) agent = Live. (c) Tavily = Mock (local stub server). (d) Bing grounding / Foundry toolbox = Signature-only |
| `lc/lc06_rag.py` | Live-tested + Mock-tested | Embeddings/stores/chain/agent/eval = Live. **Local BM25+vector hybrid** (`EnsembleRetriever`: in-process BM25 + the vector store, whose embeddings are the live `text-embedding-3-large` calls) = Live for ONE query - its retrieval output is the `Hybrid BM25+vector` line in the lc06 block below (no hit-rate eval for it); also Mock-tested offline (`tests/lc`, hash-based fake embeddings). **Azure AI Search store** (`search_type="hybrid"`, server-side BM25+vector) = Mock only (fake `SearchClient`). Real Search service = not run |
| `lc/lc07_memory.py` | Live-tested | InMemorySaver, SqliteSaver, SummarizationMiddleware, trim_messages, Store, `previous_response_id`. Foundry memory (`AzureAIMemoryMiddleware`) = Signature-only (table only) |
| `lc/lc08_middleware_mcp_streaming.py` + `mcp_demo_server.py` | Live-tested | All 8 sections live incl. stdio MCP |
| `lc/lc09_observability.py` | Live-tested (OTel, in-memory exporter) + Signature-only | LangSmith upload and Azure Monitor sink not run (no key / no App Insights) |

## Test summaries

```
$ python -m pytest tests/lc -q                       # offline; live tests auto-skip
63 passed, 12 skipped, 2 warnings in 29.86s          # 12 skipped = 3 live tests of C1a + my 9 live tests (no endpoint env set)

$ FOUNDRY_OPENAI_BASE_URL=... python -m pytest tests/lc/test_lc_tools_offline.py tests/lc/test_lc_tools_live.py -q
56 passed, 2 warnings in 84.35s                      # 47 offline (Mock-tested) + 9 live (Live-tested)

$ pip check            -> No broken requirements found.
$ ruff check <my 7 files>  -> All checks passed!     # default rules; `--select I` would only report import ordering (I001), same as the sibling tests
```

## lc05 — web search (Live)

```
(a) gpt-6-astra web_search         OK citations=2 sources=12 :: 'As of **November 25, 2026**, the newest stable Python release is **Python 3.15.2'
(a) gpt-6-astra web_search_preview OK citations=1 sources=12 :: 'As of **November 25, 2026**, the newest stable Python release is **Python 3.15.2'
(a) gpt-5.4     web_search         OK citations=1 sources=12 :: 'The newest stable Python release is **Python 3.15.2**. Python.org lists it as th'
(a) gpt-5.4     web_search_preview OK citations=2 sources=14 :: 'The newest stable **feature release** of Python is **Python 3.15**, which was re'
(a) allowed_domains=python.org -> ['https://www.python.org/downloads/']
(b) ddgs: ['- Web search with the Responses API - Microsoft Foundry | https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/web-search | Nov 17, 2026 · You can access web search through the web_search tool in the Responses API. ...
(c) skipped: TAVILY_API_KEY not set (Mock-tested in tests/lc)
(d) Signature-only: toolbox (Grounding with Bing) via MCP. Needs FOUNDRY_PROJECT_ENDPOINT + `az login`.
(e) agent+built-in: As of **November 25, 2026**, the newest stable Python release is **Python 3.15.2**, released on **October 25, 2026**. ([python.org](https://www.python.org/downloads/))  Sources: [Python downloads](htt...
      [Download Python | Python.org](https://www.python.org/downloads/)
(e) agent+ddgs: The latest stable Python release is **Python 3.15.2**, released **October 25, 2026**, according to [Python.org’s release page](https://www.python.org/downloads/release/python-3152/). Download it from...
```

**Answer to "which built-in tool type does the Foundry v1 endpoint accept?"** Both `{"type":"web_search"}` and `{"type":"web_search_preview"}`
work on both `gpt-6-astra` and `gpt-5.4` (4/4 OK). Learn recommends `web_search`; `web_search_preview` is supported but "not recommended".
Citation counts vary run to run (1–2) because the model decides what to cite; `sources` (every URL consulted) is 10–15.

How citations appear (`AIMessage`): `msg.content_blocks` → a `text` block whose `annotations` are
`{"type": "citation", "url", "title", "start_index", "end_index"}`; the raw `msg.content` holds the provider form `url_citation`.
Consulted-but-uncited URLs only appear in raw `web_search_call.action.sources` blocks, and only with `include=["web_search_call.action.sources"]`.

## lc06 — RAG (Live; 18 chunks, 3072-d)

```
chunks=18 dims=3072
  InMemory similarity k=3  ['aurora_overview_en.md', 'aurora_filter_ko.md', 'aurora_overview_en.md']
  InMemory MMR k=3         ['aurora_overview_en.md', 'aurora_troubleshooting_ko.md', 'aurora_filter_ko.md']
  InMemory cosine>=0.3     ['aurora_overview_en.md', 'aurora_filter_ko.md', 'aurora_overview_en.md', 'aurora_troubleshooting_ko.md']
  FAISS score>=0.25        ['aurora_overview_en.md', 'aurora_filter_ko.md', 'aurora_overview_en.md']
  Hybrid BM25+vector       ['aurora_filter_ko.md', 'aurora_overview_en.md', 'aurora_overview_en.md', 'aurora_troubleshooting_ko.md']
[eval] 2-step chain / InMemory      hit-rate 6/6
[eval] 2-step chain / FAISS MMR     hit-rate 6/6
[eval] agentic RAG (tool)           hit-rate 6/6
[citations] - **교체 주기:** Aurora AX-200의 HEPA 필터(AF-14)는 ... **6개월마다 교체**하는 것을 권장합니다. [1] - **사용 시간 초기화:** ... **전원 버튼을 5초 동안 길게 누르세요.** ... -> ['aurora_filter_ko.md']
[abstain]   I don't know.
```

History: the first live run scored 5/6 on all three pipelines. The "miss" was my checker (`"24 months"` vs the model's `"24-month warranty"`),
not retrieval; the expected substring was changed to the language-invariant `"24"` → 6/6. Real Azure AI Search was **not** called (Mock-tested only).

## lc07 — memory (Live)

```
[1] thread A: Your name is Minji.
    thread B: I don’t know your name yet—you haven’t shared it with me.
[1] sqlite after restart: Your favourite colour is teal.
[2] summary starts: Here is a summary of the conversation to date:  ## SESSION I
    answer: You’re Minji from Contoso Korea, planning a trip to Jeju in May with a ₩500,000 budget and a preference for a window seat.
[2] trim_messages: 10 -> 4
[3] u1 / new thread: Try a vegetarian bibimbap bowl with sautéed mushrooms, spinach, carrots, crispy tofu, and gochujang.
[3] u2 / new thread: Try lemon-garlic chicken with roasted potatoes and broccoli—easy, hearty, and all on one pan.
[4] previous_response_id: Your cat is called Nabi.
```

(The run was executed with `python -W error::DeprecationWarning`, i.e. no deprecated API is used in lc07.) Store semantic search, probed live:
`store.search(("memories","u1"), query="where does the user live", limit=2)` → `{'text': 'The user is vegetarian and lives in Busan.'}` score 0.44.

## lc08 — middleware, streaming, MCP (Live)

```
[0] shipped: AgentMiddleware, AutoModeMiddleware, ContextEditingMiddleware, FilesystemFileSearchMiddleware, HumanInTheLoopMiddleware, LLMToolSelectorMiddleware, ModelCallLimitMiddleware, ModelFallbackMiddleware, ModelRefusalMiddleware, ModelRetryMiddleware, ModelRouterMiddleware, PIIMiddleware, ProviderToolSearchMiddleware, ShellToolMiddleware, SummarizationMiddleware, TodoListMiddleware, ToolCallLimitMiddleware, ToolErrorMiddleware, ToolRetryMiddleware
[1] HITL asked for {'order_id': 'A-1002', 'amount': 5000} -> Refunded **3,000 KRW** for order **A-1002**. A human reviewer adjusted the refund from your requested 5,000 KRW to 3,000 KRW.
[2] tool results under run_limit=1: ['Tool call limit exceeded. Do not make additio', 'Tool call limit exceeded. Do not make additio', 'result for a']
[3] fallback: OK
[4] PII: Mail [REDACTED_EMAIL], card **** **** **** 1111
[5] dynamic prompt / wrap_model_call / before_model: ('Ahoy, matey!', True, [1])
[6] stream chunks per mode: {'values': 4, 'messages': 21, 'updates': 3, 'custom': 1}
[7] MCP: ['add', 'order_status'] -> - **Order A-1001:** Shipped; expected arrival is **June 3, 2026**.
- **17 + 25 = 42**.
```

Extra live probes behind the sample: `PIIMiddleware("email", strategy="block")` raised `PIIDetectionError: Detected 1 instance(s) of email in text content`;
the HITL interrupt payload is `{'action_requests': [{'name': 'refund', 'args': {...}, 'description': ...}], 'review_configs': [{'action_name': 'refund', 'allowed_decisions': ['approve','edit','reject']}]}`;
`stream(..., stream_mode=[...], version="v2")` yields dicts with keys `['type', 'ns', 'data']`.

## lc09 — observability (Live OTel to an in-memory exporter; LangSmith/Azure Monitor Signature-only)

```
[1] LangSmith env (Signature-only): {'LANGSMITH_TRACING': 'true', 'LANGSMITH_API_KEY': '***', 'LANGSMITH_PROJECT': 'lc-demo'}
[1] runs LangSmith would receive:
    llm:ChatOpenAI
    tool:add
    llm:ChatOpenAI
    chain:LangGraph
[2] answer: 2 + 3 = 5.
    span ('chat gpt-6-astra', 'chat', 55, 21)
    span ('execute_tool add', 'execute_tool', None, None)
    span ('chat gpt-6-astra', 'chat', 87, 12)
    span ('invoke_agent lc09-demo', 'invoke_agent', 142, 33)
[3] auto-tracing spans: ['chat gpt-6-astra', 'invoke_agent model', 'execute_tool add', 'invoke_agent tools', 'chat gpt-6-astra', 'invoke_agent model', 'invoke_agent AzureAIOpenTelemetryTracer']
```

Chat-span attributes observed: `gen_ai.input.messages, gen_ai.operation.name, gen_ai.output.messages, gen_ai.output.type, gen_ai.provider.name,
gen_ai.request.model, gen_ai.response.id, gen_ai.tool.definitions, gen_ai.usage.input_tokens, gen_ai.usage.output_tokens, server.address`.
The `invoke_agent` span carries `gen_ai.agent.id` = the tracer's `agent_id` and the summed token usage (142 in / 33 out = 55+87 / 21+12).
