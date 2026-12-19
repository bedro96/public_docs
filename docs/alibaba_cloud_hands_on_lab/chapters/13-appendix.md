---
title: 부록 — 치트시트, 오류 색인, 용어집, 링크
subtitle: 필요할 때 바로 펼쳐 보는 참고 자료 — 환경변수, 오류 코드, 증상별 색인, LangChain·LangGraph import 모음
minutes: 15
level: 중급
---

읽는 순서가 없는 참고 장입니다. 막혔을 때 **D. 증상별 색인**부터 보십시오.

## A. 환경변수 한눈에

| 변수 | 의미 | 기본값 | 설명 챕터 |
|---|---|---|---|
| `DASHSCOPE_API_KEY` | Model Studio API 키 (필수, 라이브 호출 시) | 없음 | 02 |
| `QWEN_REGION` | `singapore` \| `beijing` \| `us`. **키를 만든 리전**. `us`(버지니아)는 아래 두 변수 중 하나가 **꼭 필요**합니다 | `singapore` | 02 |
| `DASHSCOPE_WORKSPACE_ID` | 워크스페이스 전용 도메인 사용 시 (`us` 는 필수) | 없음 | 02 |
| `DASHSCOPE_BASE_URL` | OpenAI 호환 주소 전체 (가장 우선) | 싱가포르·베이징은 리전의 공유 도메인, `us` 는 없음 | 02, 03 |
| `QWEN_CHAT_MODEL` / `QWEN_CHEAP_MODEL` / `QWEN_REASONING_MODEL` | 역할별 모델 | `qwen3.7-plus` / `qwen3.8-flash` / `qwen4-max` | 01, 03 |
| `QWEN_CODER_MODEL` / `QWEN_VISION_MODEL` / `QWEN_OCR_MODEL` | 코드·비전·OCR | `qwen3-coder-flash` / `qwen3.7-plus` / `qwen-vl-ocr` | 03, 11 |
| `QWEN_EMBED_MODEL` / `QWEN_EMBED_DIMENSIONS` / `QWEN_EMBED_CHUNK_SIZE` | 임베딩 | `text-embedding-v4` / 1024 / 10 | 07 |
| `QWEN_RERANK_MODEL` | 리랭크 | `qwen3-rerank` | 07 |

주소를 정하는 우선순위는 `DASHSCOPE_BASE_URL` → `DASHSCOPE_WORKSPACE_ID` → `QWEN_REGION` 의 공유 도메인입니다 (`labs/qwenlab/config.py`). `QWEN_REGION=us` 는 공식 문서에 공유 도메인이 없어서 앞의 두 변수가 모두 없으면 `load_settings()` 가 `ValueError` 로 알려 줍니다 (챕터 02 4.2절).

## B. 모델 선택 요약

| 하고 싶은 일 | 모델 | 사고 모드 | 메모 |
|---|---|---|---|
| 일반 대화·RAG 답변·도구 호출 | `qwen3.7-plus` | 끔(명시) | 균형형, 컨텍스트 1M |
| 분류·라우팅·요약 같은 싼 작업 | `qwen3.8-flash` | 끔 | 입력 $0.15 / 출력 $0.47 (100만 토큰) |
| 계획·어려운 추론 | `qwen4-max` | 켬 + 스트리밍 | 입력 $1.50 / 출력 $4.50 |
| 코드 리뷰·생성 | `qwen3-coder-flash` | 끔 | 목록에 남은 코더 모델 |
| 이미지 이해 | `qwen3.7-plus` | 끔 | 멀티모달 |
| 문서·영수증 OCR | `qwen-vl-ocr` | – | 한국어 지원 문서화 |
| 검색용 임베딩 | `text-embedding-v4` | – | 1024차원, 배치 10개 |
| 검색 결과 재정렬 | `qwen3-rerank` | – | `/compatible-api/v1/reranks` |

(가격: Singapore 정가(Original). 일부 모델에는 "한시 할인" 표기가 따로 붙지만 표의 숫자는 할인 전 값이고 실제 할인은 청구서 기준 · 출처: `research/R2_facts.json`, 공식 문서 · 확인일 2026-12-19)

