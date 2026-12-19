# OUTPUTS — real captured outputs of `samples/lg/*.py`

Environment: Python 3.12 · langgraph 1.2.24 · langgraph-prebuilt 1.1.3 · langgraph-checkpoint 4.3.2 · langgraph-checkpoint-sqlite 3.1.3 ·
langchain 1.5.2 · langchain-core 1.8.4 · langchain-openai 1.8.5. Model for the LLM samples: `gpt-6-astra` on Microsoft Foundry
(Responses API, Entra auth via `az login`).

Run from `samples/` with `. .venv/bin/activate`. LLM samples run **Live** when `FOUNDRY_OPENAI_BASE_URL` is exported, otherwise they
fall back to a **Mock** scripted model (`lg/_fakes.py`). Everything else is deterministic (no LLM) and always runs as Mock/offline.
Long lines are cut at ~240 chars. Timings are wall-clock of the whole script, including Entra token + client start-up.

| Script | Status | Wall time |
|---|---|---|
| lg01_hello_graph | deterministic (no LLM) | <1 s |
| lg02_reducers_edges | deterministic | <1 s |
| lg03_parallel_send | deterministic (4 × 0.2 s sleeps) | ~1 s |
| lg04_tool_agent_from_scratch | **Live** (Astra) + Mock | 22.6 s live |
| lg05_persistence_hitl | deterministic (InMemory + SQLite) | ~1 s |
| lg06_streaming | **Live** + Mock | 14.3 s live |
| lg07_subgraphs_multiagent | **Live** + Mock | 26.7 s live |
| lg08_workflow_patterns | **Live** for patterns 1–2, deterministic for 3–5 | 16.1 s live |
| lg09_functional_api | deterministic | <1 s |
| lg10_visualize | deterministic (writes 29 `.mmd`) | ~2 s |
| lg11_runtime_context_durability | deterministic | ~1 s |

Tests: `python -m pytest tests/lg -q` → **43 passed, 6 skipped** (6 live tests skipped without the env var; same result with
`LANGGRAPH_STRICT_MSGPACK=true`). With `FOUNDRY_OPENAI_BASE_URL` exported → **49 passed** (`-m live` alone: 6 passed in 51 s).

---

## lg01_hello_graph.py

```text
== stream_mode='values': full state after each step ==
step 0: {'name': '  ada lovelace '}
step 1: {'name': 'Ada Lovelace'}
step 2: {'name': 'Ada Lovelace', 'greeting': 'Hello, Ada Lovelace!'}
step 3: {'name': 'Ada Lovelace', 'greeting': 'Hello, Ada Lovelace!', 'shout': 'HELLO, ADA LOVELACE!'}
== stream_mode='updates': what each node returned ==
{'clean': {'name': 'Ada Lovelace'}}
{'greet': {'greeting': 'Hello, Ada Lovelace!'}}
{'shout': {'shout': 'HELLO, ADA LOVELACE!'}}
== invoke: final state ==
{'name': 'Ada Lovelace', 'greeting': 'Hello, Ada Lovelace!', 'shout': 'HELLO, ADA LOVELACE!'}
== invoke(version='v2'): typed GraphOutput(value, interrupts) ==
GraphOutput {'name': 'Grace Hopper', 'greeting': 'Hello, Grace Hopper!', 'shout': 'HELLO, GRACE HOPPER!'} ()
== input_schema / output_schema narrow the public API ==
{'shout': 'HELLO, ALAN TURING!'}
== batch: graph is a Runnable ==
['HELLO, A!', 'HELLO, B!']
nodes: ['__start__', 'clean', 'greet', 'shout', '__end__']
```

## lg02_reducers_edges.py

