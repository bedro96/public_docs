---
title: "LangGraph 완전 정복 (Qwen 에이전트 편)"
subtitle: 상태·노드·엣지부터 ReAct 직접 만들기, 사고 모드 노드, 병렬 처리, 사람 승인, 체크포인트·시간 여행, 스트리밍, 신뢰성까지
minutes: 150
level: 고급
---

앞 장에서 LangChain 으로 Qwen 을 부르고(「Qwen 첫 호출: SDK부터 LangChain까지」) 체인·RAG·메모리를 만들었습니다. 체인은 "정해진 순서"에는 훌륭하지만, **상황에 따라 되돌아가고, 멈춰서 사람에게 묻고, 실패하면 재개해야 하는** 일에는 모양이 맞지 않습니다. 그 자리를 채우는 것이 LangGraph 입니다. 이 장은 LangGraph 를 "에이전트를 쉽게 만드는 도구"가 아니라 **상태를 가진 실행 엔진**으로 이해하는 데 집중합니다. 엔진을 이해하면 `create_agent` 같은 고수준 도구가 무엇을 숨기는지, 언제 직접 만들어야 하는지가 보입니다.

> [!NOTE] 이 장의 모든 코드는 가짜 모델로 검증했고, 실제 Qwen 은 호출하지 못했습니다
> 이 책을 쓰는 환경에는 Alibaba Cloud API 키가 없었습니다. 스크립트는 `DASHSCOPE_API_KEY` 가 있으면 실제 Qwen 을 부르고, 없으면 안내 문구만 출력하고 끝납니다(`[건너뜀 / skipped]`). 대신 **같은 그래프에 스크립트된 가짜 모델(`ScriptedChatModel`)과 가짜 서버(`FakeDashScope`)를 꽂아** 오프라인 테스트 51개로 검증했습니다. 그래서 이 장의 모든 코드 라벨은 `mock` 이고, `예시 출력` 은 **가짜 모델이 정해진 대로 말한 결과**입니다. 키 없이 각 절의 실행 명령을 그대로 실행하면 대부분 안내 문구만 나오고(모델을 부르지 않는 `02_state_design.py` 는 그대로 출력됩니다), 예시 출력은 테스트가 같은 `demo()` 함수에 가짜 모델을 꽂아 얻은 것입니다. 그래프의 흐름·상태·요청 본문은 실제로 검증했지만, 실제 Qwen 이 도구를 어떻게 고르고 얼마나 오래 걸리는지는 직접 확인하셔야 합니다. 이 장의 LangGraph 사실은 설치된 버전(langgraph 1.3.5, langgraph-prebuilt 1.2.0, langchain 1.7, langchain-qwq 0.4.0)의 소스와 실행으로 확인했습니다. (출처: 설치 패키지 소스·실행 · 확인일 2026-12-19)

## 이 장에서 배우는 것

1. 상태·노드·엣지·리듀서·슈퍼스텝·체크포인트라는 **여섯 개의 말**과 "hello graph"
2. 상태 설계: `TypedDict`/Pydantic, 리듀서, 입력·출력 스키마, 노드 전용(private) 상태
3. 조건부 엣지와 반복 — ReAct 에이전트를 **밑바닥부터** 만들고 `create_agent` 와 비교하기
4. 사고 모드 모델을 그래프에 넣는 법: 계획은 생각하게, 실행은 생각 없이
5. 병렬 처리: `Send` 맵-리듀스, 병렬 가지, 동시성·속도 제한 제어
6. 서브그래프: 상태를 공유하는 경우와 따로 두는 경우
7. 사람 개입(human-in-the-loop): `interrupt()` 와 `Command(resume=...)`
8. 영속성: 체크포인트, 장애 후 이어 하기, 시간 여행(재생·분기)
9. 스트리밍 모드 다섯 가지와 UI 가 고를 모드
10. 신뢰성: 재시도·캐시·타임아웃·오류 처리기·재귀 한도
11. 그래프 그리기(Mermaid, DOT)와 Functional API 맛보기

### 준비

```bash
cd docs/alibaba_cloud_hands_on_lab        # 이 실습서의 모든 명령은 이 폴더(랩 루트)에서 실행합니다
pip install -r labs/requirements.txt && pip install -e labs
export DASHSCOPE_API_KEY="sk-..."        # 선택: 없어도 테스트는 모두 돕니다
python -m pytest -q labs/tests/test_ch08_graphs.py labs/tests/test_ch08_flow.py labs/tests/test_ch08_runtime.py labs/tests/test_ch08_wire.py
```

## 1. 멘탈 모델: 상태가 흐르는 그래프

LangGraph 의 실행은 **"공유 상태 하나를 노드들이 차례로 고쳐 쓰는 것"** 입니다. 여섯 개념이 전부입니다.

| 개념 | 한 줄 설명 | 이 장에서 |
|---|---|---|
| 상태(state) | 노드들이 읽고 쓰는 공유 데이터. 키마다 스키마가 있습니다 | §2 |
| 노드(node) | 상태를 읽고 **바꿀 부분만** dict 로 돌려주는 함수 | 전 장 |
| 엣지(edge) | 다음에 실행할 노드. 고정 엣지와 조건부 엣지가 있습니다 | §3 |
| 리듀서(reducer) | 같은 키에 여러 노드가 쓸 때 **합치는 규칙**. 기본은 덮어쓰기 | §2, §5 |
| 슈퍼스텝(superstep) | 한 번에 실행되는 노드 묶음. 같은 슈퍼스텝의 노드는 병렬입니다 | §5 |
| 체크포인트(checkpoint) | 슈퍼스텝이 끝날 때마다 저장되는 상태 스냅샷 | §7, §8 |

```dot
%% alt: invoke 입력이 상태 v0 에서 노드 A, 노드 B·C 를 거치며 슈퍼스텝마다 체크포인트가 저장되고 출력이 되는 흐름
digraph model {
  rankdir=LR;
  node [shape=box, style=rounded];
  inp [label="invoke(입력)"];
  s0 [label="상태 v0"];
  n1 [label="노드 A\n(슈퍼스텝 1)"];
  s1 [label="상태 v1\n+ 체크포인트"];
  n2 [label="노드 B · C\n(슈퍼스텝 2, 병렬)"];
  s2 [label="상태 v2\n+ 체크포인트\n(리듀서가 B·C 의 쓰기를 합침)"];
  out [label="출력"];
  inp -> s0 -> n1 -> s1 -> n2 -> s2 -> out;
}
```

노드는 상태 전체를 돌려주지 않습니다. **바꿀 키만** 돌려주면 LangGraph 가 리듀서로 합쳐 새 상태를 만듭니다. 이 한 가지만 기억해도 이후 대부분의 동작이 설명됩니다. 가장 작은 예, Qwen 노드 하나와 후처리 노드 하나를 이은 그래프입니다.

{{code: labs/ch08_langgraph/01_hello_graph.py | status=mock | title=hello graph: StateGraph + Qwen 노드 + 그림}}

{{run: python labs/ch08_langgraph/01_hello_graph.py}}

`stream_mode="updates"` 는 슈퍼스텝마다 `{노드 이름: 그 노드가 돌려준 부분 상태}` 를 내보냅니다. 상태가 어떻게 자라는지 가장 잘 보이는 창이라, 디버깅할 때 먼저 켭니다.

