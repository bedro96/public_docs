# R4 — LangChain·LangGraph 개요 / 핵심 기능 / LangGraph 기초 / Foundry 통합 팩트 베이스

- 작성: researcher R4 · 기준일 **2026-11-25** (아래 모든 출처의 확인일. 각 팩트 뒤 `[S#]`/`[L#]`/`[M#]`/`[V]`는 출처표의 URL을 가리킴)
- 용도: 덱 섹션 (1) LangChain·LangGraph 개요, (2) LangChain 핵심 기능, (3) LangGraph 기초 개념, 그리고 Foundry 통합 슬라이드
- 표기: 확인하지 못한 항목은 `[검증 필요]`. 라이브 모델 호출은 R4 범위 밖(samples 담당) — 여기서는 **import·구조·오프라인 동작만** venv에서 검증함.

## 0. 출처표 (모두 확인일 2026-11-25)

### 0.1 LangChain / LangGraph / LangSmith 공식 문서
| ID | URL |
|---|---|
| S1 | https://docs.langchain.com/oss/python/langchain/overview |
| S2 | https://docs.langchain.com/oss/python/langgraph/overview |
| S3 | https://docs.langchain.com/oss/python/concepts/products |
| S4 | https://docs.langchain.com/oss/python/deepagents/overview |
| S5 | https://docs.langchain.com/langsmith/deploy-overview |
| S6 | https://docs.langchain.com/oss/python/langgraph/graph-api |
| S7 | https://docs.langchain.com/oss/python/langgraph/persistence |
| S8 | https://docs.langchain.com/oss/python/langgraph/interrupts |
| S9 | https://docs.langchain.com/oss/python/releases/langchain-v1 |
| S10 | https://docs.langchain.com/oss/python/migrate/langchain-v1 |
| S11 | https://docs.langchain.com/oss/python/langchain/middleware/overview |
| S12 | https://docs.langchain.com/oss/python/releases/langgraph-v1 |
| S13 | https://docs.langchain.com/oss/python/langgraph/functional-api |
| S14 | https://docs.langchain.com/oss/python/langgraph/local-server |
| S15 | https://docs.langchain.com/oss/python/langgraph/streaming |
| S16 | https://docs.langchain.com/oss/python/langgraph/use-subgraphs |
| S17 | https://docs.langchain.com/langsmith/studio |
| S18 | https://docs.langchain.com/langsmith/mask-inputs-outputs |
| S19 | https://docs.langchain.com/langsmith/observability · https://docs.langchain.com/langsmith/evaluation |
| S20 | PyPI JSON: https://pypi.org/pypi/{deepagents,langgraph-cli,langchain-azure-ai,langchain,langgraph}/json |

### 0.2 Microsoft Learn (Foundry)
| ID | URL |
|---|---|
| L1 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain (ms.date 2026-11-06) |
| L2 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-models |
| L3 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-hosted-agents |
| L4 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-middleware |
| L5 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-toolbox |
| L6 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-traces |
| L7 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-agents |
| L8 | https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-memory |
| L9 | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/use-foundry-models-claude (2026-09-21) |
| L10 | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/claude-models |
| L11 | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/use-foundry-models-microsoft-decision |
| L12 | https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry |
| L13 | https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle |
| L14 | https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/hosted-agents |
| L15 | https://learn.microsoft.com/en-us/azure/developer/ai/how-to/deploy-claude-foundry (Claude Bicep/Terraform starter kit) |

### 0.3 모델 발표 / 카탈로그, 로컬 검증
| ID | URL / 설명 |
|---|---|
| M1 | https://azure.microsoft.com/en-us/blog/gpt-6-astra-frontier-intelligence-for-work-now-generally-available-in-microsoft-foundry/ (2026-09-03) |
| M2 | https://ai.azure.com/catalog/models/gpt-6-astra (카탈로그 카드) |
| M3 | https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/claude-opus-5-5-comes-to-microsoft-foundry-for-long-running-coding-and-knowledge/4558051 (2026-09-22) |
| V | 로컬 `samples/.venv` (Python 3.12) 설치 소스 introspection + 오프라인 실행. 버전표는 A7 |

---

## A. 개요

### A1. LangChain은 오늘 무엇인가 (v1 이후)
- LangChain은 **에이전트 프레임워크**다. 공식 개요의 프레이밍은 "Agent = Model + Harness" 이며, `create_agent`가 *모델 + 도구 + 프롬프트 + 미들웨어*로 구성된 최소·구성 가능한 하니스(harness)다 [S1].
- `create_agent`는 구 `langgraph.prebuilt.create_react_agent`를 대체했다. 인자 `prompt`는 `system_prompt`로 개명, 훅(hook)은 **middleware**로 일원화 [S9][S10].
- LangChain 1.0은 **LangGraph 위에 구축**되지만 사용자가 LangGraph를 몰라도 쓸 수 있다 [S3]. 그래서 `create_agent`가 돌려주는 객체는 컴파일된 LangGraph(`CompiledStateGraph`)이며, 영속성·스트리밍·HITL·time travel을 공짜로 얻는다 [S10][S11][V: 노드 `['__start__','model','tools','__end__']` 확인].
- 핵심 추상화 (v1 네임스페이스 정리): `langchain.agents` · `langchain.messages` · `langchain.tools` · `langchain.chat_models.init_chat_model` · `langchain.embeddings.init_embeddings` [S10].
- **표준 content blocks**: 메시지의 `.content_blocks`가 provider 무관 공통 타입(text, reasoning, tool_call, citations, 내장 도구 등)을 제공. openai·anthropic·aws·google-genai·ollama 통합이 지원 [S9].
- **구조화 출력**: `ToolStrategy` / `ProviderStrategy` (`langchain.agents.structured_output`). 메인 루프 안에서 처리되어 **추가 LLM 호출이 없고**, prompted-output 방식은 제거됨 [S9].
- **Provider 패키지**: `langchain-openai`, `langchain-anthropic`, `langchain-azure-ai` 등 개별 배포. `init_chat_model("provider:model")` 한 줄로 전환 [S1][L2].
- 스트리밍 노드 이름이 `"agent"` → `"model"`로 바뀌었고, 런타임 `context=` / `context_schema=`가 추가됨 [S10][V: 노드명 `model` 확인].

### A2. LangGraph는 무엇인가
- **저수준 오케스트레이션 프레임워크·런타임**: "long-running, stateful agents"를 위한 것. 프롬프트·아키텍처를 강제하지 않으며 **LangChain 없이도 사용 가능** [S2].
- 제공 능력: durable execution, streaming, human-in-the-loop, persistence(checkpointer), memory(store) [S2].
- 구성요소: `StateGraph`(상태·노드·엣지), reducer, checkpointer, `interrupt`/`Command`, subgraph, Functional API(`@entrypoint`/`@task`), `Send`(fan-out) [S6][S7][S8][S13].
- v1에서 코어 API 안정화(하위 호환 약속), `create_react_agent`는 deprecated → `create_agent` [S12].
- **Durability 모드**(venv `langgraph.types.Durability`): `'sync'`(다음 스텝 전 동기 저장) / `'async'`(다음 스텝과 병행 저장) / `'exit'`(그래프 종료 시에만 저장) [V].
- 배포 계층(아래 A4)과 로컬 개발: `langgraph dev`는 **인메모리** Agent Server를 띄움 — API `http://127.0.0.1:2024`, Studio UI 링크, `/docs`; "개발·테스트용, 운영은 LangSmith Agent Server 사용" 이라고 명시 [S14]. 설치 `pip install -U "langgraph-cli[inmem]"`(Python ≥ 3.11), 템플릿 `langgraph new --template new-langgraph-project-python` [S14].