```text
reducers : {'total': 11, 'log': ['tidied'], 'best': 5, 'last': 1, 'msgs': ['R']}
router   : ['small', 'big', None] (-1 -> END, no 'out')
path map : ['even', 'odd']
loop     : {'n': 3, 'trail': [1, 2, 3]}
recursion: Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
command  : ['decided->a', 'decided->b']
msgs     : ['hi (edited)']
conflict : At key 'out': Can receive only one value per step. Use an Annotated key to handle multiple values.
```

## lg03_parallel_send.py

```text
plain log=['a', 'b', 'a2', 'join', 'join']  steps={1: ['a', 'b'], 2: ['a2', 'join'], 3: ['join']}
list  log=['a', 'b', 'a2', 'join']  steps={1: ['a', 'b'], 2: ['a2'], 3: ['join']}
defer log=['a', 'b', 'a2', 'join']  steps={1: ['a', 'b'], 2: ['a2'], 3: ['join']}
map-reduce: APPLE|BANANA|CHERRY|DATE  (0.21s for 4 x 0.2s workers)
empty fan-out: {'topics': [], 'results': []}
```

## lg04_tool_agent_from_scratch.py — Live (gpt-6-astra)

```text
run mode: LIVE gpt-6-astra (Foundry, Responses API)
[by hand] nodes=['__start__', 'llm', 'tools', '__end__']
  human 'What is the weather in Seoul, and what is 17 * 23?'
  ai    '' ["get_weather({'city': 'Seoul'})", "multiply({'a': 17, 'b': 23})"]
  tool  '14C, clear'
  tool  '391'
  ai    'Seoul is clear at 14°C, and 17 × 23 = 391.'
[create_agent] nodes=['__start__', 'model', 'tools', '__end__']
  human 'What is the weather in Seoul, and what is 17 * 23?'
  ai    '' ["get_weather({'city': 'Seoul'})", "multiply({'a': 17, 'b': 23})"]
  tool  '14C, clear'
  tool  '391'
  ai    'Seoul is clear at 14°C, and 17 × 23 = 391.'
deprecated create_react_agent -> ['LangGraphDeprecatedSinceV10: create_react_agent has been moved to `langchain.agents`. Please update your import to `from langchain.agents import create_agent`. Deprecated in LangGraph V1.0 to be removed in V2.0.']
```

Mock mode prints the identical structure (final sentence: `Seoul: 14C, clear; 17 * 23 = 391.`). Note the model issued **both tool calls in one AI
message** (parallel tool calling) and `ToolNode` returned two ToolMessages.

## lg05_persistence_hitl.py

```text
invoke  : {'x': 19, 'log': ['a', 'b', 'c']}
  step  3 next=() values={'x': 19, 'log': ['a', 'b', 'c']}
  step  2 next=('c',) values={'x': 20, 'log': ['a', 'b']}
  step  1 next=('b',) values={'x': 2, 'log': ['a']}
  step  0 next=('a',) values={'x': 1, 'log': []}
  step -1 next=('__start__',) values={'log': []}
replay  : 19 executed: ['b', 'c']
fork    : 999 executed: ['b', 'c']
durability=sync  checkpoints saved: 5
durability=async checkpoints saved: 5
durability=exit  checkpoints saved: 1
paused  : {'question': 'Pay 500?'} next = ('approve',)
reopened: {'amount': 500, 'status': 'drafted'} next = ('approve',)
resumed : {'amount': 500, 'status': 'paid'}
rejected: {'amount': 9, 'status': 'cancelled (rejected: too high)'}
static  : stopped before ('pay',) - human edits amount, then continues
static  : {'amount': 71, 'status': 'paid'}
```

`reopened:` is a second `SqliteSaver` + a brand-new graph object on the same temp `.sqlite` file ("process restart"): the paused run is still there.

## lg06_streaming.py — Live (gpt-6-astra)

