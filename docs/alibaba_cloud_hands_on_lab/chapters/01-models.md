---
title: Qwen 모델 지형과 API 이해하기
subtitle: 어떤 모델을, 어떤 주소로, 어떤 파라미터로 부를지 — 2026년 12월 기준 지도
minutes: 40
level: 입문
---

이 책의 모든 실습은 Alibaba Cloud Model Studio 에서 제공하는 Qwen 모델을 부르는 것에서 시작합니다. 이 장에서는 코드를 쓰기 전에 **지도**부터 그립니다. 모델 이름이 왜 이렇게 많은지, 어떤 이름이 "안전한 별칭"이고 어떤 이름이 "날짜가 박힌 스냅샷"인지, 어느 주소로 어떻게 호출하는지, 비용은 얼마나 드는지를 한 번에 정리합니다.

> [!NOTE] 이 장의 사실은 모두 2026-12-19 에 공식 문서로 확인한 값입니다
> 모델 id·가격·한도는 몇 주 단위로 바뀝니다. 이 장의 표는 "그날의 스냅샷"이라고 생각하고, 코드를 실행하기 전에는 공식 문서(`alibabacloud.com/help/en/model-studio`)의 모델 목록과 가격표를 다시 확인하십시오. 확인하지 못한 항목은 본문에 **확인되지 않음** 으로 표시했습니다. 가격은 별도 표기가 없으면 Singapore(International) 리전, USD, 100만 토큰당, 실시간 호출 기준입니다.

## 이 장에서 배우는 것

모델 계열과 용도, 별칭·스냅샷·폐기된 이름, 리전과 세 가지 엔드포인트, 사고 모드, 도구 호출·구조화 출력·스트리밍·멀티모달·캐시·배치, 속도 제한과 오류 코드, 그리고 "이 일에는 이 모델" 결정표와 호출 1회당 비용을 순서대로 정리합니다.

