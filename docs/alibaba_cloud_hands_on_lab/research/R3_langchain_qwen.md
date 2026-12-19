# R3 · LangChain × Qwen 연동 증거 노트

- 작성일(확인일): **2026-12-19** · 환경: Python 3.12.3, `~/.venvs/qwen-lab`
- 설치 버전: `langchain 1.7.0` · `langchain-core 1.9.5` · `langchain-openai 1.8.11` · `openai 3.74.1` · `langchain-qwq 0.4.0` · `langchain-community 0.4.2` · `dashscope 2.1.7` · `langgraph 1.3.5`
- **라이브 검증은 하나도 없다.** Alibaba API 키가 없어 DashScope 실서버를 호출한 적이 없다. 아래 "mock"은 전부 로컬 가짜 HTTP 서버(`fake_dashscope.py`, 스크래치) 또는 `httpx.MockTransport`로 얻은 **실제 요청 본문/경로/헤더**이고, 서버 응답은 Alibaba 공식 문서(2026-12-19 조회)와 공개 이슈를 근거로 흉내 낸 것이다.
- 근거 표기: `mock` = 가짜 서버/MockTransport에서 실행해 확인 · `signature` = 설치된 소스·시그니처만 확인 · `doc` = Alibaba 문서 기준(실행 불가) · `unverified` = 확인 못 함.

---

## 1. 권장안 (qwenlab 모듈이 따를 것)

**채팅·사고(thinking)는 `langchain_qwq.ChatQwen`, 임베딩은 `OpenAIEmbeddings`(`check_embedding_ctx_length=False`, `chunk_size=10`), 리랭크는 직접 만든 얇은 httpx 클라이언트(`qwen3-rerank`)를 쓴다.** `ChatQwen`은 `reasoning_content`를 `AIMessage.additional_kwargs["reasoning_content"]`(invoke·stream 모두)로 노출하는 유일한 경로이고, `enable_thinking`/`thinking_budget`가 생성자 필드이며, 스트리밍에서도 `usage_metadata`가 채워지고, 사고 모델은 내부적으로 스트리밍 호출을 한다. `ChatOpenAI`는 `reasoning_content`를 **버린다**. `ChatTongyi`/`DashScopeEmbeddings`/`DashScopeRerank`(langchain-community)는 커뮤니티 레포가 2026-06 아카이브(sunset)되었고, `DashScopeRerank`는 모델을 `gte-rerank`로 강제하므로 랩에서는 비교용으로만 언급한다. `init_chat_model`에는 qwen/dashscope provider가 **없다**. 공식 Alibaba 전용 LangChain 패키지는 PyPI에 **없다**(`langchain-alibaba`는 빈 스텁).

```python
# --- 채팅 / 사고 ---------------------------------------------------------------
from langchain_qwq import ChatQwen

BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"  # 리전별로 교체 (문자열에 "dashscope" 포함 필수: 아래 §3-b)
chat = ChatQwen(model="qwen3.6-plus", api_key=KEY, base_url=BASE_URL,
                temperature=0.3, enable_thinking=False, max_retries=2, timeout=60)      # 일반 대화: 사고 끔을 '명시'
think = ChatQwen(model="qwen3.6-plus", api_key=KEY, base_url=BASE_URL,
                 enable_thinking=True, thinking_budget=1024)                            # 사고: reasoning_content 가 additional_kwargs 에
# 구조화 출력은 '별도 인스턴스'로 (with_structured_output 이 인스턴스의 enable_thinking 을 False 로 바꿔 버린다)
extractor = ChatQwen(model="qwen3.6-plus", api_key=KEY, base_url=BASE_URL, enable_thinking=False) \
    .with_structured_output(Schema, method="function_calling")

# --- 임베딩 --------------------------------------------------------------------
from langchain_openai import OpenAIEmbeddings
emb = OpenAIEmbeddings(model="text-embedding-v4", api_key=KEY, base_url=BASE_URL,
                       dimensions=1024, check_embedding_ctx_length=False, chunk_size=10)  # qwen3.7-text-embedding 은 chunk_size=20

# --- 리랭크 (직접 HTTP, §5 의 QwenReranker) -------------------------------------
# POST {도메인}/compatible-api/v1/reranks   ← compatible-MODE 가 아니라 compatible-API
RERANK_BASE_URL = "https://dashscope-intl.aliyuncs.com/compatible-api/v1"
```

