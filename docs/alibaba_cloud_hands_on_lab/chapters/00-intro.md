---
title: 시작하기 — 이 실습서의 구성과 준비
subtitle: 무엇을 만들고, 어떤 순서로 읽고, 어떻게 돌려 보는지 — 그리고 '검증했다'는 말의 정확한 뜻
minutes: 20
level: 입문
---

이 실습서는 **Alibaba Cloud Model Studio 의 Qwen 모델을 LangChain 과 LangGraph 로 다루는 방법**을 처음부터 끝까지 따라 해 볼 수 있게 만든 한국어 핸즈온 랩입니다. 한국에서 계정을 만들고 API 키를 받는 일부터 시작해서, 챗봇·메모리·RAG·멀티 에이전트를 거쳐 실제 업무에 쓸 수 있는 사례 7가지와 운영 가이드까지 갑니다. 모든 설명은 **실제로 돌아가는 코드**와 함께 나옵니다.

## 이 실습서가 다루는 것

```dot
%% alt: 실습서의 흐름. 계정과 키, 첫 호출, LangChain, 챗봇과 메모리, RAG, LangGraph와 멀티 에이전트, 실전 사례, 운영의 순서
digraph G {
  rankdir=LR; node [shape=box, style="rounded"];
  a [label="계정·키\n(챕터 01-02)"]; b [label="첫 호출\n(03)"]; c [label="LangChain\n(04)"];
  d [label="챗봇·메모리\n(05-06)"]; e [label="RAG\n(07)"]; f [label="LangGraph\n멀티 에이전트\n(08-09)"];
  g [label="실전 사례 7\n(10-11)"]; h [label="운영\n(12)"];
  a -> b -> c -> d -> e -> f -> g -> h;
}
```

| 챕터 | 주제 | 읽는 시간 | 수준 |
|---|---|---|---|
| 01 | Qwen 모델 지형과 API 이해하기 | 40분 | 입문 |
| 02 | 한국에서 Qwen 모델 구독하기 (가입·결제·키·규제) | 45분 | 입문 |
| 03 | Qwen 첫 호출: SDK부터 LangChain까지 | 75분 | 중급 |
| 04 | LangChain으로 Qwen 앱 만들기 | 80분 | 중급 |
| 05 | Qwen으로 챗봇 만들기 | 90분 | 중급 |
| 06 | 챗봇에 기억 달기: 단기·장기 메모리 | 100분 | 중급 |
| 07 | Qwen으로 RAG 만들기 | 100분 | 중급 |
| 08 | LangGraph 완전 정복 (Qwen 에이전트 편) | 150분 | 고급 |
| 09 | 멀티 에이전트: Supervisor, Handoff, 팀 | 120분 | 고급 |
| 10 | 업무 문서와 고객 응대 — 실전 사례 3가지 | 120분 | 고급 |
| 11 | 실전 사례 4~7 — 데이터 질의, 코드 리뷰, 영수증, 다국어 응대 | 120분 | 고급 |
| 12 | 운영 가이드: 신뢰성·비용·보안·관측·평가·배포 | 90분 | 고급 |
| 부록 | 치트시트, 버전 표, 문제 해결 색인 | 참고용 | – |

시간은 읽고 코드를 한 번 돌려 보는 데 걸리는 대략의 값입니다.

## 누가, 어떤 순서로 읽으면 좋은가

| 나는… | 추천 경로 |
|---|---|
| 일단 Qwen 을 불러 보고 싶은 개발자 | 02(키만) → 03 → 04 |
| 사내 챗봇·RAG 를 만들려는 개발자 | 02 → 03 → 05 → 06 → 07 → 12 |
| 에이전트 구조를 제대로 배우려는 개발자 | 03 → 04 → 08 → 09 → 10~11 |
| 도입 여부를 판단하는 기획자·PM·보안 담당 | 01 → 02 → 10 → 11(요약만) → 12 |
| 이미 LangChain 을 쓰고 있고 모델만 바꾸려는 사람 | 03 의 마지막 절 → 04 의 `create_agent` → 12 |

## 준비물