{{output: 예시 출력 (스크립트된 가짜 모델의 답입니다 — 실제 Qwen 의 답이 아닙니다)
superstep: {'ask': {'answer': 'LangGraph 는 상태 기반 에이전트 그래프 프레임워크입니다.'}}
superstep: {'decorate': {'answer': '[답변] LangGraph 는 상태 기반 에이전트 그래프 프레임워크입니다.'}}
{'question': '상태(state)란 무엇인가요?', 'answer': '[답변] 상태는 노드가 읽고 쓰는 공유 데이터입니다.'}
}}

> [!TIP] `START` 와 `END` 는 노드가 아닙니다
> 가상의 시작·끝 지점일 뿐 상태를 바꾸지 않습니다. `compile()` 을 호출하면 그래프가 검증되어(연결되지 않은 노드, 존재하지 않는 목적지) 오류로 알려 줍니다. 컴파일된 그래프는 `Runnable` 이라 `invoke`/`stream`/`ainvoke`/`batch` 를 그대로 씁니다.

## 2. 상태 설계: 리듀서, 입출력 스키마, 노드 전용 상태

상태 설계가 그래프 품질의 절반입니다. 세 가지 도구를 한 스크립트에 모았습니다. 모델을 부르지 않으니 키 없이 그대로 실행됩니다.

- **리듀서**: `Annotated[타입, 함수]` 로 키마다 합치는 규칙을 정합니다. `MessagesState` 의 `messages` 는 `add_messages` 리듀서가 붙어 있어 **메시지를 덧붙이고, 같은 `id` 의 메시지는 교체**합니다. 직접 만든 `merge_facts`(딕셔너리 병합), `keep_unique`(중복 없는 리스트)는 병렬 노드 둘이 같은 키에 쓰는 경우를 안전하게 만듭니다.
- **입력·출력 스키마**: `StateGraph(Overall, input_schema=In, output_schema=Out)`. 호출자는 `In` 의 키만 넣을 수 있고 `Out` 의 키만 받습니다. 내부 작업용 키(`scratch`, `draft`)가 API 밖으로 새지 않습니다.
- **노드 전용 상태**: `add_node("c", c, input_schema=Scratch)` 로 노드가 **필요한 키만** 받게 합니다. 노드의 의존성이 시그니처에 드러나 테스트가 쉬워집니다.

{{code: labs/ch08_langgraph/02_state_design.py | status=mock | title=리듀서 · 입출력 스키마 · 노드 전용 상태 · Pydantic 상태}}

{{run: python labs/ch08_langgraph/02_state_design.py}}

{{output: 실제 실행 결과 (이 스크립트는 모델을 부르지 않아 가짜 값이 없습니다)
output keys: ['facts', 'messages', 'tags']
facts: {'city': '서울', 'weather': '맑음'} | tags: ['a', '공통', 'b']
last: 메모에는 'a 의 메모' 라고 적혀 있습니다.
{'title': '로그인 오류', 'priority': 5, 'notes': ['자동 분류됨']}
validation error: ValidationError
}}

출력에서 세 가지를 읽습니다. ① `a` 와 `b` 는 같은 슈퍼스텝에서 돌며 **둘 다 `facts` 에 썼지만** 리듀서가 병합해 두 키가 모두 남았습니다(리듀서가 없었다면 `InvalidUpdateError`). ② `tags` 의 `'공통'` 은 한 번만 남았습니다. ③ `scratch`·`draft` 는 출력에 없습니다.

Pydantic 상태는 **입력 검증**이 필요할 때 씁니다. 위 출력의 마지막 줄처럼 `priority=9` 로 부르면 `ValidationError` 가 납니다. 다만 직접 확인해 보니 **노드가 돌려주는 값은 검증되지 않습니다**(노드가 `{"priority": 9}` 를 돌려줘도 그대로 상태가 됩니다). 입력 경계의 검증으로만 믿으십시오. 성능이 중요하거나 상태가 크면 `TypedDict` 가 가볍습니다.

> [!WARNING] 리듀서가 없는 키에 병렬로 쓰면 오류입니다
> 같은 슈퍼스텝의 두 노드가 리듀서 없는 키에 쓰면 `InvalidUpdateError` 가 납니다. 어느 쪽이 이겨야 하는지 LangGraph 는 모르기 때문입니다. 오류를 "고치려고" 한 노드를 뒤로 미루면 병렬성이 사라지니, 먼저 **합치는 규칙이 있는지**를 묻습니다.

## 3. 조건부 엣지와 반복: ReAct 를 밑바닥부터

ReAct 에이전트는 "모델이 도구를 부르면 도구를 실행하고 모델로 돌아가고, 도구 호출이 없으면 끝낸다"는 **루프**입니다. 그래프로 보면 노드 둘과 조건부 엣지 하나입니다.

```dot
%% alt: ReAct 루프: model 노드가 도구 호출을 내면 tools 노드가 실행하고 다시 model 로 돌아가며, 호출이 없으면 끝나고 한도에 닿으면 give_up 으로 간다
digraph react {
  rankdir=LR;
  node [shape=box, style=rounded];
  start [label="START", shape=circle];
  model [label="model\nbind_tools 한 Qwen"];
  tools [label="tools\nToolNode\n(병렬 실행)"];
  giveup [label="give_up\n단계 한도 초과"];
  end [label="END", shape=circle];
  start -> model;
  model -> tools [label="tool_calls 있음\n& steps < 한도"];
  tools -> model [label="ToolMessage"];
  model -> giveup [label="한도 도달"];
  model -> end [label="tool_calls 없음\n= 최종 답"];
  giveup -> end;
}
```

{{code: labs/ch08_langgraph/03_react_from_scratch.py | status=mock | title=ReAct 에이전트 직접 만들기 (오류 피드백 · 단계 가드)}}

{{run: python labs/ch08_langgraph/03_react_from_scratch.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 서울·부산 도구 호출 두 개가 한 번에 나가는 병렬 호출 장면입니다)
human: 서울과 부산의 기온을 알려 주고 두 기온의 합도 계산해 주세요.
ai: get_temperature({'city': '서울'}), get_temperature({'city': '부산'})
tool[success] 서울 현재 기온은 3도입니다.
tool[success] 부산 현재 기온은 8도입니다.
ai: add({'a': 3, 'b': 8})
tool[success] 11.0
ai: 서울은 3도, 부산은 8도이며 합은 11입니다.
model calls: 3
}}

이 스크립트에서 눈여겨볼 곳은 네 곳입니다.

1. **병렬 도구 호출**: 한 `AIMessage` 에 `tool_calls` 가 둘이면 `ToolNode` 가 둘을 함께 실행하고 `ToolMessage` 둘을 돌려줍니다. Qwen 은 비사고 모드에서 `parallel_tool_calls` 를 켠 채로 부릅니다(§13 의 와이어 테스트가 요청 본문으로 확인합니다).
2. **도구 오류를 모델에게 돌려주기**: `ToolNode` 는 기본값이 **예외를 그대로 던집니다**. `handle_tool_errors=lambda e: ...` 를 주어야 예외가 `status="error"` 인 `ToolMessage` 로 바뀌어 모델이 "평양은 지원하지 않는 도시입니다"를 읽고 복구합니다. 테스트가 `평양` 요청으로 이 장면을 확인합니다.
3. **최대 반복 가드**: `steps` 를 상태에 두고 `route` 가 한도를 넘으면 `give_up` 으로 보냅니다. 여기서 **놓치기 쉬운 규칙**이 있습니다. 모델이 낸 `tool_calls` 마다 `ToolMessage` 가 하나씩 있어야 다음 요청이 유효합니다. 그래서 `give_up` 은 실행하지 않은 호출에도 "실행하지 않았습니다" 라는 `ToolMessage` 를 채워 넣습니다. 이것을 빼먹으면 API 가 "tool_calls 에 응답이 없다"며 요청을 거부합니다.
4. **`tools_condition`**: 마지막 메시지에 `tool_calls` 가 있으면 `"tools"`, 없으면 `END` 를 돌려주는 프리빌트 함수입니다. 한도 같은 조건을 더하려면 위처럼 감싸서 씁니다.

