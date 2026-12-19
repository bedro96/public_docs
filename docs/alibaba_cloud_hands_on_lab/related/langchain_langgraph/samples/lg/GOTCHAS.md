# GOTCHAS — LangGraph 1.2.24 (with langchain 1.5.2 / langgraph-prebuilt 1.1.3)

Every item below was **verified by running code in this repo's `.venv`** (script, test or probe named in brackets) or by reading the
installed source; anything not run is tagged `[검증 필요]`. Format: heading = *old way → new way*, then *since* (the version in the
`LangGraphDeprecatedSinceVxx` category or docstring; "unknown" when the installed source does not say) and the evidence.

Python quirk that hides most of these: `LangGraphDeprecationWarning` subclasses `DeprecationWarning`, which Python ignores outside
`__main__`. Run `python -W default script.py` (pytest shows them by default) to see them.

---

## A. Deprecated / renamed APIs

### `langgraph.prebuilt.create_react_agent` → `langchain.agents.create_agent`
- **Since** LangGraph 1.0 (`LangGraphDeprecatedSinceV10`, removal announced for 2.0). **`create_agent` is the current API.**
- Real warning text (emitted when you *call* it, not on import):
  `create_react_agent has been moved to `langchain.agents`. Please update your import to `from langchain.agents import create_agent`. Deprecated in LangGraph V1.0 to be removed in V2.0.` [lg04 `deprecated_demo()`, test_lg04_create_react_agent_is_deprecated]
- Renamed params (`inspect.signature`): `prompt=` → `system_prompt=`; `pre_model_hook` / `post_model_hook` → `middleware=[...]`; new `cache=`, `transformers=`. Unchanged: `model`, `tools`, `response_format`, `state_schema`, `context_schema`, `checkpointer`, `store`, `interrupt_before/after`, `name`.
- The compiled graph's nodes are **`model` + `tools`**; the diagram labels the tools node `__tools = <tool names>`. [lg04, lg10] (the old prebuilt graph used `agent` + `tools` — from memory of 0.x docs, not re-run `[검증 필요]`).
- `ToolNode`, `tools_condition`, `InjectedState`, `InjectedStore`, `ToolRuntime` are **still exported by `langgraph.prebuilt`** with no warning (`InjectedState`, `InjectedToolCallId`, `ToolRuntime` also import from `langchain.tools`), so the hand-built ReAct loop in lg04 is not deprecated.
- A new `langgraph.prebuilt.ToolCallTransformer` export exists; not used `[검증 필요]`.

### `MessageGraph` → `StateGraph(MessagesState)` (or a `messages: Annotated[list, add_messages]` key)
- Since 1.0 (`LangGraphDeprecatedSinceV10`): "MessageGraph is deprecated in LangGraph v1.0.0, to be removed in v2.0.0. Please use StateGraph with a `messages` key instead." [probe]

### `StateGraph(..., config_schema=X)` → `StateGraph(..., context_schema=X)` + `Runtime`
- Since 1.0, removal 2.0. Same rename on `@entrypoint(config_schema=)`. Run-scoped config is read as `runtime.context` (typed), not `config["configurable"]`. [lg11 `build_context`]

### `StateGraph(..., input=, output=)` → `input_schema=`, `output_schema=`
- Since **0.5** (`LangGraphDeprecatedSinceV05`). Same for `@entrypoint(retry=)` → `retry_policy=` (0.5). [lg01 `build_io`, probe]

### `invoke/stream(..., checkpoint_during=bool)` → `durability="sync" | "async" | "exit"`
- Since 1.0: "`checkpoint_during` is deprecated and will be removed. Please use `durability` instead." In source `True`→`"async"`, `False`→`"exit"`.
- Default is **`"async"`**. Measured checkpoints for a 3-node chain: sync = 5, async = 5, **exit = 1** (only the final one: no mid-run time-travel, no crash recovery). [lg05, test_lg05_durability_modes]
- `durability=` **without a checkpointer** → `UserWarning: durability has no effect when no checkpointer is present.` [probe]

### `NodeInterrupt` exception → `langgraph.types.interrupt(value)`; `Interrupt.interrupt_id` → `Interrupt.id`
- Both since 1.0 (`LangGraphDeprecatedSinceV10`). [probe]