```text
run mode: LIVE gpt-6-astra (Foundry, Responses API)
== v2 typed parts, several modes at once, subgraphs=True ==
  custom   from root     {'stage': 'plan'}
  updates  from root     nodes=['plan']
  custom   from research {'stage': 'search', 'topic': 'streaming'}
  updates  from research nodes=['search']
  updates  from research nodes=['rank']
  updates  from root     nodes=['research']
  updates  from root     nodes=['answer']
  part counts: {'debug': 19, 'custom': 2, 'updates': 5, 'messages': 21} | streamed answer: Streaming lets you watch or listen to content without downloading the entire file first.
== v1 (default) shapes ==
  values  : ['topic', 'notes', 'answer']
  list of modes -> tuple: ('custom', {'stage': 'plan'})
== v3 (experimental) ==
  message from node='answer': Streaming lets you watch or listen to content without downloading the entire fil
  output keys: ['topic', 'notes', 'answer']
```

Mock mode: same shape, `messages: 8` parts (word-by-word fake tokens) and the answer `LangGraph streams state, tokens and custom events.`

## lg07_subgraphs_multiagent.py — Live (gpt-6-astra)

```text
run mode: LIVE gpt-6-astra (Foundry, Responses API)
subgraphs         : {'question': 'hi', 'answer': 'hit:HI,hit:HI'}
supervisor trail  : ['researcher', 'mathematician', 'FINISH']
worker answers    : [('researcher', '[researcher] The capital of South Korea is Seoul.'), ('mathematician', '[mathematician] 12 × 12 = 144.')]
handoff path      : ['sales', 'support']
```

## lg08_workflow_patterns.py — Live for 1–2

```text
run mode: LIVE gpt-6-astra (Foundry, Responses API)
1 chain       : Keep every workflow moving—no matter what breaks.
2 routing     : billing -> I’m sorry for the duplicate charge; please provide your invoice number so I can review it and help resolve the issue.
3 parallel    : 'hello' -> {'text': 'hello', 'flags': [], 'verdict': 'ok'}
3 parallel    : 'MAIL ME AT X@Y.COM NOW' -> {'text': 'MAIL ME AT X@Y.COM NOW', 'flags': ['has_email', 'shouting'], 'verdict': 'blocked'}
4 orchestrator: ## intro: about LangGraph | ## body: about LangGraph | ## outro: about LangGraph
5 evaluator   : {'draft': 'LangGraph: state nodes edges', 'missing': [], 'tries': 4}
```

LLM wording differs from run to run; the routing label (`billing`) and the deterministic patterns (3–5) are stable.

## lg09_functional_api.py

```text
graph      : a-fact, b-fact, c-fact
functional : a-fact, b-fact, c-fact
paused     : {'question': 'Publish 3 facts?'} | task calls: 3
resumed    : {'facts': ['a-fact', 'b-fact', 'c-fact'], 'published': True} | task calls: 3 (unchanged: results were checkpointed)
memory     : total=5 -> total=12
same Pregel: Pregel - stream: [{'fetch': 'z-fact'}, {'summarize': 'z-fact'}]
```

## lg10_visualize.py

