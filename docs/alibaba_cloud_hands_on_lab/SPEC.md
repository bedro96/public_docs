# Alibaba Cloud × Qwen × LangChain × LangGraph — Hands-on Lab: 작업 계약 (SPEC)

이 문서는 여러 에이전트가 병렬로 일할 때 지키는 **계약**입니다. 결과물(독자용 문서)은 한국어, 코드·식별자·명령어는 영어입니다.

## 1. 결과물

| 산출물 | 경로 | 만든 사람 |
|---|---|---|
| 독자용 HTML 문서 (오프라인 단일 파일) | `alibaba-qwen-langchain-lab.html` | `build/build.py` 가 `chapters/*.md` + `labs/**` 로 생성 (손으로 고치지 않음) |
| 챕터 원고 | `chapters/NN-slug.md` | 챕터 담당 에이전트 |
| 실행 가능한 실습 코드 | `labs/` (Python 패키지 `qwenlab` + 챕터별 폴더) | 챕터 담당 에이전트 |
| 오프라인 테스트 | `labs/tests/` | 챕터 담당 에이전트 |
| 조사 노트 (출처 포함) | `research/` | 조사 에이전트 |
| 이전 산출물 모음 | `related/` | 오케스트레이터 |

기준일: **2026-12-19**. 모델 이름·가격·URL·버전은 반드시 출처(공식 문서 URL + 확인일)와 함께 `research/` 에 기록하고, 문서에는 "확인일 2026-12-19" 를 붙입니다. 기억에 의존해 쓰지 말고 **Web IQ 검색 / 공식 문서 / 실제 `pip` 설치·`inspect`** 로 확인합니다.

## 2. 폴더 구조

```
alibaba_cloud_hands_on_lab/
  SPEC.md  README.md
  alibaba-qwen-langchain-lab.html        # 빌드 결과
  chapters/            00-intro.md 01-models.md 02-korea-signup.md 03-first-calls.md 04-langchain.md
                       05-chatbot.md 06-memory.md 07-rag.md 08-langgraph.md 09-multiagent.md
                       10-usecases-docs.md 11-usecases-data.md 12-production.md 13-appendix.md
  labs/
    pyproject.toml  requirements.txt  .env.example  README.md
    qwenlab/                             # 공통 모듈 (아래 §4)
    ch03_models/ ch04_langchain/ ch05_chatbot/ ch06_memory/ ch07_rag/ ch08_langgraph/ ch09_multiagent/
                         ch10_usecases_docs/ ch11_usecases_data/ ch12_production/
    data/<chapter>/                      # 샘플 한국어 문서·CSV·SQLite 등 (작게, 저작권 문제 없는 직접 작성본). 챕터 담당이 자기 폴더만 만든다
    tests/                               # pytest, 전부 오프라인
  build/               build.py template.html style.css app.js
  research/            R1_korea_signup.md R2_models_api.md R3_langchain_qwen.md ...
  related/             이전에 만든 Alibaba / LangChain 자료
```

## 3. 실습 코드 규칙

- Python 3.12, 가상환경 `~/.venvs/qwen-lab` (패키지·가상환경 관리는 모두 `uv`, 설치 목록: `labs/requirements.txt`). 라이브러리는 **설치된 실제 버전**의 시그니처를 확인하고 쓴다.
- 스크립트 파일명: `NN_name.py` (예: `ch03_models/01_hello_openai_sdk.py`). 실행: `python labs/ch03_models/01_hello_openai_sdk.py`.
- **모든 스크립트는 같은 모양**: 위쪽에 import, 가운데에 순수 함수/그래프 빌더 (`build_graph(llm)`, `make_chain(llm)` — LLM을 인자로 받는다), 아래에 `def main(): ...` (실제 Qwen 호출) 과 `if __name__ == "__main__": main()`. 테스트가 같은 빌더에 가짜 모델을 꽂을 수 있어야 한다.
- API 키는 코드에 쓰지 않는다. `DASHSCOPE_API_KEY` 환경변수 (`qwenlab.config` 가 읽는다). 키가 없으면 한국어/영어로 안내하고 종료한다 (예외 스택 금지).
- 주석은 "왜"가 필요한 곳만. 한국어 설명은 챕터 원고에 쓰고 코드 주석은 짧게 (영어 또는 한국어 한 줄).
- 문서에 실리는 코드 = 실제 파일 그대로 (빌드가 파일을 읽어 넣는다). 문서용으로 따로 복사본을 만들지 않는다.
- 스크립트 하나는 **120줄 이하**를 목표로 한다 (독자가 읽을 수 있게). 길면 나눈다.

