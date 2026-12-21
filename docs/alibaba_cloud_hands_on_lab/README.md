# Alibaba Cloud × Qwen × LangChain × LangGraph — Hands-on Lab

한국어 핸즈온 실습서입니다. Alibaba Cloud Model Studio 의 **Qwen** 모델을 **LangChain** 과 **LangGraph** 로 다루는 방법을, 한국에서 계정을 만드는 일부터 챗봇·메모리·RAG·멀티 에이전트·실전 사례 7가지·운영 가이드까지 **실행 가능한 코드**와 함께 설명합니다.

- **읽는 문서**: [`alibaba-qwen-langchain-lab.html`](alibaba-qwen-langchain-lab.html) (오프라인 단일 파일, 라이트/다크, 코드 복사 버튼, 검색)
- **작성**: Microsoft Korea STU · 기준일 2026-12-19

## 이 폴더에 있는 것

| 경로 | 내용 |
|---|---|
| `alibaba-qwen-langchain-lab.html` | 읽는 문서 (`build/` 가 만든 결과물, 손으로 고치지 않습니다) |
| `chapters/` | 챕터 원고 14개 (Markdown, 00~13) |
| `labs/` | 실습 코드. 공용 모듈 `qwenlab/`, 챕터별 폴더 `ch03_models/` … `ch12_production/`, 가상 데이터 `data/`, 오프라인 테스트 `tests/` |
| `research/` | 조사 노트 (출처와 확인일 포함): 한국 가입, 모델·API, LangChain·LangGraph 연동, 함정 목록 |
| `related/` | 이전에 만든 Alibaba Cloud in Korea 브리핑, LangChain·LangGraph on Foundry 자료 (읽기용 사본) |
| `build/` | 문서 빌더 (`build.py`, 검증 `verify_doc.py`, 사용법 `README.md`) |
| `SPEC.md` | 작성 계약 (폴더 구조, 챕터 문법, 검증 라벨, 품질 기준) |

## 챕터

| # | 제목 |
|---|---|
| 00 | 시작하기 — 이 실습서의 구성과 준비 |
| 01 | Qwen 모델 지형과 API 이해하기 |
| 02 | 한국에서 Qwen 모델 구독하기 |
| 03 | Qwen 첫 호출: SDK부터 LangChain까지 |
| 04 | LangChain으로 Qwen 앱 만들기 |
| 05 | Qwen으로 챗봇 만들기 |
| 06 | 챗봇에 기억 달기: 단기·장기 메모리 |
| 07 | Qwen으로 RAG 만들기 |
| 08 | LangGraph 완전 정복 (Qwen 에이전트 편) |
| 09 | 멀티 에이전트: Supervisor, Handoff, 팀 |
| 10 | 업무 문서와 고객 응대 — 실전 사례 3가지 |
| 11 | 실전 사례 4~7 — 데이터 질의, 코드 리뷰, 영수증, 다국어 응대 |
| 12 | 운영 가이드: 신뢰성·비용·보안·관측·평가·배포 |
| 13 | 부록 — 치트시트, 오류 색인, 용어집, 링크 |

## 빠른 시작

이 폴더(랩 루트)에서 실행합니다. Python 3.12 와 [uv](https://docs.astral.sh/uv/) 가 필요합니다. 이 랩의 파이썬 패키지는 모두 uv 로 관리합니다 (uv 가 없다면 `curl -LsSf https://astral.sh/uv/install.sh | sh`).

```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r labs/requirements.txt -e labs    # 고정 버전 + 공용 모듈 qwenlab
python -m pytest -q labs            # API 키 없이 전부 돕니다
```

실제 Qwen 에 연결하려면 키를 환경변수로만 설정합니다 (코드·git 에 넣지 않습니다).

```bash
cp labs/.env.example labs/.env      # .env 는 git 에서 제외됩니다
export DASHSCOPE_API_KEY="sk-..."
export QWEN_REGION=singapore        # 키를 만든 리전 (서울 리전 없음). us 는 DASHSCOPE_WORKSPACE_ID 도 필요합니다
python labs/ch03_models/02_chatqwen_basics.py
```

문서를 다시 만들려면 (Graphviz 와 `markdown-it-py`, `pygments` 필요):

```bash
python build/build.py               # chapters/ + labs/ → alibaba-qwen-langchain-lab.html
python build/build.py --check       # 쓰지 않고 검증만
```

## 검증 상태 (정직하게)

이 실습서를 만든 환경에는 **Alibaba Cloud API 키가 없었습니다.** 그래서 **실제 Qwen 서버를 호출해 성공시킨 코드는 없습니다.** 코드마다 배지로 표시합니다.

| 배지 | 뜻 |
|---|---|
| `mock` | 가짜 모델 또는 가짜 HTTP 전송(`FakeDashScope`)으로 오프라인 실행. 실제 `ChatQwen`·`OpenAIEmbeddings` 가 보내는 **요청 모양**(경로, 헤더, 본문)까지 단언 |
| `signature` | import·시그니처만 확인 (예: Postgres 가 필요한 부분) |
| `illustrative` | 개념 설명용 |
| `live` | 실제 엔드포인트 호출 성공 — **이 실습서에는 없음** |

- 가격·모델 이름·주소·한도는 2026-12-19 에 공식 문서에서 확인한 값이며 `research/` 에 출처가 있습니다. 확인하지 못한 것은 "확인되지 않음" 으로 적었습니다.
- 개인정보 보호법 등 규제 설명은 법률 자문이 아닙니다.
- 샘플 데이터는 전부 직접 만든 가상 데이터입니다.