### 같은 에이전트를 `create_agent` 로

같은 일을 `langchain.agents.create_agent` 로 하면 위 40줄이 한 호출이 됩니다. 도구 오류 처리와 반복 한도는 **미들웨어**로 붙입니다.

{{code: labs/ch08_langgraph/04_create_agent.py | status=mock | title=create_agent + 미들웨어 (같은 에이전트)}}

{{run: python labs/ch08_langgraph/04_create_agent.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 03 과 같은 시나리오)
nodes: ['model', 'tools', 'ModelCallLimitMiddleware.before_model', 'ModelCallLimitMiddleware.after_model']
types: ['human', 'ai', 'tool', 'tool', 'ai', 'tool', 'ai']
answer: 서울은 3도, 부산은 8도이며 합은 11입니다.
}}

`create_agent` 가 돌려주는 것도 **같은 컴파일된 LangGraph 그래프**입니다. 노드 이름 `model`·`tools` 가 03 과 같은 것이 그 증거입니다. 두 가지는 직접 확인해 둔 함정입니다. ① `create_agent` 는 도구 예외를 **잡지 않고** 밖으로 던집니다(`wrap_tool_call` 미들웨어로 `ToolMessage` 로 바꿔야 합니다). ② `ModelCallLimitMiddleware(run_limit=3, exit_behavior="end")` 는 한도에서 예외 대신 "Model call limits exceeded" 메시지를 남기고 **정상 종료**합니다. 예외를 원하면 `exit_behavior="error"` 입니다.

| 상황 | 고르는 것 |
|---|---|
| 도구 몇 개를 쓰는 표준 에이전트 | `create_agent` — 코드가 적고 미들웨어(요약, 승인, 한도)가 이미 있습니다 |
| 에이전트가 **큰 그래프의 한 노드**일 때 | `create_agent` 를 노드로 넣습니다 (§6, 챕터 09 의 작업자들) |
| 도구 실행 전후에 **다른 노드**(검증, 사람 승인, 병렬 분기)를 끼워야 할 때 | 직접 만듭니다 — 엣지를 마음대로 그을 수 있습니다 |
| 라우팅이 모델 출력이 아니라 **상태의 다른 값**으로 정해질 때 | 직접 만듭니다 |
| 단계마다 모델을 바꾸는 설계(계획은 max, 실행은 flash) | 직접 만들거나, 단계별 `create_agent` 를 연결합니다 (§4) |

> [!TIP] 먼저 `create_agent` 로 시작하고, 필요가 생기면 03 처럼 풀어 쓰십시오
> 직접 만든 그래프가 정답이 아닙니다. 풀어 쓰는 비용은 유지보수입니다. 반대로 고수준 도구가 숨기는 것(오류 처리, 반복 한도)을 **모르면** 운영에서 조용히 문제가 됩니다. 03 을 한 번 직접 만들어 보는 이유입니다.

## 4. 사고 모드 모델을 그래프에 넣기

사고 모드(`enable_thinking`)를 그래프에 넣을 때 부딪치는 문제는 세 가지입니다.

1. **생각이 대화 기록에 섞이는 것.** 사고 모드 응답은 `reasoning_content` 를 `AIMessage.additional_kwargs` 에 담고 있습니다. 이것을 `messages` 에 그대로 쌓아 두면 체크포인트와 상태가 불어나고, 화면·로그로 새기 쉽습니다. 그래서 생각이 필요하면 상태의 **별도 키**(`reasoning_log`)에 따로 보관하고 메시지에서는 `strip_reasoning` 으로 뺍니다.
   - **`ChatQwen` 은 `reasoning_content` 를 다음 요청에 자동으로 다시 보내지 않습니다.** 이 환경에서 와이어로 확인했습니다. 기록 속 assistant 메시지가 `additional_kwargs` 에 생각을 가지고 있어도 요청 본문에는 `role`/`content`(와 `tool_calls`)만 나갑니다. 즉 위 분리는 "생각 토큰이 자동으로 입력 비용이 되는 것"을 막으려는 것이 아니라, 상태를 깨끗하게 두려는 설계입니다.
   - 반대로 **생각을 다음 턴에 되돌려 보내려면 직접 해야 합니다.** 공식 문서는 사고 + 도구 호출의 다중 턴에서 `reasoning_content` 를 되돌려 보내라고 설명합니다(출처: 공식 문서). 그러려면 요청 페이로드를 만드는 메서드를 오버라이드해 assistant 메시지에 `reasoning_content` 를 실어야 하고(`research/R3_pitfalls.md` #9), 그렇게 되돌린 생각은 **입력 토큰으로 과금**됩니다. 이 랩은 이 보존을 하지 않습니다. 서버가 이 필드를 받아 정확도를 높이는지는 이 환경에서 **확인되지 않았습니다**.
2. **도구 선택 강제가 깨지는 것.** 공식 문서는 사고 모드에서 **강제/객체 `tool_choice` 를 지원하지 않는다**고 설명합니다. 그리고 `ChatQwen` 은 `tool_choice="required"` 를 **조용히 `auto` 로 낮춥니다** (이 환경에서 와이어로 확인). 즉 "반드시 도구를 부르게" 만든 줄 알았는데 모델이 안 부를 수 있습니다. 구조화 출력은 내부적으로 도구 호출을 강제하므로 같은 문제에 걸립니다. (출처: 공식 문서 · 확인일 2026-12-19. 서버가 실제로 돌려주는 오류 코드는 이 환경에서 **확인되지 않음**)
3. **스트리밍 요청.** `ChatQwen` 은 사고 모드에서 요청 본문에 `stream: true` 를 실어 보냅니다(와이어 테스트로 확인). 그래프 안에서 `invoke` 만 써도 동작하지만, 서버에는 스트림으로 가고 응답은 모아서 돌려받습니다.

해법은 **역할을 쪼개는 것**입니다. "생각하는 노드"는 도구를 쓰지 않고 계획만 세웁니다. "행동하는 노드"는 사고를 끄고 계획에 따라 도구를 부릅니다. "형식 노드"는 사고를 끈 별도 모델로 구조화 출력을 만듭니다.

```dot
%% alt: 계획 노드는 사고 모드로 계획만 세우고, 행동 노드는 사고 없이 도구를 호출하며, 도구 호출이 끝나면 형식 노드가 구조화 출력을 만드는 흐름
digraph think {
  rankdir=LR;
  node [shape=box, style=rounded];
  plan [label="plan\nqwen4-max\n사고 ON · 도구 없음"];
  act [label="act\nqwen3.8-flash\n사고 OFF · tool_choice=auto"];
  tools [label="tools"];
  fmt [label="format_quote\n사고 OFF · 구조화 출력"];
  log [label="reasoning_log\n(상태의 별도 키)", shape=note];
  plan -> act [label="plan 텍스트"];
  plan -> log [style=dashed, label="생각 보관"];
  act -> tools [label="tool_calls"];
  tools -> act;
  act -> fmt [label="도구 호출 없음"];
}
```

{{code: labs/ch08_langgraph/05_thinking_nodes.py | status=mock | title=계획은 생각하게, 실행은 생각 없이 (reasoning 분리)}}

{{run: python labs/ch08_langgraph/05_thinking_nodes.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 생각 문장은 테스트용으로 적은 것입니다)
plan: 1) 노트북·모니터 단가 조회 2) 수량 곱셈 3) 합산
reasoning stored separately: ['사용자가 두 품목의 견적을 원한다. ']
reasoning inside messages: False
quote: {'lines': ['노트북 3대 4,350,000원', '모니터 2대 640,000원'], 'total_krw': 4990000}
}}