### `ValidationNode`, `AgentState`/`AgentStatePydantic`, `HumanInterruptConfig`/`ActionRequest`/`HumanInterrupt` in `langgraph.prebuilt`
- All `@deprecated` since 1.0. `ValidationNode` → "use `create_agent` from `langchain.agents` with custom tool error handling". `AgentState` → `from langchain.agents import AgentState`.
- **Trap:** the `HumanInterrupt*`/`ActionRequest` messages say to import from `langchain.agents.interrupt` — **that module does not exist in langchain 1.5.2** (`ModuleNotFoundError`). The working replacement is `langchain.agents.middleware.HumanInTheLoopMiddleware` + `InterruptOnConfig`. [probe]

### Subscripting a v2 result: `result["key"]` → `result.value["key"]`
- `invoke(..., version="v2")` returns `GraphOutput(value, interrupts)`. `result[key]` still works but warns `LangGraphDeprecatedSinceV11`. [lg01, test_lg01_v2_returns_typed_graph_output...]

---

## B. New in 1.x (not in 0.x tutorials)

### `invoke/stream(..., version="v2")` — typed results and stream parts
- Default stays **v1** (dict from `invoke`, interrupts hidden in `result["__interrupt__"]`; a list of stream modes yields `(mode, payload)` tuples).
- v2 `invoke` → `GraphOutput(.value, .interrupts)`. v2 `stream` → every part is `{"type", "ns", "data"}` for **every** mode; with `subgraphs=True` the `ns` tuple says where it came from (`("research:<task-id>",)`; `()` = root). [lg06, test_lg06_v2_parts...]

### `graph.stream_events(..., version="v3")` — experimental run object
- Emits `LangChainBetaWarning`. Returns a `GraphRunStream` with `.messages` (each has `.node` and iterable `.text` deltas), `.values`, `.output`, `.subgraphs`, `.lifecycle`, `.interrupted`. `compile(transformers=[...])` / `create_agent(transformers=...)` plug custom projections `[검증 필요: transformers not run]`. **Beta: do not build a product on it yet.** [lg06, test_lg06_v3...]

### `interrupt(value, response_schema=PydanticModel)`
- The human's `Command(resume=...)` payload is validated/coerced into the model (the node receives a `Decision` instance, not a dict); a bad payload raises pydantic `ValidationError`. `Interrupt.response_schema` carries the JSON schema so a UI can render a form. [lg05, test_lg05_resume_payload_is_validated...]

### `Overwrite(value)` bypasses a reducer
- `from langgraph.types import Overwrite`; returning `{"log": Overwrite([...])}` *replaces* an `operator.add` channel instead of appending. [lg02]

### `add_node(..., defer=, error_handler=, timeout=, cache_policy=, retry_policy=, trace_policy=, destinations=)` and `StateGraph.set_node_defaults(...)`
- `retry_policy` accepts a **sequence** (first matching policy wins — from the docstring). `set_node_defaults` applies to all nodes at `compile()`, is **not inherited by subgraphs**, and `cache_policy`/`error_handler` defaults skip error-handler nodes (docstring; defaults for `retry_policy`/`error_handler` were run in a probe). `trace_policy=TracePolicy(process_inputs=...)` only changes what is *traced* `[검증 필요: not run]`.
- `destinations=` only affects the diagram (edgeless graphs whose nodes return `Command`). [lg07, lg10]

### Node error handlers
- `add_node("boom", fn, error_handler=handler)` with `handler(state, error: NodeError) -> Command` (`NodeError.node`, `.error`); `error` is injected by its **annotation**. In the diagram it is an extra, unconnected node `__error_handler__boom`. A handler that itself raises fails the run (docstring). [lg11, test_lg11_error_handler...]

### Node timeouts: `timeout=float | timedelta | TimeoutPolicy(run_timeout, idle_timeout, refresh_on)`
- **Async nodes only.** A sync node + `timeout=` raises `ValueError: Node timeouts are only supported for async nodes...` at **`compile()`**, not at `add_node`.
- Failure is `langgraph.errors.NodeTimeoutError` (`.kind` = `"run"`/`"idle"`, `.elapsed`, `.node`). It deliberately does **not** subclass the built-in `TimeoutError`, so the default `RetryPolicy` retries it.
- `run_timeout` is a hard cap, never refreshed. `idle_timeout` is refreshed by `runtime.heartbeat()` **and, with the default `refresh_on="auto"`, by ordinary callback events** inside the node (our first test assumed otherwise and failed); `refresh_on="heartbeat"` refreshes only on explicit heartbeats. [lg11, test_lg11_node_timeouts_async_only]

