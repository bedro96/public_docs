# R3 · Qwen × LangChain/LangGraph 함정 모음 (증상 → 원인 → 해결)

> 작성일 2026-12-19 · 대상: `langchain 1.7.0`, `langchain-core 1.9.5`, `langchain-openai 1.8.11`, `openai 3.74.1`, `langchain-qwq 0.4.0`, `langgraph 1.3.5`, `langchain-community 0.4.2`, `dashscope 2.1.7`
>
> **라이브 검증은 하나도 없다.** Alibaba API 키가 없어 DashScope 실서버를 호출한 적이 없다. 증거 라벨: `mock` = 로컬 가짜 서버/`httpx.MockTransport` 로 **실제 요청 본문·예외**를 확인, `signature` = 설치된 소스/시그니처 읽기, `doc` = Alibaba·LangChain 공식 문서(2026-12-19 조회)에 근거(실행 안 함), `unverified` = 확인 못 함. 함께 보면 좋은 문서: `R3_langchain_qwen.md`(통합 매트릭스), `R3_langgraph_api.md`(API 치트시트).

## 0. 한눈에 보기

| # | 함정 | 해결 한 줄 | 근거 |
|---|---|---|---|
| 1 | `ChatOpenAI(enable_thinking=True)` → `TypeError` | `extra_body={"enable_thinking":True,"thinking_budget":N}` | `mock` |
| 2 | `ChatOpenAI` 는 `reasoning_content` 를 버린다 | `ChatQwen` 사용 | `mock` |
| 3 | `ChatOpenAI` 스트리밍에 usage 가 없다 | `stream_usage=True` | `mock` |
| 4 | 사고 모델은 스트리밍 전용인 경우가 있다 | `ChatQwen` + 사고 on, 아니면 `enable_thinking=False` | `mock`+`doc` |
| 5 | `ChatQwen.with_structured_output()` 이 인스턴스를 바꾼다 | 구조화 출력은 별도 인스턴스 | `mock` |
| 6 | 사고 모드 + 강제 `tool_choice` 오류 | `tool_choice="auto"` 또는 사고 끔 | `mock`(요청)+`doc`(오류) |
| 7 | `ChatOpenAI.with_structured_output` 기본이 `json_schema` | `method="function_calling"` 명시 | `mock` |
| 8 | `create_agent(response_format=…)` 가 `tool_choice:"required"` 를 보낸다 | `bind_tools` 오버라이드 서브클래스 또는 `ChatQwen` | `mock` |
| **9** | **`reasoning_content` 가 다음 턴 히스토리에 다시 안 실린다** | **`_get_request_payload` 오버라이드 + `preserve_thinking`** | `mock`+`doc` |
| 10 | `ChatQwQ` 기본 모델 `qwq-plus` 폐기, `__version__` 불일치 | `model=` 항상 명시 | `signature`+`doc` |
| 11 | `ChatQwen` 기본 리전은 싱가포르, 키는 리전 전용 | `base_url`/`DASHSCOPE_API_BASE` 명시 | `signature`+`mock` |
| 12 | `OpenAIEmbeddings` 토큰 ID 전송(400) / 배치 1000(400) | `check_embedding_ctx_length=False`, `chunk_size=10` | `mock`+`doc` |
| 13 | `DashScopeEmbeddings` 배치 표/전역 키 | 랩에서는 쓰지 않는다 | `signature`+`mock` |
| 14 | `DashScopeRerank` 가 `gte-rerank` 로 강제 | 직접 만든 `QwenReranker` | `mock` |
| 15 | 경로가 다르다: `compatible-mode` vs `compatible-api` | 리랭크 전용 base URL 분리 | `doc`+`mock` |
| 16 | `ChatTongyi` 스트림 퇴화·필드 부재·community sunset | 비교용으로만 | `mock`+`signature` |
| 17 | 도구 인자 JSON 오류 | 비스트림=`invalid_tool_calls`, 스트림=부분 파싱 → 검증/재시도 | `mock` |
| 18 | `init_chat_model` 에 qwen provider 가 없다 | `ChatQwen` 직접 생성 | `mock`+`signature` |
| 19 | 에이전트 도구 예외가 `invoke` 밖으로 전파 | `@wrap_tool_call` / `ToolErrorMiddleware` | `mock` |
| 20 | `GenericFakeChatModel` 은 `bind_tools` 불가 | 직접 만든 `ScriptedChatModel` | `mock` |
| 21 | `langchain.retrievers` 사라짐 | `compress_documents` 직접 호출 | `mock` |
| 22 | 한국어 분할/토큰 근사 | 글자 수 기준 + 문장 정규식 구분자 | `mock` |
| 23 | 가짜 서버/테스트 인프라 주의점 | "dashscope" 경로, `Connection: close`, `-W default` | `mock` |