`strip_reasoning` 이 행동 노드의 응답에서 `reasoning_content` 를 걷어 냅니다. 사고 모드를 켠 채 꼭 이어 가야 하는 경우(모델이 이전 생각을 이어받게 하는 `preserve_thinking`)는 위에서 말한 **명시적 보존**이고, **이전 생각이 입력 토큰으로 다시 청구됩니다**. 자동으로 일어나는 일이 아니므로, 쓰려면 페이로드 오버라이드까지 직접 넣어야 합니다. (출처: 공식 문서 · 확인일 2026-12-19)

> [!COST] 사고 토큰은 출력 단가로 청구됩니다
> 계획 노드에 `qwen4-max`(입력 $1.5 / 출력 $4.5, 100만 토큰당)를 쓰고 생각이 900토큰이면 그 노드만 출력 $0.00405 입니다. 같은 900토큰을 `qwen3.8-flash`(출력 $0.47)로 만들면 $0.000423 로 약 10배 쌉니다. "한 번만 깊게 생각하는" 노드에만 비싼 모델을 쓰고, 도구를 부르는 반복 구간은 싼 모델로 두는 것이 이 구조의 이유입니다. (출처: 공식 가격 · 확인일 2026-12-19)

## 5. 병렬 처리: `Send` 맵-리듀스와 병렬 가지

두 가지 병렬이 있습니다.

- **정적 병렬 가지**: 같은 노드에서 엣지를 둘 이상 그으면(`START → tone`, `START → keywords`) 같은 슈퍼스텝에서 함께 실행되고, `add_edge(["tone","keywords"], "merge")` 로 **둘 다 끝나야** 합류 노드가 돕니다.
- **동적 병렬 `Send`**: 문서가 몇 개일지 실행 전에는 모릅니다. 조건부 엣지 함수가 `[Send("summarize", {"doc": d}) for d in docs]` 를 돌려주면 문서 수만큼 노드 인스턴스가 병렬로 뜹니다. `Send` 의 페이로드는 **그래프 상태가 아니라 그 작업만의 입력**입니다. **문서가 0건이면 `Send` 목록이 비어 합류 노드(`reduce`)가 한 번도 돌지 않고, 결과에 `report` 키가 아예 없습니다.** 그래서 스크립트의 `fan_out` 은 빈 입력이면 모델을 부르지 않는 `no_docs` 노드로 보내 "요약할 문서가 없습니다." 를 `report` 로 돌려줍니다(테스트 `test_empty_document_list_returns_a_report_without_any_model_call`).

작업자는 싼 모델, 합치는 노드는 조금 더 좋은 모델입니다. 병렬 작업자가 같은 키(`summaries`)에 쓰므로 `operator.add` 리듀서가 필요합니다.

{{code: labs/ch08_langgraph/06_parallel_send.py | status=mock | title=Send 맵-리듀스 + 병렬 가지 + 동시성 제어}}

{{run: python labs/ch08_langgraph/06_parallel_send.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 요약 6건을 한 문단으로 합친 장면입니다)
6 summaries -> report:
주간 공지: 6건
긍정 | 출시, 센서, 변경
}}

**동시성과 속도 제한**은 세 층에서 제어합니다.

| 층 | 수단 | 비고 |
|---|---|---|
| 그래프 | `invoke(..., {"max_concurrency": 3})` | 한 슈퍼스텝에서 **동시에 진행 중인** 노드 수의 상한. 분당 요청 수(RPM) 제한이 **아닙니다** |
| 노드 | `add_node(..., retry_policy=RetryPolicy(retry_on=RateLimitError))` | 429 에만 백오프 재시도. `ValueError` 까지 재시도하면 같은 실패를 세 번 합니다 |
| 모델 | `get_chat_model("cheap", rate_limiter=paced(rpm))`, `ChatQwen(max_retries=...)`, 키/모델별 RPM | **시간 기반** 제한은 여기서 겁니다. 챕터 03 의 속도 제한 절 참고 |

Singapore 에서 별칭 `qwen3.7-plus` 는 15,000 RPM / 5M TPM 이지만, 날짜가 붙은 스냅샷 `qwen3.7-plus-2026-05-26` 은 **60 RPM** 입니다(출처: 공식 문서 · 확인일 2026-12-19). `Send` 로 200개 문서를 한꺼번에 흘리면 스냅샷 id 에서는 즉시 429 가 납니다.

`max_concurrency` 는 "동시에 몇 개"를 제한할 뿐 "1분에 몇 개"를 제한하지 않습니다. 호출이 1초에 끝나는 모델이면 `max_concurrency=3` 도 분당 180건을 보낼 수 있어 60 RPM 을 넘깁니다. RPM 은 시간 기반 제한기로 지킵니다. 스크립트의 `paced(rpm)` 은 `langchain_core` 의 `InMemoryRateLimiter` 를 모델에 붙이는 한 줄이고(`get_chat_model("cheap", rate_limiter=paced(48))`), 테스트가 같은 6건에서 `max_concurrency=3` 만 둘 때는 한꺼번에, `paced(600)` 을 붙이면 약 0.1초 간격으로 나가는 것을 확인합니다. RPM·TPM 을 함께 지키는 제한기(토큰 버킷 + 슬라이딩 윈도우 + 세마포어)는 챕터 12 의 `07_rate_limiter.py` 입니다.

> [!WARNING] 병렬 작업자의 `Send` 페이로드는 상태가 아닙니다
> 작업자 노드가 돌려준 값만 상태에 합쳐집니다. 작업자 안에서 상태 키(`state["docs"]`)를 읽으려 하면 페이로드에는 그 키가 없습니다. 필요한 값은 `Send` 에 실어 보냅니다. 또 합류 노드(`reduce`)는 **모든 `Send` 작업이 끝난 뒤 한 번만** 돕니다. 한 작업이 끝내 실패하면(재시도도 소진) 그 슈퍼스텝이 실패합니다. 그래서 병렬 작업자에는 429 전용 재시도를 꼭 붙입니다.

## 6. 서브그래프: 상태를 공유할 때와 따로 둘 때

그래프 하나가 커지면 부분 그래프로 나눕니다. 서브그래프를 부모에 연결하는 방법은 두 가지이고, 갈림길은 **상태 스키마를 공유하느냐**입니다.

