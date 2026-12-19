# R3 · LangChain 1.x / LangGraph 1.x API 치트시트 (설치본 기준, 실행 검증)

- 작성일(확인일): **2026-12-19** · Python 3.12.3 · `langchain 1.7.0` · `langchain-core 1.9.5` · `langgraph 1.3.5` · `langgraph-prebuilt 1.2.0` · `langgraph-checkpoint 4.4.1` · `langgraph-checkpoint-sqlite 3.2.0`
- 모든 스니펫은 **실제로 실행**했다(가짜 채팅 모델, 네트워크 없음). 출력은 각 항목의 `# →` 주석. 스크래치: `files/r3-langchain/snippets/s01…s24`.
- 라이브 LLM 호출 없음. Qwen 연동 부분(§C)만 가짜 DashScope 서버(`mock`)를 썼다.
- 경고는 `-W default` 로 실행해야 보인다(`LangGraphDeprecationWarning` 은 `__main__` 밖에서 기본 숨김).

## 0. 공용 가짜 채팅 모델 (랩의 `qwenlab.fakes.ScriptedChatModel` 의 바탕)

```python
import json, re
from typing import Any, Callable, Iterator
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import RunnableLambda

def ai(content: str = "", *calls: tuple[str, dict]) -> AIMessage:
    return AIMessage(content=content, tool_calls=[{"name": n, "args": a, "id": f"call_{i}", "type": "tool_call"} for i, (n, a) in enumerate(calls)])

class ScriptedChatModel(BaseChatModel):
    responder: Callable[[list[BaseMessage]], AIMessage]
    @property
    def _llm_type(self) -> str: return "scripted"
    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedChatModel": return self            # 반드시 필요 (아래 gotcha)
    def with_structured_output(self, schema: Any, **kwargs: Any) -> RunnableLambda:
        return RunnableLambda(lambda x: schema(**json.loads(self.responder(self._convert_input(x).to_messages()).text)))
    def _generate(self, messages, stop=None, run_manager: CallbackManagerForLLMRun | None = None, **kw) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self.responder(messages))])
    def _stream(self, messages, stop=None, run_manager=None, **kw) -> Iterator[ChatGenerationChunk]:
        msg = self.responder(messages)
        if msg.tool_calls:
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_calls=msg.tool_calls)); return
        for tok in re.findall(r"\S+\s*", msg.text):
            if run_manager: run_manager.on_llm_new_token(tok)
            yield ChatGenerationChunk(message=AIMessageChunk(content=tok))
```

Gotchas
- `GenericFakeChatModel` / `FakeMessagesListChatModel` 은 `bind_tools` 가 `NotImplementedError` → `create_agent(fake, tools=[...])` 불가. 위처럼 `bind_tools` 를 `self` 로 오버라이드한다(`mock`, s19/F4).
- 응답 대본은 "마지막 메시지가 `tool` 이면 최종 답, 아니면 도구 호출" 규칙이면 `create_agent` 루프를 결정적으로 돌릴 수 있다.
- 임베딩 가짜: `langchain_core.embeddings.DeterministicFakeEmbedding(size=16)` (코어에 있음).
- `tools=[람다]` 처럼 docstring 없는 함수는 `ValueError: Function must have a docstring if description not provided.`

## 1. 상태 요약