### 검증 라벨 (모든 코드 블록에 붙는다)

| 라벨 | 뜻 | 쓰는 경우 |
|---|---|---|
| `live` | 실제 Qwen 엔드포인트를 호출해 성공 | **이번 작업에는 API 키가 없으므로 쓰지 않는다** |
| `mock` | 가짜 모델/가짜 HTTP 전송(`httpx.MockTransport`)으로 오프라인 실행, 요청 형태까지 단언 | 대부분의 스크립트 |
| `signature` | import·시그니처만 확인, 실행 안 함 | 외부 서비스가 필요한 일부 (예: Postgres) |
| `illustrative` | 개념 설명용, 실행 안 함 | 최소한으로 |

챕터 원고에서 코드 포함 지시문에 `status=mock` 처럼 지정한다. 테스트 결과(통과 수)는 마지막에 오케스트레이터가 문서에 반영한다.

## 4. 공통 모듈 `labs/qwenlab/` (오케스트레이터가 만든다 — 챕터 담당은 import만 한다)

```python
from qwenlab.config import Settings, load_settings        # env → Settings (api_key, region, base_url, model ids)
from qwenlab.models import (get_chat_model, get_embeddings, get_reranker)   # 실제 Qwen 객체
from qwenlab.fakes import (ScriptedChatModel, FakeEmbeddings, mock_transport) # 테스트용
```

정확한 시그니처는 `labs/qwenlab/*.py` 를 읽는다. 챕터 담당은 이 모듈을 **고치지 말고**, 필요하면 오케스트레이터에게 보고한다.

## 5. 챕터 원고 형식 (`chapters/NN-slug.md`)

맨 위 front matter 와 일반 Markdown. 추가 문법은 아래뿐이다.

```markdown
---
title: 챕터 제목 (한국어)
subtitle: 한 줄 부제
minutes: 25
level: 입문|중급|고급
---

## 소제목
본문 …

{{code: labs/ch03_models/01_hello_openai_sdk.py | status=mock | title=OpenAI SDK로 Qwen 호출}}
{{code: labs/ch03_models/02_x.py | status=mock | lines=10-40 | title=핵심 부분만}}

> [!NOTE] 보충 설명      > [!TIP] 요령      > [!WARNING] 주의      > [!COST] 비용 관련      > [!KOREA] 한국 사용자 관련

```dot
digraph { rankdir=LR; a -> b; }       // Graphviz → 빌드가 인라인 SVG 로 변환 (색은 빌드가 입힘)
```

{{run: python labs/ch03_models/01_hello_openai_sdk.py}}      # 실행 명령 상자(복사 버튼)
{{output: 예상 출력 (직접 만든 가짜 출력이면 반드시 "예시 출력" 이라고 표시)}}
```

- 코드 블록 안에 `{{code:…}}` 를 쓰지 않는다. 한 줄에 하나, 앞뒤 빈 줄.
- 표·목록·강조·링크는 표준 Markdown. 외부 이미지 금지 (오프라인). 다이어그램은 `dot` 블록으로.
- 표 셀 안에 `|` 를 쓰려면 `\|`.
- 챕터마다 마지막에 `## 정리` (3~5줄) 과 `## 직접 해보기` (연습문제 2~3개, 정답 힌트 포함) 를 둔다.
- 사실(가격·모델명·URL·제한값)에는 각주식 출처 표기: `(출처: 공식 문서 · 확인일 2026-12-19)`. 불확실하면 "확인되지 않음" 이라고 쓴다.
- 문체: 합니다체, 친절하지만 군더더기 없이. 개발자(Python 중급)가 독자.

## 6. 품질 기준

1. 코드는 전부 오프라인 테스트가 있고 통과한다 (`cd labs && pytest -q`).
2. 모든 사실에 출처·확인일. 추측은 추측이라고 쓴다. 가입 절차 등 확인하지 못한 부분은 숨기지 않고 "직접 확인 필요" 로 표시한다.
3. 보안: 키 하드코딩 금지, `.env` 는 git 제외, 프롬프트 인젝션·PII·데이터 국외 이전 주의를 해당 챕터에 적는다.
4. 저작권: 외부 문서를 길게 복사하지 않는다. 샘플 데이터는 직접 작성한 가상 데이터.
5. 마지막에 rubber-duck QA 에이전트가 코드/사실/문서를 검토한다.