---

## 1. `ChatOpenAI` 에 `enable_thinking` 을 직접 넘기면 `TypeError`

- **증상**: `ChatOpenAI(model="qwen3.6-plus", enable_thinking=True)` → 요청 시 `TypeError: Completions.create() got an unexpected keyword argument 'enable_thinking'`.
- **원인**: `enable_thinking` 은 OpenAI 스펙에 없는 Alibaba 확장 필드다. `ChatOpenAI` 의 알 수 없는 생성자 인자는 `model_kwargs` 로 들어가 `client.create(**kwargs)` 로 전달되어 SDK 가 거부한다.
- **해결**: 본문 최상위로 병합되는 `extra_body` 를 쓴다(요청 본문 확인: `"enable_thinking":true,"thinking_budget":512` 가 최상위에 존재).

```python
from langchain_openai import ChatOpenAI
llm = ChatOpenAI(model="qwen3.6-plus", api_key=KEY, base_url=BASE,
                 extra_body={"enable_thinking": True, "thinking_budget": 512})
```

- 호출 단위로 바꾸려면 `llm.invoke(msgs, extra_body={...})`. `ChatQwen` 은 `enable_thinking=`/`thinking_budget=` 가 정식 생성자 필드다. 증거: `mock`.

## 2. `ChatOpenAI` 는 `reasoning_content` 를 버린다

- **증상**: 사고 모델 응답에서 `reasoning_content` 가 보이지 않는다. `AIMessage.additional_kwargs` 에 `refusal` 만 있다(invoke·stream 모두).
- **원인**: `langchain-openai` 의 응답 파서는 OpenAI 가 정의한 필드만 옮기고, DashScope/DeepSeek 계열의 `message.reasoning_content`/`delta.reasoning_content` 는 처리하지 않는다.
- **해결**: 사고 과정을 화면에 보여야 하는 모든 곳에서 `ChatQwen` 을 쓴다. `additional_kwargs["reasoning_content"]` 에 채워지고 `message.content_blocks` 는 `[{"type":"reasoning","reasoning":…},{"type":"text","text":…}]` 로 정규화한다. 증거: `mock`.
- 대안(권장하지 않음): `ChatOpenAI` 서브클래스에서 `_create_chat_result`/`_convert_chunk_to_generation_chunk` 를 직접 오버라이드해야 한다. 유지보수 비용이 크다.

## 3. `ChatOpenAI` 스트리밍에서 usage 가 비어 있다

- **증상**: 커스텀 `base_url` 로 `.stream()` 하면 `usage_metadata` 가 없다.
- **원인**: `stream_usage` 기본값이 OpenAI 공식 엔드포인트에서만 켜진다(`stream_options` 를 보내지 않는다).
- **해결**: `ChatOpenAI(..., stream_usage=True)` → 요청에 `stream_options:{"include_usage":true}` 가 나가고, 마지막 청크(`choices: []`)에서 `usage_metadata` 가 채워진다. `ChatQwen` 은 기본으로 `include_usage` 를 보낸다. 증거: `mock`.

## 4. 사고(thinking) 모델과 "스트리밍 전용" 제약

- **증상**: 오픈소스 계열(`qwen3-32b`, `qwen3.5-27b`, `qwen3.5-122b-a10b` 등)을 비스트리밍으로 부르면 400 `parameter.enable_thinking must be set to false for non-streaming calls`(`doc` 문구, 가짜 서버가 같은 문구로 재현, `mock`). 하이브리드 모델이 사고를 켠 채 비스트림으로 호출되어도 같은 오류가 난다.
- **원인**: `ChatQwen` 은 `"dashscope" in api_base` **이고** `_is_thinking_model()` 일 때만 내부적으로 스트리밍으로 호출한다. 판정은 모델 이름이 `qwen3` 로 시작하고 `\d+b` 패턴을 포함하며 `enable_thinking is not False` 이거나, 그 외 모델은 `enable_thinking is True` 일 때다. `enable_thinking` 을 설정하지 않은 하이브리드 모델(`qwen3.6-plus` 등)은 비스트림 호출이 된다.
- **해결**:
  1. 사고를 쓰는 호출은 `ChatQwen(..., enable_thinking=True)` — 요청에 `stream:true` 가 나간다(`mock`: `create_agent` 도구 루프의 모든 요청이 `stream:true`, `stream_options.include_usage`, `enable_thinking:true`).
  2. 사고가 필요 없으면 `enable_thinking=False` 를 **명시**한다(서버 기본이 모델 세대별로 다르다: 2026-12 문서 기준 `qwen3.5` 이후 하이브리드는 ON, `qwen-plus`/`qwen-flash` 는 OFF).
  3. 사고 on/off 와 상관없이 항상 모델명을 명시한다. 정규식에 안 걸리는 스트림 전용 모델 이름은 `unverified`.