### A3. 둘의 관계 — 한 장 스택 (덱 슬라이드용)
| 층 | 제품 | 한 줄 정의 |
|---|---|---|
| 하니스(Harness) | **Deep Agents** (SDK / Managed) | 계획·가상 파일시스템·서브에이전트·요약이 내장된 "batteries-included" 에이전트 [S4][S2] |
| 프레임워크 | **LangChain** `create_agent` | 모델·도구·미들웨어로 에이전트를 조립 [S1] |
| 런타임 | **LangGraph** | 상태·체크포인트·인터럽트·스트리밍·내구 실행 [S2] |
| 운영 | **LangSmith** | tracing·evals·prompts·배포(Agent Server)·Engine(트레이스 감시/수정 제안)·Fleet(노코드 빌더) [S1][S2][S19] |
- 분류(공식 `products` 페이지): 런타임=LangGraph/Temporal/Inngest, 프레임워크=LangChain/Vercel AI SDK/CrewAI/OpenAI Agents SDK/Google ADK/LlamaIndex, 하니스=Deep Agents SDK/Claude Agent SDK/Manus [S3].
- 기능 대응표 [S3]: 단기 메모리 = LangGraph *checkpointer* ↔ LangChain *short-term memory* ↔ Deep Agents `StateBackend`; 서브에이전트 = *subgraph* ↔ multi-agent subagents ↔ Deep Agents subagents; HITL = `interrupt` ↔ `HumanInTheLoopMiddleware` ↔ `interrupt_on`; Skills는 LangGraph 레벨에는 없음.
- 포함 관계 한 줄: **Deep Agents ⊃(builds on) LangChain ⊃(builds on) LangGraph** — 각 층은 아래 층 기능을 그대로 노출 [S2][S3].

### A4. LangSmith 와 배포 명칭 (⚠ 이름 변경 주의)
- LangSmith = **tracing / evaluation(오프라인·온라인) / prompt 관리 / 배포** 플랫폼. 트레이스를 데이터셋으로 만들어 평가에 재사용 [S19].
- **명칭 변경**: 문서에 "LangSmith Deployment is now **LangSmith Agent Server**" 로 명시. 과거 *LangGraph Platform / LangGraph Server / LangSmith Deployment*와 동일 계열 [S5]. → 덱에서는 **"LangSmith Agent Server (구 LangGraph Platform)"** 로 표기 권장.
- Agent Server는 **프레임워크 비종속**: LangGraph/LangChain 외에 Google ADK(`deployments-wrap-sdk`), 기타 프레임워크는 Functional API로 래핑 [S5][S13].
- 실행 모델: **assistants**(설정) · **threads**(상태) · **runs**(작업), 클라이언트 `RemoteGraph` [S5][V: `langgraph.pregel.remote.RemoteGraph` import OK].
- 호스팅 4형태 [S5]: **Cloud**(AWS/Azure/GCP, Plus 플랜, `langgraph deploy`) · **Self-hosted + control plane**(Enterprise, Kubernetes) · **Hybrid**(LangChain 관리 control plane + 고객 data plane) · **Standalone server**(Docker/Compose/K8s, 자체 Postgres+Redis+LangSmith 라이선스, control plane 없음).
- **Studio** = Agent Server API 프로토콜을 구현한 에이전트용 IDE: 그래프 시각화, 실행, assistants/threads 관리, 프롬프트 반복 [S17].
- 트레이스 민감정보: `LANGSMITH_HIDE_INPUTS=true` / `LANGSMITH_HIDE_OUTPUTS=true`, 규칙 기반 마스킹, Presidio 등 anonymizer, `tracing_context`로 요청별 redact, 제로 보존 요건이면 조건부 tracing [S18].

### A5. Deep Agents
- 정의: 계획(todo), **가상 파일시스템(교체 가능한 backend)**, 서브에이전트, 요약·대용량 결과 축출, 장기 메모리, skills, HITL(`interrupt_on`)을 갖춘 **에이전트 하니스**. `create_deep_agent(model=..., tools=..., system_prompt=...)` [S4].
- 제공 형태: **Managed Deep Agents**(LangSmith가 하니스·Agent Server·샌드박스·스케줄 운영) 또는 **SDK**(자체 호스팅) [S4].
- 버전: `deepagents` **0.7.41** (PyPI 2026-11-20, Python ≥ 3.11) [S20]. **venv에는 미설치** → 코드 검증 불가, 문서/PyPI 근거만 [V].
- Foundry 연계: 호스팅 어댑터로 Deep Agents도 같은 방식 호스팅 가능, 툴박스 `get_skills()`가 deepagents용 [L3][L5].

### A6. LCEL / Runnable / langchain-classic 현황
- **Runnable 프로토콜은 여전히 코어**다: `prompt | model | parser` → `RunnableSequence` 동작 확인, LangGraph 노드는 `RunnableLambda`로 래핑 [V][S6]. Learn의 Foundry tracing 페이지도 `prompt | model` 체인을 계속 사용 [L6].
- 그러나 v1 문서 체계에서 **LCEL 전용 가이드 페이지는 공식 문서 색인(llms.txt)에 없음** — 신규 개발의 1차 진입점은 `create_agent`/LangGraph [S1][V: llms.txt 검색 0건]. ("LCEL deprecated" 같은 단정은 근거 없음 → 덱에서는 *"신규는 create_agent·LangGraph 우선, LCEL은 단순 체인에 여전히 유효"* 정도로 표현) `[검증 필요: 공식 deprecation 문구]`
- **`langchain-classic` 1.1.0**: 레거시 `LLMChain`, `MultiQueryRetriever`, `OutputFixingParser`, indexing API, `hub`, `CacheBackedEmbeddings`, community re-export가 이전됨 [S10][V: `langchain_classic.chains.LLMChain`, `langchain_classic.retrievers.MultiQueryRetriever` import OK].

### A7. 버전표 (venv 설치 vs PyPI 최신, 2026-11-25)
| 패키지 | venv | PyPI 최신(업로드일) |
|---|---|---|
| langchain | 1.5.2 | 1.5.2 (2026-11-18) |
| langgraph | 1.2.24 | 1.2.24 (2026-11-20) |
| langchain-core | 1.8.4 | — |
| langchain-openai / -anthropic | 1.8.5 / 1.7.12 | — |
| langchain-azure-ai | 1.4.0 | 1.4.0 (2026-11-17), Python ≥ 3.11 |
| langchain-classic | 1.1.0 | — |
| langgraph-checkpoint / -prebuilt | 4.3.2 / 1.1.3 | — |
| langsmith | 0.16.2 | — |
| langgraph-cli | (venv 미확인) | 0.4.43 (2026-11-12) |
| deepagents | 미설치 | 0.7.41 (2026-11-20) |
[S20][V]

### A8. 언제 무엇을 쓰나 (결정표)
| 상황 | 권장 | 근거 |
|---|---|---|
| 도구 호출형 단일 에이전트를 빨리 | **LangChain `create_agent`** (+ middleware) | [S1][S9] |
| 결정적 흐름과 에이전트 단계를 섞기, 병렬 fan-out, 사람 승인, 상태 직접 제어 | **LangGraph `StateGraph`** | [S2][S6][S8] |
| 장기·다단계 작업(계획, 파일 작업, 서브에이전트, 컨텍스트 요약) | **Deep Agents** | [S4] |
| 기존 비-그래프 코드/타 프레임워크를 영속성·HITL과 함께 배포 | **Functional API** (`@entrypoint`/`@task`) | [S13] |
| `create_agent`를 더 큰 워크플로의 한 단계로 | 컴파일된 agent를 **노드/서브그래프**로 삽입 | [S11][S16] |
| 관리형 LangGraph 런타임(assistants/threads/runs, Studio, cron) | **LangSmith Agent Server** (구 LangGraph Platform) | [S5][S17] |
| Foundry 안에서 관리형 호스팅, Entra agent identity, App Insights 자동 연동 | **Foundry hosted agents** + `ResponsesHostServer` | [L3][L14] |
| 코드 없이 프롬프트형 에이전트만 | Foundry prompt agent(Agent Service) — 코드 프레임워크 불필요 | [L14] |
| 라우팅·게이트·분류·점수화를 저지연·저비용 숫자 결과로 | **Microsoft-Decision-1.1** (생성형 LLM 대신) | [L11] |
| 프레임워크 대안(비교 질문 대비) | Microsoft Agent Framework / Semantic Kernel도 hosted agents에서 지원 | [L14] |
- 한 줄 가이드: *"단순하면 create_agent → 제어가 필요하면 StateGraph → 길고 복잡하면 Deep Agents → 운영은 Foundry hosted agents 또는 Agent Server."*

---

## B. LangChain 핵심 기능 (import는 모두 venv 1.5.2에서 `hasattr` 검증 완료 [V])