| API | 위치 (1.x) | 상태 |
|---|---|---|
| `create_agent` | `langchain.agents` | **현행** (그래프 노드 `model`, `tools`) |
| `create_react_agent` | `langgraph.prebuilt` | **deprecated** (`LangGraphDeprecatedSinceV10`: "moved to `langchain.agents`", 2.0 에서 제거). 아직 동작하고 노드는 `agent`/`tools` (s24) |
| 미들웨어 | `langchain.agents.middleware` | 현행. `HumanInTheLoopMiddleware`, `SummarizationMiddleware`, `ToolRetryMiddleware`, `ModelRetryMiddleware`, `ToolErrorMiddleware`, `ModelCallLimitMiddleware`, `ToolCallLimitMiddleware`, `PIIMiddleware`, `TodoListMiddleware`, `ModelFallbackMiddleware`, `ContextEditingMiddleware`, `LLMToolSelectorMiddleware` 등 + 데코레이터 `before_model/after_model/before_agent/after_agent/wrap_model_call/wrap_tool_call/dynamic_prompt` |
| `StateGraph`, `MessagesState`, `START`, `END`, `add_messages` | `langgraph.graph` | 현행 |
| `MessageGraph` | `langgraph.graph` | deprecated (호출 시 경고, 2.0 제거) → `StateGraph(MessagesState)` |
| `ToolNode`, `tools_condition`, `InjectedState`, `InjectedStore`, `ToolRuntime`, `ValidationNode` | `langgraph.prebuilt` | 존재(`ValidationNode` 는 deprecated 취급). `AgentState` 는 `langgraph.prebuilt` 에서 **ImportError** → `langchain.agents.AgentState` |
| `Command`, `Send`, `interrupt`, `Overwrite`, `RetryPolicy`, `CachePolicy` | `langgraph.types` | 현행 |
| `InMemorySaver` (`MemorySaver` 별칭) | `langgraph.checkpoint.memory` | 현행 |
| `SqliteSaver`, `AsyncSqliteSaver` | `langgraph.checkpoint.sqlite`, `.sqlite.aio` | 현행 (별도 패키지 `langgraph-checkpoint-sqlite`) |
| `InMemoryStore` | `langgraph.store.memory` | 현행 (`index=` 로 의미 검색) |
| `trim_messages`, `RemoveMessage` | `langchain_core.messages` | 현행 |
| `REMOVE_ALL_MESSAGES` | `langgraph.graph.message` | 현행 |
| `get_stream_writer` | `langgraph.config` | 현행 |
| `Runtime`, `get_runtime` | `langgraph.runtime` | 현행 (`Runtime` 은 `langchain.agents.middleware` 에서도 재노출) |
| `ToolRuntime` | `langchain.tools` | 현행 (도구 안에서 `runtime.store/context/state`) |
| `langchain.retrievers.*` | – | **제거**(`ModuleNotFoundError`). `langchain_classic.retrievers` 로 이동 |
| `NodeInterrupt` | `langgraph.errors` | import 되지만 `interrupt()` 로 대체 |

---

## A. `create_agent` (langchain.agents)

시그니처(`signature`): `create_agent(model, tools=None, *, system_prompt=None, middleware=(), response_format=None, state_schema=None, context_schema=None, checkpointer=None, store=None, interrupt_before=None, interrupt_after=None, debug=False, name=None, cache=None, transformers=None)`. `model` 은 문자열 또는 `BaseChatModel`. 이전 `prompt=` 는 `system_prompt=` 로, `pre_model_hook/post_model_hook` 은 미들웨어로 대체되었다.

### A1. 기본 도구 루프
```python
from langchain.agents import create_agent
from langchain_core.tools import tool

@tool
def add(a: int, b: int) -> int:
    """두 수를 더한다."""
    return a + b

agent = create_agent(ScriptedChatModel(responder=responder), tools=[add], system_prompt="계산기")
out = agent.invoke({"messages": [("user", "2+3?")]})
# → [m.type] = ['human','ai','tool','ai'], 마지막 content "정답은 5 입니다."
# → agent.get_graph().nodes = ['__start__','model','tools','__end__']
# → agent.stream(..., stream_mode="updates") 키: model → tools → model
```
Gotcha: 도구 함수 예외는 **그대로 전파**된다(기본 설정에서 `ValueError` 가 `invoke` 밖으로 나감, s22). §A7 참조.