> [!WARNING] 이 표는 금방 낡습니다
> `qwen-turbo`, `qwen3-max`, `qwen3-coder-plus` 는 2026-10-10 에 폐기되었습니다. 코드는 모델 이름을 `qwenlab.config` 의 역할로만 참조하므로, 폐기되면 환경변수 한 줄로 바꿉니다.

## C. 오류 코드 → 원인 → 해결

| HTTP | 코드 | 흔한 원인 | 해결 |
|---|---|---|---|
| 400 | `InvalidParameter` | 사고 전용 모델에서 사고 끄기, `thinking_budget` 범위 밖, 도구 메시지 순서, 일부 오픈소스 사고 모델(`qwen3.5-27b` 등)의 비스트리밍 호출 | 오류 본문을 읽고 값 수정. 스트리밍 전용 모델이면 `stream=True` (상용 하이브리드 모델은 비스트리밍도 문서상 지원) |
| 400 | `InvalidParameter.NotSupportEnableThinking` | 사고 스위치가 없는 모델에 `enable_thinking` 전송 | 파라미터 제거 또는 하이브리드 모델 선택 |
| 400 | `invalid_request_error` | `json_object` 요청인데 프롬프트에 "JSON" 단어 없음 | 프롬프트에 JSON 명시 |
| 400 | `context_length_exceeded` | 입력 + 최대 출력이 컨텍스트 초과 | 히스토리·문서 줄이기 |
| 400 | `data_inspection_failed` | 콘텐츠 검수에 걸림 (이미지 포함) | 내용 변경. **맹목 재시도 금지** |
| 401 | `InvalidApiKey` | 키 오타, **키와 리전(주소) 불일치**, `sk-sp-` 플랜 키를 일반 주소에 사용 | 같은 리전에서 키 생성, `DASHSCOPE_API_KEY` 로 읽기 |
| 403 | `AccessDenied`, `Model.AccessDenied` | 모델·워크스페이스 권한 없음, 폐기된 모델 | 콘솔에서 권한 부여, 현재 모델 선택 |
| 403 | `Arrearage` | 잔액 부족·연체 | 충전 |
| 403 | `AllocationQuota.FreeTierOnly` | "무료 한도만"(Free Quota Only) 모드에서 그 모델의 무료 쿼터가 소진됨 | 기다려도 쿼터는 돌아오지 않습니다 (아래 설명) |
| 404 | `model_not_found` | 철자, 해당 리전에 없는 모델, 미활성, 폐기 | 이름과 리전별 모델 목록 확인 |
| 429 | `Throttling.RateQuota` | 분당 요청 수(RPM) 초과 | 백오프 + 지터, 트래픽 평탄화 |
| 429 | `Throttling.AllocationQuota` | 분당 토큰 수(TPM) 초과 | 토큰 줄이기, 한도 상향 요청 |
| 429 | `Throttling.Concurrency` | 동시 요청 한도 | 동시 호출 제한 (챕터 12 의 세마포어) |
| 500/502/503/504 | 내부 오류·검수 서비스·과부하·시간 초과 | 일시적 | 지수 백오프, 폴백 모델, 긴 생성은 스트리밍 |

(출처: Model Studio 오류 코드 문서, `research/R2_facts.json` · 확인일 2026-12-19. 정확한 오류 본문은 서버 응답에서 확인되지 않은 것이 있습니다 — 챕터 03·12 참고)