| # | 기능 | 한 줄 설명 | 코드 한 줄 |
|---|---|---|---|
| 1 | 에이전트 | 모델+도구+프롬프트로 도구-호출 루프를 만든다 | `from langchain.agents import create_agent` → `create_agent(model, tools=[add], system_prompt="...")` |
| 2 | 모델 통합 | `provider:model` 문자열로 모델 생성·전환 | `from langchain.chat_models import init_chat_model` → `init_chat_model("azure_ai:gpt-6-astra")` [L2] |
| 3 | 임베딩 | 동일 방식의 임베딩 팩토리 | `from langchain.embeddings import init_embeddings` → `init_embeddings("azure_ai:text-embedding-3-small", credential=cred)` [L2] |
| 4 | 도구 | 파이썬 함수를 스키마 있는 tool로 | `from langchain.tools import tool` → `@tool` |
| 5 | 메시지 | 표준 메시지 타입 + 트리밍 | `from langchain.messages import HumanMessage, trim_messages` |
| 6 | 표준 content blocks | provider 무관한 reasoning/text/tool_call 블록 | `result["messages"][-1].content_blocks` [S1][S9] |
| 7 | 구조화 출력 | 스키마 준수 응답, 추가 호출 없음 | `from langchain.agents.structured_output import ToolStrategy, ProviderStrategy` → `response_format=ToolStrategy(Schema)` |
| 8 | 미들웨어: HITL | 지정 도구 호출 전 사람 승인 | `from langchain.agents.middleware import HumanInTheLoopMiddleware` → `HumanInTheLoopMiddleware(interrupt_on={"send_email": True})` [S11] |
| 9 | 미들웨어: PII | 입출력의 PII 마스킹/차단 | `from langchain.agents.middleware import PIIMiddleware` → `PIIMiddleware("email", strategy="redact")` `[검증 필요: 인자 시그니처 — import만 확인]` |
| 10 | 미들웨어: 요약 | 긴 대화 자동 요약 | `from langchain.agents.middleware import SummarizationMiddleware` |
| 11 | 미들웨어: 복원력/비용 | 모델 fallback, 도구 재시도, 호출 횟수 제한, 도구 선택기 | `ModelFallbackMiddleware`, `ToolRetryMiddleware`, `ModelCallLimitMiddleware`, `LLMToolSelectorMiddleware` (모두 `langchain.agents.middleware`) [S9] |
| 12 | 커스텀 미들웨어 훅 | `before_agent`/`before_model`/`wrap_model_call`/`wrap_tool_call`/`after_model`/`after_agent` | `from langchain.agents.middleware import before_model, wrap_model_call` [S9] |
| 13 | 프롬프트/체인 | `ChatPromptTemplate`, `StrOutputParser`, 파이프 `\|` | `from langchain_core.prompts import ChatPromptTemplate` → `prompt \| model \| StrOutputParser()` (RunnableSequence 확인) |
| 14 | RAG 기반 | Document·분할기·벡터스토어 | `from langchain_text_splitters import RecursiveCharacterTextSplitter`, `from langchain_core.vectorstores import InMemoryVectorStore`, `from langchain_core.documents import Document` |
| 15 | Provider 패키지 | 벤더별 모델 클래스 | `from langchain_openai import ChatOpenAI`, `from langchain_anthropic import ChatAnthropic` |
| 16 | 의사결정 모델(beta) | `Choice/Noul/Score` 질문으로 숫자 판정 | `from langchain_core.decisions import BaseDecisionModel, Choice, Noul, Score` |
| 17 | 런타임 컨텍스트 | 호출별 불변 컨텍스트 주입 | `create_agent(..., context_schema=Ctx)` → `agent.invoke(inp, context=Ctx(...))` [S9] |
| 18 | 레거시 | 구 체인/retriever | `from langchain_classic.chains import LLMChain` |
- 오프라인 실증(V): `GenericFakeChatModel` + `create_agent(model, tools=[add])` → `CompiledStateGraph`, 노드 `model`/`tools`. 위 #1·#13 동작 확인.
- 덱 팁: 1~3·6·7은 "표준화", 8~12는 "프로덕션 제어(미들웨어)", 13~14는 "RAG 빌딩블록", 16은 "Foundry Decision-1 연결고리"로 묶으면 슬라이드 3~4장 분량.

---

## C. LangGraph 멘탈 모델 (정의는 [S6][S7][S8][S16] 기준, 코드는 venv로 검증 [V])

### C1. 핵심 정의
| 개념 | 정확한 정의 (다이어그램용) |
|---|---|
| **State** | 그래프 전체가 공유하는 데이터. 스키마는 `TypedDict`/`dataclass`/Pydantic. **채널(channel)** 단위로 저장. `create_agent` 상태는 TypedDict 필수 [S6][S9] |
| **Node** | `state`(선택: `config`, `runtime`)를 받아 **상태 업데이트(dict)** 를 반환하는 sync/async 함수. "일은 노드가 한다" [S6] |
| **Edge** | "다음에 무엇이 실행되는가". 일반 `add_edge`, 조건부 `add_conditional_edges`(라우팅 함수가 노드명/리스트/`END`/`Send` 반환), 진입 `START`, 조건부 진입 [S6] |
| **Command** | `Command(update=, goto=, resume=)` — 상태 업데이트와 라우팅을 한 번에. invoke 입력으로는 `Command(resume=...)`만 유효. 정적 엣지와 `Command` 라우팅을 섞지 말 것 [S6][S8] |
| **Send** | 동적 fan-out(map-reduce): 라우팅 함수가 `Send(node, payload)` 여러 개 반환 [S6] |
| **Reducer** | 채널 병합 함수 `new = reducer(current, update)`. 기본값은 **last-write-wins(덮어쓰기)**. `Annotated[list, operator.add]` 또는 `add_messages`(ID 기준 append/update)로 지정. `Overwrite`로 우회, `MessagesState`는 prebuilt [S6] |
| **Super-step** | Pregel/BSP 모델의 한 라운드. **같은 라운드의 노드는 병렬**, 순차 노드는 별도 라운드. 노드는 메시지를 받으면 active, **모든 노드가 inactive이고 전송 중 메시지가 없으면 종료** [S6] |
| **Checkpoint** | **super-step 경계**에서 저장되는 상태 스냅샷(노드 실행 도중이 아님). 따라서 재시도/재개 시 해당 노드는 **처음부터 다시 실행 → 노드는 멱등(idempotent)이어야 함** [S6][S7] |
| **Thread** | `thread_id`로 식별되는 체크포인트 시퀀스 = 하나의 대화/워크플로 런. checkpointer 사용 시 `config={"configurable":{"thread_id": ...}}` 필수 [S7] |
| **Checkpointer** | 스레드 범위 **단기 메모리**(`InMemorySaver`/`SqliteSaver`/`PostgresSaver`). 용도: 대화 연속성, HITL, time travel, 장애 복구 [S7] |
| **Store** | **스레드 간 장기 메모리**(`InMemoryStore` 등). 노드/앱 코드에서 키-값 접근. `compile(checkpointer=..., store=...)` [S7] |
| **Interrupt** | `interrupt(value)`가 그래프를 일시정지(체크포인터+thread_id 필요). 페이로드는 `result["__interrupt__"]`. `Command(resume=...)`로 재개하면 **해당 노드는 처음부터 재실행**되고 `interrupt()`가 resume 값을 반환 [S8][V] |
| **Subgraph** | 컴파일된 그래프를 다른 그래프의 노드로 사용. 상태 키 공유 시 `add_node("x", compiled)` 직접 추가, 스키마가 다르면 노드 함수 안에서 `subgraph.invoke(변환)` 호출. **자체 checkpoint namespace** 를 가짐 [S16][S7] |
| **Streaming** | `graph.stream(..., stream_mode=[...], version="v2")` — 모드: values/updates/messages/custom/checkpoints/tasks/debug, 청크는 `{type, ns, data}` (LangGraph ≥ 1.1) [S15] |
| **Functional API** | `@entrypoint`(워크플로 시작, `Pregel` 인스턴스 생성) + `@task`(작업 단위, future 반환). 일반 제어흐름 사용, 공유 state 스키마 없음, 정적 그래프 시각화 없음. 신규는 Graph API 권장, 기존 타 프레임워크 코드 배포용 [S13] |
| **Runtime** | 노드가 `runtime: Runtime[Context]`로 받는 `context`·`store`·`stream_writer` [S6] |
- **작업 단위 선택 표**(공식): plain function / task / subgraph / graph node 중 선택 [S6]. 노드 캐싱은 `CachePolicy`, 재시도는 `RetryPolicy` (`langgraph.types`, import OK) [V].
- **운영 함정** [S7]: `InMemorySaver`는 재시작 시 소실 / `PostgresSaver`의 `thread_id`는 255자 미만 / 체크포인트는 무한 증가 → 보존 정책 필요.