### A2. 미들웨어 (훅 + 요청 변형 + 동적 프롬프트)
```python
from langchain.agents.middleware import before_model, wrap_model_call, dynamic_prompt, ModelRequest

@before_model
def count(state, runtime): ...                                   # 모델 호출 직전. dict 를 반환하면 state 갱신
@wrap_model_call
def trace(request: ModelRequest, handler):
    return handler(request.override(model_settings={**request.model_settings}))   # 요청은 불변: override() 로 복사
@dynamic_prompt
def prompt(request: ModelRequest) -> str:
    return f"사용자 이름: {request.runtime.context}"

agent = create_agent(model, tools=[], middleware=[count, trace, prompt])
agent.invoke({"messages": [("user", "hi")]}, context="홍길동")
# → 모델에 첫 메시지 ('system', '사용자 이름: 홍길동') 도달, ModelRequest 필드:
#   model, messages, system_message, tool_choice, tools, response_format, state, runtime, model_settings
# → 그래프 노드: ['__start__','model','count.before_model','__end__']  (훅이 있는 미들웨어만 노드가 생김)
```
Gotcha
- `wrap_model_call`/`dynamic_prompt` 는 노드를 만들지 않는다. `before_model` 등은 `"<이름>.before_model"` 노드가 된다.
- 내장 미들웨어 생성자: `SummarizationMiddleware(model, *, trigger=("messages", 4), keep=("messages", 2), ...)`, `HumanInTheLoopMiddleware(interrupt_on: dict[str, bool | InterruptOnConfig], *, description_prefix=..., interrupt_mode="batched")`, `ToolErrorMiddleware(on_error, *, aon_error=None, tools=None)`.

### A3. `response_format` → `result["structured_response"]`
```python
from pydantic import BaseModel
from langchain.agents.structured_output import ToolStrategy, ProviderStrategy

class Review(BaseModel):
    title: str
    score: int

agent = create_agent(fake, tools=[], response_format=ToolStrategy(Review))
out = agent.invoke({"messages": [("user", "리뷰")]})
# → out["structured_response"] == Review(title='서울', score=5);  out["messages"] 타입 ['human','ai','tool']
```
- `response_format=Review`(스키마만) → `AutoStrategy`: 모델 `profile` 이 네이티브 구조화 출력을 지원하면 `ProviderStrategy`, 아니면 `ToolStrategy`. `ChatOpenAI`/`ChatQwen` 은 `profile is None` 이라 **항상 ToolStrategy**(`mock`, §C).
- `ToolStrategy(schema, tool_message_content=..., handle_errors=True)`: 검증 실패 시 모델에게 오류를 돌려주고 재시도.
- `ProviderStrategy` 는 `response_format={"type":"json_schema",...}`(`strict:false`)를 보낸다. DashScope 에서는 json_schema 지원 모델에서만 쓴다.
- **Gotcha(중요)**: 구조화 출력 도구가 있으면 `create_agent` 가 `tool_choice="any"` 를 **강제로** 설정하고(`factory.py` 1496행), `ModelRequest.tool_choice` 오버라이드는 무시된다(`wrap_model_call` 로 `"auto"` 로 바꿔도 전송은 `"required"`, `mock`/F1). 이것이 Qwen 에서 문제가 되는 이유는 §C.

### A4. `checkpointer` · `store` · `context_schema` + `ToolRuntime`
```python
from dataclasses import dataclass
from langchain.tools import tool, ToolRuntime
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

@dataclass
class Ctx:
    user_id: str

@tool
def remember(fact: str, runtime: ToolRuntime[Ctx]) -> str:
    """사실을 장기 메모리에 저장한다."""
    runtime.store.put(("memories", runtime.context.user_id), "k1", {"fact": fact})
    return "saved"

store = InMemoryStore()
agent = create_agent(model, [remember], context_schema=Ctx, checkpointer=InMemorySaver(), store=store)
cfg = {"configurable": {"thread_id": "t1"}}
agent.invoke({"messages": [("user", "기억해")]}, cfg, context=Ctx(user_id="u1"))
out = agent.invoke({"messages": [("user", "다시")]}, cfg, context=Ctx(user_id="u1"))
# → len(out["messages"]) == 8 (같은 thread_id 의 히스토리가 누적), store.get(("memories","u1"),"k1").value == {'fact': '커피는 아메리카노'}
```
Gotcha: `context=` 는 `invoke` 의 별도 키워드(구 `config["configurable"]` 방식은 `context_schema` 로 대체). `thread_id` 는 여전히 `configurable`. `ToolRuntime` 파라미터는 모델에게 보이는 도구 스키마에서 자동으로 제외된다.