보조 규칙
- 모델 이름은 항상 명시한다. `ChatQwen` 기본값은 `qwen3-32b`, `ChatQwQ` 기본값 `qwq-plus`는 2026-10-10 폐기.
- 사고 on/off는 항상 명시한다. 2026-12 문서 기준 `qwen3.5` 이후 하이브리드 모델은 서버 기본이 **사고 ON**, `qwen-plus`/`qwen-flash`는 기본 **OFF**.
- `ChatOpenAI`는 대체 경로: `ChatOpenAI(model=..., api_key=..., base_url=..., extra_body={"enable_thinking": False}, stream_usage=True, use_responses_api=False)`.
- 가짜 전송 계층(테스트): `ChatQwen`/`ChatOpenAI`/`OpenAIEmbeddings` 모두 `http_client=httpx.Client(transport=httpx.MockTransport(handler))`, `http_async_client=httpx.AsyncClient(...)`를 받는다(`mock`, §7).

---

## 2. 통합 매트릭스

### 2-1. 패키지 / 클래스

| | (a) ChatOpenAI + 호환 모드 | (b) ChatQwen / ChatQwQ | (c) ChatTongyi (+ dashscope SDK) | (d) 공식 Alibaba 패키지 | (e) init_chat_model |
|---|---|---|---|---|---|
| 패키지 | `langchain-openai 1.8.11` (+`openai 3.74.1`) | `langchain-qwq 0.4.0` (커뮤니티, 2026-10-27) | `langchain-community 0.4.2` + `dashscope 2.1.7` | **없음**. `langchain-alibaba 0.1.1`은 `__init__.py`만 있는 빈 스텁, `langchain-dashscope 0.1.8`은 2024-07 이후 방치 | `langchain 1.7.0` |
| 클래스 경로 | `langchain_openai.ChatOpenAI` | `langchain_qwq.ChatQwen`, `langchain_qwq.ChatQwQ` (둘 다 `BaseChatOpenAI` 하위) | `langchain_community.chat_models.ChatTongyi` | – | `langchain.chat_models.init_chat_model` |
| 전송 | HTTPS, `{base_url}/chat/completions` | 동일(호환 모드) | DashScope 네이티브 `/api/v1/services/aigc/...` (SDK, 동기) | – | 내부적으로 `ChatOpenAI` |
| 키 | `api_key=` | `api_key=` 또는 env `DASHSCOPE_API_KEY` | `dashscope_api_key=`(별칭 `api_key`) 또는 env | – | 대상 클래스에 위임 |
| 리전/URL | `base_url=` (필수) | `base_url=`(= `api_base` 별칭) 또는 env `DASHSCOPE_API_BASE`; **기본은 싱가포르 intl** | `base_url` 필드 **없음**. `dashscope.base_http_api_url` 전역 또는 env `DASHSCOPE_BASE_URL` | – | `base_url=` 전달 |
| 유지보수 | 활발 | 커뮤니티 1인 유지, 활발 | **sunset**(레포 2026-06-19 아카이브, import 시 DeprecationWarning) | – | 활발 |

### 2-2. 기능별 동작 (전부 `mock`)