> [!KOREA] 서울 리전은 없습니다
> 이 장을 쓴 시점에 Model Studio 추론 리전은 베이징, 싱가포르, 프랑크푸르트, 도쿄, 홍콩, 버지니아 6곳이며 **서울(한국) 리전은 목록에 없습니다**. 이 책은 그중 무료 쿼터가 있고(모델마다 다르며 없는 모델도 있습니다) 최신 모델이 폭넓게 제공되는 **싱가포르**를 한국 사용자용 기본으로 합니다. 거리상 가장 가깝다고 확인한 것은 아니며, 일본 안 추론이 필요하면 도쿄를 고려합니다 (챕터 02 2절). 프롬프트에 개인정보를 넣으면 데이터가 국외로 나가는 것이므로, 실제 서비스에서는 법무·보안 검토가 필요합니다 (구체적인 법적 요건은 이 책에서 확인하지 않았습니다 — 직접 확인 필요). (출처: https://www.alibabacloud.com/help/en/model-studio/regions/ · 확인일 2026-12-19)

## 1. 한눈에 보는 Qwen 모델 지형

Model Studio 의 텍스트 생성 모델은 "Max / Plus / Flash" 세 등급으로 이해하면 됩니다. 문서가 가리키는 기본 선택은 다음과 같습니다.

- **기본**: `qwen3.7-plus` — 능력과 비용의 균형
- **최고 성능**: `qwen4-max` — 추론·이해가 중요한 작업
- **비용 우선**: `qwen3.8-flash` — 결과가 요구 수준에 맞는지 먼저 확인한 뒤 사용

(출처: 공식 문서 · 확인일 2026-12-19)

```dot
%% alt: Model Studio API 하나가 세 가지 접속 방식과 여러 Qwen 모델 계열로 이어지는 구조
digraph models {
  rankdir=LR;
  node [shape=box, style=rounded];
  api [label="Model Studio API\n(OpenAI 호환 / DashScope / Anthropic 호환)"];
  text [label="텍스트·멀티모달 대화"];
  spec [label="전문 모델"];
  emb [label="검색 부품"];
  max [label="Max\nqwen4-max\nqwen3.8-max"];
  plus [label="Plus\nqwen3.7-plus"];
  flash [label="Flash\nqwen3.8-flash\nqwen3.7-flash"];
  coder [label="Coder\nqwen3-coder-flash"];
  ocr [label="OCR\nqwen-vl-ocr"];
  omni [label="Omni / 음성\nqwen3.8-omni-flash\nqwen3-asr-flash\nqwen3-tts-flash"];
  e [label="임베딩\ntext-embedding-v4\nqwen3.7-text-embedding"];
  r [label="리랭크\nqwen3-rerank"];
  api -> text; api -> spec; api -> emb;
  text -> max; text -> plus; text -> flash;
  spec -> coder; spec -> ocr; spec -> omni;
  emb -> e; emb -> r;
}
```

### 1.1 계열별 정리

| 계열 | 대표 id | 한 줄 설명 | 출처 라벨 |
|---|---|---|---|
| Max | `qwen4-max`, `qwen3.8-max` | 최상위 성능. 1M 컨텍스트, 이미지·비디오 입력 | 공식 문서 |
| Plus | `qwen3.7-plus` | 균형형 기본 모델. 1M 컨텍스트, 출력 최대 128k | 공식 문서 |
| Flash | `qwen3.8-flash`, `qwen3.7-flash` | 저가·저지연. 대량 처리와 분류·추출에 적합 | 공식 문서 |
| Coder | `qwen3-coder-flash` | 코드 특화. 다만 문서가 "범용 최신 모델 사용"을 권장 | 공식 문서 |
| VL / OCR | `qwen3-vl-plus`, `qwen-vl-ocr`, `qwen3.5-ocr` | Plus/Max/Flash 가 이미지·비디오를 직접 이해하므로 VL 은 보조. OCR 은 문서 인식 특화 | 공식 문서 |
| Omni | `qwen3.8-omni-flash` | 텍스트·이미지·오디오·비디오 입력, 오디오 최대 3시간 | 공식 문서 |
| ASR / TTS | `qwen3-asr-flash`, `qwen3-tts-flash` | 음성 인식(초 단위 과금), 음성 합성(글자 단위 과금) | 공식 문서 |
| 번역 | `qwen-mt-flash`, `qwen-mt-plus` | 다국어 번역 전용, 도구 호출 미지원 | 공식 문서 |
| 임베딩 | `text-embedding-v4`, `qwen3.7-text-embedding` | 텍스트 → 벡터 (한국어 포함 다국어) | 공식 문서 |
| 리랭크 | `qwen3-rerank` | 질의와 문서의 관련도 재정렬 | 공식 문서 |
| 이미지·비디오 생성 | — | 이 책 범위 밖 | — |

(출처: 공식 문서 · 확인일 2026-12-19)

Model Studio 에는 Qwen 외에도 deepseek-v4 계열, glm-5.x, kimi-k3.x, MiniMax-M2.5 같은 **서드파티 모델**이 같은 API 로 호스팅됩니다. 이 책은 Qwen 만 다루지만, 모델 이름만 바꿔서 비교해 볼 수 있다는 점은 기억해 두십시오. (출처: 공식 문서 · 확인일 2026-12-19)

### 1.2 컨텍스트와 최대 출력

| 모델 | 컨텍스트 | 최대 출력 | 사고 모드 |
|---|---|---|---|
| `qwen4-max` | 1M (입력 최대 991,808) | 131,072 (사고 시 사고+출력 262,144) | 하이브리드, **기본 ON** |
| `qwen3.8-max` | 1M | 128k | 하이브리드, 기본 ON |
| `qwen3.7-plus` | 1M | 128k | 하이브리드, 기본 ON |
| `qwen3.8-flash` | 1M | 128k | 하이브리드, 기본 ON |
| `qwen3.7-flash` | 1M | 64k | 하이브리드, 기본 ON |
| `qwen-plus` | 1M | 확인되지 않음 | 하이브리드, **기본 OFF** |
| `qwen-flash` | 1M | 확인되지 않음 | 하이브리드, **기본 OFF** |
| `qwen-max` | 32k | 확인되지 않음 | 없음 |
| `qwen-long` | 10M | 확인되지 않음 | 없음 (도구 호출 미지원) |
| `qwen4-35b-a3b` (오픈웨이트) | 1M | 확인되지 않음 | 하이브리드 |
| `qwen3.8-2.4t-a95b` (오픈웨이트) | 262,144 (확장 시 약 1.01M) | 확인되지 않음 | **사고 전용** |

(출처: 공식 문서 · 확인일 2026-12-19)

> [!NOTE] 서드파티 수치와 공식 수치가 다를 때
> 한 서드파티 사이트는 `qwen4-max` 의 최대 출력을 "393K"라고 적었지만 공식 문서는 131,072(비사고)/262,144(사고 포함)입니다. 이 책은 공식 수치를 따릅니다. 또 오픈 `qwen3.5` 계열은 문서의 표마다 컨텍스트가 256k 로도, 32k(출력 8k)로도 적혀 있어 **서로 충돌**합니다. 쓰기 전에 직접 확인하십시오.

### 1.3 별칭과 스냅샷

모델 id 는 두 종류입니다.

- **별칭(안정 이름)**: `qwen3.7-plus`, `qwen-plus`, `qwen3.8-flash` 처럼 날짜가 없는 이름. 서비스가 뒤에서 가리키는 버전을 관리합니다. 예: `qwen3.7-plus` 는 `qwen3.7-plus-2026-05-26` 과, `qwen-plus` 는 `qwen-plus-2025-12-01` 과, `qwen-flash` 는 `qwen-flash-2025-07-28` 과 같은 능력입니다.
- **스냅샷(고정 버전)**: `qwen3.7-plus-2026-05-26`, `qwen3.8-max-0902` 처럼 날짜나 번호가 붙은 이름. 결과를 재현해야 할 때 씁니다.

그런데 속도 제한에서 큰 차이가 납니다. 같은 모델이라도 **스냅샷의 RPM/TPM 이 별칭보다 훨씬 낮습니다**. 예를 들어 Singapore 에서 `qwen3.7-plus` 는 15,000 RPM / 5M TPM 이지만 `qwen3.7-plus-2026-05-26` 은 60 RPM / 1M TPM 입니다 (출처: 공식 문서 · 확인일 2026-12-19).

> [!TIP] 실습 코드는 별칭을 씁니다
> 이 책의 코드는 별칭(`qwen3.7-plus` 등)을 기본값으로 하고, 모델 id 는 환경변수로 바꿀 수 있게 만듭니다. 재현성이 꼭 필요한 평가 실험에서만 스냅샷을 쓰십시오.

### 1.4 오픈웨이트 모델과 라이선스

Qwen 은 가중치를 공개한 모델도 있고, 같은 모델을 Model Studio 에서 API 로도 호스팅합니다.

| 모델 | 구조 | 라이선스 | 비고 |
|---|---|---|---|
| `Qwen4-35B-A3B` | 네이티브 멀티모달 MoE, 총 약 35B / 활성 약 3.8B, 컨텍스트 1,048,576 | **Apache-2.0** (Hugging Face 카드) | 2026년 12월 초 공개. vLLM·SGLang·llama.cpp·MLX·Ollama 지원. 호스팅 id `qwen4-35b-a3b` |
| `Qwen3.8-2.4T-A95B` | 초대형, 텍스트 전용, 사고 전용 | **커스텀 "Qwen3.8-Max License"** (HF `license: other`) | MAU 1억 초과 또는 월 매출 $20M 초과 제품은 모델명 표기, 12개월 매출 $50M 초과 MaaS/AI 어시스턴트 사업은 별도 라이선스 |
| `Qwen3.8-27B` | 중형 | 확인되지 않음 (이번에 모델 카드로 재확인하지 못함) | 호스팅 id `qwen3.8-27b` |
| Qwen3.5 / 3.6 오픈 모델 | — | 확인되지 않음 | 호스팅 id 다수 |

(출처: Hugging Face 모델 카드·LICENSE, 공식 문서 · 확인일 2026-12-19)

> [!WARNING] "오픈 모델 = 마음대로 써도 된다"가 아닙니다
> 같은 Qwen 이라도 라이선스가 모델마다 다릅니다. 제품에 넣기 전에 해당 모델 카드의 LICENSE 를 직접 읽으십시오.

### 1.5 이미 사라진 모델 이름 (인터넷 튜토리얼의 함정)

2026년 10월 10일에 다음 id 들이 폐기되었습니다. 오래된 블로그나 예제가 아직 이 이름을 쓰고 있습니다.

| 폐기된 id | 대신 쓸 것 |
|---|---|
| `qwen-turbo` (+ realtime) | `qwen3.8-flash` 또는 `qwen3.7-flash` |
| `qwen3-max`, `qwen3-max-preview` | `qwen4-max` 또는 `qwen3.8-max` |
| `qwen3-coder-plus`, `qwen-coder-plus` | `qwen3-coder-flash` 또는 범용 `qwen3.7-plus` |
| `qwen3-vl-flash`, `qwen-vl-max`, `qwen-vl-plus` | `qwen3.7-plus` (이미지·비디오 직접 이해) |
| `qwq-plus`, `qwen-tts` | 사고 모드가 있는 `qwen3.7-plus` / `qwen3-tts-flash` |

그 밖에 qwen3-32b/8b/235b-a22b 등 일부 오픈 id, deepseek-v3/r1, kimi-k2-thinking 도 같은 공지에 있습니다. 또 `qwen4-max-preview` 는 `qwen4-max` 로 자동 연결됩니다. 이 목록이 전부라는 보장은 없으므로, `404 model_not_found` 가 나오면 id 오타·리전·폐기 여부를 차례로 확인하십시오. (출처: 공식 폐기 공지 2026-07-06 · 확인일 2026-12-19)

문서끼리도 어긋납니다. 배치 문서는 아직 `qwen-vl-max-latest` 같은 옛 id 를 예시로 보여 주므로, 가격표와 폐기 공지를 더 최신으로 취급하십시오.

## 2. 리전과 엔드포인트

### 2.1 리전

| 리전 | 리전 ID | 참고 |
|---|---|---|
| 싱가포르 | `ap-southeast-1` | **이 책의 기본.** 무료 쿼터는 싱가포르에만 있고 모델마다 따로입니다(대체로 모델당 100만 토큰, 90일이지만 **무료 쿼터가 없는 모델도 있으니** 쓸 모델을 콘솔에서 확인). 최신 모델 |
| 도쿄 | `ap-northeast-1` | 워크스페이스 도메인만 지원 |
| 홍콩 | `cn-hongkong` | 싱가포르보다 모델이 적은 것으로 보임 (정확한 목록은 확인되지 않음) |
| 베이징 | `cn-beijing` | 모델이 가장 넓지만(일부 모델은 베이징 전용) 데이터가 중국 본토에 놓임 |
| 프랑크푸르트 | `eu-central-1` | 워크스페이스 도메인만 지원 |
| 버지니아 | `us-east-1` | 미국 배포 범위. 공식 문서에 공유 도메인이 없어 워크스페이스 도메인이 필요합니다 (챕터 02 4.2절) |

(출처: https://www.alibabacloud.com/help/en/model-studio/regions/ · https://www.alibabacloud.com/help/en/model-studio/new-free-quota · 확인일 2026-12-19)

두 가지를 구분해야 합니다. **리전**은 접속점이자 데이터 저장 위치이고, 가격표의 **서비스 배포 범위**(International / Global / US / EU / Japan)는 추론이 실제 도는 곳입니다. 같은 모델도 Global 범위가 더 싼 경우가 있습니다 (예: `qwen3.8-flash` International $0.15/$0.47, Global $0.113/$0.382).

> [!WARNING] 키·엔드포인트·모델 목록은 리전마다 따로입니다
> 싱가포르에서 만든 키를 베이징 주소로 보내면 `401 InvalidApiKey` 가 납니다. 키 값이 맞아도 리전이 다르면 인증이 실패합니다.

### 2.2 접속 주소 세 종류

```dot
%% alt: 내 코드가 OpenAI SDK나 LangChain으로 호환 주소, 네이티브 주소, Anthropic 호환 주소에 접속하는 경로
digraph endpoints {
  rankdir=LR;
  node [shape=box, style=rounded];
  app [label="내 코드\n(OpenAI SDK, LangChain)"];
  ws [label="워크스페이스 도메인 (권장)\n{WorkspaceId}.ap-southeast-1\n.maas.aliyuncs.com"];
  legacy [label="기존 DashScope 도메인\ndashscope-intl.aliyuncs.com"];
  trial [label="체험 도메인\ntrial.ap-southeast-1\n.maas.aliyuncs.com"];
  sg [label="싱가포르 리전\n모델·키·데이터"];
  app -> ws [label="운영"];
  app -> legacy [label="기존 코드"];
  app -> trial [label="시험 전용"];
  ws -> sg; legacy -> sg; trial -> sg;
}
```

| 비교 | 워크스페이스 도메인 (권장) | 기존 DashScope 도메인 | 체험 도메인 |
|---|---|---|---|
| 형식 | `{WorkspaceId}.{region}.maas.aliyuncs.com` | 싱가포르 `dashscope-intl.aliyuncs.com` | `trial.{region}.maas.aliyuncs.com` |
| 요청 타임아웃 | 3600초 | 600초 | 600초 |
| 요청 본문 한도 | 128 MiB | 16 MiB | 확인되지 않음 |
| SLA | 99.9% | 99.9% | 없음 |
| 키 | **해당 워크스페이스의** 키 | 같은 리전의 아무 워크스페이스 키 | 같은 리전의 아무 키 |
| 속도 제한 | 모델별, 계정 단위 합산 | 동일 | RPM 1000(계정 단위) |
| 비고 | 신기능은 여기로 | **2026-09-30 이후 신기능 없음.** 기존 코드는 계속 동작. 프랑크푸르트·도쿄는 미지원 | 운영 비권장 |

(출처: 공식 문서 · 확인일 2026-12-19)

`{WorkspaceId}` 는 콘솔의 워크스페이스 상세 페이지에서 확인합니다. 이 책의 코드는 워크스페이스 ID 를 환경변수로 받고, 없으면 싱가포르·베이징은 기존 DashScope 도메인으로 폴백하도록 만듭니다. 버지니아(`QWEN_REGION=us`)는 폴백할 공유 도메인이 문서에 없어서 워크스페이스 ID 나 전체 주소(`DASHSCOPE_BASE_URL`) 가 없으면 코드가 오류로 알려 줍니다 (챕터 02 4.2절).

> [!NOTE] 구독형 키를 헷갈리지 마십시오
> `sk-sp-` 로 시작하는 Token Plan 키와 Coding Plan 주소(`coding-intl.dashscope.aliyuncs.com/v1`)는 **대화형 코딩 도구 전용**입니다. 일반 API 주소에 쓰면 401 이 납니다.

### 2.3 호환 계층 비교

같은 모델을 네 가지 모양으로 부를 수 있습니다. 각각 경로 끝부분(`…/compatible-mode/v1`, `…/api/v1`, `…/apps/anthropic`)이 다릅니다.

| 계층 | 경로 | 언제 쓰나 | 주의 |
|---|---|---|---|
| OpenAI 호환 — Chat Completions | `/compatible-mode/v1/chat/completions` | **이 책의 기본.** OpenAI SDK, LangChain `ChatOpenAI` 그대로 | 표준에 없는 파라미터는 `extra_body` 로 |
| OpenAI 호환 — Responses | `/compatible-mode/v1/responses` | 내장 도구(웹 검색·코드 인터프리터 등), `previous_response_id` 로 대화 상태 유지 | 입력이 컨텍스트의 약 80% 를 넘으면 **조용히 잘림**. 나열되지 않은 OpenAI 파라미터는 무시 |
| DashScope 네이티브 | `/api/v1/services/aigc/...` | 네이티브 전용 기능이 필요할 때 | 스트리밍은 헤더 `X-DashScope-SSE: enable`, 도구는 `result_format=message`, 사고 모델은 `incremental_output=true` |
| Anthropic 호환 | `/apps/anthropic/v1/messages` | Claude 계열 도구·SDK 를 연결할 때 | `/v1/messages` 만 있음(`/v1/models` 는 404). base URL 을 `/v1/` 로 끝내지 말 것 |

(출처: 공식 문서 · 확인일 2026-12-19)

네이티브 전용으로 알려진 기능은 로컬 파일 경로 입력(SDK), `vl_high_resolution_images`·`max_pixels` 같은 해상도 제어, 임베딩의 `text_type`·`instruct`·`output_type`(dense/sparse), OCR 의 내장 작업과 회전 보정입니다.

> [!WARNING] 리랭크는 경로가 한 번 더 다릅니다
> 리랭크의 OpenAI 호환 경로는 `/compatible-mode/v1` 이 아니라 `/compatible-api/v1/reranks` 이고, 본문이 평평합니다(`query`, `documents`, `top_n`, `instruct`, `return_documents`). 리랭크 문서에는 **싱가포르 예시가 있습니다**: `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-api/v1/reranks` (DashScope 네이티브 경로 `/api/v1/services/rerank/text-rerank/text-rerank` 도 같은 호스트로 예시가 있습니다). 싱가포르 모델 목록에 있는 리랭크 모델은 `qwen3-rerank` 하나이고(요청당 문서 500개, 요청당 최대 120,000 토큰), 가격은 입력 100만 토큰당 $0.1 에 무료 쿼터 100만 토큰으로 표시됩니다. `gte-rerank` 는 2026-05-30 에 종료되었고, `gte-rerank-v2`·`qwen3-vl-rerank` 는 베이징 쪽 모델입니다(OpenAI 호환 경로에서는 `model_not_supported`). 문서끼리 어긋나는 값도 있습니다: 문서 한 건당 토큰 한도가 리랭크 안내 페이지에는 32,768, API 레퍼런스에는 4,000 으로 적혀 있어 긴 문서는 직접 확인하십시오. API 레퍼런스의 호환 API 설명에는 `qwen3.7-text-rerank` 가 한 번 언급되지만 모델 표·가격표에는 없어서 사용 가능 리전과 가격은 **확인되지 않음** 이므로 이 책은 `qwen3-rerank` 를 씁니다. 싱가포르 예시는 모두 워크스페이스 도메인이고, 기존 DashScope 도메인에서 `/compatible-api/` 가 열려 있는지는 문서에서 확인하지 못했습니다. 리랭크를 쓸 때는 워크스페이스 ID 를 설정하는 쪽이 안전합니다. (출처: https://www.alibabacloud.com/help/en/model-studio/text-rerank-api · https://www.alibabacloud.com/help/en/model-studio/rerank · 확인일 2026-12-19)

### 2.4 첫 호출 모양

상태: `illustrative` (개념 설명용, 실행하지 않음)

```python
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.environ["DASHSCOPE_API_KEY"],          # 코드에 키를 쓰지 않는다
    base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
)
resp = client.chat.completions.create(
    model="qwen3.7-plus",
    messages=[{"role": "user", "content": "서울 지하철 2호선을 한 문장으로 소개해 주세요."}],
    extra_body={"enable_thinking": False},             # 비표준 파라미터는 extra_body
)
print(resp.choices[0].message.content)
```

두 가지만 기억하십시오. 키는 환경변수 `DASHSCOPE_API_KEY` 에서 읽고, `enable_thinking` 같은 비표준 파라미터는 OpenAI SDK 의 `extra_body` 에 넣습니다 (원시 HTTP 본문에서는 최상위 키입니다).

## 3. 사고(thinking) 모드

### 3.1 켜고 끄는 법

현재 주력 모델(qwen4-max, qwen3.8-*, qwen3.7-*, qwen3.6-*, qwen3.5-*)은 **하이브리드**이며 사고가 **기본 ON** 입니다. 반면 `qwen-plus`, `qwen-flash`, `qwen3-vl-plus` 는 기본 OFF 입니다. 요청마다 파라미터로 바꿉니다.

| 파라미터 | 뜻 | 메모 |
|---|---|---|
| `enable_thinking` | `true`/`false` 로 사고 켜기·끄기 | 사고 스위치가 없는 모델에 보내면 오류 |
| `thinking_budget` | 사고에 쓸 최대 토큰 수 | 양의 정수. **0 은 무효** |
| `reasoning_effort` | 사고 강도 (`qwen4-max`: none/low/high/xhigh, 기본 high) | qwen3.8-* 는 기본 xhigh, low=4,096, medium=16,384 토큰 |
| `preserve_thinking` | 이전 턴의 사고 내용을 다시 보냄 | 다시 보낸 사고는 **입력**으로 과금. qwen4/3.8 기본 true, 3.7/3.6 기본 false |
| `max_completion_tokens` | 응답 + 사고의 최대 토큰 | `max_tokens` 는 이 이름으로 대체 권장 |

(출처: 공식 문서 · 확인일 2026-12-19)

사고 내용은 응답의 `reasoning_content` 필드(스트리밍은 `delta.reasoning_content`)로 오고, 최종 답은 `content` 로 옵니다.

상태: `illustrative`

```python
stream = client.chat.completions.create(
    model="qwen4-max",
    messages=[{"role": "user", "content": "17 × 23 을 단계별로 계산해 주세요."}],
    stream=True,                                       # 사고가 길어질 수 있어 스트리밍을 권장한다 (일부 오픈소스 모델은 필수)
    stream_options={"include_usage": True},
    extra_body={"enable_thinking": True, "thinking_budget": 2000},
)
for chunk in stream:
    if chunk.choices:
        delta = chunk.choices[0].delta
        print(getattr(delta, "reasoning_content", None) or delta.content or "", end="")
    elif chunk.usage:                                  # 마지막 청크: choices 가 비어 있다
        print("\n토큰:", chunk.usage.total_tokens)
```

### 3.2 비용

- 사고 토큰은 **출력 토큰으로 과금**됩니다. 사고가 생성되지 않으면 비사고 가격이 적용됩니다.
- `qwen3.7-plus` 같은 최신 모델은 사고·비사고의 출력 단가가 같습니다. 반면 옛 `qwen-plus` 는 사고 출력이 **$4.0**(비사고 $1.2)로 더 비쌉니다.
- 사고를 끄면 지연이 60~75% 줄어든다는 것이 문서의 설명입니다 (벤더 주장).
- 사고 3,000 토큰 + 답변 500 토큰이면 출력 3,500 토큰입니다. 이 계산은 4.1절 끝에 있습니다.

### 3.3 사고 모드의 함정

| 증상 | 원인 | 해결 |
|---|---|---|
| 400 `parameter.enable_thinking only support stream call` | **일부 오픈소스** 사고 모델(예: `qwen3.5-27b`, `qwen3.5-122b-a10b`)을 비스트리밍으로 호출 | `stream=True` 로 바꾸거나 `enable_thinking=false`. 상용 하이브리드 모델(`qwen-plus`, `qwen-flash` 등)은 문서상 사고 ON 비스트리밍도 지원 |
| 400 `InvalidParameter` (사고 전용 모델에 `enable_thinking=false`) | `qwen3.8-2.4t-a95b` 같은 사고 전용 모델은 끌 수 없음 | 사고 모델을 쓰거나 하이브리드 모델로 변경 |
| 400 `InvalidParameter.NotSupportEnableThinking` | 스위치가 없는 모델에 `enable_thinking` 전달 | 파라미터 제거 |
| `thinking_budget` 와 `reasoning_effort` 동시 지정 시 오류 | qwen4-max, qwen3.8-*, qwen3.6-flash 등에서 둘 중 하나만 허용 | 하나만 사용 |
| `content` 가 비어 있고 `finish_reason=length` | 사고가 `max_completion_tokens` 를 다 씀 | 예산을 늘리거나 `thinking_budget` 로 제한 |
| `tool_choice` 로 함수를 강제하면 오류 | 사고 모드에서는 지정 함수·`required` 불가 | `enable_thinking=false` |

(출처: https://www.alibabacloud.com/help/en/model-studio/deep-thinking · 공식 문서 · 확인일 2026-12-19)

> [!TIP] 샘플링 값
> 공식 권장 샘플링(qwen4 계열)은 사고 모드 `temperature=1.0`, `top_p=0.95`, 비사고 모드 `temperature=0.7`, `top_p=0.8`, `top_k=20` 입니다. `temperature` 는 [0, 2) 범위이고, `temperature` 와 `top_p` 는 하나만 조절하는 편이 안전합니다. qwen3.8 의 사고 모드는 0.6 미만을 0.6 으로 보정합니다.

## 4. 어떤 일에 어떤 모델을 쓸까

### 4.1 가격표와 호출 1회 비용

계산식: `(입력 × 입력단가 + 출력 × 출력단가) ÷ 1,000,000`. 아래 "1회 비용"은 **입력 1,000 토큰 + 출력 500 토큰, 비사고, 캐시 없음** 기준입니다.

| 모델 | 입력 | 출력 | 1회 비용 (USD) | 1만 회 (USD) |
|---|---:|---:|---:|---:|
| `qwen3.7-flash` | 0.03 | 0.13 | 0.000095 | 0.95 |
| `qwen-vl-ocr` | 0.07 | 0.16 | 0.00015 | 1.5 |
| `qwen4-35b-a3b` | 0.06 | 0.36 | 0.00024 | 2.4 |
| `qwen-flash` | 0.05 | 0.4 | 0.00025 | 2.5 |
| `qwen3.8-flash` | 0.15 | 0.47 | 0.000385 | 3.85 |
| `qwen-plus` | 0.4 | 1.2 | 0.001 | 10 |
| `qwen3-coder-flash` | 0.3 | 1.5 | 0.00105 | 10.5 |
| `qwen3.7-plus` | 0.4 | 1.6 | 0.0012 | 12 |
| `qwen4-max` | 1.5 | 4.5 | 0.00375 | 37.5 |
| `qwen3.8-max` | 2 | 6 | 0.005 | 50 |
| `qwen3.7-max` | 2.5 | 7.5 | 0.00625 | 62.5 |

임베딩 `text-embedding-v4` 는 입력만 $0.07, 리랭크 `qwen3-rerank` 는 $0.1 입니다. 긴 입력은 구간 단가가 오릅니다. `qwen3.7-flash` 는 ≤32K 가 위 값이고 32K~256K 는 0.10/0.40, `qwen3.7-plus` 는 256K 초과 시 1.2/4.8, `qwen-plus` 는 사고 출력이 $4.0, `qwen3-coder-flash` 는 입력이 길수록 최대 1.6/9.6 까지 오릅니다. 최신 플래그십(`qwen4-max`)은 구간 구분이 없습니다. (출처: 공식 문서 · 확인일 2026-12-19)

> [!COST] 표의 가격은 정가(Original)이고, 일부 모델에는 "한시 할인" 표기가 따로 붙습니다
> 가격표는 "다음 표는 정가(Original prices)이며 일부 모델은 기간 한정 할인을 제공한다"고 밝힙니다. `qwen3.7-plus` 의 0~256K 구간은 입력 $0.4 / 출력 $1.6 이 **정가**이고 옆에 "한시 20% 할인" 표기가 붙어 있습니다. 표의 $0.4/$1.6 은 할인이 적용된 값이 **아니므로** 이 장의 계산은 정가 기준입니다. 문서는 할인 표기가 참고용이고 실제 할인은 청구서 기준이라고 하며 종료일도 적지 않았습니다 (확인되지 않음). 그러니 할인을 예산에 넣지 말고, 청구서에 할인이 나타나면 그만큼 덜 드는 것으로 보십시오. (출처: https://www.alibabacloud.com/help/en/model-studio/model-pricing · 확인일 2026-12-19)

사고를 켜고 사고 3,000 토큰이 더 생기면 출력이 3,500 토큰이 되어 `qwen3.7-plus` 는 약 $0.006, `qwen4-max` 는 약 $0.017, `qwen3.8-flash` 는 약 $0.0018 입니다. 사고 토큰 수는 질문에 따라 크게 달라지므로 이것은 예시일 뿐입니다. 환율 환산은 이 책에서 하지 않았습니다 (확인되지 않음). (비용은 위 가격표로 직접 계산한 값)

### 4.2 결정표

| 하려는 일 | 1순위 | 대안 | 이유 |
|---|---|---|---|
| 일반 대화·요약·RAG 답변 생성 | `qwen3.7-plus` | `qwen3.8-flash` | 문서 기본 권장, 1M 컨텍스트 |
| 대량 분류·추출·전처리 | `qwen3.8-flash` | `qwen3.7-flash` (짧은 입력) | 비용 최소, 결과 검증 후 사용 |
| 어려운 추론·에이전트 계획 | `qwen4-max` (사고 ON) | `qwen3.8-max` | 플래그십, `reasoning_effort` 로 강도 조절 |
| 코드 작성·리뷰 | `qwen3.7-plus` | `qwen3-coder-flash` | 문서가 범용 최신 모델을 권장 |
| 이미지·스크린샷 이해 | `qwen3.7-plus` | `qwen3-vl-plus` | 별도 VL 불필요 |
| 문서·표·영수증 OCR | `qwen-vl-ocr` | `qwen3.5-ocr` | 내장 작업(문서 파싱·표·핵심 정보), 한국어 지원 명시 |
| 음성 → 텍스트 | `qwen3-asr-flash` | `qwen3.8-omni-flash` | 초 단위 과금 |
| 텍스트 → 음성 | `qwen3-tts-flash` | — | 10,000자당 $0.1, 한글 한 글자 = 1자 |
| 임베딩 | `text-embedding-v4` | `qwen3.7-text-embedding` | 아래 설명 |
| 리랭크 | `qwen3-rerank` | — | 싱가포르 문서·가격($0.1/M)이 있는 텍스트 리랭크. `qwen3.7-text-rerank` 는 호환 API 설명에 이름만 나와 확인되지 않음 |
| 번역 | `qwen3.7-plus` | `qwen-mt-flash` | 번역 전용 모델은 도구 호출 불가 |
| 초장문(수백만 토큰) 문서 | `qwen3.7-plus` (1M) | `qwen-long` (10M) | `qwen-long` 은 도구 호출 불가 |

이 책의 기본 설정은 `chat=qwen3.7-plus`, `cheap=qwen3.8-flash`, `reasoning=qwen4-max`, `embedding=text-embedding-v4`, `rerank=qwen3-rerank` 입니다.

> [!NOTE] 임베딩은 왜 `text-embedding-v4` 인가
> 임베딩 문서(2026-11-10)는 `qwen3.7-text-embedding` 을 우선 소개합니다. 같은 가격($0.07)에 201개 언어를 지원하고 지시문·희소 벡터를 쓸 수 있으며, 문서는 v4 대비 지시 따르기 +16.4%, 희소 +8.4% 라고 적었습니다 (**벤더 주장**). 그런데 임베딩·리랭크 가이드(2026-11-02)는 여전히 `text-embedding-v4` + `qwen3-rerank` 를 권장하고, v4 는 문서와 리전 커버리지가 더 넓습니다. 그래서 책의 기본은 v4 로 두고, 모델 id 를 환경변수로 바꿔 `qwen3.7-text-embedding` 으로 갈아타 보는 실험을 연습문제로 둡니다. 임베딩 모델을 바꾸면 벡터 공간이 달라지므로 **인덱스를 다시 만들어야** 합니다.

사양 비교: `text-embedding-v4` 는 차원 2048/1536/**1024**(기본)/768/512/256/128/64, 배치 10개, 텍스트당 8,192 토큰, 100+ 언어, 1,800 RPM 입니다. `qwen3.7-text-embedding` 은 차원 2560/2048/1536/**1024**(기본)/768/512/256, 배치 20개(배치당 128K 토큰), 201개 언어, 2,000 RPM 이고 텍스트당 입력 한도는 확인되지 않았습니다. 차원 파라미터는 OpenAI SDK 에서 `dimensions`, DashScope 네이티브에서 `dimension` 입니다. (출처: 공식 문서 · 확인일 2026-12-19)

리랭크 `qwen3-rerank` 의 한도는 문서 500개, 항목당 4,000 토큰, 요청당 120,000 토큰입니다. 한도를 넘으면 **잘라 주지 않고 400** 을 돌려줍니다. 비용은 `질의 토큰 × 문서 수 + 문서 토큰` 입니다. 점수는 0~1 이지만 **한 요청 안에서만** 상대적으로 의미가 있습니다.

## 5. 도구 호출과 구조화 출력

### 5.1 도구 호출 (Function Calling)

- `qwen4-max`, `qwen3.8-max/flash`, `qwen3.7-plus/flash/max`, `qwen-max` 등 주요 모델은 함수 호출을 지원합니다. `parallel_tool_calls` 의 기본값은 `true` 입니다.
- `qwen-mt-*`, `qwen-long`, `qwen-plus-character` 는 **도구 호출을 지원하지 않습니다**.
- `qwen3-coder-flash` 는 함수 호출은 되지만 내장 도구(웹 검색 등)는 안 됩니다.
- `tool_choice` 는 `auto`, `none`, 지정 함수를 지원하며 Qwen 은 **`required` 를 지원하지 않습니다**. 사고 모드에서는 지정 함수 강제도 불가능하므로, 도구를 반드시 호출시키려면 `enable_thinking=false` 로 끕니다.
- 배열·객체 인자를 스트리밍하려면 `tool_stream=true` 를 씁니다.
- `assistant` 메시지의 `tool_calls` 다음에는 같은 `tool_call_id` 를 가진 `tool` 메시지가 와야 하며, 순서가 틀리면 400 입니다.

(출처: 공식 문서 · 확인일 2026-12-19)

### 5.2 구조화 출력

| 모드 | 요청 | 조건 |
|---|---|---|
| JSON 모드 | `response_format={"type": "json_object"}` | 프롬프트에 **"JSON"** 이라는 단어가 있어야 함 (없으면 400) |
| JSON 스키마 | `response_format={"type": "json_schema", "json_schema": {"name": ..., "schema": {...}, "strict": True}}` | 지원 모델이 제한적, 일부 스키마 키워드 거부 |

(출처: 공식 문서 · 확인일 2026-12-19)

- 구형 Qwen3.5/3.6 과 `qwen-plus`/`qwen-flash` 는 비사고 모드에서만 `json_object` 를 지원합니다.
- 구조화 출력과 `max_tokens` 를 함께 쓰지 마십시오.
- `multipleOf`, `uniqueItems`, `contains`, `patternProperties`, `propertyNames` 같은 스키마 키워드는 400 으로 거부됩니다.
- 이미지 같은 멀티모달 입력이 있으면 `json_object` 로 폴백합니다.

> [!WARNING] 문서가 서로 다른 말을 합니다 — json_schema 지원 범위
> 모델별 기능 표는 `qwen4-max`, `qwen3.7-plus/flash/max`, `qwen3.8-max/flash` 가 구조화 출력 "Supported" 라고 하지만, 구조화 출력 페이지의 비교표는 json_schema 가 "일부 qwen-plus 에만" 된다고 적었습니다. 그래서 이 책의 코드(챕터 03 5절)는 **함수 호출(`function_calling`) 방식을 기본**으로 쓰고, `json_schema` 를 먼저 시도하는 경로(`extract_auto`)는 **400 을 받으면 `function_calling` 으로 내려갑니다**. `json_object` 모드는 프롬프트에 "JSON" 이라는 단어가 있을 때 쓰는 선택지입니다. 어느 방식이든 모델이 약속한 JSON 을 항상 지킨다고 믿지 말고, 파싱 후 Pydantic 으로 검증하십시오.

## 6. 스트리밍과 사용량

- 스트리밍은 SSE 입니다. 비스트리밍은 `choices[0].message.content`, 스트리밍은 `choices[0].delta.content` 에 글자가 오고 `data: [DONE]` 으로 끝납니다.
- 토큰 사용량이 필요하면 `stream_options={"include_usage": True}` 를 줍니다. **`stream=True` 일 때만** 유효하고 비스트리밍에 넣으면 오류입니다. 마지막 청크는 `choices=[]` 이고 `usage` 가 들어 있습니다.
- 과금은 스트리밍과 비스트리밍이 같습니다. 중간에 끊으면 서버가 종료 요청을 받기 전까지 생성된 출력만 과금됩니다.
- 사고가 길어질 수 있으므로 사고 모델은 스트리밍이 사실상 기본입니다 (상용 하이브리드 모델은 비스트리밍도 되지만, 일부 오픈소스 사고 모델은 스트리밍만 됩니다). 워크스페이스 도메인의 타임아웃은 3,600초, 기존 도메인은 600초입니다.

(출처: 공식 문서 · 확인일 2026-12-19)

## 7. 멀티모달 입력

Plus/Max/Flash 는 같은 `chat.completions` 호출에서 이미지·비디오를 받습니다.

| 입력 | 형식 | 한도 |
|---|---|---|
| 이미지 | `image_url` 파트에 `https://` URL 또는 `data:image/png;base64,...` | BMP/JPEG/PNG/TIFF/WEBP/HEIC (4K 초과는 JPEG/PNG 만). URL 200 MiB, Base64 50 MiB. 요청 본문 128 MiB. 최대 2048장(qwen4-max·3.8·3.7-plus), 구 모델 256장 |
| 비디오 | 비디오 URL(최대 2GB, qwen3.8/3.7 은 2초~2시간) 또는 이미지 리스트(4~8000장) | 최대 64개, `fps` 0.1~10 (기본 2). Base64 는 10 MB 미만. **비디오에서 오디오는 이해하지 못함** |
| 오디오 | `input_audio` 파트 (mp3/wav) | **Omni 모델만**. `qwen3.8-omni-flash` 는 오디오 최대 3시간 |

(출처: 공식 문서 · 확인일 2026-12-19)

- 이미지 토큰 수는 `높이 × 너비 ÷ (32 × 32) + 2` (Qwen3.x). `vl_high_resolution_images=true` 면 최대 16,384 토큰까지 올립니다.
- 공개 URL 은 응답에 `Content-Length` 와 `Content-Type` 이 있어야 하고, 사내 OSS 내부 주소는 쓸 수 없습니다. 안 될 때는 Base64 로 보내십시오.
- OCR 모델은 기본 최대 출력이 4,096 토큰(요청 시 8,192)입니다. 긴 문서는 쪼개거나 `qwen3.5-ocr` 의 PDF 파싱(Responses API)을 고려하십시오.

## 8. 컨텍스트 캐시와 배치

### 8.1 컨텍스트 캐시

같은 앞부분(시스템 프롬프트, 긴 문서)을 반복해서 보내면 비용을 줄일 수 있습니다.

| 종류 | 방법 | 과금 |
|---|---|---|
| 명시적 캐시 | 메시지 content 파트에 `"cache_control": {"type": "ephemeral"}` | 생성 시 입력가의 **125%**, 적중 시 **10%** (모델별 예외 있음) |
| 암묵적 캐시 | 자동. 끌 수 없고 적중 보장 없음 | 적중분 **20%**, 생성 비용 없음 |

(출처: 공식 문서 · 확인일 2026-12-19)

- 명시적 캐시는 최소 1,024 토큰, 마커 최대 4개, TTL 5분입니다. `qwen4` 계열은 `ttl: "1h"` 도 쓸 수 있으나 수동 브레이크포인트와 함께 써야 합니다.
- 한 요청에서 명시적/암묵적 캐시는 택일입니다.
- 적중 여부는 `usage.prompt_tokens_details.cached_tokens` 로 확인합니다.
- `qwen4-max`, `qwen4-35b-a3b`, `qwen3.8-max`, `qwen3.8-flash` 는 125%/10% 규칙의 **예외**이므로 가격 페이지를 직접 확인하십시오.

상태: `illustrative`

```python
messages = [
    {"role": "system", "content": [
        {"type": "text", "text": "<긴 사내 규정 전문 ...>", "cache_control": {"type": "ephemeral"}},
    ]},
    {"role": "user", "content": "휴가 이월 규정을 요약해 주세요."},
]
```

> [!COST] 캐시와 배치 할인은 겹치지 않습니다
> 배치(50% 할인)와 캐시 할인은 **중복 적용되지 않습니다**. 둘 중 유리한 쪽을 고르십시오.

### 8.2 배치 호출

- 즉시 결과가 필요 없는 대량 작업은 OpenAI 호환 배치(파일 업로드 → 배치 생성 → 폴링 → 결과 다운로드)로 처리하면 실시간 가격의 **50%** 입니다. 속도 제한 대상도 아닙니다.
- `completion_window` 는 24h~336h, 파일당 최대 50,000건·500 MB 입니다. 무료 테스트 모델 `batch-test-model`(100줄·1 MB 이하)로 흐름을 먼저 시험할 수 있습니다.
- JSONL 의 `enable_thinking` 은 `extra_body` 가 아니라 **본문 최상위 키**여야 합니다. 최신 모델은 배치에서 컨텍스트가 256K 로 제한됩니다.
- 싱가포르에서 배치를 지원하는 모델은 `qwen3.8-max`, `qwen-max`, `qwen3.7-plus`, `qwen-plus`, `qwen-flash` 로 확인했습니다. 베이징은 임베딩·OCR 까지 더 넓습니다.

(출처: 공식 문서 · 확인일 2026-12-19)

## 9. 속도 제한과 오류 다루기

### 9.1 속도 제한

한도는 **모델별로 계정 단위**로 합산됩니다. 같은 계정의 모든 RAM 사용자·워크스페이스·키가 하나의 몫을 나눠 씁니다. 지표는 분당 호출 수(RPM)와 분당 토큰 수(TPM, 입력+출력)이며, 서비스는 RPM÷60 같은 초 단위 버스트도 제한할 수 있습니다.

| 모델 (Singapore, International) | RPM | TPM |
|---|---:|---:|
| `qwen3.7-plus` | 15,000 | 5,000,000 |
| `qwen3.7-flash` | 15,000 | 5,000,000 |
| `qwen-plus` | 600 | 1,000,000 |
| `qwen3.7-max` | 600 | 1,000,000 |
| `qwen-vl-ocr` | 60,000 | 30,000,000 |
| `text-embedding-v4` | 1,800 | 1,000,000 |

최신 플래그십은 **월 지출 구간별로 TPM 이 늘어나는** 동적 한도입니다. 예: `qwen4-max` 는 월 지출 ≤$8k 이면 5M, $8k~$140k 이면 10M, 그 이상이면 20M TPM 입니다. `qwen3.8-max` 는 2M/5M/10M 입니다. (출처: 공식 문서 · 확인일 2026-12-19)

### 9.2 429 의 종류와 대처

| 메시지(요지) | 코드 | 뜻 | 대처 |
|---|---|---|---|
| "Requests rate limit exceeded" | `Throttling.RateQuota` | RPM 초과 | 호출 간격 평탄화, 백오프 |
| "Allocated quota exceeded" | `Throttling.AllocationQuota` | TPM 초과 | 토큰 수 줄이기, 한도 증설 요청 |
| "Request rate increased too quickly" | `Throttling.BurstRate` | 급격한 증가 | 서서히 올리기 |
| "Too many requests" | `Throttling.ResourceExhausted` | 플랫폼 부하 (과금 안 됨) | 나중에 재시도 |
| "Running requests reach the limit" | `Throttling.Concurrency` | 동시 실행 제한 | 동시성 제한 |

완화책은 요청 평탄화, 지수 백오프(+지터), 폴백 모델(예: `qwen3.7-plus` → `qwen3.8-flash`), 스냅샷 대신 별칭 사용, 한도 증설 요청입니다. 배치는 속도 제한 대상이 아닙니다. (출처: 공식 문서 · 확인일 2026-12-19)

### 9.3 자주 만나는 오류 코드

| HTTP | 코드 | 흔한 원인 | 고칠 곳 |
|---|---|---|---|
| 400 | `InvalidParameter` | 사고 전용 모델에서 사고 끄기, 일부 오픈소스 사고 모델의 비스트리밍 호출, 범위 밖 값(temperature 0~2, top_p 0 초과 1 이하, n 1~4), 도구 메시지 순서 | 메시지 본문 읽기 |
| 400 | `data_inspection_failed` | 콘텐츠 검열에 걸림 (입력 이미지도 해당) | 내용 변경. 맹목적 재시도 금지 |
| 400 | `context_length_exceeded` | 입력+출력이 컨텍스트 초과 | 히스토리 줄이기 |
| 401 | `InvalidApiKey` | 키 오타, `os.getenv("sk-xxx")` 같은 오용, **키와 리전 불일치**, `sk-sp-` 키 오용 | 키·리전·base URL 맞추기 |
| 403 | `AccessDenied` / `Arrearage` / `BudgetLimitExceeded` / `AllocationQuota.FreeTierOnly` | 권한·연체·예산·무료 쿼터 소진(Free Quota Only 모드) | 콘솔에서 확인 |
| 404 | `model_not_found` | id 오타, 이 리전에 없는 모델, 미활성화, 폐기된 모델 | id·리전 확인 |
| 404 | `model_not_supported` | 이 API 계층이 지원하지 않는 모델 | DashScope 네이티브로 |
| 5xx | 500/502/503/504 | 일시 장애 (502·504 는 출력 검열 서비스 계열 포함) | 지수 백오프 재시도 |

(출처: 공식 문서 · 확인일 2026-12-19)

> [!TIP] 재시도는 "일시적인 것만"
> 429(속도 제한)와 5xx 는 백오프 후 재시도하지만, 400·401·403·404 는 재시도해도 같은 결과입니다. 재시도 로직은 오류 코드로 분기하십시오. 실제 구현은 이 책의 공통 모듈과 다음 장들에서 다룹니다.

## 10. 한국어 품질은 어느 정도인가

가장 솔직한 답은 "벤더 발표는 많지만, 우리가 쓰는 호스팅 모델에 대한 한국어 독립 벤치마크는 아직 찾지 못했다"입니다. 근거를 구분해서 보십시오.

| 근거 | 내용 | 구분 |
|---|---|---|
| core.today (2026-12-16) | 오픈 `Qwen4-35B-A3B`(BF16, 자체 하네스, 0-shot, 추론 OFF)를 한국어 59,463문항으로 평가. KMMLU 60.95%(같은 매체 비교: Raon-1-mini 58.22%, Nemotron 3.5 63.95%), KoBEST COPA 96.70%, BoolQ 94.16%, HellaSwag 69.20%, KLUE NLI 89.77%, WiC 59.13% | **독립(서드파티)** |
| `qwen4-max` 발표 | 16개 벤치 중 15개에서 `qwen3.8-max` 상회 | **벤더 주장** |
| `qwen4-max`·`qwen3.7-plus`·`qwen3.8-flash` 의 한국어 전용 독립 평가 | 찾지 못함 | 확인되지 않음 |
| 한글 토큰 효율(글자당 토큰 수) | 찾지 못함 | 확인되지 않음 |

(출처: https://core.today/blog/qwen4-korean-language-benchmark-2026 · https://core.today/blog/korean-llm-qwen4-raon-nemotron-comparison-2026 · https://aclanthology.org/2025.naacl-long.206.pdf · 공식 문서 · 확인일 2026-12-19)

이 수치를 읽을 때 주의할 점이 있습니다.

- **API 로 부르는 Max/Plus/Flash 가 아니라 오픈 가중치 모델**의 결과입니다. 그대로 일반화하지 마십시오.
- 같은 평가에서 WiC(같은 뜻인지 판단)는 "같은 의미"로 크게 치우쳤고(다른 의미 재현율 22%), **선택지 순서를 바꾸면 판정의 69.5%가 달라졌습니다**. 객관식 점수는 순서에 흔들릴 수 있다는 뜻입니다.
- 벤치마크는 일반 능력의 지표일 뿐, "내 서비스의 한국어 문서"에서의 품질은 직접 재야 합니다.

> [!KOREA] 한국어 서비스를 만든다면
> 한국어 평가 세트를 20~50문항이라도 직접 만들어 모델 후보(`qwen3.8-flash`, `qwen3.7-plus`, `qwen4-max`)를 같은 조건에서 비교하십시오. 선택지가 있는 문제는 **보기 순서를 섞어 두 번 채점**하면 순서 편향을 가려낼 수 있습니다. 비용이 가장 싼 모델이 충분하다면 그것이 정답입니다.

## 11. 흔한 함정 모음

앞에서 나온 것을 체크리스트로 다시 모았습니다.

1. **폐기된 id**: `qwen-turbo`, `qwen3-max`, `qwen3-coder-plus`, `qwen-vl-max` 등은 2026-10-10 에 폐기되었습니다. 옛 튜토리얼을 그대로 복사하지 마십시오.
2. **사고 모드 오류**: 일부 오픈소스 사고 모델(`qwen3.5-27b` 등)의 비스트리밍 호출, 사고 전용 모델의 `enable_thinking=false`, `thinking_budget=0`, `thinking_budget` + `reasoning_effort` 동시 지정은 400 입니다. 상용 하이브리드 모델의 사고 ON 비스트리밍 호출은 문서상 지원됩니다.
3. **도구 강제**: 사고 모드에서는 `tool_choice` 로 함수를 강제할 수 없고, Qwen 은 `required` 를 지원하지 않습니다.
4. **JSON 출력**: `json_object` 는 프롬프트에 "JSON" 단어가 필요하고, `json_schema` 지원은 문서마다 다르니 400 을 받으면 `function_calling` 으로 내려가는 경로를 두십시오 (챕터 03).
5. **스냅샷의 낮은 속도 제한**, **키·리전 불일치(401)**, 그리고 600초 타임아웃의 **기존 DashScope 도메인**.
6. **가격**: 표의 숫자는 정가(Original)이고 `qwen3.7-plus` 등에는 "한시 할인" 표기가 따로 붙습니다 (실제 할인은 청구서 기준). International 과 Global 은 단가가 다릅니다. 사고 토큰은 출력 단가로 과금되어 `content` 가 비어도 비용이 생길 수 있습니다.
7. **무료 쿼터는 모델마다 따로이고 대체로 100만 토큰이지만 없는 모델도 있습니다.** 실시간 호출·싱가포르 한정이며 배치·파인튜닝에는 적용되지 않습니다. `Free Quota Only` 를 켜 두면 소진 후 403 이 나지만, 설정 반영 지연 동안은 소진 후에도 요금이 발생할 수 있으니 완전한 지출 차단 장치로 믿지 마십시오 (챕터 02 6.3절). (출처: https://www.alibabacloud.com/help/en/model-studio/new-free-quota · 확인일 2026-12-19)
8. **리전별 모델 차이**: `qwen3-vl-embedding`, `qwen3-vl-rerank`, `gte-rerank-v2` 는 베이징 전용입니다.

> [!WARNING] 보안 습관
> API 키는 코드·노트북·깃에 넣지 마십시오. `DASHSCOPE_API_KEY` 환경변수와 `.env`(깃 제외)를 쓰고, 키가 노출되었다면 콘솔에서 즉시 폐기·재발급하십시오. 모델 응답에 포함된 외부 문서의 지시를 그대로 실행하지 않는 것(프롬프트 인젝션 대비)은 이후 에이전트 챕터에서 다룹니다.

## 정리

- 모델은 **Max(`qwen4-max`) / Plus(`qwen3.7-plus`) / Flash(`qwen3.8-flash`)** 세 등급이 중심이고, 이미지·비디오는 같은 모델이 직접 처리합니다. 문서의 기본 권장도 `qwen3.7-plus` 입니다.
- 이름은 **별칭**을 쓰고(스냅샷은 한도가 낮음), `qwen-turbo`·`qwen3-max` 같은 **폐기된 id** 를 피하십시오. 한국에는 리전이 없으니 싱가포르를 쓰되 개인정보 국외 이전을 의식하십시오.
- 사고 모드는 요청마다 `enable_thinking`/`thinking_budget` 으로 제어하며, 사고 토큰은 **출력 단가**로 과금됩니다. 강제 도구 호출·사고 전용 모델·일부 오픈소스 모델의 비스트리밍에서 오류가 납니다.
- 호출 1회(입력 1,000 + 출력 500 토큰)는 Flash 가 약 $0.0004, Plus 가 약 $0.0012, Max 가 약 $0.004 입니다. 대량 작업은 캐시·배치로 더 줄일 수 있습니다.
- 429 는 종류를 구분해 백오프·폴백으로 다루고, 한국어 품질은 벤치마크가 아니라 **내 데이터로 직접 평가**하십시오.

## 직접 해보기

**연습 1. 비용 견적.** 고객 문의 분류 서비스가 월 10만 건을 처리하고, 한 건의 평균이 입력 1,500 토큰 + 출력 400 토큰(사고 OFF)입니다. `qwen3.8-flash` 와 `qwen3.7-plus` 의 월 비용을 계산하고, 배치(50% 할인)를 쓸 수 있다면 얼마가 되는지 구하십시오.

> 정답 힌트: 한 건 비용은 `(1500 × 입력단가 + 400 × 출력단가) ÷ 1,000,000`. flash 는 `(225 + 188) ÷ 1,000,000 = $0.000413` 이므로 월 약 **$41.3**, plus 는 `(600 + 640) ÷ 1,000,000 = $0.00124` 이므로 월 약 **$124**. 배치면 각각 절반인 약 $20.7 / $62. 단, `qwen3.7-plus` 의 $0.4/$1.6 은 정가이고 "한시 할인" 표기가 따로 있어 실제 청구액은 할인만큼 달라질 수 있습니다(예산에는 정가를 쓰십시오). 그리고 8.2절의 "배치 지원 모델" 목록에서 `qwen3.8-flash` 가 싱가포르 배치 목록에 있는지 먼저 확인하십시오 (이 책 조사에서는 목록에 없었으므로 `qwen-flash` 로 계산해야 할 수 있습니다).

**연습 2. 사고 스위치 관찰.** 같은 수학 문제를 `enable_thinking` 을 켠 스트리밍 호출과 끈 호출로 보내고, (a) 마지막 청크의 `usage` 에서 출력 토큰 수, (b) 응답 시간, (c) `reasoning_content` 의 유무를 비교하십시오. 그다음 `thinking_budget` 을 500 과 4,000 으로 바꿔 보십시오. (실제 호출에는 API 키가 필요하며, 이 책의 공통 모듈을 쓰면 됩니다.)

> 정답 힌트: 사고 ON 이 출력 토큰·지연이 훨씬 클 것으로 예상됩니다(사고 토큰이 출력으로 과금되므로). `stream_options={"include_usage": True}` 를 빼면 스트리밍에서는 사용량이 오지 않습니다. 사고 ON 으로 비스트리밍 호출을 해 보는 것도 좋은 연습입니다. 상용 하이브리드 모델은 문서상 성공해야 하고, `qwen3.5-27b` 같은 일부 오픈소스 모델은 400 이 날 수 있습니다 (이 책은 실제 호출을 확인하지 못했습니다). `thinking_budget=0` 은 무효라는 점도 확인하십시오.

**연습 3. 한국어 미니 평가.** 직접 만든 한국어 객관식 20문항(예: 사내 규정·시사·문법)으로 `qwen3.8-flash`, `qwen3.7-plus`, `qwen4-max` 를 비교하는 표를 만드십시오. 각 문항을 **보기 순서를 바꿔 두 번** 채점하고, 정확도·순서 변경 시 답이 바뀐 비율·1문항당 비용을 적으십시오.

> 정답 힌트: 정답이 있는 문항은 직접 지어 저작권 문제를 피하십시오. 순서 변경으로 답이 바뀌는 비율이 높은 모델은 객관식 형식에 약한 것입니다 (core.today 보고에서도 보기 순서를 바꾸면 판정이 크게 달라졌습니다). 가장 싼 모델이 목표 정확도를 넘으면 그것을 기본값으로 하십시오. 호출 비용은 4.1절의 단가와 `usage` 값으로 계산합니다.