### A5. HumanInTheLoopMiddleware + 재개
```python
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.types import Command
agent = create_agent(fake, [send_mail], middleware=[HumanInTheLoopMiddleware(interrupt_on={"send_mail": True})], checkpointer=InMemorySaver())
r = agent.invoke({"messages": [("user", "메일")]}, cfg)
# → r["__interrupt__"][0].value["action_requests"][0]["name"] == "send_mail"
r = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), cfg)      # approve / edit / reject
# → ['human','ai','tool','ai'], 도구 결과 "sent to a@b.c"
```
Gotcha: 체크포인터가 없으면 인터럽트를 재개할 수 없다. `langchain.agents.interrupt` 같은 모듈은 없다.

### A6. 컨텍스트 요약 미들웨어
```python
from langchain.agents.middleware import SummarizationMiddleware
agent = create_agent(model, [], middleware=[SummarizationMiddleware(model=summ_model, trigger=("messages", 4), keep=("messages", 2))])
# 7개 입력 → 4개로 압축, 첫 메시지가 "Here is a summary of the conversation to date: ..." (영어 템플릿)
```
Gotcha: 요약 프롬프트 템플릿이 영어이므로 한국어 대화에서는 `summary_prompt` 를 직접 지정하는 편이 낫다(`signature`).

### A7. 도구 오류 처리
```python
from langchain.agents.middleware import wrap_tool_call, ToolErrorMiddleware
from langchain_core.messages import ToolMessage

@wrap_tool_call
def catch(request, handler):
    try:
        return handler(request)
    except Exception as e:
        return ToolMessage(content=f"도구 오류: {e}", tool_call_id=request.tool_call["id"], status="error")
# 또는 middleware=[ToolErrorMiddleware(lambda exc, req: f"{type(exc).__name__}: {exc}")]
# → ToolMessage.status == "error", 모델이 복구 응답("복구함")을 이어서 생성 (두 방식 모두 확인)
```
Gotcha: `@tool(handle_tool_error=True)` 는 `@tool` 이 받지 않는 인자(`TypeError`), `tool.handle_tool_error = True` 로 설정해도 `create_agent` 에서는 예외가 그대로 전파되었다(`mock`). 미들웨어를 쓴다. `ToolErrorMiddleware` 는 `on_error` 가 `None` 을 돌려주면 예외를 그대로 전파한다.

---

## B. LangGraph 코어

### B1. StateGraph + MessagesState + add_messages
```python
from langgraph.graph import StateGraph, MessagesState, START, END
from langchain_core.messages import AIMessage

g = StateGraph(MessagesState)
g.add_node("greet", lambda s: {"messages": [AIMessage("안녕하세요")]})     # add_messages 리듀서가 append
g.add_edge(START, "greet"); g.add_edge("greet", END)
out = g.compile().invoke({"messages": [("user", "hi")]})
# → [('human','hi'), ('ai','안녕하세요')]   (튜플 입력은 자동으로 HumanMessage 로 변환)
```

### B2. ToolNode + tools_condition (수동 ReAct 루프)
```python
from langgraph.prebuilt import ToolNode, tools_condition
llm = ScriptedChatModel(responder=responder).bind_tools([add])
g = StateGraph(MessagesState)
g.add_node("model", lambda s: {"messages": [llm.invoke(s["messages"])]})
g.add_node("tools", ToolNode([add]))
g.add_edge(START, "model")
g.add_conditional_edges("model", tools_condition)        # tool_calls 있으면 "tools", 없으면 END
g.add_edge("tools", "model")
# → ['human','ai','tool','ai']
```
Gotcha: `tools_condition` 이 반환하는 노드 이름은 정확히 `"tools"`. 다른 이름이면 매핑 dict 를 준다.