### `RetryPolicy`, `runtime.execution_info`
- `RetryPolicy(initial_interval=0.5, backoff_factor=2.0, max_interval=128, max_attempts=3, jitter=True, retry_on=<exception type(s) or predicate>)`; only the failing node is re-run (a `KeyError` not matching `retry_on=ConnectionError` is raised immediately — tested). `runtime.execution_info` has `node_attempt` (1,2,3…), `thread_id`, `run_id`, `checkpoint_id`, `task_id`; `thread_id` is `None` when no thread was configured. [lg11, test_lg11_retry_*]

### `CachePolicy(ttl, key_func)` + `compile(cache=InMemoryCache())`
- `from langgraph.cache.memory import InMemoryCache`. A second call with the same key skips the node; `stream_mode="updates"` marks it: `{'slow': {...}, '__metadata__': {'cached': True}}`. `@entrypoint(cache=InMemoryCache())` and `@task(cache_policy=...)` exist in the signatures `[검증 필요: not run]`. [lg11, test_lg11_cache_policy...]

### `Runtime` object (`from langgraph.runtime import Runtime`)
- Inject it by annotating a node parameter `runtime: Runtime[Ctx]`. Fields: `context`, `store`, `stream_writer`, `previous`, `execution_info`, `server_info`, `control`; methods `heartbeat()`, `override`, `merge`, `patch_execution_info`, plus `drain_requested`/`drain_reason`. `invoke(..., context={...})` supplies the context.
- If you forget `context=`, `runtime.context` is `None` → your own `TypeError: 'NoneType' object is not subscriptable`. [lg11, test_lg11_context...]

### `LANGGRAPH_STRICT_MSGPACK=true`
- Restricts checkpoint deserialization to an allow-list (default **off**). All lg05 flows and the whole `tests/lg` suite pass with it on. A "strict resume" mode (`UnknownInterruptError`, internal config key `__pregel_strict_resume`) also exists in 1.2 — not exercised `[검증 필요]`.

### `HumanInTheLoopMiddleware` for `create_agent`
- `create_agent(..., middleware=[HumanInTheLoopMiddleware(interrupt_on={"multiply": True, "get_weather": False})], checkpointer=...)` pauses **before the tool runs**. Interrupt value: `{"action_requests": [{"name","args","description"}], "review_configs": [{"action_name","allowed_decisions": ["approve","edit","reject","respond"]}]}`. Resume with `Command(resume={"decisions": [{"type": "approve"}]})` or `{"type": "reject", "message": "..."}` (the rejection text reaches the model as a ToolMessage). [test_lg04_create_agent_human_in_the_loop...]

---

## C. Behaviour that surprised us

### Default `recursion_limit` is 10007, not 25
- `langgraph/_internal/_config.py`: `DEFAULT_RECURSION_LIMIT = getenv("LANGGRAPH_DEFAULT_RECURSION_LIMIT", "10007")`. A runaway loop with no explicit limit therefore runs ~10 000 steps before `GraphRecursionError: Recursion limit of 10007 reached without hitting a stop condition...` (we reproduced the 10007 text). 0.x tutorials say 25 — I recall that older default but did not re-test it, so the "since" is unknown. **Always pass `{"recursion_limit": N}` for loops/agents.** [lg02 probe; lg02 uses an explicit 5]

### Parallel branches of different length: the join node runs twice
- `add_edge("a2", "join"); add_edge("b", "join")` fires `join` as soon as *either* arrives → `log=['a','b','a2','join','join']`. Fix with **`add_edge(["a2","b"], "join")`** (waits for all) or **`add_node("join", fn, defer=True)`** (runs when nothing else is pending). Both → one run. Measured with `stream_mode="debug", version="v2"`. [lg03, test_lg03_*]

### Two parallel nodes writing the same key without a reducer
- `InvalidUpdateError: At key 'out': Can receive only one value per step. Use an Annotated key to handle multiple values.` [lg02]

### `Command(goto=...)` does not replace static edges
- A node with `add_edge("x","b")` that returns `Command(goto="a")` runs **both** `a` and `b`. [test_lg02_command_goto_runs_in_addition...]

### `Send` fan-out of an empty list
- If the conditional edge returns `[]`, the workers *and* the downstream `reduce` node are skipped; the run just ends (no `summary` key). Guard for empty input. [lg03]