| 방식 | 언제 | 방법 |
|---|---|---|
| 노드로 직접 추가 | 부모와 **키 이름이 겹침** | `parent.add_node("review", review_graph)` — 겹치는 키가 자동으로 오갑니다 |
| 노드 함수에서 호출 | 서브그래프의 상태가 **전혀 다름** | 노드 안에서 입력을 변환해 `sub.invoke(...)` 하고 결과를 부모 상태로 변환합니다 |

{{code: labs/ch08_langgraph/07_subgraphs.py | status=mock | title=서브그래프: 상태 공유 vs 노드에서 호출}}

{{run: python labs/ch08_langgraph/07_subgraphs.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 어느 그래프의 어느 노드가 돌았는지 보여 주는 `subgraphs=True` 스트림입니다)
parent               ['write']
subgraph review      ['check']
subgraph review      ['revise']
parent               ['review']
subgraph to_english  ['translate']
parent               ['to_english']
Delivery usually takes two to three days.
}}

`stream(..., subgraphs=True)` 는 서브그래프 안쪽의 노드까지 보여 줍니다. 부모의 `review` 한 칸 안에서 `check` → `revise` 가 돌았다는 것이 출력에 드러납니다. 노드 함수에서 서브그래프를 부르는 방식(`to_english`)에서는 노드가 **돌려준 값만** 부모 상태에 들어갑니다. 이 성질은 챕터 09 에서 "팀 안의 잡담이 위로 올라가지 않게" 하는 데 그대로 씁니다. 반대로 `messages` 같은 키를 공유해 노드로 직접 추가한 서브그래프는 그 키의 변경이 리듀서를 거쳐 부모에 합쳐지니, 무엇이 위로 올라가는지 키 단위로 확인하십시오.

## 7. 사람 개입: `interrupt()` 와 `Command(resume=...)`

환불, 삭제, 송금처럼 **되돌릴 수 없는 도구**는 실행 전에 사람의 승인을 받아야 합니다. LangGraph 의 `interrupt(값)` 는 그 자리에서 그래프를 멈추고 `값` 을 호출자에게 보여 줍니다. 호출자가 `Command(resume=응답)` 로 다시 부르면, **`interrupt()` 가 그 응답을 반환**하며 이어집니다.

```dot
%% alt: model 이 위험한 도구를 고르면 act 노드가 interrupt 로 멈추고 체크포인트를 저장하며, 사람이 응답하면 같은 스레드에서 이어져 도구가 실행되는 흐름
digraph hitl {
  rankdir=LR;
  node [shape=box, style=rounded];
  model [label="model\n환불 도구 호출 결정"];
  act [label="act 노드\ninterrupt({tool, args})"];
  save [label="체크포인트 저장\n(thread_id)", shape=cylinder];
  human [label="사람\napprove / edit / reject"];
  run [label="도구 실행"];
  model -> act;
  act -> save [label="멈춤 → __interrupt__"];
  save -> human [label="invoke 결과로 전달"];
  human -> act [label="invoke(Command(resume=…))"];
  act -> run [label="interrupt 가 응답을 반환"];
}
```

{{code: labs/ch08_langgraph/08_human_in_the_loop.py | status=mock | title=환불 전 승인: approve · edit · reject, 다중 interrupt, 체크포인터 없을 때}}

{{run: python labs/ch08_langgraph/08_human_in_the_loop.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 5만 원 환불 요청을 사람이 3만 원으로 고쳐 승인한 장면입니다)
paused: {'tool': 'issue_refund', 'args': {'order_id': 'A-1001', 'amount': 50000}}
answer: 3만 원으로 환불 처리했습니다.
without checkpointer: Cannot use Command(resume=...) without checkpointer
}}

세 가지 응답을 모두 같은 코드로 받습니다. **approve**(그대로 실행), **edit**(인자를 고쳐서 실행 — 위 출력), **reject**(실행하지 않고 "거절했습니다" 를 `ToolMessage` 로 돌려줌). 모델은 거절도 하나의 도구 결과로 읽고 사용자에게 설명합니다.

이 구조에서 반드시 알아야 할 동작이 두 가지 있습니다.

1. **재개하면 노드가 처음부터 다시 실행됩니다.** `interrupt()` 호출까지의 코드가 한 번 더 돕니다. 그래서 `interrupt()` **앞에는 부작용(결제, 메일 발송)을 두지 않습니다.** 위 스크립트는 위험한 호출을 전부 먼저 `interrupt` 로 묻고, 그 뒤에서만 도구를 실행합니다. 한 노드에 `interrupt` 가 둘 이상이면 재개할 때마다 **호출 순서대로** 저장된 응답이 돌아옵니다. 그래서 `interrupt` 의 순서를 조건에 따라 바꾸면 응답이 엉뚱한 곳에 들어갑니다. 테스트가 환불 두 건과 조회 한 건이 한 메시지에 섞인 경우를 확인합니다. 위험한 호출마다 재개가 한 번씩(총 두 번) 필요하고, 승인·거절 결과가 각 `tool_call_id` 에 맞게 `ToolMessage` 로 돌아갑니다.
2. **체크포인터가 없으면 재개할 수 없습니다.** 멈춘 상태를 저장할 곳이 없기 때문입니다. 마지막 줄이 그 실패입니다. `interrupt()` 는 체크포인터 없이도 `__interrupt__` 를 반환하지만 `Command(resume=...)` 에서 `RuntimeError` 가 납니다. 모든 호출에는 `thread_id` 를 담은 설정(`{"configurable": {"thread_id": ...}}`)이 필요하고, 같은 `thread_id` 가 같은 대화입니다.

> [!WARNING] 승인 화면에는 "모델이 고른 인자"를 그대로 보여 주십시오
> 사람이 승인하는 것은 도구 이름이 아니라 **인자**입니다. 모델이 프롬프트 인젝션(웹 문서나 사용자 입력 속 숨은 지시)에 속아 엉뚱한 주문번호나 금액을 고르는 것을 막는 마지막 방어선이 이 화면입니다. 승인 응답에 `edit` 를 허용하면 서버에서도 금액 상한 같은 규칙을 한 번 더 검사하십시오. 승인 로그에는 개인정보(이름, 연락처)를 마스킹해 남깁니다.

## 8. 영속성과 시간 여행

체크포인터를 달면 **슈퍼스텝마다 상태가 저장**됩니다. 이것이 사람 개입뿐 아니라 세 가지를 가능하게 합니다.

- **내구성 있는 실행**: 프로세스가 죽어도, 같은 `thread_id` 로 `invoke(None, 설정)` 하면 **끝난 노드를 다시 돌리지 않고** 죽은 지점부터 이어 갑니다.
- **기록 조회**: `get_state_history(설정)` 가 체크포인트를 최신부터 돌려줍니다.
- **시간 여행**: 과거 체크포인트에서 다시 실행(replay)하거나, 상태를 고쳐서 **분기(fork)** 합니다.

스크립트는 `SqliteSaver` 를 `TemporaryDirectory` 안에 만듭니다(파일이 저장소에 남지 않습니다). "프로세스 종료"는 `polish` 노드가 예외를 던지게 하고, 새 연결과 **새 그래프 객체**로 이어 받아 흉내 냅니다.

{{code: labs/ch08_langgraph/09_persistence_timetravel.py | status=mock | title=SqliteSaver: 장애 후 이어 하기 · 기록 · 재생 · 분기}}