### B3. Command(update+goto) 와 Send(map-reduce)
```python
import operator
from typing import Annotated, TypedDict
from langgraph.types import Command, Send

class S(TypedDict):
    items: list[str]
    results: Annotated[list[str], operator.add]          # 병렬 쓰기는 리듀서 필수

def router(state: S) -> Command:
    return Command(update={"results": ["routed"]}, goto="fan")
def fan(state: S):
    return [Send("worker", {"item": i}) for i in state["items"]]      # 항목마다 worker 병렬 실행
def worker(arg: dict):
    return {"results": [arg["item"].upper()]}

g = StateGraph(S)
g.add_node("router", router, destinations=("fan",))      # Command 를 반환하는 노드는 destinations 로 그래프에 간선 표시
g.add_node("fan", lambda s: {}); g.add_node("worker", worker)
g.add_edge(START, "router"); g.add_conditional_edges("fan", fan, ["worker"]); g.add_edge("worker", END)
g.compile().invoke({"items": ["a", "b"], "results": []})
# → {'items': ['a','b'], 'results': ['routed','A','B']}
```
Gotcha: `Send` 로 보낸 상태는 그래프 상태가 아니라 임의 dict. 리듀서가 없는 키를 병렬 노드가 쓰면 `InvalidUpdateError`. `destinations` 를 빼면 시각화(`draw_mermaid`)에 간선이 안 나온다.

### B4. interrupt + Command(resume=)
```python
from langgraph.types import interrupt, Command
def ask(state): return {"answer": interrupt({"question": "계속할까요?"})}       # resume 값이 반환값이 된다
app = g.compile(checkpointer=InMemorySaver())
r1 = app.invoke({"answer": ""}, cfg)       # → r1["__interrupt__"][0].value == {'question': '계속할까요?'}
app.invoke(Command(resume="네"), cfg)       # → {'answer': '네'}
```
Gotcha: 재개하면 **인터럽트가 있던 노드가 처음부터 다시 실행**된다. `interrupt` 앞의 부수효과는 멱등으로 만든다. 체크포인터와 `thread_id` 가 필수. v2 호출에서는 `result.interrupts` 로 읽는다(§B10).

### B5. InMemorySaver · SqliteSaver · AsyncSqliteSaver
```python
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver
saver = SqliteSaver(sqlite3.connect("checkpoints.sqlite", check_same_thread=False))   # 또는 with SqliteSaver.from_conn_string(path) as saver:
app = g.compile(checkpointer=saver)
app.invoke({"messages": [("user", "hi")]}, {"configurable": {"thread_id": "s1"}})
# → len(list(app.get_state_history(cfg))) == 3, len(app.get_state(cfg).values["messages"]) == 2

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
async with AsyncSqliteSaver.from_conn_string("async_ck.sqlite") as saver:
    app = g.compile(checkpointer=saver); await app.ainvoke({"messages": [("user", "hi")]}, cfg)   # → 2 messages
```
Gotcha: `SqliteSaver(conn)` 는 `check_same_thread=False` 연결이 필요. 비동기 그래프에는 `AsyncSqliteSaver` 를 쓴다. 파일은 작업 디렉터리에 생기므로 `.gitignore` 하고 테스트는 `:memory:`/임시 경로를 쓴다.

### B6. InMemoryStore 의미 검색
```python
from langchain_core.embeddings import DeterministicFakeEmbedding   # 실제 랩에서는 OpenAIEmbeddings(Qwen)
from langgraph.store.memory import InMemoryStore
store = InMemoryStore(index={"embed": DeterministicFakeEmbedding(size=16), "dims": 16, "fields": ["text"]})
store.put(("user", "u1", "mem"), "m1", {"text": "서울에 산다"})
store.put(("user", "u1", "mem"), "m2", {"text": "커피를 좋아한다"})
hit = store.search(("user", "u1", "mem"), query="커피를 좋아한다", limit=1)[0]
# → hit.key == 'm2', hit.value == {'text': '커피를 좋아한다'}, hit.score == 1.0
```
Gotcha: `index["dims"]` 는 임베딩 차원과 **정확히 일치**해야 한다. `fields` 를 생략하면 값 전체를 임베딩한다. 임베딩 모델은 `Embeddings` 객체(Qwen 은 §R3_langchain_qwen 의 `OpenAIEmbeddings`, `chunk_size=10`)를 그대로 넣을 수 있다.