### Time travel is still `invoke(None, checkpoint_config)`
- Replaying from a checkpoint re-runs only the nodes *after* it (`executed: ['b','c']`); `update_state(checkpoint_config, {...})` creates a **new fork checkpoint** — invoke with the returned config. History is newest-first; checkpoint-id prefixes look identical, so print `metadata["step"]`. `interrupt_before=["b"]` can also be passed to `invoke()` per call, not only to `compile()`. [lg05, probe]

### Static vs dynamic interrupts
- `compile(interrupt_before=[...])` stops **before** a node and continues with `invoke(None, cfg)` (optionally after `update_state`). `interrupt()` inside a node pauses *inside* it and continues with `Command(resume=value)`; on resume **the node restarts from its first line**, so keep side effects after the `interrupt()` call. [lg05]

### `ToolNode` error handling defaults
- Only argument-validation errors become an error `ToolMessage`; **a tool that raises is re-raised** (the run fails). `handle_tool_errors=True` → `"Error: ValueError('...')\n Please fix your mistakes."`, `handle_tool_errors="text"` → that text, unknown tool → `Error: nope is not a valid tool, try one of [...]`.
- `ToolNode.invoke()` outside a graph fails with `ValueError: Missing required config key 'N/A' for 'tools'`; always run it as a node. [test_lg04_toolnode_error_handling_defaults, probe]

### Responses API drops `AIMessage.name` (supervisor pattern)
- langchain-openai's Responses-API conversion ignores the message `name` ("name parameter unsupported"), so a supervisor LLM cannot tell which worker spoke. Put the worker name **in the content** (`[researcher] ...`). Without it the live supervisor re-routed to the same worker 6× (95 s). Always add a loop guard (each worker at most once) and a `recursion_limit`. [lg07, test_lg07_supervisor_loop_guard...]

### Live Astra content is a list of blocks
- `AIMessage.content` from the Responses API is a list; use `message.text` (and `.text` on stream chunks) instead of `str(content)`. `bind_tools` and `with_structured_output(PydanticModel)` both work live. [lg04, lg07, lg08]

### `get_graph()` calls your `CachePolicy.key_func` with an empty input
- Drawing simulates a run, so `key_func=lambda s: s["q"]` raised `KeyError: 'q'` in `lg10`. Use `s.get("q")`. [lg11 `build_cache`, lg10]

### Drawing: what the diagrams really show
- `draw_mermaid()` output starts with a YAML front-matter (`config: flowchart: curve: linear`). Conditional edges are **dotted**, and visible at all, only if the router declares `Literal[...]` (or `Command[Literal[...]]`) as return type, you pass a path map / target list, or the node has `destinations=`.
- `get_graph(xray=True)` expands subgraphs, including a graph that a **plain function node invokes internally** (the lg07 `mapped` wrapper was detected). Subgraph member ids use `\3a` for `:` `[검증 필요: not rendered in a Mermaid renderer]`.
- **PNG:** `draw_mermaid_png()` defaults to the `mermaid.ink` web API (needs network and sends the diagram to a third party); the only offline method, `pyppeteer`, is not installed → PNG was **not generated**. Render the `.mmd` files with mermaid-cli / mermaid.live. Functional-API entrypoints draw as one node. [lg10]

### Functional API specifics
- `@entrypoint(...)` returns a normal `Pregel` (same `invoke/stream/get_state/interrupt`); a checkpointer is required for `interrupt()` and `previous`. On resume the function re-runs from the top but finished `@task` results come from the checkpoint (task calls stayed 3). `entrypoint.final(value=..., save=...)` separates the returned value from what the next run sees as `previous`. `@task(retry_policy=RetryPolicy(...))` retried a flaky task to success (probe); `@entrypoint(context_schema=...)` + a `runtime: Runtime[Ctx]` parameter works (probe). [lg09, test_lg09_*]

---

## D. Requested items that do **not** exist / do not work offline

- `langchain.agents.interrupt` (named by the deprecation message) — **does not exist** in langchain 1.5.2; use `HumanInTheLoopMiddleware`.
- `draw_mermaid_png()` offline — **not available** here (needs mermaid.ink or `pyppeteer`).
- Node timeouts for **sync** nodes — **not supported by design** (rejected at `compile()`).
- Everything else the task asked about **exists in 1.2.24** and was run: `defer=True`, `version="v2"` streaming, `get_stream_writer`, `Command(graph=Command.PARENT)`, `Runtime`/`context_schema`, `RetryPolicy`, `CachePolicy`, node `timeout`, `durability=`.