{{run: python labs/ch08_langgraph/09_persistence_timetravel.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — `llm calls` 숫자가 "끝난 노드를 다시 돌리지 않았다"는 증거입니다)
run 1 failed: 프로세스가 중간에 종료되었습니다
pending node: ('polish',) | llm calls so far: 2
run 2 done: 초안: AI 도입 배경과 계획을 정리합니다. (검수 완료) | llm calls: 2
step= 3 next=() keys=['topic', 'outline', 'draft', 'final']
step= 2 next=('polish',) keys=['topic', 'outline', 'draft']
step= 1 next=('draft',) keys=['topic', 'outline']
step= 0 next=('outline',) keys=['topic']
step=-1 next=('__start__',) keys=[]
fork: 초안(포크): 위험과 일정 중심 정리. (검수 완료)
old branch kept: 초안: AI 도입 배경과 계획을 정리합니다. (검수 완료)
checkpoints in thread: 8
}}

읽는 법입니다. 첫 실행은 `polish` 에서 실패했고 **그 시점까지 모델 호출은 2번**(개요, 초안)이었습니다. 두 번째 실행은 `polish` 한 노드만 돌아 완료했고 모델 호출 합계는 **그대로 2** 입니다. 비싼 모델 호출을 다시 쓰지 않는다는 것이 체크포인트의 실용적 가치입니다. 분기는 `draft` 직전 체크포인트(`next=('draft',)`)에서 `update_state` 로 상태를 고친 뒤 `invoke(None, 분기_설정)` 으로 이어 갑니다. **원래 갈래는 지워지지 않고** 같은 스레드 기록에 남습니다(체크포인트 8개). 호출 수는 모델 객체의 `.calls` 가 아니라 `config["callbacks"]` 에 넣은 작은 `CallCounter` 콜백(`on_chat_model_start`)으로 셉니다. `.calls` 는 이 실습서의 `ScriptedChatModel` 에만 있고 실제 `ChatQwen` 에는 없어서, 키를 넣고 진짜 모델로 돌리면 `AttributeError` 가 났기 때문입니다(`test_crash_recovery_counts_calls_with_a_real_chatqwen_too` 가 가짜 DashScope 서버로 이 경로를 실행합니다). 12절 Functional API 예제도 같은 방식으로 셉니다.

| 저장소 | 용도 | 비고 |
|---|---|---|
| `InMemorySaver` | 테스트, 데모 | 프로세스가 끝나면 사라집니다 |
| `SqliteSaver` | 로컬 개발, 단일 프로세스 | 이 장의 예. 파일 경로 관리 필요 |
| Postgres 등 | 운영, 여러 인스턴스 | 운영 챕터에서 다룹니다 (이 장에서는 실행하지 않았습니다) |

> [!WARNING] 체크포인트에는 대화 전체가 들어갑니다
> 상태에 담긴 사용자 메시지, 도구 결과, 개인정보가 **그대로 저장소에 남습니다**. 보존 기간과 삭제 절차(스레드 단위 삭제)를 정하지 않으면 개인정보 보관 이슈가 됩니다. 또 체크포인트 직렬화 대상은 직렬화 가능한 값이어야 하므로, 연결 객체나 클라이언트를 상태에 넣지 마십시오.

## 9. 스트리밍 모드: 무엇을 UI 에 보낼까

`stream_mode` 는 "그래프가 하는 일의 **어느 창을 열 것인가**"를 정합니다.

| 모드 | 내보내는 것 | 쓰임 |
|---|---|---|
| `values` | 슈퍼스텝마다 **전체 상태** | 상태 전체를 그대로 그리는 디버그 화면 |
| `updates` | 슈퍼스텝마다 `{노드: 부분 상태}` | 진행 단계 표시, 노드별 결과 |
| `messages` | 모델이 내는 **토큰 조각**과 메타데이터 | 채팅 UI 의 타자 효과 |
| `custom` | 노드가 `get_stream_writer()` 로 쓴 **임의 값** | "문서 2건 찾음" 같은 진행 안내 |
| `debug` | 작업 시작·종료, 체크포인트 등 상세 이벤트 | 문제 추적 |

{{code: labs/ch08_langgraph/10_streaming_modes.py | status=mock | title=스트리밍 모드 다섯 가지 + 채팅 UI 조합}}

{{run: python labs/ch08_langgraph/10_streaming_modes.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 토큰은 가짜 스트림이 단어 단위로 쪼갠 것입니다)
values  : [['question'], ['question', 'context'], ['question', 'context', 'answer']]
updates : [['retrieve'], ['answer']]
custom  : [{'progress': '문서 검색 중'}, {'progress': '문서 2건 찾음'}]
messages: 영업일 기준 3일 이내에 처리됩니다. <- {'answer'}
debug   : ['task', 'task_result', 'task', 'task_result']
--- what a chat UI usually wants: updates + messages + custom in one loop
[상태] 문서 검색 중
[상태] 문서 2건 찾음
[노드 완료] ['retrieve']
[토큰] '영업일 '
[토큰] '기준 '
[토큰] '3일 '
[토큰] '이내에 '
[토큰] '처리됩니다.'
[노드 완료] ['answer']
}}

**채팅 UI 의 기본형은 `["updates", "messages", "custom"]` 를 한 루프에서 받는 것**입니다. 토큰은 `messages` 로, 단계 표시는 `updates`·`custom` 으로 받습니다. 두 가지를 조심하십시오. ① 그래프에 모델 노드가 여럿이면 `messages` 에 **모든 노드의 토큰**이 섞여 오니 메타데이터의 `langgraph_node` 로 걸러야 합니다(스크립트가 그렇게 합니다). ② 사고 모드 모델을 쓰면 생각 조각이 토큰 스트림에 섞여 올 수 있으니(실제 서버에서는 확인하지 못했습니다), 사용자 화면에 생각을 보여 줄지 정책으로 정하고 `reasoning_content` 를 걸러 내십시오. `debug` 는 체크포인터가 없으면 `task`/`task_result` 이벤트만, 체크포인터가 있으면 `checkpoint` 이벤트가 더해집니다(직접 확인).

> [!TIP] 서버에서는 `astream` 을 쓰십시오
> 위 스크립트는 읽기 쉬운 동기 `stream` 입니다. FastAPI 같은 비동기 서버에서는 `astream` + 서버 전송 이벤트(SSE)가 맞습니다. 노드가 `async def` 여야 `timeout=` 같은 일부 기능이 동작한다는 점은 §10 에서 봅니다.

## 10. 신뢰성: 재시도, 캐시, 타임아웃, 오류 처리기, 재귀 한도

운영에서 그래프가 죽는 이유는 대부분 모델이 아니라 **주변**입니다. 429, 일시적 네트워크 오류, 무한 루프, 멈춘 호출입니다. 1.3.5 에서 다섯 가지를 확인했습니다.

| 수단 | 사용 | 확인한 동작 |
|---|---|---|
| `RetryPolicy` | `add_node(..., retry_policy=RetryPolicy(max_attempts=3, retry_on=Transient))` | 지정한 예외만 재시도. 첫 두 번 실패, 세 번째 성공 |
| `CachePolicy` | `add_node(..., cache_policy=CachePolicy(key_func=..., ttl=...))` + `compile(cache=InMemoryCache())` | **같은 입력 두 번에 노드는 한 번만** 실행 |
| `timeout=` | `add_node(..., timeout=0.2)` | **비동기 노드에서만** 적용되고 `NodeTimeoutError` 를 냄 |
| `error_handler` | `add_node(..., error_handler=fn)` | 노드가 실패하면 호출되어 **폴백 상태를 돌려줄 수 있음** (그래프는 계속 진행) |
| `recursion_limit` | `invoke(..., {"recursion_limit": 5})` | 초과하면 `GraphRecursionError` |