### B7. trim_messages · RemoveMessage · add_messages
```python
from langchain_core.messages import HumanMessage, AIMessage, RemoveMessage, trim_messages
from langgraph.graph.message import add_messages, REMOVE_ALL_MESSAGES
msgs = [HumanMessage("a", id="1"), AIMessage("b", id="2"), HumanMessage("c", id="3"), AIMessage("d", id="4")]
trim_messages(msgs, max_tokens=2, token_counter=len, strategy="last", start_on="human")   # → ['c','d']
add_messages(msgs, [RemoveMessage(id="1"), RemoveMessage(id="2")])                         # → ['c','d']
add_messages(msgs, [RemoveMessage(id=REMOVE_ALL_MESSAGES), HumanMessage("new")])           # → ['new']
```
Gotcha: `trim_messages` 의 `token_counter` 는 필수(`len`, `"approximate"`, 모델 객체 중 하나). Qwen 토크나이저와 다른 근사값이므로 한도에 여유를 둔다. `RemoveMessage` 는 메시지에 `id` 가 있어야 동작한다(리듀서가 id 로 삭제).

### B8. 스트리밍 모드
```python
from langgraph.config import get_stream_writer
def node(state):
    get_stream_writer()({"progress": "50%"})            # custom 모드로 임의 이벤트
    return {"out": llm.invoke("날씨").content}
for mode in ("values", "updates", "custom", "messages"):
    list(app.stream({"out": ""}, stream_mode=mode))
# values   → [{'out': ''}, {'out': '서울은 맑습니다'}]
# updates  → [{'node': {'out': '서울은 맑습니다'}}]
# custom   → [{'progress': '50%'}]
# messages → [(AIMessageChunk '서울은 ', {'langgraph_node': 'node', ...}), ('맑습니다', ...), ('', ...)]   # 마지막 빈 청크 = 종료 표지
app.stream(..., stream_mode=["updates", "custom"])      # 리스트면 (모드, 청크) 튜플
```
Gotcha: `messages` 모드는 노드 안의 `llm.invoke` 호출에서도 토큰을 가로챈다(콜백 경유). 모델이 `_stream` 을 구현해야 토큰 단위로 나온다. 마지막에 `content == ""` 인 청크가 있으니 UI 에서 걸러낸다. `get_stream_writer` 는 `langgraph.config` 에 있다.

### B9. 서브그래프
```python
sub = StateGraph(S); sub.add_node("up", lambda s: {"text": s["text"].upper()}); sub.add_edge(START, "up"); sub.add_edge("up", END)
parent = StateGraph(S); parent.add_node("sub", sub.compile())        # 컴파일된 그래프를 노드로
parent.add_edge(START, "sub"); parent.add_edge("sub", END)
parent.compile().invoke({"text": "abc"})                              # → {'text': 'ABC'}
for ns, chunk in parent.compile().stream({"text": "abc"}, stream_mode="updates", subgraphs=True): ...
# → ('sub:<uuid>',) {'up': {...}} 그리고 () {'sub': {...}}
```
Gotcha: 서브그래프 상태 스키마가 부모와 키를 공유하면 그대로 노드로 넣고, 다르면 래퍼 함수에서 변환한다. `subgraphs=True` 일 때 청크가 `(namespace, chunk)` 튜플이 된다. 서브그래프 안의 `interrupt` 는 부모 체크포인터를 공유한다.

### B10. 런타임 컨텍스트 · v2 출력 · 재시도
```python
from dataclasses import dataclass
from langgraph.runtime import Runtime
from langgraph.types import RetryPolicy
@dataclass
class Ctx: lang: str
def node(state: S, runtime: Runtime[Ctx]): return {"out": f"lang={runtime.context.lang}"}
g = StateGraph(S, context_schema=Ctx); g.add_node("n", node, retry_policy=RetryPolicy(max_attempts=3)); ...
app.invoke({"out": ""}, context=Ctx(lang="ko"))                        # → {'out': 'lang=ko'}
r = app.invoke({"out": ""}, context=Ctx(lang="ko"), version="v2")      # → GraphOutput(value={'out': 'lang=ko'}, interrupts=())
for p in app.stream({"out": ""}, context=Ctx(lang="ko"), stream_mode="updates", version="v2"):
    p["type"], p["ns"], p["data"]                                      # → 'updates', (), {'n': {...}}
```
Gotcha: `config_schema` 는 deprecated → `context_schema`. `version="v2"` 는 `GraphOutput`(`.value`, `.interrupts`)와 `{"type","ns","data"}` 스트림 파트를 돌려준다.