```text
graph                        nodes edges  file
lg01_hello                       5     4  lg/diagrams/lg01_hello.mmd
lg01_hello_io                    5     4  lg/diagrams/lg01_hello_io.mmd
lg02_reducers                    5     5  lg/diagrams/lg02_reducers.mmd
lg02_router                      5     6  lg/diagrams/lg02_router.mmd
lg02_loop                        3     3  lg/diagrams/lg02_loop.mmd
lg02_command                     5     5  lg/diagrams/lg02_command.mmd
lg03_fan_list                    6     6  lg/diagrams/lg03_fan_list.mmd
lg03_map_reduce                  4     3  lg/diagrams/lg03_map_reduce.mmd
lg04_react_by_hand               4     4  lg/diagrams/lg04_react_by_hand.mmd
lg04_create_agent                4     4  lg/diagrams/lg04_create_agent.mmd
lg05_chain                       5     4  lg/diagrams/lg05_chain.mmd
lg05_pay_dynamic                 6     6  lg/diagrams/lg05_pay_dynamic.mmd
lg05_pay_static                  5     3  lg/diagrams/lg05_pay_static.mmd
lg06_stream_parent               6     5  lg/diagrams/lg06_stream_parent.mmd
lg07_subgraphs                   4     3  lg/diagrams/lg07_subgraphs.mmd
lg07_supervisor                  5     6  lg/diagrams/lg07_supervisor.mmd
lg07_handoff                    10    12  lg/diagrams/lg07_handoff.mmd
lg08_chain                       5     5  lg/diagrams/lg08_chain.mmd
lg08_routing                     6     7  lg/diagrams/lg08_routing.mmd
lg08_parallel                    6     7  lg/diagrams/lg08_parallel.mmd
lg08_orchestrator                5     4  lg/diagrams/lg08_orchestrator.mmd
lg08_evaluator                   4     4  lg/diagrams/lg08_evaluator.mmd
lg09_graph_version               4     3  lg/diagrams/lg09_graph_version.mmd
lg09_entrypoint                  3     2  lg/diagrams/lg09_entrypoint.mmd
lg09_entrypoint_hitl             3     2  lg/diagrams/lg09_entrypoint_hitl.mmd
lg11_context                     3     2  lg/diagrams/lg11_context.mmd
lg11_retry                       3     2  lg/diagrams/lg11_retry.mmd
lg11_cache                       3     2  lg/diagrams/lg11_cache.mmd
lg11_error_handler               4     2  lg/diagrams/lg11_error_handler.mmd

29 diagrams written to lg/diagrams/ (PNG skipped: needs mermaid.ink or pyppeteer)
```

Example `lg/diagrams/lg08_routing.mmd` (routing pattern; dotted edges = conditional):

```mermaid
graph TD;
	__start__([<p>__start__</p>]):::first
	classify(classify)
	billing(billing)
	technical(technical)
	other(other)
	__end__([<p>__end__</p>]):::last
	__start__ --> classify;
	classify -.-> billing;
	classify -.-> other;
	classify -.-> technical;
	billing --> __end__;
	other --> __end__;
	technical --> __end__;
```

(The generated file also starts with a YAML front-matter block `config: flowchart: curve: linear` and ends with three `classDef` lines.)
The `.mmd` files were **not** rendered to PNG/SVG here (no mermaid.ink call by design, `pyppeteer` not installed); the text was only
generated by LangGraph. Whether every file renders in a given Mermaid version is `[검증 필요]` — subgraph node ids use the `\3a` escape for `:`.

## lg11_runtime_context_durability.py

```text
context      : {'out': 'hi bob'}
retry        : {'out': 'ok on attempt 3'} attempts seen: [1, 2, 3]
cache        : ['answer to x', 'answer to x', 'answer to y'] real calls: ['x', 'y']
cache stream : [{'slow': {'out': 'answer to x'}, '__metadata__': {'cached': True}}]
run_timeout 0.15s : NodeTimeoutError kind=run elapsed=0.15s
idle 0.25s + heartbeat: {'out': 'done'}
idle 0.25s, no beat   : NodeTimeoutError kind=idle
sync+timeout : Node timeouts are only supported for async nodes because sync Python e ...
handler      : {'out': 'recovered from boom: kaboom'}
```

## Test run

```text
$ python -m pytest tests/lg -q
ssssss...........................................                        [100%]
43 passed, 6 skipped in 4.34s

$ export FOUNDRY_OPENAI_BASE_URL=https://<resource>.openai.azure.com/openai/v1/ ; python -m pytest tests/lg -q
49 passed in 62.89s        (43 offline + 6 live)

$ python -m pytest tests/lg -m live -q
6 passed, 43 deselected in 50.66s
  (slowest earlier run: 17.9 s supervisor, 11.4 s chain+routing, 4.6 s agent-by-hand, 4.6 s handoff, 4.1 s create_agent, 2.1 s token streaming)

$ ruff check lg tests/lg
All checks passed!
```