### C2. 오프라인 실증 결과 (V)
```python
class S(TypedDict):
    log: Annotated[list[str], operator.add]; ans: str
# START→a, START→b (병렬 super-step 1) → ask (super-step 2: interrupt) → END
app = g.compile(checkpointer=InMemorySaver())
r = app.invoke({"log": [], "ans": ""}, {"configurable": {"thread_id": "t1"}})
# r["__interrupt__"] == [Interrupt(value={'q':'approve?'}, ...)]; app.get_state(cfg).next == ('ask',)
app.invoke(Command(resume="yes"), cfg)  # → {'log': ['a','b','ask'], 'ans': 'yes'}
```
- 병렬 노드 `a`,`b`의 `log` 업데이트가 reducer(`operator.add`)로 병합되어 `['a','b',...]`, 인터럽트 시점의 `next`는 `('ask',)`, `get_state_history` 체크포인트 3개 확인.

### C3. LangGraph 다이어그램 스펙 5종 (이미지 생성기용)
> 공통 규칙: 인포그래픽 스타일, 가로 세로 비율은 슬라이드 우측 패널(세로형)에 맞출 것. **박스 라벨은 비워 두고**(빈 박스) 실제 텍스트는 PPT 텍스트박스로 얹는다 → 아래 `라벨` 열은 *덱 작성자가 텍스트박스로 넣을 문구*. 팔레트 제안: 파랑(#0078D4) 노드, 청록 상태, 주황 인터럽트, 회색 체크포인트.

**D1. StateGraph 해부도 (State·Node·Edge)**
- 박스: `START`(원), 노드 3개(`classify`, `search`, `answer`), `END`(원), 하단에 폭 넓은 **State 박스**(채널 `messages`, `route`).
- 화살표: START→classify(일반 엣지, 실선) → **다이아몬드(조건부 엣지)** → search / answer(점선 2갈래) ; search→answer ; answer→END. 모든 노드↔State 박스 사이 양방향 가는 화살표(read/write).
- 라벨: "State(공유 채널)", "Node = 함수", "Normal edge", "Conditional edge", 범례 박스 2개.

**D2. Super-step 메시지 전달 (Pregel)**
- 세로 3열(**Super-step 0 / 1 / 2**)로 구분하는 점선 장벽(barrier) 2개.
- 열 0: 노드 `A`. 열 1: 노드 `B`, `C` **나란히(병렬)**. 열 2: 노드 `D`.
- 화살표: A→B, A→C(메시지, 봉투 아이콘), B→D, C→D. 각 열 아래 **체크포인트 아이콘**(디스크)이 3개.
- 라벨: "병렬 실행", "super-step 경계 = checkpoint 저장", "모든 노드 inactive → 종료".

**D3. Reducer 병합**
- 좌/우 2패널. 좌: **기본(last-write-wins)** — 노드 `a`·`b` 두 화살표가 한 채널 박스 `x`로 들어가고 결과 박스엔 "마지막 값만 남음"(뒤 값 진하게, 앞 값 취소선 스타일).
- 우: **reducer `add_messages`/`operator.add`** — 같은 두 화살표가 채널 `messages`로 들어가 가운데 **병합 기호(⊕)** 를 통과, 결과 리스트 `[a, b]`가 쌓인 카드 스택.
- 라벨: "default: overwrite", "reducer: merge", "Annotated[list, operator.add]".

**D4. Checkpointer · Thread · Store · Interrupt 사이클**
- 가로 흐름: `invoke` → 노드 `ask` → **주황 `interrupt()` 박스** → "Paused (state saved)" → 사람 아이콘(승인) → `Command(resume=…)` → 노드 `ask`(처음부터 재실행, 회전 화살표) → 다음 노드 → END.
- 하단 밴드: **Thread `t1`** 안에 체크포인트 카드 `ckpt 0 → 1 → 2` 가로 나열(Checkpointer). 하단 우측 분리된 원통 **Store**(스레드 간 공유, `thread t1`·`t2` 양쪽에서 화살표).
- 라벨: "Checkpointer = 단기(스레드)", "Store = 장기(스레드 횡단)", "재개 시 노드 처음부터 → 멱등 필수".

**D5. Subgraph / `create_agent`를 노드로**
- 큰 외곽 박스 **Parent graph**: `START`→`plan`→**[Agent 서브그래프 박스]**→`review`→`END`.
- 서브그래프 박스 내부: `model` ⇄ `tools` 루프(원형 화살표), 위쪽에 **Middleware 레이어 띠**(`before_model`, `wrap_tool_call`, `HITL`) 가로로 감쌈.
- 우측 점선 라벨: "자체 checkpoint namespace", "상태 키 공유 시 add_node(compiled)", "다르면 wrapper 함수".

---

## D. Foundry 통합 팩트

### D1. 모델 연결 면(surface) 정리
| 면 | 엔드포인트 / 인증 | LangChain 클래스 | 근거 |
|---|---|---|---|
| **Azure OpenAI v1** | `https://<resource>.openai.azure.com/openai/v1/`, `api-version` 불필요, `OpenAI()` 클라이언트 사용, Entra 토큰은 `api_key=token_provider`로 자동 갱신 | `AzureAIOpenAIApiChatModel` / `ChatOpenAI(base_url=...)` | [L13] |
| **Responses API** | 위와 동일 엔드포인트의 `/responses`. `AzureAIOpenAIApiChatModel`은 **기본이 Responses API**, `use_responses_api=False`로 Chat Completions 전환 | `AzureAIOpenAIApiChatModel` | [L2][V] |
| **Foundry 프로젝트 엔드포인트** | `https://<resource>.services.ai.azure.com/api/projects/<project>` — Entra ID + Azure RBAC. API 키는 직접 `/openai/v1` 엔드포인트에서만 | `init_chat_model("azure_ai:<model>")` (langchain ≥ 1.2.13 필요) | [L1][L2] |
| **Anthropic Messages (Claude)** | `https://<resource>.services.ai.azure.com/anthropic` → `/anthropic/v1/messages`, 헤더 `anthropic-version: 2023-06-01`, Entra 스코프 `https://ai.azure.com/.default`; Responses API 아님 | `AzureAIAnthropicChatModel`(= `ChatAnthropic` 서브클래스, 내부 `AnthropicFoundry`) | [L9][V] |
| **Decision API** | `{endpoint}/providers/microsoft/v1/systemone` | 직접 REST 또는 `AzureAIOpenAIApiDecisions`(실험적, `/openai/v1/decisions`, 현재 `gpt-6-luna`) | [L11][V] |
- 프로젝트 엔드포인트는 `AZURE_AI_PROJECT_ENDPOINT` **→** `FOUNDRY_PROJECT_ENDPOINT` 순으로 해석(전자가 우선). Learn 페이지는 둘을 혼용하지만 **설치된 1.4.0 소스(`utils/env.py`)는 둘 다 지원** [V][L1][L7].
- 기타 환경변수 [L2][V]: `OPENAI_BASE_URL`, `OPENAI_API_KEY`/`AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT_NAME`, `ANTHROPIC_FOUNDRY_RESOURCE`(리소스명만 주면 `https://<r>.services.ai.azure.com/anthropic/` 합성), `AZURE_AI_MODEL_DEPLOYMENT_NAME`(호스팅 샘플). 구 `AZURE_AI_INFERENCE_ENDPOINT`/`AZURE_AI_CREDENTIALS`는 더 이상 사용 안 함 [L2].
- 서버측 내장 도구(`langchain_azure_ai.tools.builtin`: WebSearchTool, FileSearchTool, ImageGenerationTool…)는 **OpenAI 계열 전용**; ImageGenerationTool은 `x-ms-oai-image-generation-deployment` 헤더 필요 [L2].
- 클래스 별칭: `AzureAIChatCompletionsModel`은 1.4.0에서 **`AzureAIOpenAIApiChatModel`로 연결되는 호환 shim**(`chat_models.__getattr__`). `AzureAIEmbeddingsModel`(구 Inference SDK)은 `TYPE_CHECKING` 전용 → 기본 설치에서 import 불가, `[v1]` extra 필요 [V].

### D2. `langchain-azure-ai` 1.4.0 모듈 지도 (venv introspection [V] + Learn [L1])
- 설치: `pip install -U langchain-azure-ai azure-identity` · extras `[tools]`, `[hosting]`, `[opentelemetry]`, `[v1]`(구 Inference/classic Agents). Python ≥ 3.11. 의존: `azure-ai-projects>=2.2,<3`, `langchain>=1.2.12`, `langgraph>=1.2.16`, `azure-ai-contentsafety`, `azure-search-documents` [V: METADATA].
- 아래는 `__all__`/`__getattr__` 레지스트리에서 확인한 실제 공개 심볼. ★ = 선택 extra가 없으면 import 시 ImportError(클래스 존재는 소스로 확인) — 이번 venv에는 `hosting`/`tools`/`opentelemetry` extras·`langchain-azure-cosmosdb` 미설치.

| 서브모듈 | 공개 심볼 | 메모 |
|---|---|---|
| `chat_models` | `AzureAIOpenAIApiChatModel`, `AzureAIAnthropicChatModel`, (shim) `AzureAIChatCompletionsModel` | OpenAI v1/Responses 및 Anthropic Messages |
| `embeddings` | `AzureAIOpenAIApiEmbeddingsModel`, `AzureOpenAIEmbeddings` | `init_embeddings("azure_ai:...", credential=...)` |
| `vectorstores` | `AzureSearch`(Azure AI Search), `AzureCosmosDBNoSqlVectorSearch`★, `AzureCosmosDBMongoVCoreVectorSearch`★, `AzureDocumentDBVectorSearch`★ | Foundry IQ = Azure AI Search [L1]; Cosmos 계열은 `langchain-azure-cosmosdb` 필요 |
| `retrievers` | `AzureAISearchRetriever`, `AzureAIMemoryRetriever`, `AzureCognitiveSearchRetriever` | 검색 env: `AZURE_AI_SEARCH_SERVICE_NAME`/`_INDEX_NAME`/`_AD_TOKEN`/`_API_KEY` |
| `tools` | `AzureAIProjectToolbox`(preview), `AzureAIDocumentIntelligenceTool`★, `AzureAIImageAnalysisTool`★, `AzureAIContentUnderstandingTool`, `AzureAISpeechToTextTool`, `AzureAITextToSpeechTool`, `AzureAITextAnalyticsHealthTool`, `AzureAIServicesToolkit`, `AzureLogicAppTool`★, `AzureOpenAIModelImageGenTool`, `AzureOpenAITranscriptionsTool`, `AzureAIMemoryRetrieverTool`, `tools.builtin` | `[tools]` extra |
| `agents` | `AgentServiceFactory`(Agent Service v2), `ResponsesAgentNode`, `AgentServiceAgentState`; 클래식은 `agents.v1` | `get_agent_node(name, version="latest")`, `create_prompt_agent(...)` [L7] |
| `agents.hosting` | `ResponsesHostServer`★, `InvocationsHostServer`★, `FoundryCheckpointSaver`★, `FoundryConversationChainStore`, `HostingFeature`, `run`(모듈 CLI) | `[hosting]` extra(`wrapt`, `azure-ai-agentserver-*`) |
| `agents.middleware` | `AzureContentModerationMiddleware`, `AzurePromptShieldMiddleware`, `AzureGroundednessMiddleware`, `AzureProtectedMaterialMiddleware`, `AzureContentModerationForImagesMiddleware`, `AzureContentSafetyPolicyMiddleware`(통합), `AzureAIMemoryMiddleware`, `ContentSafetyViolationError` | 위 5개는 venv에서 import 성공 |
| `chat_history` | `AzureAIMemoryChatMessageHistory`, `CosmosDBChatMessageHistory`★ | Foundry Memory 연계 [L8] |
| `callbacks.tracers` | `AzureAIOpenTelemetryTracer`★, `AzureAIOpenTelemetryInstrumentor`, `enable_auto_tracing`/`disable_auto_tracing`/`is_auto_tracing_enabled` | `[opentelemetry]` extra |
| `evaluation` | `FoundryEvaluator`, `FoundryEvaluatorSuite`, `FoundryEvalResult`, `create_analyst_subgraph`, `create_eval_optimize_subgraph`, `messages_to_foundry_format`, `tool_schemas_to_foundry_format` | 평가를 **LangGraph 서브그래프**로 제공 |
| `document_loaders` | `AzureAIContentUnderstandingLoader` | Content Understanding |
| `query_constructors` | `cosmosdb_no_sql` | self-query용 |
| `decisions` | `AzureAIOpenAIApiDecisions` | 실험적 |

### D3. 에이전트·메모리·툴박스 (Learn 팩트)
- **Agent Service v2 연동** [L7]: `AgentServiceFactory(project_endpoint=..., credential=...)` → `get_agent_node(name=..., version="latest")`로 Foundry 에이전트를 LangGraph 노드로 래핑, `create_prompt_agent(...)`로 코드에서 정의, 호스티드 도구(ImageGen, Code Interpreter, file search, MCP) 지원. 상태에 `azure_ai_agents_conversation_id` 키 추가. (env `AZURE_AI_PROJECT_ENDPOINT`)
- **Foundry Memory** [L8]: 사용자 프로필 메모리 + 대화 요약 메모리를 user/session/resource ID 범위로 저장. `AzureAIMemoryChatMessageHistory(project_endpoint, credential, store_name, scope=user_id, ...)`(기본 update 지연 ≈ 300초), `AzureAIMemoryRetriever.get_retriever(k=5)`. 스토어 생성은 `AIProjectClient(...).beta.memory_stores.create(MemoryStoreDefaultDefinition(...))`. **장기 메모리용이며 단기 상태는 런타임(checkpointer)에 둘 것.**
- **Toolbox** [L5]: `AzureAIProjectToolbox(project_endpoint=..., toolbox_name=...)` — **preview**(`ExperimentalWarning`). 여러 MCP를 한 엔드포인트로 노출. `aget_tools()`, `get_tools_requiring_approval()`(`require_approval == always`), OAuth consent fallback tool, `get_resources(scheme="skills")`/`get_skills()`(deepagents용). 의존: `langchain-mcp-adapters`, `httpx`.
- **Content Safety 미들웨어** [L4]: `AzureContentModerationMiddleware(categories=["Hate","Violence","SelfHarm"], severity_threshold=4, exit_behavior="error"|"replace"|"continue")` → `ContentSafetyViolationError`; `AzurePromptShieldMiddleware`(user prompt·문서 대상 prompt injection); groundedness·protected material 미들웨어; env `FOUNDRY_PROJECT_ENDPOINT` 또는 `AZURE_CONTENT_SAFETY_ENDPOINT`(+키).
- **Tracing** [L6][V]: `AzureAIOpenTelemetryTracer(project_endpoint=..., credential=..., name=..., agent_id=..., trace_all_langgraph_nodes=True)`; App Insights 연결 문자열은 프로젝트에서 해석하거나 `connection_string`/`APPLICATION_INSIGHTS_CONNECTION_STRING`. **`enable_content_recording` 기본값 `True`(소스 확인)** → 운영에서 `False`로 메시지·도구 인자 본문 redact. 자동 계측 env: `AZURE_TRACING_GEN_AI_CONTENT_RECORDING_ENABLED`, `AZURE_TRACING_AGENT_ID`, `AZURE_TRACING_ALL_LANGGRAPH_NODES`, `OTEL_TRACE_LANGGRAPH_STATE`, `OTEL_MAX_STATE_SIZE`. 노드 메타데이터 `otel_trace: True|False`, `message_keys`/`message_paths`. 스팬: agent·model·tool·retrieval(`gen_ai.agent.id`). 부착: `.with_config({"callbacks":[tracer]})`.
- **Foundry 평가** [V]: `FoundryEvaluator` 등 + `create_eval_optimize_subgraph`(평가-최적화 루프를 서브그래프로).

### D4. Foundry 호스티드 에이전트에 LangGraph 올리기 [L3][L14]
- 설치 `pip install -U "langchain-azure-ai[hosting]>=1.3.0"`. 코드: `ResponsesHostServer(graph).run(port=8088)`.
- **Responses 프로토콜**: `POST /responses`, OpenAI 호환 + SSE 스트리밍(`response.created` / `response.output_text.delta` / `response.completed`), 히스토리는 `previous_response_id`/`conversation`. **Invocations 프로토콜**: `POST /invocations` `{"message","stream"}` + `x-agent-session-id`(플랫폼이 히스토리를 저장하지 않음). 호스티드 에이전트 컨테이너는 Responses/Invocations/Invocations(WebSocket)/Activity 중 선택 [L14].
- 상태: checkpointer가 있으면 LangGraph 체크포인트가 상태의 원천(`store=false`는 1.3.0부터 HTTP 400), 없으면 Responses 히스토리 사용. `enable_response_branching=True`로 분기/되감기/재생성.
- 운영용 checkpointer: **`FoundryCheckpointSaver`**(Foundry State Store; 기본 TTL **30일**, 로컬 실행 시 `FOUNDRY_HOSTING_ENVIRONMENT` 미설정이면 로컬 디렉터리 폴백 — 소스 확인 [V]) 또는 비동기 **`CosmosDBSaver`**(`langchain-azure-cosmosdb`).
- **HITL 매핑**: `interrupt()` → `function_call` 항목 `__hosted_agent_adapter_interrupt__` + `mcp_approval_request`(`server_label="langgraph"`); 재개는 `function_call_output` 또는 `mcp_approval_response`; reject 시 응답 실패 [L3].
- 기본 호스트는 상태에 `messages` 필드를 기대; 다르면 `build_input`/`parse_request`/`handle_create` 오버라이드. 기존 `langgraph.json` 그래프는 `python -m langchain_azure_ai.agents.hosting.run [graph] --protocol responses|invocations` [L3].
- 배포: `azd ext install azure.ai.agents` → `azd ai agent init -t <azure.yaml URL>` → `azd ai agent run` → `azd provision` → `azd deploy`(소스 코드 배포), 또는 Foundry Toolkit VS Code 확장. 호스티드 런타임 Python 3.13, `PYTHONNOUSERSITE=1` 설정 [L3].
- 플랫폼 동작 [L14]: 컨테이너 이미지를 ACR에 푸시 → Agent Service가 pull → **전용 Entra agent identity** 부여 + 전용 엔드포인트 노출. 세션별 **VM 격리 샌드박스**, `$HOME`·`/files` 영속, scale-to-zero + stateful resume, 선택적 **고객 VNet outbound**, **App Insights 연결 문자열 자동 주입**(프로토콜 라이브러리 사용 시 OTel 트레이스 기본 방출). 플랫폼이 `FOUNDRY_PROJECT_ENDPOINT` 주입 [L3].
- 에이전트 identity는 Foundry 프로젝트 호출 권한이 있어야 함; **배포에는 Foundry Project Manager** 필요 [L3][L12].

### D5. 인증·권한
- **원칙: Entra ID 우선, 키는 예외.** 프로젝트 엔드포인트는 Entra+RBAC만; 키는 직접 `/openai/v1` 엔드포인트용. `DefaultAzureCredential`(개발) → 운영은 `ManagedIdentityCredential` [L1].
- Entra 스코프: **OpenAI v1/Decision-1 = `https://cognitiveservices.azure.com/.default`**(CONTEXT의 라이브 검증 기준, Decision Learn 예제도 동일 [L11]); **Claude = `https://ai.azure.com/.default`** [L9]. ⚠ Learn의 v1 API 페이지 예제는 OpenAI v1에도 `https://ai.azure.com/.default`를 사용 [L13] → **페이지 간 불일치**, 라이브 환경에선 둘 다 동작 가능성이 있으나 **덱에는 "공식 문서 기준 + 우리 라이브 검증 기준"으로 구분 표기** `[검증 필요: 두 스코프 호환 여부]`.
- RBAC 롤 이름 변경(ID·권한 불변) [L12]: Azure AI User/Owner/Account Owner/Project Manager → **Foundry User / Foundry Owner / Foundry Account Owner / Foundry Project Manager**. 개발자 최소 권한 = **Foundry User**(리소스 + 프로젝트 관리형 ID 양쪽에 부여), 에이전트 호출만 필요하면 **Foundry Agent Consumer**(최소 권한). 에이전트 단위 스코프 할당 가능.
- 직접 `/openai/v1` Entra 호출 문서의 전제 롤은 **Cognitive Services OpenAI User** [L13]; 반면 Foundry RBAC 문서는 "Cognitive Services Usages Reader 외 `Cognitive Services*` 롤은 Foundry 시나리오에 부적합, **Azure AI Developer 롤도 Foundry 프로젝트용이 아님**"이라고 권고 [L12]. Claude 문서는 403 해결책으로 Contributor/Owner(리소스 그룹) 또는 "Cognitive Services User"를 안내 [L9]. → 롤 표기가 문서마다 다르므로 **덱에는 "Foundry User(권장) / 직접 데이터 플레인은 Cognitive Services OpenAI User"로 병기** `[검증 필요: 최소 롤 확정은 라이브 샘플의 실제 롤 할당 결과와 대조]`. 같은 맥락에서 Foundry Memory 페이지는 "Azure AI Developer" 롤을 요구한다고 적었으나 [L8], RBAC 문서는 이 롤이 Foundry 프로젝트용이 아니라고 하므로 `[검증 필요]`.
- 배포(관리) 권한: Decision-1.1 = **Cognitive Services Contributor** [L11]; Claude = 리소스 그룹 **Contributor/Owner** + Azure Marketplace 구독 권한 [L9].

### D6. 모델 팩트 — GPT-6 Astra
- 상태: 2026-09-03 **GA**, 모든 고객·Foundry에서 이용 [M1]. 카탈로그: 버전 `2026-09-03`, 게시자 OpenAI, "Direct from Azure", 유형 **Chat completion + Responses**, 입력 text+image, 출력 text, **컨텍스트 1,050k(≈1.05M)·최대 출력 128k** [M2].
- 배포 유형: **Standard**(Global / US Data Zone), **Provisioned Throughput**(Global / US Data Zone, Data Zone은 Global 대비 10% 프리미엄 — 정확한 PTU 가격은 Azure OpenAI 가격 페이지 참조) [M1].
- 가격(USD / 1M 토큰, Standard) [M1]:

| 배포 | 컨텍스트 구간 | 입력 | 캐시 입력 | 캐시 쓰기 | 출력 |
|---|---|---|---|---|---|
| Global Standard | short | 10 | 1 | 12.5 | 50 |
| Global Standard | long | 20 | 2 | 25 | 75 |
| Data Zone US | short | 11 | 1.1 | 13.75 | 55 |
| Data Zone US | long | 22 | 2.2 | 27.5 | 82.5 |
- `[검증 필요]` short/long 구분 토큰 임계값 — 블로그 표에서 확인 못함(가격 페이지 대조 필요).
- 기능: computer use, tool use, planning, 엔터프라이즈 통제(Entra·프라이빗 네트워킹·콘텐츠 필터링), 프롬프트·출력은 학습에 사용되지 않음 [M1]. 범위 밖: fine-tuning, RFT graders, predicted outputs, deprecated local-shell 도구 [M2].
- 연결 팁: Responses API가 기본 → `AzureAIOpenAIApiChatModel`의 기본 경로와 일치 [L2].
- `[검증 필요]` 제3자 GitHub 스냅샷은 "입력 922,000 / 출력 128,000, knowledge cutoff 2026-04, multi-agent orchestration(preview)"로 적었으나 **공식 근거 아님** — 컨텍스트는 공식 카탈로그값 1,050k 사용(입력 상한 vs 컨텍스트 윈도우 구분은 미확인).

### D7. 모델 팩트 — Claude Opus 5.5
- 상태: **GA, Hosted on Azure(v2)** — Anthropic 인프라 호스팅 버전도 GA. `claude-opus-5-5-fast` 변형은 Hosted on Azure GA / Anthropic 호스팅 N/A [L10][M3]. 블로그 게시 2026-09-22 [M3].
- **컨텍스트 1M / 최대 출력 128K** (Learn 모델 표에서 확인) [L10].
- 특성: 장시간 에이전틱 코딩, **adaptive thinking 상시 on + `effort`(기본 medium, `xhigh`·`max` 지원)**; `thinking: disabled` 또는 수동 `budget_tokens`는 **HTTP 400**, `thinking` 생략 시 adaptive로 동작; per-turn effort 제어, 대화 중 `role:"system"`, 토큰 예산 `task_budget`(β) [L10]. 베타 API: 비동기 compaction, keep-tail compaction, 대화 중 도구 변경(thinking·prompt caching 보존) [M3].
- 배포 유형: **Global Standard**, **US DataZone**(Hosted on Azure) [M3][L10]. 청구는 Azure Marketplace 구독 + **CCU(Claude Consumption Units)** [L10] `[검증 필요: CCU↔USD 환산은 claude-models-billing 페이지 확인]`.
- 가격(블로그, USD / 1M 토큰) [M3]: 입력 **$4**, 캐시 히트 **$0.20**, 캐시 쓰기 **$5**(1시간 캐시 $8), 출력 **$20**; "Long Context" 행도 동일 가격(롱컨텍스트 할증 없음).
- 호출: `POST https://<resource>.services.ai.azure.com/anthropic/v1/messages`, `model` = **배포 이름**, Python은 `AnthropicFoundry(azure_ad_token_provider=get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default"), base_url=".../anthropic")` 또는 LangChain `AzureAIAnthropicChatModel` [L9][V].
- 배포 요건 [L9][L15]: 유료 Azure 구독 + Azure Marketplace 구독, 리소스 그룹 Contributor/Owner. **배포 시 `modelProviderData`(organizationName, countryCode, industry) 필요** — 공식 Bicep/Terraform 스타터 킷이 이 블록을 deployment에 전송해 Marketplace 약관을 대리 수락(`azd up`). **값은 사용자 조직 정보이므로 임의 작성 금지.**
- ⚠ **한국 대상 청중 주의**: Learn은 **South Korea의 Enterprise Account, CSP 구독, non-pay-as-you-go(무료/학생/크레딧 전용), 스폰서 크레딧 전용 구독을 미지원**으로 기재 [L9] `[검증 필요: 배포 직전 최신 문구 재확인]`. 또한 **Zero Data Retention(ZDR) 구독에서는 Covered Model이 400 `invalid_request_error`("data retention required")** — 새 구독으로 우회하거나 Anthropic과 협의 [L9].
- Mythos 계열은 **Entra 전용**(키 불가) [L9]. 이 구독에는 Opus 5.5 **미배포**(CONTEXT) → 라이브 데모는 사전 배포 필요.

### D8. Microsoft-Decision-1.1 (구 "Decision-1")
- Learn 최신 명칭은 **Microsoft-Decision-1.1**, GA. 분류·라우팅·랭킹·채점·이진 판정용 **비생성형 결정 모델**: 자유서술이나 근거 텍스트 없이 **타입이 있는 숫자 결과(확률)** 를 반환 [L11].
- 질문 유형 3종 [L11]: **`noul`**(참/거짓 확률 0~1) · **`choice`**(옵션 1개 + 옵션별 확률) · **`score`**(순서 척도, 레벨 인덱스의 **확률 가중 평균** — 절대 보정값 아님, 상대 순위/임계값에 사용).
- 호출: `POST {resource endpoint}/providers/microsoft/v1/systemone`, 본문 `{"model": <배포명>, "state": 텍스트|JSON, "assets": {이미지 base64}, "questions": {...}}`; 응답 `answers.<질문명>` [L11]. 한 요청에 질문 여러 개 결합 가능. 이미지 입력은 `image:<name>` 참조.
- 인증: Entra 토큰(`https://cognitiveservices.azure.com`/`.default`) 권장, 키는 `api-key` 헤더 [L11].
- 배포: 모델명 `Microsoft-Decision-1.1`, 버전 1, `GlobalStandard` 또는 지역별 `DataZoneStandard`; 배포 권한 Cognitive Services Contributor; `az cognitiveservices account deployment create --model-name "Microsoft-Decision-1.1" --model-format Microsoft --model-version "1" --sku-name GlobalStandard` [L11].
- 에이전트 연계 아이디어: **프롬프트 인젝션 게이트(`noul`)**, **도구 호출이 운영 데이터를 건드리는지 판정(`noul`)**, **모델·도구·에이전트 라우팅(`choice`)**, 낮은 top probability → 사람/상위 모델로 에스컬레이션 [L11]. LangChain 쪽은 `langchain_core.decisions`(`Choice`/`Noul`/`Score`)와 `AzureAIOpenAIApiDecisions`(실험적) [V].
- `[검증 필요]` 우리 라이브 deployment 이름은 CONTEXT/skill에서 `Decision-1`로 기록 — 모델 버전(1.0 vs 1.1)과 일치 여부 샘플 담당자 확인.

---

## E. Foundry + LangGraph 레퍼런스 아키텍처

### E1. 구성요소와 인증 흐름 (서술)
1. **클라이언트**(웹/Teams/배치) → 앱 엔드포인트(호스티드 에이전트 `/responses` 또는 Container Apps/AKS의 API).
2. **LangGraph 앱**(`create_agent`/`StateGraph`, 필요 시 Deep Agents): 미들웨어 체인(Content Safety·Prompt Shield·PII·HITL) → 노드/도구.
3. **모델 호출**: `AzureAIOpenAIApiChatModel`(GPT-6 Astra, Responses API) · `AzureAIAnthropicChatModel`(Claude Opus 5.5, Messages API) · Decision-1.1(`/providers/microsoft/v1/systemone`) — 모두 **Entra 토큰**(MI/agent identity) [L1][L9][L11].
4. **지식/도구**: Azure AI Search(`AzureSearch`/`AzureAISearchRetriever`), Cosmos DB, Toolbox(MCP) + `require_approval`, Document Intelligence 등 [L1][L5].
5. **상태/메모리**: checkpointer(`FoundryCheckpointSaver` / `CosmosDBSaver` / `PostgresSaver`), 장기 메모리(Foundry Memory 또는 Store) [L3][L8][S7].
6. **관측**: `AzureAIOpenTelemetryTracer` → **Application Insights**(+ 선택적 LangSmith) [L6][S19].
7. **평가**: `FoundryEvaluator`/LangSmith evals(오프라인·온라인) [V][S19].
- **인증 흐름**: 사용자(Entra) → 앱(MI 또는 hosted agent identity) → `azure-identity` 토큰(`.default` 스코프) → 모델/검색/Content Safety. 호스티드 에이전트는 **전용 agent identity**를 부여받고, 프로젝트 MI에는 Foundry User 필요 [L12][L14].

### E2. 호스팅 옵션 비교
| 옵션 | 무엇 | 장점 | 유의점 | 근거 |
|---|---|---|---|---|
| **Foundry hosted agents** | 컨테이너를 ACR에 올려 Agent Service가 실행 | agent identity, 세션 VM 격리, scale-to-zero, App Insights 자동 주입, `azd` 배포, Responses 프로토콜 | `messages` 상태 가정, 체크포인터는 Foundry State Store/Cosmos 권장, 일부 기능 preview | [L3][L14] |
| **Azure Container Apps** | 직접 컨테이너 운영(FastAPI/`langgraph` + 자체 체크포인터) | 단순·저비용, 이벤트/HTTP 스케일 | 인증·관측·상태 저장소를 직접 구성 | (일반 Azure 패턴) `[검증 필요: Learn 근거 링크 미수집]` |
| **AKS** | K8s에서 Agent Server standalone 또는 자체 앱 | 완전 제어, 사내 네트워크 | 운영 부담 큼 | [S5] (Agent Server는 K8s 지원) |
| **LangSmith Agent Server** | 관리형/자체 호스트 LangGraph 런타임 | assistants/threads/runs, Studio, cron, 영속성 자동 | Cloud는 LangChain SaaS(Azure 리전 선택 가능), Standalone은 Postgres+Redis+라이선스 필요 | [S5][S7] |
- 선택 가이드: **Foundry 중심 + 거버넌스** → hosted agents / **기존 컨테이너 표준** → Container Apps / **LangGraph 전용 기능(Studio·assistants)** → Agent Server.

### E3. 다이어그램 스펙 3종 (빈 박스 + PPT 텍스트박스 규칙 동일)
**E-D1. 컴포넌트·인증 흐름 (가로형 3-tier)**
- 좌: 사용자/클라이언트(사람 아이콘) → 중: **App tier** 큰 박스(내부: `LangGraph graph`, `Middleware 띠`, `Checkpointer`) → 우: **Foundry / Azure 서비스** 박스 묶음(GPT-6 Astra, Claude Opus 5.5, Decision-1.1, Azure AI Search, Toolbox/MCP, Content Safety).
- 화살표: 사용자→앱(HTTPS), 앱→각 서비스(**자물쇠 + "Entra token"** 표시, 점선 = 토큰 발급 흐름: 앱 ↔ Entra ID).
- 라벨: "Managed Identity / agent identity", "Foundry User", "key 사용 안 함".

**E-D2. 호스팅 옵션 4레인**
- 가로 4레인(Foundry hosted agents / Container Apps / AKS / Agent Server). 각 레인 동일 구조: `Image → Runtime → Endpoint`; 공통으로 아래에 **공유 서비스 밴드**(Foundry 모델, App Insights, Key Vault 없이 MI).
- hosted agents 레인에만 "agent identity" 배지·"세션별 VM 격리" 배지·"/responses" 엔드포인트 아이콘. Agent Server 레인에 "assistants / threads / runs" 3개 소형 박스.
- 라벨은 레인 제목 4개 + 배지 3개.

**E-D3. 관측·안전 파이프라인 (요청 1건의 생애)**
- 위→아래 세로 흐름: 사용자 입력 → **Prompt Shield**(주황 필터) → **PII middleware** → 모델 호출 → **Content Moderation**(출력) → **HITL 승인 게이트**(도구 호출 전) → 도구 실행 → 응답.
- 측면: 모든 단계에서 **OTel span**(작은 점 마커)이 우측 **Application Insights** 박스로 모임; 우측 하단 **Foundry Evaluators / LangSmith** 박스.
- 라벨: "enable_content_recording=False", "require_approval=always", "span: agent/model/tool/retrieval".

---

## F. 보안·운영 체크리스트 (엔터프라이즈)

| # | 항목 | 권장 조치 | 근거 |
|---|---|---|---|
| 1 | **키 대신 Entra** | `DefaultAzureCredential`(개발) → 운영 `ManagedIdentityCredential`; 키 비활성화 정책 검토 | [L1][L12] |
| 2 | **최소 권한 RBAC** | 개발자 Foundry User, 호출 전용은 Foundry Agent Consumer, 배포는 Foundry Project Manager; 에이전트 스코프 할당 활용; 구 롤 이름 혼용 주의 | [L12][L3] |
| 3 | **프라이빗 네트워킹** | Foundry 리소스/프로젝트 네트워크 격리, 호스티드 에이전트 **고객 VNet outbound** 사용, 서브넷 용량 계획 | [L14][M1] |
| 4 | **콘텐츠 필터** | `AzureContentModerationMiddleware`(severity_threshold, `exit_behavior`), 이미지용 미들웨어, protected material·groundedness 검사 | [L4] |
| 5 | **프롬프트 인젝션** | `AzurePromptShieldMiddleware`(사용자 프롬프트+문서 모두), 필요 시 Decision-1.1 `noul` 게이트 병행, 도구 결과도 비신뢰 입력으로 처리 | [L4][L11] |
| 6 | **PII** | LangChain `PIIMiddleware`, 트레이스는 `enable_content_recording=False` / `LANGSMITH_HIDE_INPUTS·OUTPUTS` / Presidio anonymizer | [S9][L6][S18] |
| 7 | **도구 권한** | 읽기/쓰기 도구 분리, Toolbox `get_tools_requiring_approval()`(`require_approval=always`), 에이전트 identity에 필요한 리소스 권한만, 쓰기 도구는 HITL | [L5][L12] |
| 8 | **HITL** | `HumanInTheLoopMiddleware(interrupt_on=...)` 또는 `interrupt()`; 호스티드에서는 `mcp_approval_request`로 노출, reject 시 응답 실패 처리 확인 | [S11][S8][L3] |
| 9 | **체크포인트·내구성** | 운영은 `FoundryCheckpointSaver`/`CosmosDBSaver`/`PostgresSaver`(인메모리 금지), 보존 정책(Foundry State Store 기본 TTL 30일), 노드 **멱등성** 설계, `thread_id` < 255자 | [L3][S7][V] |
| 10 | **트레이싱 보존·데이터 거주** | App Insights 보존 기간·리전 설정, 본문 기록 기본 on이므로 명시적으로 off/마스킹, LangSmith 사용 시 데이터 위치·보존 정책 확인(자체 호스팅 옵션) | [L6][S18][S5] |
| 11 | **모델 데이터 거버넌스** | Global vs **Data Zone** 배포 선택(데이터 처리 위치), Astra 프롬프트·출력 학습 미사용, Claude는 ZDR/Covered Model 제약 확인 | [M1][L9] |
| 12 | **Claude 구독 적격성** | 한국 Enterprise Account·CSP·비종량제 구독 미지원, Marketplace 구독·`modelProviderData`(실제 조직 정보) 사전 준비 | [L9][L15] |
| 13 | **비용·폭주 방지** | `ModelCallLimitMiddleware`, `ToolRetryMiddleware`, `ModelFallbackMiddleware`, `SummarizationMiddleware`, 캐시 활용(Astra 캐시 입력 1/10 가격; Opus 캐시 히트 $0.20) | [S9][M1][M3] |
| 14 | **평가·회귀** | 오프라인 데이터셋 평가 + 온라인 평가, Foundry Evaluators / LangSmith evals를 CI에 연결 | [S19][V] |
| 15 | **API 버전/안정성** | v1 API(`api-version` 불필요), 응답 객체는 필요한 필드만 파싱, preview 기능(Toolbox 등)은 SLA 없음 표기 | [L13][L5] |
| 16 | **공급망** | 패키지 버전 고정(`langchain-azure-ai==1.4.0` 등), extras 명시, SBOM | [S20][V] |

---

## G. 덱 작성자용 주의·`[검증 필요]` 모음

### G1. 문서 간 불일치/주의 (덱에서 단정 금지)
1. **프로젝트 엔드포인트 env**: Learn은 `FOUNDRY_PROJECT_ENDPOINT`와 `AZURE_AI_PROJECT_ENDPOINT` 혼용 → 1.4.0 소스(`utils/env.py`)는 둘 다 읽으며 `AZURE_AI_PROJECT_ENDPOINT`가 우선 [V]. (해결됨)
2. **Entra 스코프**: OpenAI v1에 대해 Learn은 `https://ai.azure.com/.default`(v1 API 페이지) vs `https://cognitiveservices.azure.com/.default`(Decision 페이지·우리 라이브) → `[검증 필요]`.
3. **RBAC 롤명**: Foundry User(신) / Azure AI User(구) / Cognitive Services OpenAI User(직접 v1) 병존 → 위 D5처럼 병기.
4. **Decision-1 vs 1.1**: Learn 최신은 1.1 → 슬라이드 표기는 "Microsoft-Decision-1.1" 권장.
5. **LangGraph Platform → Agent Server** 명칭 변경 → "LangSmith Agent Server (구 LangGraph Platform)".
6. **Foundry Toolbox·Content Safety 일부·hosted agents 세부 세션 API는 preview** 표기 포함 [L5][L14].

### G2. 미검증 목록
- Astra short/long 토큰 임계값, 입력 상한(922k 스냅샷은 비공식) — D6.
- Opus 5.5 CCU↔USD 환산 — D7.
- 한국 구독 미지원 문구의 최신성 — D7/F12.
- `PIIMiddleware` 생성자 인자 — B9 (import만 확인).
- Container Apps 호스팅의 Learn 근거 링크 — E2.
- "LCEL deprecated" 공식 문구 — A6.
- `deepagents` 실제 코드 동작(venv 미설치).
- 라이브 모델 호출/배포 상태(Astra·Luna·임베딩은 eus2에 배포됨, **Opus 5.5·Decision은 CONTEXT 기준 확인 필요**)는 samples 담당.

### G3. 덱 문장으로 바로 쓸 수 있는 핵심 메시지 (한 줄)
- "LangChain은 에이전트를 **조립**하고, LangGraph는 에이전트를 **운영 가능한 상태 머신**으로 만든다."
- "Foundry는 모델·도구·평가·호스팅·거버넌스를, LangGraph는 제어 흐름·상태·HITL을 맡는다."
- "키 없이 Entra로, 본문 기록은 끄고, 체크포인트는 영속 저장소에."