- 로컬 테스트 서버의 URL 에 `dashscope` 가 없으면 내부 스트리밍이 꺼진다(→ #23).

## 5. `ChatQwen.with_structured_output()` 이 인스턴스를 변경한다

- **증상**: 구조화 출력을 한 번 만든 뒤 같은 `llm` 으로 일반 호출하면 사고가 꺼져 있다.
- **원인**: 모델 이름에 `"thinking"` 이 없으면 `with_structured_output` 이 `self.enable_thinking = False` 로 **자기 자신을 수정**한다(함수 호출 강제 `tool_choice` 가 사고와 충돌하기 때문). `mock` 확인.
- **해결**: 구조화 출력용 인스턴스를 따로 만든다.

```python
chat = ChatQwen(model="qwen3.6-plus", enable_thinking=True, **conn)        # 사고용
struct = ChatQwen(model="qwen3.6-plus", enable_thinking=False, **conn)     # 구조화 출력 전용
review_llm = struct.with_structured_output(Review, method="function_calling")
```

## 6. 사고 모드에서 강제/`required` `tool_choice` 는 오류

- **증상**(`doc`): `The tool_choice parameter does not support being set to required or object in thinking mode`.
- **원인**: `ChatOpenAI.with_structured_output(method="function_calling")` 은 `parallel_tool_calls:false` 와 객체형 `tool_choice={"type":"function","function":{"name":"Review"}}` 를 보낸다(`mock` 으로 요청 확인). 사고 켜진 Qwen 에서는 서버가 거부한다(서버 응답은 `doc` 근거, 미실행).
- **해결** (요청 수준 `mock` 확인):
  1. `with_structured_output(Review, method="function_calling", tool_choice="auto")` → `tool_choice:"auto"` 전송.
  2. `bind_tools([Review], tool_choice="auto") | PydanticToolsParser(tools=[Review], first_tool_only=True)`.
  3. 구조화 출력 전용 모델만 `extra_body={"enable_thinking": False}`. (`ChatQwen` 은 5번 항목대로 스스로 이렇게 한다.)

## 7. `with_structured_output` 의 기본 method 가 클래스마다 다르다

| 클래스 | 기본 `method` |
|---|---|
| `ChatOpenAI` | `json_schema` (`response_format:{"type":"json_schema","json_schema":{"strict":true,…}}`) |
| `BaseChatOpenAI` 일반 | `function_calling` |
| `ChatQwen` | `function_calling` (`json_schema` 는 `json_mode` 로 치환) |
| `ChatQwQ` | `function_calling` 강제 |

- **증상**: `ChatOpenAI` + Qwen 에서 `with_structured_output(Review)` 가 400 (`doc`: `json_schema` 는 qwen4-max, qwen3.7/3.8 plus·flash·max, deepseek-v4* 같은 일부 모델만 지원).
- **해결**: 항상 `method="function_calling"` 을 **명시**한다(Qwen 에서 가장 넓게 동작). `json_mode` 는 프롬프트에 단어 "json" 이 없으면 400(`doc`)이며, `ChatQwen` 의 `json_mode` 는 시스템 프롬프트를 주입하는데 문구에 오타("responds withJSON")가 있다(`mock`). `include_raw=True` 로 `parsing_error` 를 받아 재시도 로직에 쓴다.

## 8. `create_agent(response_format=Schema)` + `ChatOpenAI` → `tool_choice:"required"`

- **증상**: `create_agent(ChatOpenAI(...), [], response_format=ToolStrategy(Review))` 요청에 `tool_choice:"required"` 가 나간다. Qwen 은 `required` 를 지원하지 않는다(`doc`).
- **원인**: 팩토리가 구조화 출력 도구를 강제하려고 `tool_choice="any"` 로 `bind_tools` 를 호출하고, `ChatOpenAI` 가 이를 `"required"` 로 변환한다. `wrap_model_call` 에서 `request.tool_choice` 를 덮어쓰는 방법은 **효과가 없다**(`factory.py` 가 이후에 다시 덮어쓴다, `mock` 확인).
- **해결 A** (`ChatOpenAI` 를 꼭 써야 할 때, `mock` 으로 `tool_choice:"auto"` 전송 확인):

```python
class QwenChatOpenAI(ChatOpenAI):
    def bind_tools(self, tools, *, tool_choice=None, **kw):
        if tool_choice in ("any", "required"):
            tool_choice = "auto"          # DashScope Qwen: "required" 미지원
        return super().bind_tools(tools, tool_choice=tool_choice, **kw)
```

- **해결 B**: `ChatQwen` 을 쓴다. 스스로 `auto` 로 낮춘다(`ChatQwen + ToolStrategy` 요청: `tool_choice:"auto"`, `tools:["Review"]`, `mock`).
- 주의: `ProviderStrategy`(=`response_format={"type":"json_schema",…,"strict":false}`)는 `json_schema` 지원 모델에서만 쓴다. 미지원 가짜 서버에서는 `StructuredOutputValidationError`(`mock`). 모델이 도구 호출 대신 자연어로 답하면 `ToolStrategy` 도 이 오류가 날 수 있으므로 `handle_errors` 를 확인한다.

## 9. `reasoning_content` 가 멀티턴 히스토리에 다시 실리지 않는다

- **증상**: 사고 + 함수 호출 루프의 두 번째 요청에서 assistant 메시지의 키가 `content/role/tool_calls` 뿐이다(`ChatOpenAI`, `ChatQwen` 모두, `mock`). Alibaba 문서(`doc`, QwenCloud thinking 가이드)는 사고 + 도구 호출의 다중 턴에서 `reasoning_content` 를 되돌려 보내라고 하며, 생략하면 정확도가 떨어진다고 한다.
- **원인**: LangChain 의 메시지→OpenAI 딕셔너리 변환이 `reasoning_content` 를 알지 못한다.
- **해결** (`mock` 확인: 두 번째 요청의 assistant 메시지에 `reasoning_content` 와 최상위 `preserve_thinking:true` 가 나감):

```python
from langchain_core.messages import AIMessage
from langchain_qwq import ChatQwen

class EchoReasoningQwen(ChatQwen):
    def _get_request_payload(self, input_, *, stop=None, **kwargs):
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        src = self._convert_input(input_).to_messages()
        for raw, msg in zip(payload["messages"], src):
            if isinstance(msg, AIMessage) and msg.additional_kwargs.get("reasoning_content"):
                raw["reasoning_content"] = msg.additional_kwargs["reasoning_content"]
        return payload

llm = EchoReasoningQwen(model="qwen3.6-plus", enable_thinking=True,
                        extra_body={"preserve_thinking": True}, **conn)
```

- `preserve_thinking` 은 Qwen3.6/3.7/3.8·kimi 계열에서 `extra_body` 로 제어하고, `qwen4-max` 는 기본 true(`doc`). 해당 모델이 아니면 필드를 빼도 된다. `zip` 은 시스템 메시지 포함 순서가 같다는 전제로 동작했다(`mock`); 비정상 히스토리(메시지 병합 등)에서는 인덱스가 어긋날 수 있으니 `id` 로 매칭하는 편이 더 안전하다(`unverified`).
- 서버가 실제로 이 필드를 받아 정확도를 높이는지는 `unverified`.

## 10. `ChatQwQ` 기본 모델과 버전 문자열

- `ChatQwQ` 의 기본 `model="qwq-plus"` 는 2026-10-10 에 폐기되었다(`doc`). `ChatQwen` 의 기본은 `qwen3-32b`. **항상 `model=` 을 명시**한다.
- `langchain_qwq.__version__` 은 `"1.0.0"` 인데 설치된 패키지(`pip freeze`)는 `0.4.0` 이다. 버전 판정은 `pip`/`importlib.metadata` 로 한다(`signature`).

## 11. `ChatQwen` 의 기본 리전과 키

- **증상**: 키 없이 기본 `base_url` 로 `ChatQwen(model=…)` → `ValidationError`. 키가 있어도 리전이 다르면 `401 InvalidApiKey`(`doc`: Alibaba API 키는 리전 전용).
- **원인**: 기본 base 가 싱가포르 `https://dashscope-intl.aliyuncs.com/compatible-mode/v1`. 서울/베이징/미국 등은 별도 도메인이다.
- **해결**: `base_url=`(또는 `DASHSCOPE_API_BASE`)와 키를 같은 리전으로 맞춘다. 랩의 `qwenlab` 설정 모듈이 한곳에서 읽도록 한다. `ChatQwen` 내부 스트리밍 판정이 URL 에 "dashscope" 가 들어가는지 보므로 (#4) 프록시 도메인을 쓰면 사고 모델 호출이 비스트림이 될 수 있다.

## 12. `OpenAIEmbeddings` + DashScope: 토큰 ID 와 배치 한도

- **증상 1**: 기본 설정에서 `embed_documents` → 400 `InternalError.Algo.InvalidParameter: Value error, contents is neither str nor list of str.: input.contents`(공개 이슈에서 보고된 실제 메시지; 가짜 서버가 토큰 ID 리스트를 같은 문구로 거부하도록 재현, `mock`).
- **원인 1**: `check_embedding_ctx_length=True`(기본)이면 `tiktoken` 으로 토큰화한 **정수 ID 리스트**를 보낸다. DashScope 는 문자열만 받는다.
- **증상 2**: `check_embedding_ctx_length=False` 로 바꾸면 400 `batch size ... not larger than 10`.
- **원인 2**: 기본 `chunk_size=1000`(OpenAI 한도 2048 가정). DashScope 는 `text-embedding-v3/v4` 에서 요청당 10행, `qwen3.7-text-embedding` 20행(`doc`).
- **해결**:

```python
from langchain_openai import OpenAIEmbeddings
emb = OpenAIEmbeddings(model="text-embedding-v4", api_key=KEY, base_url=BASE,
                       check_embedding_ctx_length=False, chunk_size=10, dimensions=1024)
```

  23개 입력 → 10/10/3 세 번 요청 확인(`mock`). `encoding_format:"base64"` 가 항상 전송되고 `dimensions` 는 지정할 때만 나간다. `embed_query` 는 문자열 1개짜리 리스트를 보낸다. 서버가 호환 모드에서 `base64` 를 받아들이는지와 배치 한도를 호환 엔드포인트가 실제로 강제하는지는 `unverified`.
- 행당 입력 한도(v4: 8192 토큰)를 넘기지 않도록 청크를 자른다(#22). 에러가 나면 청크 길이부터 줄인다.
- 벡터 저장소 차원과 `dimensions` 가 일치해야 한다(`InMemoryStore` 의 `index["dims"]` 도 동일).

## 13. `DashScopeEmbeddings` (community) 주의점

- 내부 `BATCH_SIZE = {v1:25, v2:25, v3:10, v4:10}`, 표에 없는 모델은 25. → `qwen3.7-text-embedding`(한도 20)·미래 모델에서 400 (`mock`).
- 생성 시 **전역** `dashscope.api_key` 를 설정하는 부작용이 있어 키가 다른 두 클라이언트가 충돌한다. `dimension`/`text_type` 인자가 없다. 유지보수 중단(community sunset)이므로 랩 본문은 `OpenAIEmbeddings`, 이쪽은 비교용으로만.

## 14. `DashScopeRerank` 는 `qwen3-rerank` 를 쓸 수 없다

- **증상**: `DashScopeRerank(model="qwen3-rerank")` 인데 요청 본문이 `"model":"gte-rerank"`(`mock`).
- **원인**: 클래스 내부에서 모델을 고정한다. 경로도 네이티브 `/api/v1/services/rerank/text-rerank/text-rerank`.
- **해결**: 호환 경로 `POST {domain}/compatible-api/v1/reranks` 로 직접 호출하는 얇은 `QwenReranker`(`R3_langchain_qwen.md` §5 의 코드, `BaseDocumentCompressor` 하위, `httpx.Client` 주입 가능). 요청 본문 `{"model":"qwen3-rerank","query":…,"documents":[…],"top_n":2}`, 응답 `results[{index, relevance_score}]` 를 `mock` 으로 확인했다.
- 요청당 최대 500문서·120,000 토큰, 한도를 넘으면 자르지 않고 400, `top_n` 미지정 시 전체 반환(`doc`). 호환 경로는 `qwen3-rerank` 만 지원(`gte-rerank-v2`, `qwen3-vl-rerank` 는 `model_not_supported`, `doc`).

## 15. 채팅/임베딩 경로 ≠ 리랭크 경로

- 채팅·임베딩: `{domain}/compatible-mode/v1/chat/completions`, `/embeddings`.
- 리랭크: `{domain}/compatible-api/v1/reranks` (**`mode` 가 아니라 `api`**). base URL 을 하나만 설정해 두고 `/reranks` 를 붙이면 404. 설정에 `rerank_base_url` 을 따로 둔다. 레거시 공용 도메인에서 `compatible-api` 가 열려 있는지는 `unverified`.

## 16. `ChatTongyi` (langchain-community) 의 함정

모두 `mock`/`signature` 로 확인했다. 랩 본문에서는 쓰지 않고 "왜 안 쓰는가"의 근거로만 쓴다.

- `.stream()`/`.astream()` 이 **한 번의 비스트림 호출로 퇴화**한다: 생성자에 `streaming=True` 를 주지 않으면 langchain-core 1.9.5 의 `_streaming_disabled` 가 스트림을 끈다.
- `base_url`/`temperature` 필드가 없다(`model_kwargs` 로 전달). `top_p=0.8` 이 항상 전송된다.
- `usage_metadata` 가 `None` 이다. 토큰 수는 `response_metadata["token_usage"]` 에 있다.
- `with_structured_output(method=…)` → `ValueError`. 시스템 메시지가 첫 번째가 아니면 `ValueError`. 메시지 변환이 손실적이다.
- 네이티브 `dashscope` SDK 경로는 `qwen3.5` 이후 모델에서 실패할 가능성이 있다(`doc`, `unverified`).
- `langchain-community` 레포는 2026-06-19 아카이브(sunset)되었다.

## 17. 도구 호출 인자 JSON 오류

- 비스트림: 깨진 인자(`{"city": "서울"` 등)는 예외 없이 `AIMessage.invalid_tool_calls` 에 들어가고 `tool_calls` 는 비어 있다(`ChatOpenAI`, `ChatQwen` 비스트림, `mock`).
- 스트림 집계: 부분 JSON 을 **관대하게 파싱**하므로 닫히지 않은 `{"city": "서울"` 도 유효한 호출로 합쳐진다(`ChatOpenAI` 스트림, `ChatQwen` 사고 스트림, `mock`). 누락된 필수 인자는 도구 실행 시점에 `ValidationError` 로 드러난다.
- `ChatQwQ` 는 인자 조각을 버퍼링하고 `json_repair` 로 복구한다.
- **해결**: ① `invalid_tool_calls` 가 있으면 한 번 재시도하거나 "인자 JSON 이 잘못됨"이라는 `ToolMessage` 를 돌려준다. ② 도구 입력은 pydantic 스키마로 검증한다. ③ 에이전트에서는 도구 오류를 `ToolMessage(status="error")` 로 바꿔(#19) 모델이 스스로 복구하게 한다. 실서버에서 어떤 모델이 얼마나 자주 깨진 JSON 을 내는지는 `unverified`.

## 18. `init_chat_model` 에는 Qwen provider 가 없다

- `init_chat_model("qwen3.6-plus")` → `ValueError: Unable to infer model provider`. 지원 provider 목록에 `qwen/dashscope/alibaba/tongyi` 가 없다(`signature`).
- `init_chat_model("qwen3.6-plus", model_provider="openai", base_url=…, api_key=…)` 는 동작하지만 **`ChatOpenAI` 를 돌려주므로** #1~#3, #7~#9 의 제약을 그대로 받는다(`mock`). 
- `init_embeddings("text-embedding-v4", provider="openai", base_url=…, check_embedding_ctx_length=False, chunk_size=10)` 는 동작한다(`mock`).
- **해결**: 랩은 `qwenlab` 의 팩토리 함수에서 `ChatQwen` 을 직접 만든다. 공식 Alibaba 전용 LangChain 패키지는 PyPI 에 없다(`langchain-alibaba` 는 빈 스텁).

## 19. 에이전트에서 도구 예외가 `invoke` 밖으로 전파된다

- **증상**: 도구가 `ValueError` 를 던지면 `create_agent(...).invoke()` 가 그대로 예외로 끝난다.
- **원인/잘못된 시도**: `@tool(handle_tool_error=True)` 는 `TypeError`(해당 인자를 받지 않는다). `tool.handle_tool_error = True` 로 속성을 설정해도 `create_agent` 에서는 전파된다(`mock`).
- **해결** (`mock` 확인: `ToolMessage.status == "error"`, 모델이 복구 응답을 이어서 생성):

```python
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage

@wrap_tool_call
def tool_errors(request, handler):
    try:
        return handler(request)
    except Exception as exc:
        return ToolMessage(content=f"도구 오류: {type(exc).__name__}: {exc}",
                           tool_call_id=request.tool_call["id"], status="error")

agent = create_agent(llm, tools, middleware=[tool_errors])
# 또는 ToolErrorMiddleware(lambda exc, req: f"{type(exc).__name__}: {exc}")
```

- `ToolErrorMiddleware` 는 `on_error`/`aon_error` 가 필요하고, 콜백이 `None` 을 돌려주면 예외를 그대로 전파한다.

## 20. 테스트용 가짜 모델은 `bind_tools` 가 안 된다

- `GenericFakeChatModel`, `FakeMessagesListChatModel` 에 `bind_tools` 를 호출하면 `NotImplementedError` → `create_agent(fake, tools=[…])` 불가(`mock`).
- **해결**: `bind_tools` 가 자기 자신을 돌려주고 미리 정한 `AIMessage` 를 차례로 내놓는 `ScriptedChatModel`(`R3_langgraph_api.md` §0)을 쓴다. 도구 호출은 `AIMessage(content="", tool_calls=[{"name":…,"args":…,"id":…}])` 로 만든다. `_stream` 을 구현하지 않으면 `stream_mode="messages"` 가 토큰 단위로 나오지 않는다.

## 21. `langchain.retrievers` 가 없다

- `from langchain.retrievers import ContextualCompressionRetriever` → `ModuleNotFoundError`(langchain 1.x, `mock`). `langchain_classic.retrievers` 에는 남아 있지만 `langchain-classic` 은 `langchain-community` 의존으로만 설치된다.
- **해결**: 벡터 검색(`vectorstore.similarity_search(q, k=20)`) → `QwenReranker.compress_documents(docs, q)` 로 직접 이어 붙인다. 그래프 노드 두 개로 만들면 교육용으로도 더 명확하다.

## 22. 한국어 텍스트 분할과 토큰 근사

- 한국어는 조사·어미가 붙어 같은 글자 수라도 토큰이 많다. `tiktoken cl100k_base` 로 744자 한국어 문단이 649 토큰(≈0.87 토큰/글자)이었다. Qwen 토크나이저는 다르므로 근사일 뿐이다(`mock`). → **글자 수 기준** 분할(`chunk_size` 는 글자 수)로 한도에 여유를 둔다(예: 임베딩 행당 8192 토큰 한도에는 300~800자면 충분).
- 기본 구분자(`["\n\n","\n"," ",""]`)는 문장 경계를 모른다. 리터럴 구분자 `"다. "` 를 `keep_separator` 기본값(`True` = 구분자를 **다음** 청크 앞에 붙임)과 같이 쓰면 청크가 `"다. 임베딩 …"` 처럼 **구두점으로 시작**한다(테스트에서 8개 중 7개가 그랬다).
- **해결** (문장 끝 구두점 뒤에서 자르고 구두점을 앞 청크에 유지; 1884자 → 8청크, 모두 `.!?` 로 끝남, 양끝 공백 없음, `mock`):

```python
from langchain_text_splitters import RecursiveCharacterTextSplitter
splitter = RecursiveCharacterTextSplitter(
    chunk_size=300, chunk_overlap=50,
    is_separator_regex=True, keep_separator="end",
    separators=[r"\n\n", r"\n", r"[.!?](?=\s)", r"\s", ""],
)
```

- 함정: `is_separator_regex=True` 와 `keep_separator=False` 를 함께 쓰면 청크를 다시 합칠 때 정규식 **원문 문자열**이 텍스트에 섞여 들어간다(`"…안전합니다.(?<=[.!?])\s+네, …"` 가 청크에 나타났다, `mock`). 정규식 구분자는 `keep_separator="end"`(또는 `"start"`)와 함께 쓴다. 구분자를 정규식으로 해석시키려면 `is_separator_regex=True` 가 필요하다(없으면 `re.escape` 되어 리터럴 취급).
- `RecursiveCharacterTextSplitter.from_tiktoken_encoder(...)` 도 동작하지만 Qwen 토큰과 같지 않다.

## 23. 가짜 서버/테스트 인프라 주의점

- **"dashscope" 경로**: `ChatQwen` 의 내부 스트리밍 판정은 `api_base` 에 `dashscope` 가 들어 있는지를 본다. 로컬 가짜 서버는 `http://127.0.0.1:PORT/dashscope/compatible-mode/v1` 처럼 만든다(`mock`: 이름이 `localhost` 이면 비스트림 호출이 나갔다).
- **`httpx.MockTransport` 주입**: `ChatOpenAI`/`ChatQwen`/`OpenAIEmbeddings` 모두 `http_client=httpx.Client(transport=httpx.MockTransport(handler))` 와 `http_async_client=httpx.AsyncClient(transport=…)` 로 네트워크 없이 테스트된다(`mock`). SSE 는 `httpx.Response(200, headers={"content-type":"text/event-stream"}, content=b"data: …\n\n…data: [DONE]\n\n")`.
- **실제 TCP 가짜 SSE 서버**는 `Connection: close` 를 보내야 클라이언트가 스트림 끝을 인식한다.
- **경고 가시성**: `LangGraphDeprecationWarning` 은 `__main__` 밖에서 기본적으로 숨겨진다. `python -W default` 또는 `pytest -W default` 로 확인한다.
- `openai 3.74.1` 은 `httpx` 가 아니라 별도 패키지 `httpx2`(>=2.12)에 의존한다. 그래도 `httpx 0.29.0` 의 `httpx.Client(transport=httpx.MockTransport(...))` 주입은 동작했다(`mock`, `out_i.txt`). `requirements.txt` 에 `httpx` 도 핀해 둔 이유다.
- 체크포인터 SQLite 파일은 작업 디렉터리에 생기므로 테스트는 `":memory:"`/`tmp_path` 를 쓰고 `.gitignore` 에 `*.sqlite` 를 둔다.

## 24. 기타 짧은 메모

- `create_react_agent`(`langgraph.prebuilt`)는 `LangGraphDeprecatedSinceV10` 경고와 함께 아직 동작한다(노드 이름 `agent`/`tools`). 새 코드는 `langchain.agents.create_agent`(노드 `model`/`tools`). `langgraph.prebuilt.AgentState` 는 `ImportError` → `langchain.agents.AgentState`. `MessageGraph` 는 deprecated.
- `Send` 로 병렬 노드가 쓰는 상태 키에 리듀서가 없으면 `InvalidUpdateError`(`mock`). `Command` 를 돌려주는 노드는 `add_node(..., destinations=("b",))` 가 없으면 `draw_mermaid()` 에 간선이 빠진다(`mock`). 조건부 간선도 경로 매핑 없이는 목적지가 그림에 안 나온다.
- `interrupt` 는 재개 시 해당 **노드를 처음부터 다시 실행**한다. 앞쪽 부수효과는 멱등으로 만든다. 서브그래프 안의 `interrupt` 도 부모 체크포인터로 재개된다(`mock`).
- `ToolRuntime` 파라미터는 모델이 보는 도구 스키마에서 자동 제외된다(`['fact']` 만 노출, `mock`).
- `InMemoryStore(index={"dims":…,"embed":…})` 의 `dims` 가 실제 임베딩 차원과 다르면 검색이 실패한다.
- `langmem 0.0.30` 은 설치본 venv 에 없고 `langchain-anthropic`/`anthropic` 을 끌고 온다. 필수가 아니므로 `InMemoryStore` + 도구 2개로 대체 가능(`R3_langgraph_api.md` §D).

## 25. 확인하지 못한 것 (`unverified`)

1. DashScope 실서버의 모든 동작(키가 없어 호출 0회). 가짜 서버의 응답 형태는 공식 문서·공개 이슈를 근거로 흉내 낸 것이다.
2. 호환 모드 `/embeddings` 가 `encoding_format:"base64"` 를 받는지, 배치 한도(10/20)를 실제로 강제하는지.
3. 모델별 `json_schema`/`tool_choice`(강제·`required`) 지원 여부와 사고 모드에서의 실제 오류 문구. 이 문서의 오류 문구는 `doc` 인용이다.
4. `reasoning_content` 되돌려 보내기(#9)가 서버 쪽 정확도에 주는 효과, `preserve_thinking` 의 실제 수용 여부.
5. `ChatTongyi`(네이티브 SDK)의 `qwen3.5+` 동작, 리랭크 문서당 토큰 한도와 레거시 도메인의 `compatible-api` 가용성.
6. `ChatQwen` 이 정규식(`\d+b`)에 안 걸리는 스트림 전용 모델명에서 비스트림 호출을 하는 경우.
7. `langmem` 의 LLM 기반 `create_memory_store_manager`/`create_memory_manager`(가짜 모델로 실행하지 않음).