{{code: labs/ch08_langgraph/11_reliability.py | status=mock | title=RetryPolicy · CachePolicy · timeout · error_handler · recursion_limit}}

{{run: python labs/ch08_langgraph/11_reliability.py}}

{{output: 예시 출력 (스크립트가 일부러 만든 실패 — 실제 서버의 오류가 아닙니다)
retry   : 반갑습니다. | attempts: 3
cache   : node ran 1 time(s) for 2 identical requests
timeout : Node 'slow' exceeded its run timeout of 0.200s (elapsed: 0.202s).
fallback: 죄송합니다. 지금은 답변할 수 없습니다. (ValueError)
loop    : Recursion limit of 5 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
}}

직접 부딪쳐서 알아낸 함정 세 가지입니다.

1. **`error_handler` 의 두 번째 인자에는 `error: NodeError` 라는 타입 주석이 필수입니다.** 주석이 없으면 값이 주입되지 않아 `missing 1 required positional argument` 가 납니다.
2. **`timeout` 은 비동기 노드에서만 작동하고, `NodeTimeoutError` 는 `TimeoutError` 가 아닙니다.** 타임아웃만으로는 재시도되지 않습니다(`retry_policy` 가 없으면 시도 1번, 실패). 노드에 `RetryPolicy` 를 붙이고 `retry_on` 을 지정하지 않으면 기본 판별 함수가 `NodeTimeoutError` 를 재시도 대상으로 봅니다(`RetryPolicy(max_attempts=2)` 이면 시도 2번 — 1.3.5 에서 세어 확인했고 `test_ch08_runtime.py` 가 고정합니다). `retry_on=Transient` 처럼 좁히면 타임아웃은 재시도되지 않습니다. 느린 호출이 두 번, 세 번 비용을 내길 원치 않으면 `retry_on` 을 좁히십시오.
3. **`recursion_limit` 은 슈퍼스텝 수 기준이고, 1.3.5 의 기본값은 10007 입니다.** 설치된 소스에서 `DEFAULT_RECURSION_LIMIT` 가 환경변수 `LANGGRAPH_DEFAULT_RECURSION_LIMIT` 의 기본값 `10007` 로 정의된 것을 확인했습니다(옛 자료의 "25" 는 더 이상 맞지 않습니다). 에이전트 루프는 한 바퀴(model → tools)에 슈퍼스텝 두 개를 쓰니, 기본값이면 폭주해도 오랫동안 돌고 그동안 비용이 쌓입니다. 호출마다 현실적인 값(예: 20~50)을 직접 지정하십시오. 한도는 안전망이고, 루프를 끝내는 것은 상태 기반의 종료 조건(§3 의 `steps`)입니다. (출처: langgraph 1.3.5 소스 · 확인일 2026-12-19)

> [!COST] 캐시는 "같은 입력"에만 듣습니다
> `CachePolicy` 의 `key_func` 가 키를 정합니다. 질문 문장이 조금만 달라도 적중하지 않으니, 정규화(공백·대소문자 제거)한 값으로 키를 만들 때 효과가 큽니다. 대신 **답이 시간에 따라 바뀌는 노드**(재고, 환율)에는 `ttl` 을 짧게 두거나 캐시를 쓰지 마십시오. 오래된 답이 "정상 동작"처럼 보이는 것이 가장 찾기 어려운 버그입니다.

## 11. 그래프 그리기: Mermaid 와 DOT

`get_graph()` 가 돌려주는 그래프를 문서와 리뷰에 그림으로 씁니다. 01 번 스크립트의 마지막 두 출력이 그것입니다. `draw_mermaid()` 는 GitHub·Notion 등이 렌더링하는 텍스트를 만들고, 이 책 빌드는 오프라인이라 `to_dot()` 로 Graphviz 소스를 만들어 `dot` 블록에 넣었습니다. 노드 이름과 조건부 엣지(점선)는 이렇게 얻습니다.

{{output: 예시 출력 (01 번 스크립트의 나머지 출력 — 두 그림 모두 코드가 만든 실제 결과입니다)
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	ask(ask)
	decorate(decorate)
	__end__([<p>__end__</p>]):::last
	__start__ --> ask;
	ask --> decorate;
	decorate --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

digraph G {
  rankdir=LR;
  "__start__";
  "ask";
  "decorate";
  "__end__";
  "__start__" -> "ask";
  "ask" -> "decorate";
  "decorate" -> "__end__";
}
}}

```dot
%% alt: hello graph 의 START, ask, decorate, END 가 차례로 이어진 그래프
digraph G {
  rankdir=LR;
  node [shape=box, style=rounded];
  "__start__" [shape=circle, label="START"];
  "ask";
  "decorate";
  "__end__" [shape=circle, label="END"];
  "__start__" -> "ask";
  "ask" -> "decorate";
  "decorate" -> "__end__";
}
```

> [!NOTE] 그림은 "코드와 함께 늘 최신"이어야 합니다
> 손으로 그린 그림은 한 달이면 코드와 어긋납니다. CI 에서 `to_dot()` 결과를 저장소의 `.dot` 파일과 비교하는 테스트를 하나 두면, 그래프 구조가 바뀔 때 그림도 함께 고치게 됩니다. 조건부 엣지는 `get_graph().edges` 의 `conditional` 속성으로 점선 처리했습니다. 다만 **조건부 엣지 함수가 어디로 갈 수 있는지**는 `path_map`(또는 `add_conditional_edges` 의 세 번째 인자 목록)을 적어 주어야 그림에 나타납니다. 이 장의 스크립트가 목적지 목록을 항상 적는 이유입니다.

## 12. Functional API 한 바퀴: `@task` 와 `@entrypoint`

같은 아이디어를 그래프 대신 **일반 파이썬 함수**로 쓰는 방식입니다. `@task` 는 "한 번 실행하고 결과를 저장하는 단위"이고, `@entrypoint` 는 그 작업들을 엮는 함수입니다. 분기·반복을 평범한 `if`/`for` 로 쓸 수 있어 짧은 흐름에 편합니다. 체크포인터를 달면 **끝난 `@task` 의 결과가 저장**됩니다.

{{code: labs/ch08_langgraph/12_functional_api.py | status=mock | title=@task / @entrypoint + 장애 후 이어 하기}}

{{run: python labs/ch08_langgraph/12_functional_api.py}}

{{output: 예시 출력 (스크립트된 가짜 모델 — 두 번째 실행의 모델 호출이 1번뿐인 것이 요점입니다)
no checkpointer: 요약됨 1 | model calls: 4
run 1 failed: merge 단계에서 장애 발생 | summarize calls: 3
run 2: 요약됨 1 | new model calls: 1
}}

첫 실행에서 `summarize` 가 세 번 끝난 뒤 `merge` 가 실패했습니다. `wf.invoke(None, CFG)` 로 이어 받자 **`merge` 만 다시** 돌아 새 모델 호출이 1번입니다. 같은 입력으로 `invoke` 를 다시 부르면 **새 실행이 시작되어 태스크도 다시 돕니다**(`None` 으로 부를 때만 이어 받습니다). 그래서 입력을 넣어 부르는 것과 `None` 으로 재개하는 것을 헷갈리지 않아야 합니다.