> [!COST] `AllocationQuota.FreeTierOnly` 는 "기다리면 풀리는" 오류가 아닙니다
> 무료 쿼터는 모델마다 따로이고, 활성화 후 90일이 지나면 쓰지 않은 분량도 소멸하며 **다시 지급하거나 연장하지 않습니다**. 새 계정을 만들어도 추가 무료 쿼터는 없습니다. 그래서 대기는 해결책이 아닙니다. 계속 쓰려면 ① 해당 모델의 `Free Quota Only` 를 끄고(반영에 시간이 걸립니다. 챕터 02 6.3절) ② **종량제로 과금**되는 것을 받아들여야 합니다. 요금은 모델 단가대로이고, 입력 1,000 + 출력 500 토큰(비사고) 한 번에 `qwen3.8-flash` 약 $0.0004, `qwen3.7-plus` 약 $0.0012, `qwen4-max` 약 $0.004 입니다 (챕터 01 4.1절, Singapore 정가). 끄기 전에 예산 알림부터 설정하고, 다른 모델의 남은 무료 쿼터를 쓰려면 코드의 `model` 을 직접 바꿔야 합니다(자동 전환 없음). (출처: https://www.alibabacloud.com/help/en/model-studio/new-free-quota · 확인일 2026-12-19)

## D. 증상별 색인 — 이럴 때 어디를 보나

| 증상 | 가장 흔한 원인 | 챕터 |
|---|---|---|
| `401 InvalidApiKey` 인데 키는 맞다 | 키 리전과 주소 불일치 | 02, 03 |
| 키를 어디에 두어야 할지 모르겠다 | 환경변수, 시크릿 저장소 | 02, 12 |
| 사고 모드를 켰더니 `TypeError` | `ChatOpenAI` 에 직접 인자 전달 | 03 |
| `reasoning_content` 가 비어 있다 | `ChatOpenAI` 는 버림, `ChatQwen` 사용 | 03 |
| 구조화 출력을 쓰자 사고가 꺼졌다 | `with_structured_output` 이 인스턴스를 바꿈 | 03, 04 |
| `tool_choice` 오류 | 사고 모드에서 강제/`required` 불가 | 03, 08 |
| `create_agent(response_format=…)` 결과가 `None` | 강제 `tool_choice` 가 `auto` 로 내려감 | 04 |
| 임베딩이 `400 contents is neither str…` | `check_embedding_ctx_length=False` 누락 | 07 |
| 임베딩 `400 batch size` | 배치 10개 제한, `chunk_size=10` | 07 |
| RAG 가 엉뚱한 문서를 고른다 | 청크 크기·MMR·리랭크 설정 | 07 |
| "모른다"고 답해야 하는데 지어낸다 | 점수 문턱으로는 부족, 근거 검사 필요 | 07 |
| 다른 사용자 기억이 섞인다 | 네임스페이스 접두 검색, 같은 `thread_id` | 06 |
| 승인(`interrupt`)이 재개되지 않는다 | 체크포인터 없음, 노드가 재실행됨 | 08 |
| 에이전트가 끝없이 돈다 | 재귀 한도 기본값이 매우 큼 | 08, 09 |
| 도구 예외가 `invoke` 밖으로 튄다 | 기본은 예외를 잡지 않음 | 04, 08 |
| 멀티 에이전트 비용이 폭증한다 | 에이전트 수 × 컨텍스트 | 09, 12 |
| 429 가 계속 난다 | RPM/TPM/동시성, 재시도 폭풍 | 03, 12 |
| 개인정보를 모델에 보내도 되나 | 국외 이전 동의·마스킹 | 02, 12 |
| 비용을 알고 싶다 | 토큰 추적기, 가격표 | 03, 04, 12 |

## E. 이 실습서에서 발견한 함정 모음

세부 설명과 재현 코드는 각 챕터에 있습니다. 한눈에 보기 위한 요약입니다.

| # | 함정 | 해결 | 챕터 |
|---|---|---|---|
| 1 | `ChatOpenAI(enable_thinking=…)` → `TypeError` | `extra_body` 로 전달하거나 `ChatQwen` 사용 | 03 |
| 2 | `ChatOpenAI` 가 `reasoning_content` 를 버림 | `ChatQwen` | 03 |
| 3 | 스트리밍에서 usage 가 비어 있음 | `stream_usage=True` / `ChatQwen` | 03 |
| 4 | 사고 모델은 스트리밍 전용인 경우가 있음 | 사고는 `streaming=True` | 03, 08 |
| 5 | `with_structured_output` 이 인스턴스 변경 | 별도 인스턴스 | 03, 04 |
| 6 | 사고 모드 + 강제 `tool_choice` 오류 | 계획은 사고, 실행은 비사고 | 08 |
| 7 | 클래스마다 `with_structured_output` 기본 method 가 다름 | `function_calling` 을 명시 | 03 |
| 8 | `ChatQwen` 이 `required` 를 `auto` 로 강등 | 강제하려면 도구 이름 지정 | 04, 08 |
| 9 | 멀티턴에서 `reasoning_content` 가 히스토리에 안 실림 | 문서의 `preserve_thinking` 참고, 필요 시 직접 첨부 | 03 |
| 10 | `OpenAIEmbeddings` 기본 설정이 토큰 ID 를 보냄 | `check_embedding_ctx_length=False` | 07 |
| 11 | 임베딩 배치 한도 10 | `chunk_size=10` | 07 |
| 12 | `DashScopeRerank` 가 `qwen3-rerank` 를 못 씀 | 직접 만든 `QwenReranker` | 07 |
| 13 | 채팅/임베딩 경로 ≠ 리랭크 경로 | `compatible-mode` vs `compatible-api` | 07 |
| 14 | `ChatTongyi` `.stream()` 이 한 덩어리로 퇴화 | `streaming=True` 또는 사용하지 않기 | 03 |
| 15 | 도구 인자 JSON 오류 | 검증과 재시도, `invalid_tool_calls` 확인 | 03, 08 |
| 16 | `init_chat_model` 에 Qwen provider 가 없음 | `ChatQwen` 직접 생성 (아래 설명) | 13 |
| 17 | 도구 예외가 에이전트 밖으로 전파 | `@wrap_tool_call` 또는 도구 안에서 처리 | 04, 08 |
| 18 | `langchain.retrievers` 가 없음 | 검색 후 직접 리랭크 | 07 |
| 19 | `create_react_agent` 는 deprecated | `create_agent` 또는 직접 `StateGraph` | 04, 08 |
| 20 | 재귀 한도 기본값 10007 | 명시적으로 낮게 설정 | 08, 09 |
| 21 | `interrupt()` 는 노드를 재실행 | 부작용 코드는 `interrupt` 뒤에 | 08, 10 |
| 22 | SDK 기본 재시도 2회 + 직접 재시도 → 폭풍 | `max_retries=0` + 직접 재시도 층 | 12 |
| 23 | 예산 초과 예외가 삼켜짐 | 콜백에 `raise_error=True` | 12 |
| 24 | 잘린 SSE 스트림이 조용히 끝남 | 종료 사유 확인 | 12 |
| 25 | `.with_fallbacks()` 가 모든 예외를 잡음 | 예외 종류를 제한 | 03, 12 |

### E 표 #16 설명: `init_chat_model` 로는 `ChatQwen` 을 얻을 수 없습니다

`init_chat_model` 은 `"openai:gpt-…"` 처럼 provider 이름으로 모델 클래스를 골라 주는 LangChain 의 편의 함수입니다. 이 실습서는 고정 버전(`langchain 1.7.0`, `langchain-qwq 0.4.0`, `langchain-openai 1.8.11`)에서 직접 실행해 다음을 확인했습니다 (`mock`, 키 없이 객체 생성만 시도).

| 호출 | 결과 |
|---|---|
| `init_chat_model("qwen3.8-flash", model_provider="qwen" \| "dashscope" \| "alibaba" \| "tongyi", …)` | `ValueError: Unsupported provider=…` (내장 provider 목록에 Qwen 계열이 없음) |
| `init_chat_model("qwen3.8-flash", api_key=…)` (provider 생략) | `ValueError: Unable to infer model provider…` (모델 이름만으로는 추론하지 못함) |
| `init_chat_model("qwen3.8-flash", model_provider="openai", base_url=…, api_key=…, extra_body={"enable_thinking": False})` | 동작은 하지만 **`ChatOpenAI`** 가 만들어집니다 |

세 번째 방법은 OpenAI 호환 주소로 보내므로 호출 자체는 가능해 보이지만, 챕터 03 에서 본 `ChatOpenAI` 의 한계(`reasoning_content` 를 버림, 사고 파라미터는 `extra_body` 로만 전달)를 그대로 갖습니다. 그래서 이 책은 모든 곳에서 `ChatQwen` 을 `qwenlab.get_chat_model()` 로 직접 만듭니다. 이 결과는 위 버전 조합에서 얻은 것이므로, 버전을 올렸다면 provider 목록이 바뀌었는지 다시 확인하십시오. (확인 방법: 위 버전의 `langchain` 을 설치한 환경에서 직접 실행 · 확인일 2026-12-19)

## F. import 치트시트 (LangChain 1.x · LangGraph 1.x)

아래 import 는 설치된 버전(`langchain 1.7.0`, `langgraph 1.3.5`, `langchain-qwq 0.4.0`)에서 모두 실행해 확인했습니다 (`mock`/import 확인). 버전이 바뀌면 경로가 달라질 수 있으니 `labs/requirements.txt` 의 고정 버전과 함께 쓰십시오.

```python
# Qwen
from langchain_qwq import ChatQwen
from langchain_openai import OpenAIEmbeddings

# LangChain
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage, SystemMessage, RemoveMessage, trim_messages
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.tools import tool
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

# LangGraph
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import Command, Send, interrupt, RetryPolicy
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.store.memory import InMemoryStore
```

## G. 어떤 추상화를 쓸까

| 상황 | 추천 |
|---|---|
| 한 번 부르고 끝, 의존성을 줄이고 싶다 | OpenAI SDK 또는 `ChatQwen.invoke` (챕터 03) |
| 프롬프트 → 모델 → 파서 파이프라인 | LCEL 체인 (챕터 04) |
| 도구를 쓰는 에이전트, 빠르게 | `create_agent` (챕터 04) |
| 분기·루프·승인·복구·병렬이 필요 | 직접 만든 `StateGraph` (챕터 08) |
| 여러 역할이 협업 | supervisor 또는 handoff (챕터 09) |

## H. 용어집

| 용어 | 뜻 |
|---|---|
| Model Studio (Bailian, 바이리엔) | Alibaba Cloud 의 모델 API 서비스. Qwen 호출의 관문 |
| DashScope | Model Studio API 의 옛 이름이자 네이티브 API·도메인 이름 |
| 호환 모드 (compatible-mode) | OpenAI 와 같은 형식으로 부르는 엔드포인트 |
| 워크스페이스 도메인 | `{WorkspaceId}.{리전}.maas.aliyuncs.com` 형태의 전용 주소 (공유 도메인보다 권장) |
| 사고(thinking) 모드 | 답하기 전에 추론 토큰을 만드는 모드. `enable_thinking` |
| `reasoning_content` | 사고 과정 텍스트. 출력 토큰으로 과금됩니다 |
| 하이브리드 모델 | 사고를 켜고 끌 수 있는 모델 |
| 컨텍스트 윈도우 | 한 번에 처리할 수 있는 입력 + 출력 토큰 한도 |
| RPM / TPM | 분당 요청 수 / 분당 토큰 수 한도 |
| 체크포인터 | 그래프 상태를 단계마다 저장해 재개·되감기를 가능하게 하는 저장소 |
| 스토어 (Store) | 스레드를 넘어 공유되는 장기 메모리 저장소 |
| HITL | Human-in-the-loop. 사람이 중간에 승인·수정 |
| RAG | 검색한 근거를 모델에 주고 답하게 하는 방식 |
| MMR | 비슷한 결과를 줄여 다양성을 높이는 검색 방식 |
| RRF | 여러 순위를 합치는 Reciprocal Rank Fusion |
| 리랭크 | 검색 결과를 질문 관련도로 다시 정렬 |
| PIPA(개인정보 보호법) | 한국의 개인정보 보호법. 국외 이전 조항(제28조의8)이 중요 |
| 프롬프트 인젝션 | 입력 데이터에 심어 모델을 조종하려는 공격 |
| `mock` | 가짜 모델·전송으로 돌린 오프라인 검증 |

## I. 모델이 폐기되었을 때 (업데이트 절차)

1. 오류가 `404 model_not_found` 또는 `403 Model.AccessDenied` 인지 확인합니다 (위 C 표).
2. 공식 모델 목록과 가격 페이지에서 후속 모델 이름을 확인합니다 (아래 링크).
3. 환경변수(`QWEN_CHAT_MODEL` 등)로 바꿔서 챕터 12 의 평가 도구로 **회귀 점검**을 합니다. 이름만 바꿔 배포하지 마십시오. 모델이 바뀌면 답변 형식, 토큰 사용량, 구조화 출력 성공률이 달라집니다.
4. 별칭(alias)과 날짜 스냅샷을 구분하십시오. 스냅샷은 속도 한도가 훨씬 낮을 수 있습니다 (챕터 01).

## J. 링크 (공식 문서 · 확인일 2026-12-19)

| 주제 | 주소 |
|---|---|
| Model Studio 문서 홈 | https://www.alibabacloud.com/help/en/model-studio/ |
| 주소(Base URL)와 리전 | https://www.alibabacloud.com/help/en/model-studio/base-url · https://www.alibabacloud.com/help/en/model-studio/regions/ |
| 무료 쿼터 (신규 사용자) | https://www.alibabacloud.com/help/en/model-studio/new-free-quota |
| 가격 | https://www.alibabacloud.com/help/en/model-studio/model-pricing |
| 결제 통화 변경 | https://www.alibabacloud.com/help/en/user-center/modify-payment-currency |
| 사고 모드 | https://www.alibabacloud.com/help/en/model-studio/deep-thinking |
| 함수 호출 | https://www.alibabacloud.com/help/en/model-studio/qwen-function-calling |
| 구조화 출력 | https://www.alibabacloud.com/help/en/model-studio/qwen-structured-output |
| 임베딩 | https://www.alibabacloud.com/help/en/model-studio/text-embedding-synchronous-api |
| 리랭크 | https://www.alibabacloud.com/help/en/model-studio/rerank |
| 계정 관리 | https://www.alibabacloud.com/help/en/account/ |
| LangChain / LangGraph 문서 | https://docs.langchain.com |
| 국가법령정보센터 (개인정보 보호법) | https://www.law.go.kr/ |

더 자세한 출처와 확인 과정은 저장소의 `research/` 폴더(`R1`~`R3`)에 있습니다. 링크는 바뀔 수 있습니다.

## K. 코드 색인과 검증 현황

이 문서 맨 아래의 **코드 색인**에 모든 코드 파일이 챕터·배지·줄 수와 함께 정리되어 있습니다. **검증 현황** 상자에는 마지막 빌드 시점의 오프라인 테스트 통과 개수가 표시됩니다. 두 값이 이 문서를 읽는 시점의 저장소와 다르면 문서를 다시 빌드하십시오 (방법은 저장소의 `build/README.md`, Graphviz 와 `markdown-it-py`·`pygments` 가 필요합니다).

## 정리

- 막히면 **D. 증상별 색인** → 해당 챕터, 오류 코드면 **C**, 모델이 사라졌으면 **I**.
- 환경변수는 **A**, 모델 선택은 **B**, 함정 요약은 **E**.
- 이 표들의 값은 2026-12-19 기준입니다. 모델·가격은 쓰기 전에 다시 확인하십시오.

## 직접 해보기

1. **D 표**에서 지금까지 겪은 증상 하나를 골라, 연결된 챕터의 해결 코드가 테스트로 재현되는지 찾아 실행해 보십시오.
2. 환경변수 `QWEN_CHAT_MODEL=qwen-plus` 로 바꾸고 `python -m pytest -q labs` 를 돌려 보십시오. 어떤 테스트가 모델 이름에 의존하고, 어떤 것은 의존하지 않는지 정리해 보십시오.
3. **F 표**의 import 를 파이썬 셸에서 직접 실행해 보고, 설치한 버전에서 실패하는 줄이 있는지 확인하십시오.