### B11. `get_graph().draw_mermaid()`
```python
print(g.compile().get_graph().draw_mermaid())
# → "---\nconfig:\n  flowchart:\n    curve: linear\n---\ngraph TD;\n\t__start__([<p>__start__</p>]):::first\n\tmodel(model)\n ...
#    model -.-> __end__;  model -.-> tools;  tools --> model;"     (조건부 간선은 점선)
```
Gotcha: `draw_mermaid()` 는 문자열만 만든다(네트워크 불필요). PNG 는 `draw_mermaid_png()` 가 외부 렌더러(mermaid.ink)를 호출하므로 오프라인 테스트에서 쓰지 않는다. 조건부 간선의 경로 매핑을 dict 로 주지 않으면 목적지가 시각화에서 빠진다.

### B12. 타임 트래블
```python
app = g.compile(checkpointer=InMemorySaver()); cfg = {"configurable": {"thread_id": "t"}}
app.invoke({"n": 1}, cfg)                                           # inc(+1) → dbl(*2) → {'n': 4}
hist = list(app.get_state_history(cfg))                             # 최신 → 과거
past = next(s for s in hist if s.next == ("dbl",))                  # 'inc' 직후 체크포인트
app.invoke(None, past.config)                                       # 그 지점부터 재실행 → {'n': 4}
fork = app.update_state(past.config, {"n": 10})                     # 상태를 고쳐 새 가지
app.invoke(None, fork)                                              # → {'n': 20}
```
Gotcha: 재생/포크에는 `invoke(None, <checkpoint config>)`. `thread_id` 만 주고 `checkpoint_id` 가 없으면 최신 상태에서 이어진다.

---

## C. Qwen 과 결합할 때 (가짜 DashScope 서버, `mock`)

| 조합 | 실제 전송 | 해석 |
|---|---|---|
| `create_agent(ChatQwen(enable_thinking=True), [tool])` 도구 루프 | 1·2번째 요청 모두 `stream:true`, `parallel_tool_calls:true`, `stream_options.include_usage`, `enable_thinking:true`. AIMessage `additional_kwargs` 에 `reasoning_content` | 동작. 단 **2번째 요청의 assistant 메시지에 `reasoning_content` 가 없다**(키 `content/role/tool_calls` 뿐) |
| `create_agent(ChatQwen(enable_thinking=False), response_format=ToolStrategy(Review))` | `tool_choice:"auto"`, `tools:["Review"]`, `stream:false` | 동작. `ChatQwen.bind_tools` 가 `"any"` 를 `"auto"` 로 강등 |
| `create_agent(ChatOpenAI(...), response_format=ToolStrategy(Review))` 또는 `response_format=Review` | **`tool_choice:"required"`** | Alibaba 문서상 Qwen 은 `required` 미지원(`doc`) → 서버가 400 이거나 무시할 수 있음 |
| 같은 조합 + `ProviderStrategy(Review)` | `response_format: json_schema (strict:false)` | json_schema 미지원 모델이면 비-JSON 이 와서 `StructuredOutputValidationError`(가짜 서버가 일반 텍스트를 돌려줘 재현) |
| `create_agent(...).stream(..., stream_mode="messages")` | `(chunk, metadata)`; chunk 의 `additional_kwargs["reasoning_content"]` 가 사고 구간 동안 채워지고 `content == ""` | UI 에서 사고/답변을 분리 가능 |
| `stream_mode=[...], version="v2"` | `{'type','ns','data'}` dict | |

수정 방법 (모두 `mock` 확인)
- `ChatOpenAI` 로 `create_agent(response_format=...)` 를 쓸 거면 `bind_tools` 를 오버라이드한 서브클래스로 `required` → `auto` 를 강등한다(전송이 `tool_choice:"auto"` 가 됨). `wrap_model_call` 에서 `request.tool_choice` 를 바꾸는 방식은 **통하지 않는다**(F1).
  ```python
  class QwenChatOpenAI(ChatOpenAI):
      def bind_tools(self, tools, *, tool_choice=None, **kw):
          return super().bind_tools(tools, tool_choice="auto" if tool_choice in ("any", "required") else tool_choice, **kw)
  ```