| | StateGraph | Functional API |
|---|---|---|
| 흐름 표현 | 노드·엣지 (그림이 그려집니다) | 파이썬 제어문 |
| 상태 | 명시적 스키마와 리듀서 | 함수 지역 변수 + 태스크 결과 |
| 병렬 | `Send`, 정적 가지 | 태스크를 먼저 모두 호출하고 나중에 결과를 모읍니다 |
| 시각화·스트리밍 세부 | 풍부 | 단순 |
| 어울리는 일 | 복잡한 분기, 팀(챕터 09) | 짧은 파이프라인, 기존 코드에 내구성만 더하기 |

## 13. 이 모든 것을 어떻게 검증했나: 테스트와 와이어 레벨 확인

59개 테스트가 네 파일에 나뉘어 있고 전부 오프라인입니다.

| 파일 | 검증하는 것 |
|---|---|
| `test_ch08_graphs.py` | hello graph, 리듀서·입출력 스키마, ReAct 직접 구현(병렬 호출·오류 피드백·단계 가드), `create_agent`, 사고 모드 노드 |
| `test_ch08_flow.py` | `Send` 맵-리듀스와 동시성(빈 입력 경로, `max_concurrency` 는 속도 제한이 아니고 시간 기반 `paced()` 는 제한한다는 것), 서브그래프, interrupt(승인·수정·거절·다중), 체크포인터 없는 실패, SqliteSaver 장애 복구(진짜 `ChatQwen` 경로 포함)와 기록·분기 |
| `test_ch08_runtime.py` | 스트리밍 모드, 재시도·캐시·타임아웃(재시도 정책이 없으면 1번, 맞는 정책이 있으면 2번 시도)·오류 처리기·재귀 한도, Functional API(진짜 `ChatQwen` 경로 포함) |
| `test_ch08_wire.py` | **실제 `ChatQwen` 의 도구 루프**를 가짜 DashScope 서버(`FakeDashScope`)에 연결해 요청 본문을 단언 — `reasoning_content` 를 다시 보내지 않는다는 것 포함 |

와이어 테스트가 요청 본문에서 확인한 것은 다음과 같습니다.

- 첫 요청에 `tools` 가 실리고, **두 번째 요청에 `tool` 역할 메시지가 실립니다**(도구 결과가 모델에게 돌아간다).
- 비사고 모드는 `stream: false`, `enable_thinking: false`, `parallel_tool_calls: true` 입니다. 사고 모드는 `stream: true`, `enable_thinking: true`, `thinking_budget` 가 실리고, 응답의 `reasoning_content` 가 `additional_kwargs` 에 들어옵니다.
- 도구 예외는 `ToolMessage(status="error")` 로 바뀌어 모델에게 **오류 문장 그대로** 전달됩니다.
- `tool_choice="required"` 는 요청에서 `auto` 로 낮춰집니다. 이름을 지정하면 객체로 나갑니다.
- 사고 모드에서 객체 `tool_choice` 를 거부하는 서버는 **공식 문서의 설명을 따른 가상 서버**(`thinking_aware_server`)로 흉내 냈습니다. 실제 서버의 오류 코드는 이 환경에서 확인되지 않았습니다.

> [!KOREA] 한국어 에이전트에서 따로 볼 것
> ① 도구 설명(docstring)을 한국어로 써도 Qwen 이 잘 고르지만, **도구 인자 이름은 영어 식별자**(`order_id`)로 두는 편이 JSON 인자를 안정적으로 만듭니다. ② 승인 화면과 로그에 한국어 개인정보(이름, 주민등록번호, 전화번호)가 들어가므로 마스킹 후 기록하고, 프롬프트와 체크포인트가 국외(싱가포르 리전) 서버·저장소로 가는지 법무·보안 검토를 받으십시오(챕터 02 「한국에서 Qwen 모델 구독하기」의 점검표 참고). 구체적 법적 요건은 이 책에서 확인하지 않았습니다 — 직접 확인 필요.

## 정리

- LangGraph 는 **공유 상태에 노드가 부분 업데이트를 쓰고 리듀서가 합치는** 실행 엔진입니다. 슈퍼스텝마다 체크포인트가 생긴다는 점이 나머지 기능(사람 개입, 복구, 시간 여행)의 바탕입니다.
- ReAct 는 `model → tools → model` 루프입니다. 도구 오류는 `ToolMessage` 로 돌려주고, **모든 `tool_call` 에 `ToolMessage` 를 채우고**, 상태 기반 반복 한도를 두십시오. 표준형은 `create_agent`, 중간에 다른 단계를 끼워야 하면 직접 만듭니다.
- 사고 모드 모델은 **계획 노드에만** 쓰고, 생각은 상태의 별도 키에 보관하며, 도구를 부르는 노드는 사고를 끄고 `tool_choice` 를 `auto` 로 둡니다(`required` 는 `auto` 로 낮춰집니다).
- `Send` 로 병렬화하되 429 전용 `RetryPolicy` 와 모델의 시간 기반 `rate_limiter` 로 속도 제한을 지키고(`max_concurrency` 는 동시 진행 수만 제한합니다), 빈 입력은 따로 처리하고, 되돌릴 수 없는 도구는 `interrupt()` 로 승인받으며, 체크포인터와 `thread_id` 는 필수입니다.
- 운영 전에 재시도·캐시·타임아웃·`error_handler`·`recursion_limit` 을 넣고, 스트리밍은 `["updates","messages","custom"]` 로 UI 를 만드십시오.

## 직접 해보기

1. **리듀서 실험.** `02_state_design.py` 에서 `facts` 의 `Annotated[dict, merge_facts]` 를 일반 `dict` 로 바꾸고 실행해 `InvalidUpdateError` 를 확인하십시오. 그다음 `merge_facts` 를 "이미 있는 키는 덮어쓰지 않는" 버전으로 바꿔, `a` 와 `b` 가 같은 키에 쓸 때 누가 이기는지 정해 보십시오. *힌트: 같은 슈퍼스텝의 쓰기 순서는 노드 이름순이 아니라 보장되지 않는 것으로 취급해야 하므로, 순서에 의존하지 않는 규칙(합집합, 최댓값)이 안전합니다.*
2. **승인 규칙 추가.** `08_human_in_the_loop.py` 의 `act` 노드가 `issue_refund` 의 금액이 `lookup_order` 가 알려 준 결제 금액을 **넘으면 `edit` 응답도 거부**하도록 서버 쪽 검사를 넣으십시오. 테스트(`labs/tests/test_ch08_flow.py`)에 "10만 원으로 고쳐도 막힌다"는 케이스를 하나 더하십시오. *힌트: `interrupt` 가 응답을 돌려준 뒤, 도구 실행 직전에 검사하면 부작용 전에 막을 수 있습니다.*
3. **장애 복구 확인.** `09_persistence_timetravel.py` 에서 장애를 `outline` 단계에 심어 보고(첫 노드), 복구 후 모델 호출 수가 어떻게 달라지는지 예상한 다음 확인하십시오. 이어서 `get_state_history` 로 분기할 체크포인트를 `outline` 직전으로 바꿔 분기 결과가 어떻게 달라지는지 비교해 보십시오. *힌트: 실패한 첫 노드는 체크포인트가 `__start__` 직후뿐이므로 "끝난 노드 수"가 0 입니다.*