- **Python 3.12** (이 실습서의 모든 버전은 3.12 에서 확인했습니다).
- **[uv](https://docs.astral.sh/uv/)**: 이 실습서의 파이썬 패키지와 가상환경은 모두 uv 로 관리합니다. 가상환경 생성과 패키지 설치가 `pip` 보다 빠르고, 시스템에 3.12 가 없으면 uv 가 내려받아 줍니다. 아직 없다면 한 번만 설치합니다 (`curl -LsSf https://astral.sh/uv/install.sh | sh`, 설치 후 새 터미널을 엽니다. 다른 방법은 uv 문서의 Installation 절을 보십시오).
- 터미널 (Linux, macOS, Windows 의 WSL).
- **Alibaba Cloud API 키는 선택입니다.** 키가 없어도 모든 테스트와 스크립트(키 없음 안내 출력)가 돌아갑니다. 실제 Qwen 에 연결해 보려면 챕터 02 에서 키를 만드십시오. 무료 한도, 결제, 개인정보 국외 이전 같은 한국 사용자 고려 사항이 거기에 있습니다.

### 설치와 첫 실행

```bash
git clone https://github.com/bedro96/public_docs.git
cd public_docs/docs/alibaba_cloud_hands_on_lab     # 이 실습서의 모든 명령은 이 폴더(랩 루트)에서 실행합니다
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r labs/requirements.txt -e labs    # 고정 버전 설치 + 공용 모듈 qwenlab 을 import 할 수 있게 합니다
```

`uv pip` 은 `pip` 와 같은 인자를 받는 uv 의 명령입니다. 이 책의 `requirements.txt` 는 검증한 버전을 모두 고정해 두었으므로 그대로 설치합니다. 이후 챕터에서 "패키지를 설치합니다" 라고 하면 이 가상환경을 켠 채로 `uv pip install ...` 을 쓰면 됩니다. `pip install` 이 아닙니다.

{{run: python -m pytest -q labs}}

키가 없어도 위 테스트는 전부 통과해야 합니다. 통과한다면 환경이 올바르게 준비된 것입니다.

키가 있다면 환경변수로만 넘깁니다. 코드와 git 에는 절대 넣지 않습니다.

```bash
cp labs/.env.example labs/.env   # .env 는 git 에서 제외되어 있습니다
export DASHSCOPE_API_KEY="sk-..."
export QWEN_REGION=singapore   # 키를 만든 리전. 기본값이 싱가포르입니다 (singapore | beijing, us 는 아래 설명)
```

`QWEN_REGION=us`(버지니아)는 공식 문서에 공유 도메인이 없어서, `DASHSCOPE_WORKSPACE_ID`(워크스페이스 ID) 나 `DASHSCOPE_BASE_URL`(전체 주소)을 함께 주지 않으면 `load_settings()` 가 안내 메시지와 함께 오류를 냅니다 (챕터 02 4.2절).

{{run: python labs/ch03_models/02_chatqwen_basics.py}}

> [!KOREA] 키와 리전은 한 쌍입니다
> Model Studio 에는 서울 리전이 없습니다. 이 실습은 공식 문서에 나온 리전 가운데 **싱가포르**를 한국 사용자용 기본값으로 씁니다. 이유는 문서로 확인한 두 가지입니다 — 무료 쿼터가 싱가포르에만 있고(모델마다 다르며 없는 모델도 있습니다), 최신 Qwen 모델이 가장 폭넓게 제공됩니다. 거리상 가장 가깝다고 확인한 것은 아닙니다. 키는 만든 리전의 주소에서만 동작하며, 다른 주소에 보내면 `401` 이 돌아옵니다. 자세한 이유와 개인정보 국외 이전 주의 사항은 챕터 02 에 있습니다.
>
> (출처: https://www.alibabacloud.com/help/en/model-studio/regions/ · https://www.alibabacloud.com/help/en/model-studio/new-free-quota · 확인일 2026-12-19)

## 폴더 구조

```text
alibaba_cloud_hands_on_lab/
  alibaba-qwen-langchain-lab.html   ← 지금 읽고 있는 문서 (build/ 가 chapters/ 와 labs/ 로 만든 결과물)
  chapters/                         ← 챕터 원고 (Markdown)
  labs/
    qwenlab/                        ← 공용 모듈: 설정, 모델 생성, 리랭커, 테스트용 가짜 서버
    ch03_models/ … ch12_production/ ← 챕터별 실습 코드
    data/                           ← 직접 만든 가상 한국어 데이터 (문서, CSV, 이미지)
    tests/                          ← 전부 오프라인으로 도는 pytest
  research/                         ← 조사 노트 (출처와 확인일 포함)
  related/                          ← 이전에 만든 Alibaba·LangChain 자료
```

이 문서에 나오는 코드는 `labs/` 안의 **실제 파일 그대로**입니다. 문서용으로 따로 줄이거나 고친 복사본이 없고, 문서를 만드는 빌드가 파일을 읽어 넣습니다. 그래서 문서의 코드와 테스트가 통과한 코드가 같습니다.

## 공용 모듈 `qwenlab` 한눈에 보기

모든 챕터의 스크립트는 모델을 직접 만들지 않고 `qwenlab` 의 함수를 씁니다. 모델 이름, 주소, 사고 모드 같은 결정이 한곳에 모여 있어서 챕터마다 반복하지 않고, 모델이 바뀌어도 한 군데만 고치면 됩니다.

| 함수 | 하는 일 |
|---|---|
| `load_settings()` | 환경변수에서 키, 주소(리전/워크스페이스), 모델 이름을 읽습니다 |
| `get_chat_model(role, thinking=…)` | `ChatQwen` 을 만듭니다. `role` 은 `chat`, `cheap`, `reasoning`, `coder`, `vision`, `ocr` |
| `get_structured_model(Schema)` | 구조화 출력용 **별도 인스턴스** (이유는 챕터 03) |
| `get_embeddings()` | `text-embedding-v4` 임베딩 (배치 10개 제한 반영) |
| `get_reranker()` | `qwen3-rerank` 호출 클라이언트 |
| `fakes.*` | 테스트용 가짜 모델, 가짜 임베딩, **DashScope 흉내 서버** |

역할별 기본 모델은 다음과 같습니다 (확인일 2026-12-19, 폐기되면 환경변수로 바꿉니다).

| 역할 | 기본 모델 | 환경변수 |
|---|---|---|
| chat | `qwen3.7-plus` | `QWEN_CHAT_MODEL` |
| cheap | `qwen3.8-flash` | `QWEN_CHEAP_MODEL` |
| reasoning | `qwen4-max` | `QWEN_REASONING_MODEL` |
| coder | `qwen3-coder-flash` | `QWEN_CODER_MODEL` |
| vision | `qwen3.7-plus` | `QWEN_VISION_MODEL` |
| ocr | `qwen-vl-ocr` | `QWEN_OCR_MODEL` |
| 임베딩 | `text-embedding-v4` | `QWEN_EMBED_MODEL` |
| 리랭크 | `qwen3-rerank` | `QWEN_RERANK_MODEL` |

(출처: `research/R2_facts.json`, 공식 문서 · 확인일 2026-12-19)

## '검증했다'는 말의 정확한 뜻

이 실습서를 만든 환경에는 **Alibaba Cloud API 키가 없었습니다.** 그래서 **실제 Qwen 서버를 호출해 성공시킨 코드는 하나도 없습니다.** 모든 코드 블록 머리에 붙은 배지가 그 사실을 정직하게 보여 줍니다.

| 배지 | 뜻 | 이 문서에서 |
|---|---|---|
| `live` | 실제 Qwen 엔드포인트를 호출해 성공 | **없음** |
| `mock` | 가짜 모델 또는 가짜 HTTP 전송으로 오프라인 실행, 요청 형태까지 단언 | 대부분 |
| `signature` | import 와 시그니처만 확인, 실행 안 함 | 외부 서비스가 필요한 일부 (예: Postgres) |
| `illustrative` | 개념 설명용 | 최소한 |

`mock` 이 보장하는 것과 보장하지 않는 것을 구분해 주십시오.

- **보장하는 것**: 코드의 제어 흐름(그래프, 상태, 메모리, 승인 중단), 그리고 **라이브러리가 서버로 보내는 요청의 모양** (경로, 헤더, `enable_thinking`·`tools`·`stream` 같은 본문 필드). 요청 모양은 실제 `ChatQwen`·`OpenAIEmbeddings` 를 가짜 서버에 연결해 확인했습니다.
- **보장하지 않는 것**: 실제 서버의 응답과 모델의 답변 품질, 지연 시간, 한국어 정확도, 서버가 특정 모델에서 특정 옵션을 받아 주는지. 공식 문서에만 있고 실행해 보지 못한 항목은 본문에서 "확인되지 않음" 이라고 적었습니다.

그래서 이 코드를 처음 실제 키로 돌릴 때는 **챕터 12 의 평가 도구와 운영 점검표**를 함께 쓰는 것을 권합니다. 응답 모양이 다르면 `FakeDashScope` 와 실제 응답의 차이를 가장 먼저 의심하십시오.

> [!WARNING] 가격과 모델 이름은 금방 바뀝니다
> 모델 이름, 가격, 주소, 한도는 2026-12-19 에 공식 문서에서 확인한 값입니다. 모델은 폐기되고(예: `qwen-turbo`, `qwen3-max`, `qwen3-coder-plus` 는 이미 목록에서 빠졌습니다) 가격은 바뀝니다. 쓰기 전에 챕터 01 의 확인 방법으로 다시 확인하십시오. 가격표의 일부 모델에는 "한시 할인" 표기가 붙어 있지만 표의 숫자는 정가(Original)이고 실제 할인은 청구서 기준이라고 문서가 밝힙니다.

## 이 실습서의 약속

1. **출처와 확인일**: 사실 주장에는 출처와 확인일을 붙였습니다. 확인하지 못한 것은 확인하지 못했다고 씁니다.
2. **키는 환경변수로만**: 코드, 예시, 로그 어디에도 키를 넣지 않습니다.
3. **사용자 입력은 데이터**: 프롬프트 인젝션 방어와 개인정보 마스킹을 해당 챕터마다 다룹니다. 승인·권한 같은 보안 결정은 프롬프트가 아니라 **코드**가 합니다.
4. **한국어 우선**: 프롬프트, 샘플 데이터, 출력이 한국어입니다. 데이터는 전부 직접 만든 가상 데이터이고 실제 인물·회사·개인정보가 아닙니다.
5. **법률 자문이 아닙니다**: 개인정보 보호법 등 규제 설명은 개발자가 확인할 점을 정리한 것이며, 실제 서비스 전에는 법무·보안 담당자와 확인하십시오.

## 정리

- 이 문서는 계정·키(01-02)에서 시작해 호출(03-04), 챗봇·메모리·RAG(05-07), 에이전트(08-09), 사례(10-11), 운영(12)으로 이어집니다.
- 코드는 `labs/` 의 실제 파일이고, 키 없이도 `pytest` 로 전부 돌아갑니다.
- 모든 코드는 `mock` 입니다. 실제 서버 응답은 확인하지 못했고, 그 한계를 배지와 본문에 밝혔습니다.
- 모델 선택, 사고 모드, 임베딩 배치 같은 결정은 `qwenlab` 한곳에 있습니다.

## 직접 해보기

1. 위 설치 절차대로 환경을 만들고 `python -m pytest -q labs` 를 돌려 통과 개수를 확인해 보십시오. 몇 개가 통과했습니까? (힌트: 마지막 절 "검증 현황" 상자와 비교합니다.)
2. `qwenlab/config.py` 를 열어 `DASHSCOPE_WORKSPACE_ID` 를 설정했을 때 `load_settings()` 가 만드는 `base_url` 이 어떻게 바뀌는지 예측하고, 파이썬 셸에서 확인해 보십시오. `QWEN_REGION` 만 `us` 로 바꾸면 어떻게 되는지도 확인하십시오. (힌트: 환경 매핑을 인자로 넘기면 실제 환경을 건드리지 않습니다. 예: `load_settings({"QWEN_REGION": "us"})`)
3. 본인의 역할에 맞는 추천 경로를 골라 첫 두 챕터의 `직접 해보기` 를 먼저 풀어 보십시오.