- 랩 기본은 `ChatQwen` 을 쓰므로 위 서브클래스가 필요 없다.

---

## D. langmem

- 설치본 venv 에는 **없다**. PyPI 최신은 `langmem 0.0.30`(2025-10-27). `pip install --dry-run langmem` 은 `langchain-anthropic 1.9.1`, `anthropic 2.23.0`, `trustcall 0.0.39`, `dydantic`, `docstring_parser`, `opentelemetry-api` 를 함께 끌어오지만 langchain/langgraph 코어 버전은 건드리지 않는다. 공용 venv 를 오염시키지 않으려고 스크래치 디렉터리(`--target`)에 따로 설치해 검증했다.
- 공개 API: `create_manage_memory_tool`, `create_search_memory_tool`, `create_memory_manager`, `create_memory_store_manager`, `create_memory_searcher`, `create_prompt_optimizer`, `create_multi_prompt_optimizer`, `create_thread_extractor`, `ReflectionExecutor`, `Prompt`.
- 실행 확인(가짜 모델, `DeterministicFakeEmbedding` 스토어):
  ```python
  from langmem import create_manage_memory_tool, create_search_memory_tool
  tools = [create_manage_memory_tool(namespace=("memories", "{user_id}")), create_search_memory_tool(namespace=("memories", "{user_id}"))]
  agent = create_agent(fake, tools, store=store)                                  # store 에 index= 필요
  agent.invoke({"messages": [("user", "기억해")]}, {"configurable": {"user_id": "u1"}})
  # → 도구 이름 'manage_memory' / 'search_memory', args ['action','content','id'], store.search(("memories","u1")) == [{'content': '커피를 좋아한다'}]
  ```
- Gotcha: 네임스페이스 템플릿 `{user_id}` 는 `config["configurable"]` 에서 채워진다(`context=` 가 아님). 의미 검색에는 임베딩 인덱스가 있는 스토어가 필요하다. `create_memory_store_manager`/`create_memory_manager`(LLM 이 기억을 추출·병합)는 trustcall 로 모델의 `bind_tools` 를 쓰므로 가짜 모델로는 **실행하지 않았다**(`signature`만). 랩에서 쓰려면 `pip install langmem` 이 별도로 필요하고 anthropic 계열 패키지가 딸려 온다. 필수가 아니면 `InMemoryStore` + 직접 만든 도구 2개로 대체하는 쪽을 권한다.

## E. deprecated / 이동 요약 (실행 확인)

| 옛 코드 | 새 코드 | 근거 |
|---|---|---|
| `from langgraph.prebuilt import create_react_agent` | `from langchain.agents import create_agent` | 경고 문구 "has been moved to `langchain.agents`", 아직 동작(`works: 3`) |
| `prompt="..."` | `system_prompt="..."` | `create_agent` 시그니처 |
| `pre_model_hook/post_model_hook` | `@before_model/@after_model` 미들웨어 | `langchain.agents.middleware` |
| `langgraph.prebuilt.AgentState` | `langchain.agents.AgentState` | `ImportError` 확인 |
| `MessageGraph` | `StateGraph(MessagesState)` | 경고 "to be removed in v2.0.0" |
| `config_schema=` | `context_schema=` + `Runtime[Ctx]` | 시그니처 |
| `NodeInterrupt` | `interrupt()` | 아직 import 가능 |
| `langchain.retrievers.ContextualCompressionRetriever` | 직접 `compress_documents` 호출 또는 `langchain_classic.retrievers` | `ModuleNotFoundError` |

## F. 출처

- 설치된 소스: `langchain/agents/{factory,structured_output}.py`, `langchain/agents/middleware/*`, `langgraph/{graph,prebuilt,types,runtime,checkpoint,store}/…`
- 이전 프로젝트 `~/docs/langchain-langgraph/samples/lg/_fakes.py`, `GOTCHAS.md`(langgraph 1.2.24 기준)를 출발점으로 삼고 전부 1.3.5 에서 다시 실행했다.
- LangChain 문서 https://docs.langchain.com (create_agent, middleware, structured output, human-in-the-loop) — 2026-12-19 조회
