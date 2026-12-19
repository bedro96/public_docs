# R1. LangChain / LangGraph 버전별 변경·폐기 (덱 섹션 "버전별 변경/폐기"의 단일 사실 소스)

- 작성: researcher R1 · 조사 기준일(모든 URL 열람일): **2026-11-25**
- 실측 환경: `samples/.venv` (Python 3.12) — `langchain 1.5.2`, `langgraph 1.2.24`, `langchain-core 1.8.4`, `langchain-classic 1.1.0`, `langchain-community 0.4.2`, `langgraph-prebuilt 1.1.3`, `langchain-openai 1.8.5`, `langchain-azure-ai 1.4.0`
- 표기: **[PyPI]** 날짜·`Requires-Python` / **[GH]** GitHub release / **[Docs]** 공식 문서 / **[실측]** venv에서 직접 import·실행 / **[검증 필요]** 확인하지 못함
- 날짜는 PyPI 최초 업로드(UTC) 기준이며, 마이너 버전은 "해당 마이너의 첫 정식 릴리스"를 뜻함. 프리릴리스(a/rc)는 별도 표기.

## 0. 출처 목록 (전부 2026-11-25 열람)

| ID | 출처 | URL |
|---|---|---|
| S1 | What's new in LangChain v1 | https://docs.langchain.com/oss/python/releases/langchain-v1 |
| S2 | What's new in LangGraph v1 | https://docs.langchain.com/oss/python/releases/langgraph-v1 |
| S3 | LangChain v1 migration guide | https://docs.langchain.com/oss/python/migrate/langchain-v1.md |
| S4 | LangGraph v1 migration guide | https://docs.langchain.com/oss/python/migrate/langgraph-v1.md |
| S5 | Python changelog | https://docs.langchain.com/oss/python/releases/changelog.md |
| S6 | Versioning / 지원 정책 | https://docs.langchain.com/oss/python/versioning.md |
| S7 | langchain GitHub releases | `gh api repos/langchain-ai/langchain/releases` (1,453건) · https://github.com/langchain-ai/langchain/releases |
| S8 | langgraph GitHub releases | `gh api repos/langchain-ai/langgraph/releases` (608건) · https://github.com/langchain-ai/langgraph/releases |
| S9 | langchain-azure releases | `gh api repos/langchain-ai/langchain-azure/releases` · https://github.com/langchain-ai/langchain-azure/releases |
| S10 | PyPI JSON | `https://pypi.org/pypi/<package>/json` (22개 패키지) |
| S11 | v0.2 마이그레이션·deprecations (아카이브) | `gh api repos/langchain-ai/langchain/contents/docs/docs/versions/v0_2/{index,deprecations}.mdx?ref=v0.3` |
| S12 | v0.3 마이그레이션 (아카이브) | `gh api repos/langchain-ai/langchain/contents/docs/docs/versions/v0_3/index.mdx?ref=v0.3` |
| S13 | LangChain v0.1.0 발표 (2024-01-08) | https://www.langchain.com/blog/langchain-v0-1-0 |
| S14 | langchain-community 중단 공지 (#674, 2026-05-22) | https://github.com/langchain-ai/langchain-community/issues/674 |
| S15 | langchain PR #41765 `feat(core): add decision models` | https://github.com/langchain-ai/langchain/pull/41765 |
| S16 | langchain PR #41766 `feat(langchain): add model router and auto mode middleware` | https://github.com/langchain-ai/langchain/pull/41766 |
| S17 | langchain-azure PR #1343 `feat(azure-ai): add Azure OpenAI Decisions integration` | https://github.com/langchain-ai/langchain-azure/pull/1343 |
| S18 | Azure OpenAI Decisions API (Microsoft Learn, ms.date 2026-11-06) | https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/decisions |

참고: `python.langchain.com` 구 URL은 새 문서로 리다이렉트되므로 0.x 근거는 GitHub `v0.3` 브랜치 원문(S11·S12)을 썼다. 0.1/0.2 GitHub release 본문은 비어 있다("Package-specific release note generation coming soon").

---

## 1. LangChain 타임라인 (v0.1 → 1.5.x)

### 1-1. 마이너별 요약 표

| 버전 | 날짜 [PyPI] | 신규/변경 | 폐기·제거 | 마이그레이션 | Python |
|---|---|---|---|---|---|
| 0.0.x | 2022-10-25 ~ 2024-01-03 (0.0.354) | 단일 `langchain` 패키지에 모든 통합 포함 | — | — | ≥3.8.1 |
| **0.1** | 2024-01-06 (블로그 2024-01-08), 마지막 0.1.20 = 2024-05-10 | `langchain-core`(추상화) · `langchain-community`(서드파티 통합) 분리, ~10개 파트너 패키지(`langchain-openai` 등) 분리. 버전 정책 시작: breaking=minor 증가, fix/feature=patch [S13] | `Chain.__call__`·`AgentType` 등 0.1.0 deprecated, `LLMChain` 0.1.17 deprecated (당시 제거 목표 0.3.0, 이후 2.0.0으로 연기) [S11] | `langchain-cli migrate`가 옛 import를 `langchain_community`/`langchain_core`로 치환 | ≥3.8.1 |
| **0.2** | 2024-05-17 ~ 0.2.17 (2024-11-04) | `langchain`이 통합-불가지론(integration-agnostic)이 되어 `langchain-community` 의존 제거, `astream_events` v2 [S11] | breaking: 명시적 LLM/Embedding 필수(`VectorStoreToolkit`, `VectorstoreIndexCreator` 등), `NatBotChain.from_default` 삭제. `predict`/`predict_messages`/`__call__`/`get_relevant_documents`/`format_tool_to_openai_function` 등 deprecated 대량 지정 [S11] | `langchain-cli migrate`를 **2회** 실행해야 community→partner까지 치환 [S11] | ≥3.8.1 |
| **0.3** | 2024-09-13 ~ 0.3.30 (2026-05-07) | **pydantic v2 전용**(`pydantic_v1` 금지), `init_chat_model`, rate limiter, 메시지 유틸, custom event dispatch [S12] | Python 3.8 제거. 레거시 chain/agent는 "1.0에서 제거" 예고. 0.3.30(2026-05-07)에서 hub deprecated·`loads/dumps` 보강 [S7] | `from langchain_core.pydantic_v1 import X` → `from pydantic import X`; 서브클래스는 `validator`→`field_validator` [S12] | ≥3.9 |
| **1.0** | 2025-10-17 ~ 1.0.8 (2025-11-19). 프리릴리스 a1 2025-08-27, rc2 2025-10-17 | **`create_agent`**(LangGraph 위 재구현), **middleware**, 표준 `content_blocks`, `ToolStrategy`/`ProviderStrategy`, `context=`/`context_schema=`, 네임스페이스 대폭 축소, **`langchain-classic`** 신설 [S1][S3] | 구 chain/retriever/indexing/hub/memory/community re-export를 `langchain-classic`으로 이동, `langgraph.prebuilt.create_react_agent` 대체, `.text()` 메서드 deprecated, `AIMessage.example` 삭제, 기존 deprecated API 삭제 [S3] | `create_react_agent` → `create_agent`; `prompt=` → `system_prompt=`; 훅 → middleware; 레거시는 `pip install langchain-classic` 후 import 경로 `langchain_classic.*` [S3] | **≥3.10** (3.9 제거, 3.14 지원) |
| 1.1 | 2025-11-24 ~ 1.1.3 (2025-12-08) | model profiles(`.profile`), SummarizationMiddleware 유연 트리거, `ProviderStrategy`가 profile에서 자동 추론, `system_prompt`에 `SystemMessage` 허용, `ModelRetryMiddleware`, OpenAI moderation middleware [S7] | — | — | ≥3.10 |
| 1.2 | 2025-12-15 ~ 1.2.18 (2026-05-08) | tool `extras`, strict `ProviderStrategy`(1.2.0), 미들웨어로 동적 tool 등록(1.2.7), `wrap_model_call`이 `Command` 반환(1.2.9), HITL `respond` 결정(1.2.17) [S7] | 1.2.18에서 `langchain-classic` deprecation 메시지를 `create_agent`로 재지정, hub deprecated [S7] | — | ≥3.10 |
| 1.3 | 2026-05-12 ~ 1.3.18 (2026-08-27) | 에이전트 `stream_events(version="v3")`(1.3.0; 알파 1.3.0a1=2026-05-01), HITL `interrupt_mode`·`when`(1.3.3), `ProviderToolSearchMiddleware`(1.3.7), `ToolErrorMiddleware`(1.3.14), 표준 모델 예외 타입(1.3.16) [S7] | — | — | ≥3.10 |
| 1.4 | 2026-09-03 ~ 1.4.10 (2026-11-10) | **`langchain.mcp`**(`MCPAdapter`, beta, extra `langchain[mcp]`)로 `langchain-mcp-adapters`(`MultiServerMCPClient`) 대체, SummarizationMiddleware `summarizer=`(1.4.5), HITL `interrupt_mode="per_call"`(1.4.6 · 차기 major에서 기본값 예정), `refusal` 표준 content block(1.4.9), Python 3.10 EOL 경고(1.4.8, 2026-11-02) [S7] | — | `MultiServerMCPClient` → `MCPAdapter` | ≥3.10 |
| **1.5** | 2026-11-11 ~ **1.5.2 (2026-11-18)** | **Decisions API**(`langchain_core.decisions`, core 1.8.0) 기반 `ModelRouterMiddleware`·`AutoModeMiddleware`(beta, #41766). 1.5.1/1.5.2: warning-filter race 수정, 합성 HITL tool-message 메타데이터 [S7][S16] | **Python 3.10 제거**(core ≥1.8.0 요구) [S7] | 3.10 사용자는 core 1.7.x/langchain 1.4.x에 머묾 | **≥3.11** |

- `langchain-core` 마이너 첫 릴리스: 0.2.0 2024-05-17 · 0.3.0 2024-09-13 · 1.0.0 2025-10-17 · 1.1.0 2025-11-21 · 1.2.0 2025-12-12 · 1.3.0 2026-04-17 · 1.4.0 2026-05-11 · 1.5.0 2026-07-21 · 1.6.0 2026-08-19 · 1.7.0 2026-10-22 · **1.8.0 2026-11-11** [PyPI]
- core 1.7.0(2026-10-22): `tool-call-delta` 스트리밍 이벤트 도입, 1.6.13 대비 `message.tool_calls` 순회 breaking → **클라이언트를 서버보다 먼저 업그레이드** [S7].
- core 1.3.0 / langchain 1.2.16(2026-04-29): content-block 중심 스트리밍(v2) #36834 [S7].
- 지원 정책 [S6]: LangChain·LangGraph **1.0 = LTS**. 이전 major는 다음 major 이후 최소 12개월 MAINTENANCE. `langchain 0.3`·`langgraph 0.4`는 2026-12까지 maintenance. `deepagents`는 pre-1.0.

### 1-2. 1.0에서 달라진 것 (S1·S3 요약 + 실측)

| 영역 | 이전 | 1.0 이후 | 근거 |
|---|---|---|---|
| 에이전트 생성 | `langgraph.prebuilt.create_react_agent` | `langchain.agents.create_agent` (알파 a3에서 rename, a4에서 middleware) | S3 · 실측 LG01 |
| 훅 | `pre_model_hook`·`post_model_hook`·`state_modifier` | middleware: `before_agent`·`before_model`·`wrap_model_call`·`wrap_tool_call`·`after_model`·`after_agent` | S1·S3 |
| 내장 미들웨어 | — | PII, Summarization, HumanInTheLoop, ModelFallback, ToolRetry, TodoList(구 Planning), ShellTool, FileSearch, ContextEditing, LLMToolSelector, ToolCallLimit, ModelCallLimit | S1 |
| 구조화 출력 | 별도 노드/`response_format` | `ToolStrategy`·`ProviderStrategy`(`langchain.agents.structured_output`), 메인 루프에서 생성, prompted output 제거 | S3 · 실측 LG15 |
| 메시지 내용 | 제공자별 `content` | 표준 `content_blocks` 프로퍼티. `content`에 직렬화는 opt-in: `output_version="v1"` 또는 `LC_OUTPUT_VERSION=v1` | S1·S3 · 실측 LC37·LC38 |
| 런타임 설정 | `config["configurable"]` | `context=` / `context_schema=` / `ToolRuntime` (구 방식도 계속 동작) | S3 · 실측 LG16 |
| 스트림 노드명 | `"agent"` | `"model"` | 실측 LC44 |
| 상태 스키마 | pydantic/dataclass 허용 | 문서상 **TypedDict만**(`AgentState` 상속) | S3. 단, 실측 LC49에서 `BaseModel` state_schema가 오류 없이 동작 → "미보장"으로 표현 |
| 사전 바인딩 | `model.bind_tools(...)`된 모델·`ToolNode` 전달 | `create_agent`는 raw model + tool list만 수용 | S3 · 실측 LC36(`tools=ToolNode(..)` → `TypeError`) |
| 네임스페이스 | 광범위 | `langchain.agents`·`messages`·`tools`·`chat_models`·`embeddings`만 (+1.4 `langchain.mcp`) | S3 · 실측 1.5.2: `langchain.agents.__all__`=`['AgentState','create_agent']`, `langchain.chat_models`=`['BaseChatModel','init_chat_model']`, `langchain.embeddings`=`['Embeddings','init_embeddings']`, `langchain.tools`=`['BaseTool','InjectedState','InjectedStore','InjectedToolArg','InjectedToolCallId','ToolException','ToolRuntime','tool']` |
| `langchain-classic` | — | legacy chains, retrievers, indexing API, hub, `CacheBackedEmbeddings`, community re-export, OutputFixingParser 이동 | S3 |
| 텍스트 분할기 | `langchain.text_splitter` | `langchain_text_splitters` | 실측 LC09 |
| Anthropic | `max_tokens` 기본 1024 | 모델별 기본값 | S3 |
| OpenAI Responses | 별도 필드 | 응답 item을 `content`에 저장이 기본 (복원: `output_version="v0"`) | S3 |
| 기타 | `AIMessage.example`, `.text()` 메서드 | 삭제 / `.text` 프로퍼티(메서드 호출은 경고, 2.0 제거) | 실측 LC28·LC43 |

---

## 2. LangGraph 타임라인 (v0.1 → 1.2.x)

| 버전 | 날짜 [PyPI] | 신규/변경 | 폐기·제거 | 마이그레이션 | Python |
|---|---|---|---|---|---|
| 0.0.x | 2024-01-08 ~ 0.0.69 | 초기 `Graph`/`StateGraph` | — | — | — |
| 0.1 | 2024-06-22 ~ 0.1.19 (2024-08-01) | 첫 마이너 라인(`StateGraph`, `MessageGraph`, `ToolExecutor`; 0.3/0.6에서 각각 제거·deprecated된 점으로 역추정) `[검증 필요: 0.1 release 본문 없음]` | — | — | ≥3.9 |
| **0.2** | 2024-08-07 ~ 0.2.76 (2025-02-26) | **체크포인터 패키지 분리**: `langgraph-checkpoint`(1.0.0=2024-08-02)·`-sqlite`·`-postgres`(2024-08-07), 모든 노드 stream 출력. 0.2.6 `NodeInterrupt`, 0.2.22 state_schema 누락 경고, **0.2.46 `Command`**(`GraphCommand`), **0.2.47 `interrupt()`+`Command(resume=)`**, 0.2.55 `Command.send` 제거(→`goto`), 0.2.64–0.2.74 **Functional API**(`@entrypoint`·`@task`; 0.2.68 beta, 0.2.74 정식 2025-02-19), 0.2.70 `create_react_agent(version="v2")`(Send 병렬 tool) [S8] | `thread_ts`/`parent_ts`→`checkpoint_id`/`parent_checkpoint_id`, `from langgraph.checkpoint import ...` re-export 제거, `SqliteSaver.from_conn_string`이 context manager, `create_function_calling_executor`·`prebuilt.agent_executor` 삭제 [S8] | 체크포인터는 별도 설치(`pip install langgraph-checkpoint-sqlite`) | ≥3.9 |
| **0.3** | 2025-02-27 ~ 0.3.34 (2025-04-24) | 0.3.1: `langgraph.prebuilt`를 **`langgraph-prebuilt`**(2025-02-27, 0.1.1)로 분리(langgraph 기본 의존성, namespace package) [S8] | `langgraph.prebuilt.tool_executor`(`ToolExecutor`·`ToolInvocation`), `create_react_agent(messages_modifier=)` 삭제 [S8] | `ToolNode` 사용, `prompt=` 사용 | ≥3.9 |
| **0.4** | 2025-04-29 ~ 0.4.9 (2025-06-25) | 0.4.0: `values`/`updates` 스트림에 interrupt 전파, `Interrupt.interrupt_id`·`StateSnapshot.interrupts`, `Command(resume={id: value})`. 0.4.2: prebuilt 병렬 tool을 Send로 기본 처리. **0.4.4(2025-05-15): node cache** — `InMemoryCache`·default `cache_policy` (`CachePolicy`) [S8] | 0.4.1: **pydantic v1 지원 중단**. 0.4.8–0.4.10에서 `MessageGraph` 삭제를 시도했으나 **되돌림** [S8] | — | ≥3.9 |
| **0.5** | 2025-06-26 ~ 0.5.4 (2025-07-21) | `state_schema` 필수화, 체크포인팅 개편, `NodeBuilder`, `stream_mode="debug"` = `["tasks","checkpoints"]` 별칭 [S8] | `input`/`output` → `input_schema`/`output_schema` (옛 이름 경고), `retry` → `retry_policy` [S8] · 실측 LG07·LG13 | 새 인자명 사용 | ≥3.9 |
| **0.6** | 2025-07-28 ~ 0.6.11 (2025-10-21) | **Context API**: `context_schema`·`Runtime[Context]`(`langgraph.runtime`)·`invoke(..., context=)`; Functional API `previous`; 0.6.0a1 durability 인자(#5432) → 0.6.3(2025-08-03) `durability=` ; 0.6.5 Redis node cache; prebuilt 0.6 동적 model/tool 선택 [S8] | 0.6.4(2025-08-07): **`MessageGraph` deprecated**(#5843); `config_schema` deprecated(2.0 제거) [S8] | `config_schema`→`context_schema`, `config["configurable"]`→`runtime.context` | ≥3.9 |
| **1.0** | 2025-10-17 ~ 1.0.10 (2026-02-27) | 핵심 API 안정화(`StateGraph`·`interrupt()`·`Command`·`Send`·`MemorySaver` 유지) [S2][S4] | **Python 3.9 제거**. deprecated: `create_react_agent`, `AgentState*`(→ `langchain.agents.AgentState`), `HumanInterruptConfig`/`ActionRequest`(→ `InterruptOnConfig`), `HumanInterrupt`(→ `HITLRequest`), `ValidationNode`, `MessageGraph`, `NodeInterrupt`, `checkpoint_during`, `langgraph.constants.Send` 등 → 모두 "to be removed in V2.0" [S4] · 실측 §5 | `create_react_agent` → `langchain.agents.create_agent` | **≥3.10** |
| 1.1 | 2026-03-10 ~ 1.1.10 (2026-04-27) | **`version="v2"`** `stream()`/`astream()`: 타입이 있는 `StreamPart`(`type`·`ns`·`data`, `langgraph.types`의 TypedDict). `invoke(..., version="v2")` → `GraphOutput`(`.value`·`.interrupts`), pydantic/dataclass 자동 coercion. opt-in·하위호환. time-travel 수정 [S8] · 실측 LG19·LG20 | — | 기본값은 v1 유지 | ≥3.10 |
| 1.2 | 2026-05-12 ~ **1.2.24 (2026-11-20)** | `DeltaChannel`(beta), 노드별 `timeout=`(`TimeoutPolicy(run_timeout, idle_timeout)`·`NodeTimeoutError`, async 전용), `error_handler=`(`NodeError`), graceful shutdown `RunControl.request_drain()`→`GraphDrained`, `stream_events(version="v3")`(beta). 1.2.3 RemoteGraph v3 스트리밍, 1.2.12 `interrupt()` `response_schema`, 1.2.20(2026-11-05) task 내 `interrupt()`마다 고유 id, 1.2.23 Send로 분기한 tool call이 edge와 동일 state 수신 [S8] | timeout·error handler는 **Python 전용** | — | ≥3.10 |

- 보조 패키지 최신 [PyPI]: `langgraph-prebuilt 1.1.3`(2026-11-19), `langgraph-checkpoint 4.3.2`(2026-11-14), `-sqlite 3.1.3`, `-postgres 3.2.1`, `langgraph-sdk 0.4.14`, `langgraph-cli 0.4.43`.
- `langchain 1.5.2`는 `langgraph>=1.2.12,<1.3.0`을 요구, `langgraph 1.2.24`는 `langgraph-prebuilt>=1.1.3,<1.2.0` 요구 [실측 `importlib.metadata`].
- `deepagents` 마이너 [S8]: 0.4.0(2026-02-10) · 0.5.0(2026-04-07) · 0.6.0(2026-05-12, `DeltaChannel`, 스레드 영속화 후 롤백 불가) · 0.7.0(2026-07-24, `TodoListMiddleware` opt-in, backend shim 제거). 최신 0.7.41.
- **`interrupt()` vs `interrupt_before`**: `interrupt()`+`Command(resume=)`가 0.2.47 이후 권장 패턴. `NodeInterrupt`는 1.0부터 deprecated이나 1.2.24에서도 동작(interrupt가 기록됨). 정적 `compile(interrupt_before=[...])`는 경고 없이 계속 동작 [실측].
- node cache(`cache_policy`) 최초 도입 PR 번호는 release 본문에 없음 → 0.4.4에서 `InMemoryCache`·default `cache_policy` 확인까지만 근거 있음 `[검증 필요: 최초 PR]`.

---

## 3. 패키지 지도 (2026-11-25 기준)

| 패키지 | 책임 | 최신 [PyPI] | Requires-Python | 비고 |
|---|---|---|---|---|
| `langchain` | `create_agent`, middleware, `langchain.messages/tools/chat_models/embeddings`, `langchain.mcp`(beta) | 1.5.2 (11-18) | ≥3.11 | `langchain-core>=1.8.0`, `langgraph>=1.2.12,<1.3`, `pydantic>=2.7.4` |
| `langchain-core` | Runnable/LCEL, messages(`content_blocks`), tools, prompts, `langchain_core.decisions`, 콜백 | 1.8.4 (11-19) | ≥3.11 | 1.8.0에서 3.10 제거 |
| `langchain-classic` | 레거시 chains/agents(`AgentExecutor`·`initialize_agent`)/retrievers/memory/indexes/hub/evaluation | 1.1.0 (11-23) | ≥3.11 | 1.0.0a1=2025-10-07. 이전 `langchain 0.x` 호환용(유지보수 모드) |
| `langchain-community` | 서드파티 통합 모음 | 0.4.2 (2026-05-22) | ≥3.10 | **sunset(2026-05-22, #674)**: import 시 `DeprecationWarning` [S14]·[실측]. 신규 통합 없음, 독립 패키지/MCP로 이전 |
| `langchain-experimental` | 실험 기능 | 0.4.2 (2026-05-22) | ≥3.10 | 이후 릴리스 없음 `[검증 필요: 공식 sunset 여부]` |
| `langchain-text-splitters` | `RecursiveCharacterTextSplitter` 등 | 1.2.0 (11-23) | ≥3.11 | `langchain.text_splitter` 대체 |
| `langchain-openai` / `-anthropic` | OpenAI·Anthropic 통합 | 1.8.5 / 1.7.12 | ≥3.11 | openai 1.8.0(2026-11-13)에서 3.10 제거·`OpenAIClassifier` 추가 |
| `langchain-azure-ai` | Foundry/Azure AI 통합: Azure OpenAI·Foundry agent(v2) 호스팅, Content Safety·Prompt Shield 미들웨어, AI Search, Decisions | 1.4.0 (11-17) | ≥3.11 | 첫 릴리스 0.1.0=2024-12-16, 1.0.0=2025-10-22. `langchain>=1.2.12`, `langchain-core>=1.8.0`, `langchain-openai>=1.8.0` |
| `langgraph` | `StateGraph`·Pregel 런타임·`interrupt`/`Command`/`Send`·Functional API·streaming | 1.2.24 (11-20) | ≥3.10 | |
| `langgraph-prebuilt` | `ToolNode`·`tools_condition`·`InjectedState`; deprecated `create_react_agent`·`AgentState` | 1.1.3 (11-19) | ≥3.10 | 0.3.1에서 분리(2025-02-27) |
| `langgraph-checkpoint` | 체크포인터 base·`InMemorySaver`·serde·cache base | 4.3.2 (11-14) | ≥3.10 | 1.0.0=2024-08-02 |
| `langgraph-checkpoint-sqlite` / `-postgres` | SQLite / Postgres 체크포인터 | 3.1.3 / 3.2.1 | ≥3.10 | 별도 설치. `langgraph-checkpoint-redis`(0.6.0, ≥3.10)도 별도 패키지 `[검증 필요: 메인테이너]` |
| `langgraph-sdk` / `langgraph-cli` | LangGraph Platform/Server 클라이언트 / CLI(`langgraph dev`) | 0.4.14 / 0.4.43 | ≥3.10 | 0.1.0=2024-05-02 |
| `langsmith` | 트레이싱·평가 SDK (`langchain.smith` 대체 방향) | 0.16.2 (11-24) | ≥3.11 | |
| `deepagents` | 장기 실행 deep agent 하네스(TodoList·filesystem·subagent) | 0.7.41 (11-20) | ≥3.11 | 첫 릴리스 0.0.1=2025-07-29, pre-1.0 |
| `langgraph-supervisor` / `-swarm` | 멀티에이전트 헬퍼 | 0.0.31 (2025-11-19) / 0.1.0 (2025-12-04) | ≥3.10 | v1 문서는 `create_agent` 기반 sub-agent 패턴 권장 [S4] |
| `langchain-mcp-adapters` | MCP 클라이언트(`MultiServerMCPClient`) | 0.3.2 (venv 설치본) | `[검증 필요]` | 1.4부터 `langchain.mcp.MCPAdapter`(beta)가 대체 |

최소 Python 이력: `langchain` 0.1–0.2 ≥3.8.1 → 0.3 ≥3.9 → 1.0–1.4 ≥3.10 → **1.5 ≥3.11**. `langgraph` 0.x ≥3.9 → **1.0 ≥3.10(1.2.24도 동일)**. 따라서 2026-11-25 현재 `langgraph`만 3.10을 지원하고 `langchain` 계열(core·openai·azure-ai·langsmith 포함)은 3.11 이상이다 [PyPI].

---

## 4. 신규 Decision-model API

| 항목 | 내용 |
|---|---|
| 코어 | `langchain_core.decisions` — `BaseDecisionModel`(`RunnableSerializable[ClassifierRequest, ClassifierResponse]`), 질문 타입 `Noul`(예/아니오 확률)·`Choice`(레이블 선택+확률)·`Score`(등급)·`Box`(이미지 좌표), 응답 `ClassifierResponse(model, answers, usage, request_id)` |
| 도입 버전 | **`langchain-core 1.8.0` (2026-11-11)** — PR **#41765** `feat(core): add decision models` (merged 2026-11-11T14:20Z, @ccurme). 같은 릴리스에서 Python 3.10 제거 #41267 [S7][S15] |
| 선행 | `langchain-typesafe 0.0.1`(2026-11-04) `TypeSafeClassifier` → 0.0.2(11-05) → **0.1.0(2026-11-11) #41767: `TypeSafeClassifier`가 BaseDecisionModel 구현**. core 쪽 변경점(`extra="forbid"`, `Box` 추가, `Usage` 제거→`UsageMetadata` 등)은 PR 본문 표 참조 [S15] |
| 미들웨어 | `ModelRouterMiddleware(choices=, instructions=, classifier=)`·`AutoModeMiddleware` — **langchain 1.5.0 (2026-11-11)**, PR #41766. `classifier`는 필수(`BaseDecisionModel`), 상태 **beta** [S16] · 실측: 인스턴스화 시 `LangChainBetaWarning` |
| OpenAI | `langchain_openai.decisions.OpenAIClassifier`(BaseDecisionModel 구현) — **`langchain-openai 1.8.0` (2026-11-13)**, #41787 "for the GA Decisions API". 같은 패키지의 native `OpenAIDecisions`(`DecisionRequest`/`DecisionResponse`)는 설치본에 존재하나 도입 버전은 `[검증 필요]`. 상태 **`@beta()`** (실측: `LangChainBetaWarning: The class OpenAIClassifier is in beta`). 지원 모델 `gpt-6-luna`; `Box` 미지원(`ValueError`), `Choice` ≥2 레이블, 질문 하나라도 refusal이면 `ModelRefusalError` [S7] · 소스 docstring |
| Azure | `langchain_azure_ai.decisions.AzureAIOpenAIApiDecisions`(`OpenAIClassifier` 상속) — **`langchain-azure-ai 1.4.0` (2026-11-17)**, PR **langchain-azure#1343**(merged 2026-11-17T04:52Z), 후속 #1383(core ≥1.8 요구). 상태 **`@experimental`** (실측: `ExperimentalWarning`). 엔드포인트 `/openai/v1/decisions`, 키 또는 Entra ID(`DefaultAzureCredential`), Foundry project endpoint 지원. Microsoft-Decision-1(`/providers/microsoft/v1/systemone`)은 **범위 제외** [S9][S17] |
| 서비스 | Azure OpenAI Decisions API: 전용 엔드포인트 `/openai/v1/decisions`, 현재 `gpt-6-luna`만 지원, 리전 롤아웃 중(East US 2 제외), `openai>=3.26.0` 필요 [S18] |

실측: `BaseDecisionModel`을 상속한 스텁(`_provider`·`_classify` 구현)에 `invoke({"state": ..., "questions": {"urgent": Noul(..), "dept": Choice(..)}})`를 호출하면 `ClassifierResponse`가 반환되고 `-W error::DeprecationWarning`에서도 경고가 없음(코어 자체는 beta 표시 아님; beta/experimental은 OpenAI·Azure·미들웨어 쪽). 구현 모델이 반환하는 값: `answers["urgent"].noul == 0.93`, `answers["dept"].choice == "billing"`.

```python
from langchain_core.decisions import Choice, Noul
from langchain_azure_ai.decisions import AzureAIOpenAIApiDecisions   # experimental

d = AzureAIOpenAIApiDecisions(endpoint="https://<res>.openai.azure.com/openai/v1",
                              credential=DefaultAzureCredential(), model="<gpt-6-luna deployment>")
r = d.invoke({"state": "Please refund the duplicate charge.",
              "questions": {"refund": Noul(instructions="Is a refund requested?")}})
```
(생성자·필드 시그니처는 설치본 소스 확인. 실제 서비스 호출은 자격 증명 없이 수행하지 않았음 `[검증 필요: 라이브 호출]`.)

---

## 5. 폐기/제거 → 대체 치트 표 (venv 실측, langchain 1.5.2 / langgraph 1.2.24)

결과 약어: **IE**=`ImportError`, **MNF**=`ModuleNotFoundError`, **TE**=`TypeError`, **W**=경고 발생(동작은 함), **OK**=경고 없이 동작. 경고 클래스: `LGv10`=`LangGraphDeprecatedSinceV10`, `LGv05`=`LangGraphDeprecatedSinceV05`, `LCdep`=`LangChainDeprecationWarning`. 각 줄은 별도 프로세스 `python -W always`로 실행한 결과다.

### 5-1. LangGraph

| # | Old (≤0.6) | 실측 결과 | New (1.x) | 비고 |
|---|---|---|---|---|
| G01 | `from langgraph.prebuilt import create_react_agent`<br>`create_react_agent(model, [])` | **W LGv10** "moved to `langchain.agents`… removed in V2.0" | `from langchain.agents import create_agent`<br>`create_agent(model, tools=[])` | 가장 큰 변경 |
| G02 | `from langgraph.prebuilt.chat_agent_executor import AgentState` | OK (데코레이터는 있으나 TypedDict라 런타임 무경고) | `from langchain.agents import AgentState` | 소스에 `@deprecated(category=LGv10)` 존재 |
| G03 | `from langgraph.prebuilt import ValidationNode`<br>`ValidationNode([Schema])` | import OK, 생성 시 **W LGv10** | `create_agent` + tool 에러 처리 | 자동 검증 |
| G04 | `from langgraph.prebuilt.interrupt import HumanInterruptConfig, ActionRequest, HumanInterrupt` | OK (TypedDict, 런타임 무경고) | `from langchain.agents.middleware.human_in_the_loop import HumanInTheLoopMiddleware, InterruptOnConfig, HITLRequest` | 소스상 deprecated |
| G05 | `MessageGraph()` | **W LGv10** "to be removed in v2.0.0" | `StateGraph(MessagesState)` | 0.6.4에서 deprecated |
| G06 | `StateGraph(S, config_schema=Cfg)` | **W LGv10** | `StateGraph(S, context_schema=Ctx)` | 2.0 제거 |
| G07 | `StateGraph(S, input=In, output=Out)` | **W LGv05** | `StateGraph(S, input_schema=In, output_schema=Out)` | 0.5 deprecated |
| G08 | `raise NodeInterrupt("approve?")` | **W LGv10**; 동작함(interrupt 기록) | `ok = interrupt("approve?")` + `invoke(Command(resume=True), cfg)` → `{'a': 2}` | 새 방식 end-to-end 실행 확인 |
| G09 | `from langgraph.prebuilt import ToolExecutor, ToolInvocation` | **IE** | `from langgraph.prebuilt import ToolNode` | 0.3에서 삭제 |
| G10 | `create_react_agent(m, [], messages_modifier="..")` | **TE** unexpected keyword `messages_modifier` | `create_agent(m, tools=[], system_prompt="..")` | 0.3에서 삭제 |
| G11 | `from langgraph.checkpoint import MemorySaver` | **IE** | `from langgraph.checkpoint.memory import InMemorySaver` | 0.2에서 re-export 제거 |
| G12 | `Command(send=[Send("n", {})])` | **TE** unexpected `send` | `Command(goto=[Send("n", {})])` | 0.2.55 |
| G13 | `g.add_node("n", fn, retry=RetryPolicy())` | **W LGv05** | `add_node(..., retry_policy=RetryPolicy())` | |
| G14 | `create_react_agent(m, [], pre_model_hook=fn)` | **W LGv10** (함수 자체가 deprecated) | `@before_model def f(state, runtime): ...`; `create_agent(m, tools=[], middleware=[f])` | |
| G15 | `create_react_agent(m, [], response_format=Schema)` | **W LGv10** | `create_agent(m, tools=[], response_format=ToolStrategy(Schema))` | |
| G16 | `config["configurable"]["k"]` + `invoke(x, {"configurable": {"k": 5}})` | **OK** (경고 없음, `{'a': 5}`) | `def n(s, runtime: Runtime[Ctx])` · `invoke(x, context={"k": 5})` → `{'a': 5}` | 구 방식 계속 지원 |
| G17 | `from langgraph.prebuilt import InjectedState, InjectedStore, ToolNode, tools_condition` | **OK** | `from langchain.tools import InjectedState, InjectedStore, ToolRuntime` | `ToolNode`·`tools_condition`은 prebuilt 유지 |
| G18 | `invoke(x, cfg, checkpoint_during=True)` | **W LGv10** "use `durability`" | `invoke(x, cfg, durability="async")` (`checkpoint_during=False` → `durability="exit"`) | 소스 `pregel/main.py`: `durability = "async" if checkpoint_during else "exit"` (langgraph 1.2.24). `"sync"`는 이 매핑에 없는 더 엄격한 별도 옵션(다음 step 시작 전 체크포인트 저장 완료 대기). `durability`: `"exit"`/`"async"`/`"sync"` |
| G19 | `stream(x, stream_mode="updates")` → `dict` | OK | `stream(x, stream_mode="updates", version="v2")` → `{'type':'updates','ns':(),'data':{'n':{'a':1}}}` | 1.1 신규, opt-in |
| G20 | `invoke(x)` → `dict` | OK | `invoke(x, version="v2")` → `GraphOutput(.value, .interrupts)` | 1.1 신규, opt-in |
| G21 | `compiled.config_schema()` | **W LGv10** | `compiled.context_schema` | |
| G22 | `StateGraph()` (state_schema 생략) | **TE** missing `state_schema` | `StateGraph(S)` | 0.2.22 경고 → 0.5 필수 |
| G23 | `from langgraph.constants import Send` | **W LGv10** | `from langgraph.types import Send` | |
| G24 | `Interrupt(..).interrupt_id` | **W LGv10** "use `id`" | `Interrupt(..).id` | 0.4 추가 → 1.0 deprecated |
| G25 | `SqliteSaver.from_conn_string(":memory:")`를 그대로 사용 | context manager 객체(`.put` 없음) | `with SqliteSaver.from_conn_string(":memory:") as s:` | 0.2 변경, 별도 패키지 `langgraph-checkpoint-sqlite` |
| G26 | `g.add_node("n", fn, input=S)` | **W LGv05** | `add_node(..., input_schema=S)` | |
| G27 | `compile(interrupt_before=["n"])` | **OK** (정지 후 `invoke(None, cfg)`로 재개) | 정적 breakpoint는 유지; 승인 흐름은 `interrupt()` 권장 | 폐기 아님 |
| G28 | (신규) `add_node(.., cache_policy=CachePolicy(ttl=60))` + `compile(cache=InMemoryCache())` | **OK** | — | node cache 동작 확인 |

### 5-2. LangChain

| # | Old (≤0.3) | 실측 결과 | New (1.x) | 비고 |
|---|---|---|---|---|
| C01 | `from langchain.chains import LLMChain` | **MNF** `langchain.chains` | `prompt \| llm` (LCEL) 또는 `from langchain_classic.chains import LLMChain` | classic 생성 시 **W LCdep** "deprecated in LangChain 0.1.17, removed in 2.0.0" |
| C02 | `from langchain.agents import AgentExecutor` | **IE** | `from langchain.agents import create_agent` (레거시: `langchain_classic.agents`) | classic import 시 **W** community sunset |
| C03 | `from langchain.agents import initialize_agent, AgentType` | **IE** | `create_agent(...)` | classic `initialize_agent([tool], llm, agent=...)`는 동작하며 **W LCdep** "Use `create_agent`… Migration guide: …/migrate/langchain-v1" |
| C04 | `from langchain.agents import create_react_agent` (ReAct 프롬프트판) | **IE** | `from langchain.agents import create_agent` | 동명 다른 함수 주의 |
| C05 | `from langchain.agents import create_tool_calling_agent` | **IE** | `create_agent` | |
| C06 | `from langchain import hub` | **IE** | `from langsmith import Client`(→ `Client().pull_prompt`) ; classic `hub.pull/push`는 `@deprecated(since="1.0.6")` | `[검증 필요]`: `Client().pull_prompt` 시그니처는 실행 안 함 |
| C07 | `from langchain.retrievers import MultiQueryRetriever` | **MNF** | `from langchain_classic.retrievers import MultiQueryRetriever` | classic 경로 import OK |
| C08 | `from langchain.memory import ConversationBufferMemory` | **MNF** | `create_agent(m, tools=[], checkpointer=InMemorySaver())` | classic `ConversationBufferMemory()`는 **W LCdep** "deprecated in 0.3.1, removed in 2.0.0. Use `create_agent`" |
| C09 | `from langchain.text_splitter import RecursiveCharacterTextSplitter` | **MNF** | `from langchain_text_splitters import RecursiveCharacterTextSplitter` | |
| C10 | `from langchain_core.pydantic_v1 import BaseModel` | **MNF** | `from pydantic import BaseModel` | 0.3에서 금지, 1.x에서 삭제 |
| C11 | `from langchain.output_parsers import OutputFixingParser` | **MNF** | `from langchain_classic.output_parsers import OutputFixingParser` | |
| C12 | `from langchain.prompts import ChatPromptTemplate` | **MNF** | `from langchain_core.prompts import ChatPromptTemplate` | |
| C13 | `from langchain.schema import HumanMessage` | **MNF** | `from langchain.messages import HumanMessage` | `langchain_core.messages`도 가능 |
| C14 | `from langchain.chat_models import ChatOpenAI` | **IE** | `from langchain.chat_models import init_chat_model` / `from langchain_openai import ChatOpenAI` | |
| C15 | `from langchain_community.chat_models import ChatOpenAI` | **IE** | `from langchain_openai import ChatOpenAI` | community import는 **W** sunset |
| C16 | `from langchain.embeddings import OpenAIEmbeddings` | **IE** | `from langchain_openai import OpenAIEmbeddings` | `init_embeddings`는 `langchain.embeddings`에 유지 |
| C17 | `from langchain.vectorstores import FAISS` | **MNF** | `from langchain_community.vectorstores import FAISS` (**W** sunset) | 가능하면 전용 파트너 패키지 |
| C18 | `from langchain.document_loaders import TextLoader` | **MNF** | `from langchain_community.document_loaders import TextLoader` (**W** sunset) | |
| C19 | `from langchain.callbacks import StdOutCallbackHandler` | **MNF** | `from langchain_core.callbacks import StdOutCallbackHandler` | |
| C20 | `from langchain.docstore.document import Document` | **MNF** | `from langchain_core.documents import Document` | |
| C21 | `from langchain.globals import set_llm_cache` / `from langchain.storage import InMemoryStore` | **MNF** / **MNF** | `langchain_core.globals` / `langchain_core.stores` | |
| C22 | `from langchain.evaluation import load_evaluator` / `from langchain.smith import RunEvalConfig` | **MNF** / **MNF** | `langchain_classic.evaluation` / `langsmith.evaluate` | `langsmith` import OK |
| C23 | `from langchain.embeddings import CacheBackedEmbeddings` | **IE** | `from langchain_classic.embeddings import CacheBackedEmbeddings` | |
| C24 | `from langchain.indexes import SQLRecordManager` | **MNF** | `langchain_classic.indexes` | classic 쪽은 venv에 `greenlet` 없어 import 실패 → 모듈 존재만 확인 `[검증 필요: greenlet 설치 후 재실행]` |
| C25 | `message.text()` | **W LCdep** "Calling .text() as a method is deprecated" (값은 반환) | `message.text` | 2.0 제거 |
| C26 | `llm.predict("hi")` | **AttributeError** | `llm.invoke("hi").content` | 0.2에서 deprecated → 1.0 삭제 |
| C27 | `llm("hi")` (`__call__`) | **TE** not callable | `llm.invoke("hi")` | |
| C28 | `BaseRetriever.get_relevant_documents` | 속성 없음(`hasattr`=False) | `retriever.invoke(query)` | |
| C29 | `from langchain_core.utils.function_calling import convert_pydantic_to_openai_function` | **IE** | `convert_to_openai_function` | |
| C30 | `from langchain_core.utils.function_calling import format_tool_to_openai_function` | **IE** | `convert_to_openai_function` | 옛 함수와 같은 모양(`{name, description, parameters}`)을 돌려줌 (1.8.4 실측). `convert_to_openai_tool`은 `{"type": "function", "function": {...}}`로 한 겹 더 감싸므로 **스키마 모양이 다름** - 대체재가 아님 |
| C31 | `create_agent(m, tools=[], prompt="..")` | **TE** unexpected `prompt` | `create_agent(m, tools=[], system_prompt="..")` | `SystemMessage`도 허용(1.1) |
| C32 | `create_agent(m, tools=ToolNode([t]))` | **TE** `'ToolNode' object is not iterable` | `create_agent(m, tools=[t])` | |
| C33 | `AIMessage(content=[...]).content`로 제공자별 블록 파싱 | OK(동작) | `AIMessage(..).content_blocks` → `[{'type':'text','text':'x'}]` | 표준 블록(`reasoning`·`tool_call`·`refusal` 등) |
| C34 | `AIMessage(content="x", example=True)` | 예외 없음, 필드 무시(`hasattr example`=False) | 파라미터 제거 | 조용히 무시되므로 주의 |
| C35 | `ChatOpenAI(..., use_responses_api=True).output_version` | `None` | `ChatOpenAI(..., output_version="v1")` | `LC_OUTPUT_VERSION=v1`도 가능 |
| C36 | `for c in create_react_agent(..).stream(.., stream_mode="updates")` → 노드 `['agent']` | **W LGv10** | `create_agent(..)` → 노드 `['model']` | 스트림 소비 코드 수정 필요 |
| C37 | `class St(BaseModel)` 를 `state_schema=`로 전달 | 이 버전에서는 오류 없이 동작(`invoke` OK) | `class St(AgentState): topic: str` | 문서는 TypedDict만 지원 → 비보장 |
| C38 | `from langchain_mcp_adapters.client import MultiServerMCPClient` | OK (0.3.2 설치) | `from langchain.mcp import MCPAdapter` | 실측: extra 없이는 **MNF `fastmcp`**; 소스상 import 시 `LangChainBetaWarning`. 정상 import는 `[검증 필요: pip install "langchain[mcp]"]` |
| C39 | `from langgraph_supervisor import create_supervisor` | venv 미설치(**MNF**) | sub-agent를 tool로 감싼 `create_agent` 패턴 | `[검증 필요: 패키지 자체 deprecated 여부]` |
| C40 | (신규) `from langchain.agents.middleware import SummarizationMiddleware, HumanInTheLoopMiddleware, PIIMiddleware, ModelFallbackMiddleware, ToolRetryMiddleware, TodoListMiddleware, ModelRetryMiddleware` | **OK** | `ModelRouterMiddleware`, `AutoModeMiddleware` (1.5, beta; 생성 시 **W `LangChainBetaWarning`**) | |
| C41 | (신규) `from langchain_core.decisions import BaseDecisionModel, Noul, Choice, Score, Box` | **OK** (무경고) | `OpenAIClassifier` (**W Beta**), `AzureAIOpenAIApiDecisions` (**W ExperimentalWarning**) | §4 |

요약 (총 69행 = G28 + C41): **실제로 실패**(IE/MNF/TE/AttributeError)하는 행은 LangGraph 5건(G09·G10·G11·G12·G22)과 LangChain 30여 건(C01–C24 대부분, C26–C32). **경고 후 동작**은 LangGraph 14건(G01·G03·G05–G08·G13–G15·G18·G21·G23·G24·G26)과 LangChain의 `.text()`(C25)·구 stream 소비(C36)·`langchain_classic` 경로(C01/C03/C08)다. 즉 `langchain` 1.x는 **1.0 때 일괄 삭제**(classic으로 이동)이고, `langgraph` 1.x는 **경고 후 2.0 제거** 단계다.

### 5-3. Python 버전 확인 한계

- Python 3.10 환경에서 `langchain 1.5`/`core 1.8` 설치 거부 동작은 PyPI `Requires-Python` 메타데이터(≥3.11)로만 확인했고 3.10 인터프리터로 재현하지 않았다 `[검증 필요: 3.10 실행 재현]`.

---

## 6. 덱 작성 시 주의 (SE 관점 요약)

1. "LangChain 1.0 = LTS, `create_agent` + middleware가 표준 진입점; LangGraph는 1.0 이후 additive(1.1 `version="v2"`, 1.2 timeout/error_handler/`DeltaChannel`)" — 1.x에서 breaking은 **언어/패키지 최소 버전**(3.9→3.10→3.11)과 **stream/tool-call 이벤트 규약**(core 1.7.0)이 대표적.
2. 고객 코드 점검 순서: ① `python -W error::DeprecationWarning`로 import 실행 → ② `langchain.chains|memory|retrievers|hub|prompts|schema|text_splitter|pydantic_v1` 사용처 → `langchain-classic` 또는 LCEL/`create_agent`로 이전 → ③ `langgraph.prebuilt.create_react_agent`·`AgentState`·`MessageGraph`·`NodeInterrupt`·`config_schema` → 1.x API → ④ `langchain-community` import는 sunset 경고이므로 전용 패키지/MCP로.
3. Foundry 고객: `langchain-azure-ai 1.4.0`은 `langchain>=1.2.12`, `langchain-core>=1.8.0`, `langchain-openai>=1.8.0`을 요구 → **Python 3.11 필수**. Decisions 기능은 `gpt-6-luna` 배포 + 리전 롤아웃에 의존하며 LangChain 쪽 클래스가 beta/experimental임을 명시할 것.
4. 날짜/버전은 PyPI·GitHub 스냅샷(2026-11-25)이므로 덱에는 "2026-11 기준"을 명기.

## 7. `[검증 필요]` 목록

1. node cache `cache_policy` 최초 도입 PR (0.4.4 release에는 InMemoryCache·default cache_policy까지만 기재).
2. `initialize_agent` 최초 deprecated 버전(0.1.x 문서에는 `AgentType`·`Chain.__call__` 0.1.0, `LLMChain` 0.1.17만 확인).
3. `langchain.hub` → LangSmith `Client().pull_prompt` 대체 코드 실행.
4. `langchain.mcp.MCPAdapter` 정상 import/베타 경고 실행(`langchain[mcp]` extra 미설치), `langchain-mcp-adapters` Requires-Python.
5. `langgraph-supervisor` 패키지 자체의 deprecation 상태(venv 미설치).
6. `langchain-experimental` sunset 여부, `langchain_classic.indexes`(greenlet 필요) 실행.
7. Decisions API 라이브 호출(자격 증명 없이 미수행), Python 3.10 설치 거부 재현.
8. `create_agent`의 pydantic `state_schema` 금지 — 문서는 TypedDict만 허용, 런타임에서는 허용됨(동작 비보장).