| 기능 | (a) ChatOpenAI | (b) ChatQwen | (b') ChatQwQ | (c) ChatTongyi |
|---|---|---|---|---|
| invoke | ✅ | ✅ | ✅ | ✅ |
| stream | ✅ (usage 는 `stream_usage=True` 필요) | ✅ usage 포함 | ✅ 항상 내부 스트리밍 | ⚠️ `streaming=True` 를 생성자에 주지 않으면 `.stream()` 이 **한 덩어리 비스트리밍 호출**로 퇴화 |
| async | ✅ | ✅ | ✅ | ⚠️ SDK 가 동기라 executor 로 감쌈 |
| bind_tools | ✅ | ✅ (`parallel_tool_calls=True` 기본) | ✅ | ✅ (스트림 집계도 OK) |
| tool_choice | `"auto"`/이름 OK, `"required"`/`"any"` 는 `"required"` 로 전송 → Qwen 문서상 **미지원**(`doc`) | `"required"`/`"any"` → **`"auto"` 로 강등**, 이름 지정은 강제 객체 | 강제 안 함 | SDK 경로, 해당 없음 |
| with_structured_output 기본 `method` | **`json_schema`** (`ChatOpenAI` 오버라이드; 부모 `BaseChatOpenAI` 는 `function_calling`) | `function_calling` | `function_calling` 로 **강제**(다른 값 무시) | `method=` 인자 자체가 `ValueError` (function calling 고정) |
| function_calling | ✅, 단 **강제 `tool_choice`** 전송 | ✅ 강제 `tool_choice` + `enable_thinking:false` 로 인스턴스 변경 | ✅ (강제 tool_choice 안 보냄) | ✅ |
| json_mode | ✅ `response_format: json_object` | ✅ + 시스템 프롬프트 주입 | 무시(function_calling) | ❌ |
| json_schema | `response_format: json_schema` + `strict:true` 전송. 미지원 모델은 비-JSON 반환(`doc`) | **json_mode 로 치환** | 무시 | ❌ |
| thinking 파라미터 | `extra_body={"enable_thinking":..,"thinking_budget":..}` **만** 가능. 직접 kwarg 는 `TypeError` | 생성자 필드 `enable_thinking`, `thinking_budget` (+`extra_body`) | `extra_body={"enable_thinking": True}` 필수 | `model_kwargs={"enable_thinking": True}` |
| reasoning_content 위치 | ❌ **버려짐**(`additional_kwargs` 에 `refusal` 만) | ✅ `additional_kwargs["reasoning_content"]` (invoke/stream/집계) | ✅ 동일 | ✅ `additional_kwargs`, 단 tool_calls 가 없을 때만 |
| usage_metadata | ✅ invoke / ❌ stream(`stream_usage=True` 시 ✅). reasoning 토큰은 `output_token_details.reasoning` | ✅ invoke·stream 모두 | ✅ | ❌ `None`. 대신 `response_metadata["token_usage"]` |
| vision | ✅ `image_url` 블록, v1 `{"type":"image","url":..}` 블록도 변환 | ✅ 동일(vl 모델 필요) | 동일 | ✅ 네이티브 `[{"image":url},{"text":..}]`, OpenAI 형식은 변환 안 됨 |
| temperature | ✅ | ✅ | ✅ | ❌ 필드 없음 → `model_kwargs`. `top_p=0.8` 이 **항상** 전송 |
| 잘못된 tool 인자 JSON | 비스트림: `invalid_tool_calls`. 스트림: 부분 JSON 자동 보정 | 비스트림: `invalid_tool_calls`. 스트림(사고 모델): 보정 | 버퍼링 + `json_repair` 로 복구 | – |

### 2-3. `init_chat_model` (e)

- `_BUILTIN_PROVIDERS` 에 qwen/dashscope/alibaba/tongyi 가 **없다** (`signature` + `mock`): `model_provider="qwen"|"alibaba"|"dashscope"|"tongyi"` 는 `ValueError: Unsupported provider`. provider 없이 `init_chat_model("qwen3.6-plus")` 는 `Unable to infer model provider`.
- 되는 형태: `init_chat_model("qwen3.6-plus", model_provider="openai", base_url=..., api_key=..., extra_body={"enable_thinking": False})` 또는 `"openai:qwen3.6-plus"` → 결과는 `ChatOpenAI` (그래서 `reasoning_content` 를 잃는다). 요청 본문 `{"model":"qwen3.6-plus","enable_thinking":false,...}`, 경로 `/compatible-mode/v1/chat/completions` (`mock`).
- `init_embeddings("text-embedding-v4", provider="openai", base_url=..., check_embedding_ctx_length=False, chunk_size=10)` → `OpenAIEmbeddings` (`mock`, 12개 입력 → 배치 `[10, 2]`).
- 결론: 랩은 `init_chat_model` 을 쓰지 않고 `ChatQwen` 을 직접 만든다.

---

## 3. 방법별 상세와 실제 요청 (`mock`)

### 3-a. `ChatOpenAI` → DashScope 호환 모드

- 요청: `POST {base_url}/chat/completions`, 헤더 `Authorization: Bearer ***`, `user-agent: OpenAI/Python 3.74.1`.
- 일반 호출 본문: `{"model":"qwen-plus","stream":false,"messages":[{"content":"안녕","role":"user"}],"temperature":0.2}`.
- `extra_body={"enable_thinking": True, "thinking_budget": 512}` 는 본문 **최상위**에 병합된다. `ChatOpenAI(enable_thinking=True)` 는 `TypeError: Completions.create() got an unexpected keyword argument`.
- 응답의 `reasoning_content` 는 invoke·stream 모두 **사라진다**. `response_metadata.model_provider == "openai"`.
- 스트리밍 usage: 커스텀 `base_url` 에서는 `stream_usage` 가 꺼져 있어 usage 가 없다. `stream_usage=True` 를 주면 `stream_options.include_usage=true` 가 전송되고 마지막 청크(`choices: []`)에서 `usage_metadata` 가 채워진다.
- `with_structured_output(Review)` 기본값은 **json_schema** 라서 `response_format={"type":"json_schema","json_schema":{"strict":true,...}}` 가 나간다. 이 방식은 문서상 일부 모델(qwen4-max, qwen3.7/3.8 plus·flash·max, deepseek-v4*)만 지원하므로 `method="function_calling"` 을 **명시**한다.
- `function_calling` 은 `parallel_tool_calls:false` 와 **강제** `tool_choice={"type":"function","function":{"name":"Review"}}` 를 보낸다. 문서상 사고 모드에서 강제/`required` tool_choice 는 오류(`doc`: "The tool_choice parameter does not support being set to required or object in thinking mode"). 우회 3가지(요청 수준 `mock`): ① `with_structured_output(Review, method="function_calling", tool_choice="auto")` → `tool_choice:"auto"`, ② `bind_tools([Review], tool_choice="auto") | PydanticToolsParser(tools=[Review], first_tool_only=True)`, ③ 구조화 출력용 모델만 `extra_body={"enable_thinking": False}`.
- `json_mode` 는 `response_format={"type":"json_object"}` 이고 **프롬프트에 "json" 이라는 단어가 없으면 400**(`doc`, 가짜 서버가 재현).
- 호환 모드는 Responses API 로 라우팅되지 않는다(`base_url` 지정 시 `/chat/completions`). 그래도 `use_responses_api=False` 를 명시.
- `temperature`, `max_tokens`, `seed`, `model_kwargs` 는 그대로 본문에 들어간다.
- 비전: `{"type":"image_url","image_url":{"url":...}}` 와 v1 콘텐츠 블록 `{"type":"image","url":...}` 모두 `image_url` 로 변환.

### 3-b. `langchain_qwq.ChatQwen` / `ChatQwQ`

- `from langchain_qwq import ChatQwen, ChatQwQ`. 둘 다 `BaseChatOpenAI` 하위라서 호환 모드 경로/헤더는 (a)와 같다. 요청 예(`enable_thinking=True, thinking_budget=256`): `{"model":"qwen3.6-plus","stream":true,"messages":[...],"stream_options":{"include_usage":true},"enable_thinking":true,"thinking_budget":256}`.
- 기본 base URL 은 `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`(싱가포르). 키가 없고 기본 base 이면 `ValidationError: If using default api base, DASHSCOPE_API_KEY must be set`. **키는 리전 전용**이라 베이징/홍콩/미국/워크스페이스 키는 `base_url` 을 반드시 맞춘다.
- `AIMessage.additional_kwargs["reasoning_content"]` 에 사고 텍스트가 들어가고(invoke·stream 청크별·집계), `response_metadata.model_provider == "dashscope"`. 스트림 마지막 청크에 `usage_metadata`(`output_token_details.reasoning` 포함). 비동기도 동작.
- **내부 스트리밍 규칙(`signature` + `mock`)**: `ChatQwen.invoke` 는 `"dashscope" in api_base` **그리고** `_is_thinking_model()` 일 때만 `stream:true` 로 보낸다.
  - 이름에 `\d+b`(예: `qwen3-32b`, `qwen3.5-27b`)가 있으면 `qwen3` 로 시작·`instruct` 미포함·`enable_thinking is not False` 일 때 True.
  - 그 외 이름(예: `qwen3.6-plus`)은 `enable_thinking is True` 일 때만 True. 즉 `enable_thinking` 을 안 주면 비스트림으로 간다(상용 모델은 비스트림 사고도 가능하므로 대체로 문제 없음, 오픈소스 스트림 전용 모델은 실패 가능).
  - `localhost` 같은 커스텀 URL 에는 "dashscope" 가 없어 내부 스트리밍이 꺼진다. 테스트 서버 경로는 `/dashscope/compatible-mode/v1` 처럼 만든다.
- `bind_tools`: `parallel_tool_calls=True` 기본, `"required"`/`"any"` → `"auto"`, 이름 지정은 `{"type":"function","function":{"name":...}}`. `bind_tools` 는 `enable_thinking` 을 바꾸지 않는다.
- **`with_structured_output()` 이 인스턴스를 변경한다**(모델 이름에 "thinking" 이 없을 때 `enable_thinking=False` 로 설정, `mock` 확인). 공유 인스턴스가 사고를 잃으므로 구조화 출력은 별도 인스턴스에서 호출한다. `function_calling` 은 강제 tool_choice + `enable_thinking:false`; `json_mode` 는 `response_format:json_object` + 시스템 프롬프트(오타 "responds withJSON"); `json_schema` 는 json_mode 로 치환; `include_raw=True` 지원(`raw/parsed/parsing_error`).
- `ChatQwQ`: 항상 스트리밍, `extra_body={"enable_thinking": True}` 필요, 도구 인자를 버퍼링해 `json_repair` 로 복구, `with_structured_output` 은 항상 function_calling(강제 tool_choice 없음).
- 비전: `HumanMessage(content_blocks=[{"type":"image","url":...},{"type":"text","text":...}])` → `image_url` 로 변환. `qwen3-vl-plus` 같은 vl 모델 필요.
- `langchain_qwq.middleware.DashScopeContextCacheMiddleware` 가 있다(컨텍스트 캐시, `signature`). `__version__` 문자열은 "1.0.0" 이지만 패키지 버전은 0.4.0.
- 의존성: `langchain>=1.0.5`, `langchain-openai>=1.1.14`, `langgraph>=1.1.5`, `json-repair 0.53.x`.

### 3-c. `ChatTongyi` (+ `dashscope` SDK)

- 경로 `/api/v1/services/aigc/text-generation/generation`, 모델명에 `vl` 이 있으면 `/services/aigc/multimodal-generation/generation`. 본문 `{"model":"qwen-plus","parameters":{"top_p":0.8,"result_format":"message"},"input":{"messages":[...]}}`. 스트리밍은 `Accept: text/event-stream` + `X-DashScope-SSE: enable` + `parameters.incremental_output:true`(도구가 없을 때만).
- `top_p=0.8` 이 항상 붙고, `temperature`/`enable_thinking` 은 `model_kwargs` 로만. 리전은 `dashscope.base_http_api_url`.
- **`.stream()` 퇴화(`mock`)**: langchain-core 1.9.5 의 `_streaming_disabled` 때문에 `streaming=True` 를 생성자에 주지 않으면 `.stream()`/`.astream()` 이 비스트림 호출 1번 → 청크 1개.
- usage 는 `response_metadata["token_usage"]`(`input_tokens/output_tokens/total_tokens`)에만 있고 `usage_metadata` 는 `None`.
- `with_structured_output(Review)` 는 되지만 `method=` 를 주면 `ValueError: Received unsupported arguments`. 시스템 메시지가 첫 번째가 아니면 `ValueError`. 메시지 변환이 손실적.
- 문서상 Qwen3.5 이후 계열은 멀티모달 인터페이스를 쓰고 `Generation` 예제가 `url error` 를 내므로 최신 모델에서 실패할 가능성이 크다(`doc`, `unverified`).

### 3-d. 공식 Alibaba 패키지 (PyPI 조사)

- `langchain-alibaba 0.1.1`: 빈 스텁. `langchain-dashscope 0.1.8`: 2024-07, 방치. `langchain-qwq`만이 LangChain 문서(docs.langchain.com Alibaba Cloud provider, chat integrations 표)에 올라 있는 Qwen 전용 패키지이며 커뮤니티가 유지한다.

---

## 4. 임베딩 (`mock`)

| | `OpenAIEmbeddings` 기본 | `OpenAIEmbeddings(check_embedding_ctx_length=False)` | `DashScopeEmbeddings` (community) |
|---|---|---|---|
| 경로 | `/compatible-mode/v1/embeddings` | 동일 | `/api/v1/services/embeddings/text-embedding/text-embedding` (본문 `input.texts` + `parameters.text_type`) |
| 입력 | **토큰 ID 배열** `[[31495,...],...]` → DashScope 400 `contents is neither str nor list of str` | 문자열 리스트 | 문자열 리스트 |
| 배치 | – | 기본 `chunk_size=1000` → 400 `batch size ... not larger than 10`. `chunk_size=10` 이면 23개 → 10/10/3 OK | 내부 `BATCH_SIZE` 표 `{v1:25,v2:25,v3:10,v4:10}`, 기본 25 → `qwen3.7-text-embedding`(한도 20)에서 400 |
| 차원 | `dimensions=` 지정 시에만 전송, `encoding_format:"base64"` 항상 전송 | 동일 | `dimension` 파라미터 없음 |
| 기타 | – | `embed_query` 는 문자열 1개짜리 리스트, `aembed_documents` OK | 전역 `dashscope.api_key` 를 설정하는 부작용, `text_type` 은 document 고정에 가깝다 |

- Alibaba 문서(`doc`): `text-embedding-v4` 차원 2048~64(기본 1024), 1요청 10행, 행당 8192 토큰. `qwen3.7-text-embedding` 차원 2560/2048/1536/1024(기본)/768/512/256, 1요청 20행, 행당 128k 토큰. 네이티브 파라미터는 `dimension`, `text_type`(document/query), `instruct`(query 일 때만 유효). 호환 모드의 `OpenAIEmbeddings` 로는 `text_type` 을 지정할 수 없다.
- 가짜 서버의 배치 제한(10/20)은 문서 기준 재현이며 실서버 호환 엔드포인트가 동일하게 강제하는지는 `unverified`.
- 권장 구성: §1 의 `OpenAIEmbeddings(...)`. 벡터 저장소는 `langchain_core.vectorstores.InMemoryVectorStore`(덤프/로드 `mock` 확인)가 의존성이 가장 적고, FAISS 는 `langchain_community.vectorstores.FAISS`(+`faiss-cpu`) 로 동작하지만 community 의존이다(`mock` 확인).

## 5. 리랭크

- `DashScopeRerank(model="qwen3-rerank")` 는 모델을 무시하고 본문에 `"model":"gte-rerank"` 를 넣는다(`mock`). 경로 `/api/v1/services/rerank/text-rerank/text-rerank`, 본문 `{"input":{"query","documents"},"parameters":{"return_documents":false,"top_n":2}}`, 점수는 `metadata["relevance_score"]`.
- `qwen3-rerank` 호출(문서 기준): OpenAI 호환 `POST {도메인}/compatible-api/v1/reranks`(**`compatible-api`**), 평면 본문 `{model, query, documents, top_n, instruct, return_documents}` → `{"results":[{"index","relevance_score","document?"}],"usage":{...}}`. 네이티브는 `POST /api/v1/services/rerank/text-rerank/text-rerank` 에 `{model, input, parameters}`. 호환 경로는 `qwen3-rerank` 만 지원(`gte-rerank-v2`, `qwen3-vl-rerank` 는 `model_not_supported`), 요청당 최대 500문서·120,000 토큰, 문서가 한도를 넘으면 잘라 주지 않고 400, `top_n` 미지정 시 전체 반환. 워크스페이스 도메인 예: `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-api/v1`.
- 권장 구현(`mock` 실행 확인: 요청 경로 `/compatible-api/v1/reranks`, 본문 `{"model":"qwen3-rerank","query":"서울 날씨","documents":[...],"top_n":2}`):

```python
from typing import Any, Optional, Sequence
import httpx
from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from pydantic import ConfigDict, Field

class QwenReranker(BaseDocumentCompressor):
    model_config = ConfigDict(arbitrary_types_allowed=True)
    api_key: str
    base_url: str                              # .../compatible-api/v1
    model: str = "qwen3-rerank"
    top_n: Optional[int] = 3
    instruct: Optional[str] = None
    timeout: float = 30.0
    http_client: Optional[httpx.Client] = Field(default=None, exclude=True)   # 테스트에서 MockTransport 주입

    def rerank(self, query: str, documents: Sequence[str]) -> list[tuple[int, float]]:
        body: dict[str, Any] = {"model": self.model, "query": query, "documents": list(documents)}
        if self.top_n is not None:
            body["top_n"] = self.top_n
        if self.instruct:
            body["instruct"] = self.instruct
        client = self.http_client or httpx.Client(timeout=self.timeout)
        r = client.post(f"{self.base_url.rstrip('/')}/reranks", json=body, headers={"Authorization": f"Bearer {self.api_key}"})
        r.raise_for_status()
        return [(x["index"], x["relevance_score"]) for x in r.json()["results"]]

    def compress_documents(self, documents: Sequence[Document], query: str, callbacks: Callbacks = None) -> Sequence[Document]:
        if not documents:
            return []
        return [Document(page_content=documents[i].page_content, metadata={**documents[i].metadata, "relevance_score": s})
                for i, s in self.rerank(query, [d.page_content for d in documents])]
```

- 주의: `langchain.retrievers.ContextualCompressionRetriever` 는 langchain 1.x 에서 **사라졌다**(`ModuleNotFoundError`). `langchain_classic.retrievers` 에 남아 있지만 `langchain-classic` 은 `langchain-community` 를 통해서만 설치된다. 랩에서는 "검색 → `reranker.compress_documents` 직접 호출"로 쓴다.
- 실서버의 문서당 토큰 한도(문서 페이지마다 값이 다름)와 레거시 도메인에서의 `compatible-api` 경로 가용성은 `unverified`.

## 6. reasoning_content 는 어디로 가는가 (요약)

| 경로 | invoke | stream | 비고 |
|---|---|---|---|
| `ChatOpenAI` | 없음 | 없음 | 커스텀 파서를 쓰거나 `ChatQwen` 으로 교체 |
| `ChatQwen`/`ChatQwQ` | `additional_kwargs["reasoning_content"]` | 청크별 `additional_kwargs["reasoning_content"]`(사고 구간 동안 `content == ""`) | 집계(`+`)하면 문자열이 이어 붙는다 |
| `ChatTongyi` | `additional_kwargs["reasoning_content"]` | 동일 | tool_calls 가 있는 턴에서는 안 채워짐 |

- 저장 위치는 `additional_kwargs` 이고 `content` 문자열은 순수 답변이다. 읽기 전용 속성 `message.content_blocks` 는 이를 `[{"type":"reasoning","reasoning":"생각 중"},{"type":"text","text":"안녕하세요"}]` 로 정규화해 보여 준다(invoke·스트림 집계 모두, `mock`). UI 코드는 어느 쪽을 써도 되지만 `additional_kwargs["reasoning_content"]` 가 가장 단순하다.
- 다음 요청의 히스토리로는 `ChatQwen` 도 `reasoning_content` 를 다시 **보내지 않는다**(`create_agent` 도구 루프 두 번째 요청에서 assistant 메시지 키가 `content/role/tool_calls` 뿐, `mock`). Alibaba 문서(`doc`)는 "사고 + 함수 호출의 다중 턴에서는 reasoning_content 를 되돌려 보내라, 생략하면 정확도가 떨어진다", Qwen3.6/3.7/3.8 계열은 `preserve_thinking`(`extra_body`)로 제어한다고 한다. 되돌려 보내는 서브클래스를 `mock` 으로 확인했다: R3_pitfalls.md #9.

## 7. 가짜 전송 계층 (오프라인 테스트용, `mock` 실행 확인)

```python
import json, httpx
from langchain_qwq import ChatQwen

def handler(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)                       # 요청 본문/경로를 여기서 검증
    chunks = [  # SSE: 사고 -> 본문 -> usage(choices=[]) -> [DONE]
        {"choices": [{"index": 0, "delta": {"role": "assistant", "content": "", "reasoning_content": ""}}]},
        {"choices": [{"index": 0, "delta": {"reasoning_content": "생각 중"}}]},
        {"choices": [{"index": 0, "delta": {"content": "안녕하세요"}}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5,
                                  "completion_tokens_details": {"reasoning_tokens": 1}}},
    ]
    base = {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": body["model"]}
    data = "".join(f"data: {json.dumps({**base, **c}, ensure_ascii=False)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx.Response(200, content=data.encode(), headers={"content-type": "text/event-stream"})

llm = ChatQwen(model="qwen3.6-plus", api_key="k", base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
               enable_thinking=True, http_client=httpx.Client(transport=httpx.MockTransport(handler)),
               http_async_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
m = llm.invoke("hi")
# m.content == "안녕하세요", m.additional_kwargs == {"reasoning_content": "생각 중"}, m.usage_metadata["output_token_details"] == {"reasoning": 1}
```

- `base_url` 에 "dashscope" 가 들어 있어야 `enable_thinking=True` 일 때 `stream:true` 로 나간다(핸들러가 `stream` 을 가정해도 됨). 비사고 호출은 `stream:false` + 일반 JSON 응답.
- 임베딩: `OpenAIEmbeddings(..., http_client=..., http_async_client=...)` 에서 `data=[{"object":"embedding","index":i,"embedding":[...]}]` 를 돌려주면 된다(23개 입력 → 요청 3번).
- `openai 3.74.1` 은 내부적으로 `httpx2` 를 쓰는데도 표준 `httpx.Client`/`AsyncClient` 주입을 받아들인다(`mock`).
- 실제 TCP 서버가 필요하면 SSE 응답에 `Connection: close` 를 붙인다(안 그러면 `http.server` 기반 가짜 서버에서 스트림이 끝나지 않는다).

## 8. 확인하지 못한 것 (`unverified`)

1. 모든 실서버 동작(라이브 호출 0회). 응답 형태는 공식 문서와 공개 이슈를 근거로 흉내 낸 것.
2. 호환 모드 임베딩의 실제 배치 한도(10/20) 강제 방식, `encoding_format: base64` 수용 여부.
3. 모델별 `json_schema`/`tool_choice`/강제 tool_choice+사고 조합의 실제 허용 여부(문서 기준만).
4. Qwen3.5+ 에서 `ChatTongyi`(네이티브 SDK) 실패 여부.
5. 리랭크 문서당 토큰 한도, 레거시 공유 도메인의 `/compatible-api/v1/reranks` 가용성.
6. 스트림 전용 오픈소스 모델 중 이름에 `\d+b` 가 없는 모델에서 `ChatQwen` 비스트림 호출 실패 여부(휴리스틱만 확인).
7. `langmem` 의 LLM 기반 기능(`create_memory_store_manager` 등)은 실행하지 않았다(R3_langgraph_api.md 참조).

## 9. 출처 (2026-12-19 조회)

- Alibaba Cloud Model Studio: Base URL https://www.alibabacloud.com/help/en/model-studio/base-url · 사고 모드 https://www.alibabacloud.com/help/en/model-studio/deep-thinking · Function calling https://www.alibabacloud.com/help/en/model-studio/qwen-function-calling · 구조화 출력 https://www.alibabacloud.com/help/en/model-studio/qwen-structured-output · 임베딩 https://www.alibabacloud.com/help/en/model-studio/text-embedding-synchronous-api · 리랭크 https://www.alibabacloud.com/help/en/model-studio/rerank
- QwenCloud 사고 가이드(`preserve_thinking`) https://docs.qwencloud.com/developer-guides/text-generation/thinking
- PyPI: `langchain-qwq`, `langchain-alibaba`, `langchain-dashscope`, `langchain-community`, `dashscope`, `langmem`
- LangChain 문서: Alibaba Cloud provider / chat integrations 페이지, langchain-community sunset(이슈 langchain-community #674)
- 설치된 소스: `langchain_qwq/{base,chat_models}.py`, `langchain_openai/chat_models/base.py`, `langchain_community/{chat_models/tongyi.py, embeddings/dashscope.py, document_compressors/dashscope_rerank.py}`, `langchain/chat_models/base.py`, `dashscope/`
