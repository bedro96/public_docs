# R2 — Qwen 모델 지형과 API: 근거 노트

- 확인일(모든 항목): **2026-12-19**
- 라벨: **[R]** = 공식 문서/원문에서 직접 읽음 · **[I]** = 읽은 사실에서 추론/계산 · **[U]** = 확인되지 않음
- 약어: `docs/` = `https://www.alibabacloud.com/help/en/model-studio/` (이하 "MS/")
- 가격은 모두 USD / 100만 토큰, Singapore "International" 배포 범위, 실시간 호출, 캐시·배치 할인 없음 기준이다.
- 짝 파일: `R2_facts.json` (코드 작성자용), 독자용 설명은 `chapters/01-models.md`.

---

## 1. 모델 계열 (현재 권장 모델)

| # | 주장 | 출처 (확인일 2026-12-19) | 라벨 |
|---|---|---|---|
| 1.1 | Plus/Max/Flash 는 텍스트·이미지·비디오 입력, 텍스트 출력. 이미지/비디오 때문에 별도 VL 모델로 갈아탈 필요 없음 | MS/text-generation-model (Last Updated Dec 15, 2026) | [R] |
| 1.2 | 기본 선택 `qwen3.7-plus`(균형), 최고 성능 `qwen4-max`, 비용 우선 `qwen3.8-flash` | MS/text-generation-model, MS/models (Dec 17) | [R] |
| 1.3 | `qwen4-max`: 컨텍스트 1M, 최대 입력 991,808(사고 시 983,616), 최대 출력 131,072(비사고)/262,144(사고+출력), CoT 최대 262,144 | MS/qwen4-max (Nov 16 계열 페이지) | [R] |
| 1.4 | `qwen4-max` 공개일 2026-11-16 (서드파티 보도) | 서드파티 요약 페이지(apidog/datacamp 등) — 공식 공개일 문구는 확인하지 못함 | [U] |
| 1.5 | `qwen4-max` 최대 출력 "393K" 라는 서드파티 수치 ↔ 공식 131,072/262,144. **충돌 → 공식 수치 채택** | 서드파티 vs MS/qwen4-max | [R]/충돌 |
| 1.6 | `qwen3.8-max`(1M, 출력 128k) 는 직전 세대 최상위. 스냅샷 `qwen3.8-max-0902` 는 별도 id(속도 제한이 훨씬 낮음) | MS/text-generation-model, MS/rate-limit | [R] |
| 1.7 | `qwen3.7-max` = `qwen3.7-max-2026-05-20` 과 동일. 2026-06-08 스냅샷도 가격표에 있음. `qwen3.7-max-preview` 는 사고 전용 | MS/model-pricing | [R] |
| 1.8 | `qwen3.7-plus` = `qwen3.7-plus-2026-05-26` 의 별칭. 컨텍스트 1M, 출력 128k, 이미지 2048장, 이미지당 16M 픽셀, 비디오 2시간/2GB | MS/text-generation-model, MS/model-pricing | [R] |
| 1.9 | `qwen3.8-flash`: 1M, 출력 128k. `qwen3.7-flash` = 2026-07-15 스냅샷 별칭, 출력 64k. qwen3.6/3.5 plus·flash 출력 64k | MS/text-generation-model | [R] |
| 1.10 | `qwen-plus` = `qwen-plus-2025-12-01`, `qwen-flash` = `qwen-flash-2025-07-28`: 하이브리드이지만 **사고 기본 OFF**. `qwen-max` 는 32k·비사고 전용 | MS/text-generation-model, MS/model-pricing | [R] |
| 1.11 | `qwen-long` 컨텍스트 10M, 도구 호출 미지원 | MS/text-generation-model (+ 도구 호출 페이지의 미지원 목록) | [R] |
| 1.12 | 서드파티 호스팅 모델도 같은 API 로 제공: deepseek-v4-pro-0813, deepseek-v4.1-flash-1214, glm-5.4/5.3, kimi-k3.1-pro/k3, MiniMax-M2.5 | MS/models | [R] |
| 1.13 | 문서의 Qwen-Coder 페이지: "범용 최신 모델 사용을 권장, Coder 모델 대신" | MS/qwen-coder (Dec 15) | [R] |
| 1.14 | `qwen3-coder-flash` = 2025-07-28 스냅샷 별칭, 1M, 함수 호출 지원·내장 도구 미지원, 구간 가격 0.3/1.5 → 1.6/9.6 | MS/model-pricing, MS/text-generation-model | [R] |
| 1.15 | OCR: `qwen-vl-ocr`(= 2025-11-20, Qwen3-VL 기반), `qwen3.5-ocr`(Qwen3.5 기반, PDF·멀티턴). 한국어는 다국어 인식 목록에 명시 | MS/qwen-vl-ocr (Dec 18) | [R] |
| 1.16 | Omni: `qwen3.8-omni-flash` 오디오 3시간·비디오 2시간, 함수 호출·사고·웹 검색 지원 | MS/omni | [R] |
| 1.17 | 번역 전용 `qwen-mt-plus/flash/lite` (도구 호출 미지원), 문서 마이닝 `Qwen-Doc`, 리서치 `Qwen-Deep-Research`, 캐릭터 `qwen-plus-character` 등 도메인 모델 존재 | MS/text-generation-model | [R] |
| 1.18 | 이미지/비디오 생성 모델은 이 챕터 범위 밖 (이름만 언급) | — | [I] |

### 1.A 공개 가중치(오픈웨이트) 모델과 라이선스

| 주장 | 출처 | 라벨 |
|---|---|---|
| `Qwen4-35B-A3B`: 네이티브 멀티모달 MoE, 총 ~35B/활성 ~3.8B, 컨텍스트 1,048,576, HF 카드 `license: apache-2.0`, 2026-12-03/04 공개 | https://huggingface.co/Qwen/Qwen4-35B-A3B , https://huggingface.co/blog/qwen4 | [R] |
| 호스팅 id `qwen4-35b-a3b` 컨텍스트 1M·하이브리드 사고, 가격 0.06/0.36 | MS/model-pricing | [R] |
| HF 카드 권장 샘플링: 사고 T=1.0/top_p 0.95/top_k 20, 비사고 T=0.7/0.8/20 | HF 카드 | [R] |
| vLLM·SGLang·llama.cpp·MLX·Ollama 지원 | HF 카드/블로그 | [R] |
| `Qwen3.8-2.4T-A95B`: 사고 전용·텍스트 전용, 네이티브 컨텍스트 262,144(확장 시 ~1.01M). 커스텀 "Qwen3.8-Max License"(HF `license: other`): MIT 풍 기반 + MAU 1억 초과 또는 월 매출 $20M 초과 제품은 모델명 표기, 12개월 매출 $50M 초과 MaaS/"AI Work Assistant" 사업은 별도 라이선스 | https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B (README·LICENSE) | [R] |
| `qwen3.8-27b` 라이선스 Apache-2.0 여부 | 이번 조사에서 모델 카드로 재확인하지 못함 | [U] |
| qwen3.5/3.6 오픈 모델 라이선스 | 재확인하지 못함 | [U] |
| 호스팅된 오픈 id: qwen3.5-397b-a17b/122b-a10b/27b/35b-a3b, qwen3.6-27b/35b-a3b, qwen3.8-27b, qwen3.8-2.4t-a95b | MS/text-generation-model | [R] |
| qwen3.5 오픈 모델 컨텍스트: 한 표는 256k, 다른 표는 32k(출력 8k). **충돌 → 둘 다 기록, 쓰기 전 확인** | MS/text-generation-model 내 두 표 | [R]/충돌 |
| 일부 오픈 qwen3.5 사고 모델은 스트리밍 전용 (현재 deep-thinking 페이지 문구: "parameter.enable_thinking only support stream call"; error-code 페이지의 "This model only support stream mode" 는 현재 페이지에서 재확인하지 못함) | MS/deep-thinking, MS/error-code | [R] |

---

## 2. 폐기(Retirement) — 가장 흔한 함정

| 주장 | 출처 | 라벨 |
|---|---|---|
| 2026-10-10 폐기: `qwen-turbo`(+realtime), `qwen3-coder-plus`, `qwen-coder-plus`, `qwen3-max`(+preview), `qwen3-vl-flash`, `qwen-vl-max`, `qwen-vl-plus`, `qwq-plus`, qwen3-coder-next/30b/480b, qwen3-32b/8b/235b-a22b 등, deepseek-v3/r1, kimi-k2-thinking, `qwen-tts`(+realtime) | https://www.alibabacloud.com/en/notice/model_studio_notice_of_retirement_for_selected_legacy_mainline_models_79e , https://www.alibabacloud.com/en/notice/model_studio_notice_on_the_postponed_retirement_of_selected_legacy_models_7d0 (공지일 2026-07-06) | [R] |
| 2026-05-13: `qwen-max-latest`, `qwen-max-2025-01-25`, qwen-turbo 스냅샷, qwen-vl 스냅샷이 베이징·싱가포르에서 해제 | 위 공지 | [R] |
| `qwen-turbo` 는 현재 가격표에 없음 → 이전 랩 아이디어의 "저가 모델 = qwen-turbo" 는 폐기해야 함 | MS/model-pricing (부재 확인) | [R]/[I] |
| 배치 문서가 여전히 `qwen-vl-max-latest` 같은 구 id 를 예시로 사용 (문서 간 불일치) | MS/batch-interfaces-compatible-with-openai | [R] |
| `qwen4-max-preview` 는 폐기, `qwen4-max` 로 자동 라우팅 | MS/qwen4-max | [R] |
| `gte-rerank`(v1) 2026-05-30 중단 예정 | MS/text-rerank-api | [R] |
| 위 목록이 전부라는 보장 없음 (공지 요약 기준) | — | [U] |

---

## 3. 가격 (USD / 1M tokens, Singapore International)

출처 공통: MS/model-pricing (확인일 2026-12-19).

| 모델 | 입력 | 출력 | 메모 | 라벨 |
|---|---:|---:|---|---|
| qwen4-max | 1.5 | 4.5 | 0~1M 구간 단일가, Global 범위 1.413/4.24 | [R] |
| qwen3.8-max | 2 | 6 | | [R] |
| qwen3.7-max | 2.5 | 7.5 | | [R] |
| qwen3.7-plus | 0.4 | 1.6 | 0~256K. 256K~1M 은 1.2/4.8. 가격표는 "원가(Original prices)" 이고 별도로 **"기간 한정 20% 할인"** 표기가 붙음(참고용, 실제 할인은 청구서 기준, 종료일 없음) → 위 숫자는 정가. 사고·비사고 출력가 동일. Global 0.276/1.101 | [R] |
| qwen3.8-flash | 0.15 | 0.47 | Global 0.113/0.382 | [R] |
| qwen3.7-flash | 0.03 | 0.13 | ≤32K. 32K~256K 0.10/0.40, 256K~1M 0.20/0.80 | [R] |
| qwen3.6-plus / qwen3.5-plus | 0.5 / 0.4 | 3 / 2.4 | | [R] |
| qwen3.6-flash / qwen3.5-flash | 0.25 / 0.1 | 1.5 / 0.4 | | [R] |
| qwen-plus | 0.4 | 1.2 (비사고) / 4.0 (사고) | 0~256K. 256K~1M 1.2/3.6/12 | [R] |
| qwen-flash | 0.05 | 0.4 | 256K~1M 0.25/2 | [R] |
| qwen-max | 1.6 | 6.4 | | [R] |
| qwen4-35b-a3b | 0.06 | 0.36 | 오픈웨이트 호스팅 | [R] |
| qwen3.8-27b | 0.5 | 3 | | [R] |
| qwen3.8-2.4t-a95b | 2 | 6 | | [R] |
| qwen3-coder-flash | 0.3 | 1.5 | ≤32K, 이후 0.5/2.5 · 0.8/4 · 1.6/9.6 | [R] |
| qwen3-vl-plus | 0.2 | 1.6 | ≤32K, 이후 0.3/2.4 · 0.6/4.8 | [R] |
| qwen-vl-ocr | 0.07 | 0.16 | | [R] |
| qwen3.5-ocr | — | — | 베이징 0.069/0.275. 싱가포르 가격은 못 봄 | [U] |
| qwen3.8-omni-flash | 0.15 | 0.47 | qwen3.5-omni 는 오디오 가격 별도 | [R] |
| qwen-mt-plus / flash / lite | 2.46 / 0.16 / 0.12 | 7.37 / 0.49 / 0.36 | | [R] |
| qwen3.7-text-embedding | 0.07 | — | Global 0.069 | [R] |
| text-embedding-v4 / v3 | 0.07 | — | 베이징 v4 0.072 | [R] |
| tongyi-embedding-vision-plus | 0.09 | — | flash: 이미지·비디오 0.03, 텍스트 0.09 | [R] |
| qwen3-rerank | 0.1 | — | 베이징 0.069 | [R] |
| qwen3-asr-flash | $0.000035 / 초 | | | [R] |
| qwen3-tts-flash | $0.1 / 10K 글자 | | 한글 1자 = 1글자. qwen-audio-3.1-tts-plus $0.3/10K | [R] |

- 사고 토큰은 **출력 토큰**으로 과금한다. 사고가 생성되지 않으면 비사고 가격 적용. 스트리밍과 비스트리밍 동일 과금, 중단 시 서버가 종료 요청을 받기 전까지 생성된 출력만 과금 (MS/deep-thinking, MS/stream) [R]
- 배치는 실시간 가격의 **50%**. 캐시 할인과 배치 할인은 **중복 적용되지 않음** (MS/batch-interfaces-compatible-with-openai, MS/context-cache) [R]
- 무료 쿼터: 모델별로 대체로 100만 토큰(없는 모델도 있음, 예: `qwen3-coder-flash`), 90일, 재발급·연장 없음, **싱가포르 한정**, 실시간 호출만 (배치·파인튜닝 제외). "Free Quota Only" 는 적용 지연 동안 과금될 수 있다는 경고가 있음 (MS/new-free-quota, 2026-12-19 재확인) [R]
- 원/달러 환율은 이 노트에서 다루지 않는다 (확인하지 않음) [U]

### 3.A 1,000 입력 + 500 출력 토큰 1회 호출 비용 (비사고·캐시 없음) [I: 위 단가로 계산]

| 모델 | 계산 | USD |
|---|---|---:|
| qwen3.7-flash | 1000×0.03 + 500×0.13 (÷1e6) | 0.000095 |
| qwen-flash | 1000×0.05 + 500×0.4 | 0.00025 |
| qwen4-35b-a3b | 1000×0.06 + 500×0.36 | 0.00024 |
| qwen3.8-flash | 1000×0.15 + 500×0.47 | 0.000385 |
| qwen-plus | 1000×0.4 + 500×1.2 | 0.001 |
| qwen3-coder-flash | 1000×0.3 + 500×1.5 | 0.00105 |
| qwen3.7-plus | 1000×0.4 + 500×1.6 | 0.0012 |
| qwen3.8-27b | 1000×0.5 + 500×3 | 0.002 |
| qwen4-max | 1000×1.5 + 500×4.5 | 0.00375 |
| qwen3.8-max | 1000×2 + 500×6 | 0.005 |
| qwen3.7-max | 1000×2.5 + 500×7.5 | 0.00625 |
| qwen-vl-ocr | 1000×0.07 + 500×0.16 | 0.00015 |

사고 예시 (사고 3,000토큰 + 답변 500토큰, 출력 3,500): qwen3.7-plus ≈ 0.0004+0.0056 = **0.006**, qwen4-max ≈ 0.0015+0.01575 = **0.01725**, qwen3.8-flash ≈ 0.00015+0.001645 = **0.0018**. [I] — 사고 토큰 수는 질문에 따라 크게 달라지므로 어디까지나 예시이다.

---

## 4. 리전·엔드포인트

| 주장 | 출처 | 라벨 |
|---|---|---|
| 리전 6곳: 베이징 `cn-beijing`, 싱가포르 `ap-southeast-1`, 프랑크푸르트 `eu-central-1`, 도쿄 `ap-northeast-1`, 홍콩 `cn-hongkong`, 버지니아 `us-east-1` | MS/regions , MS/base-url | [R] |
| **서울/한국 리전은 목록에 없음.** 싱가포르·도쿄·홍콩이 대안(거리 순서는 문서에서 확인하지 못함) | MS/regions (부재), Web 검색 | [R]/[I] |
| PAI(서울) 에 자체 호스팅하는 경로는 이 조사 범위 밖 | — | [U] |
| 키·엔드포인트·모델 목록은 리전별. 불일치하면 401 `InvalidApiKey` | MS/regions, MS/error-code | [R] |
| "리전" = 접속점·데이터 저장 위치, "서비스 배포 범위"(International/Global/US/EU/Japan) = 추론이 실제 도는 곳 | MS/regions , MS/model-pricing | [R] |
| **전용 워크스페이스 도메인(권장)** `https://{WorkspaceId}.{region}.maas.aliyuncs.com` + `/compatible-mode/v1`(OpenAI) · `/api/v1`(DashScope) · `/apps/anthropic`(Anthropic). 타임아웃 3600초, SLA 99.9%, 본문 128 MiB. 키는 해당 워크스페이스 소속이어야 함 | MS/base-url , MS/regions | [R] |
| **기존 DashScope 도메인**: 베이징 `dashscope.aliyuncs.com`, 싱가포르 `dashscope-intl.aliyuncs.com`, 홍콩 `cn-hongkong.dashscope.aliyuncs.com`. "기존 도메인 계속 사용 가능"하나 2026-09-30 이후 신기능 없음, 타임아웃 600초, 요청 본문 16 MiB, 프랑크푸르트·도쿄 미지원. **버지니아 `dashscope-us.aliyuncs.com` 은 문서가 충돌**: base-url 페이지(Oct 11)는 여전히 나열하지만 regions 페이지(Dec 10)는 미국 DashScope 도메인을 "Not supported" 로 표기하고 버지니아 공지는 워크스페이스로 옮기라고 안내 → 이 랩은 `us` 에 워크스페이스 호스트/전체 base URL 을 요구 | MS/regions , MS/base-url , MS/usa-virginia-global | [R]/충돌 |
| 체험 도메인 `trial.{region}.maas.aliyuncs.com`: RPM 1000, SLA 없음, 운영 비권장 | MS/regions | [R] |
| Token Plan(`sk-sp-`)·Coding Plan(`coding-intl.dashscope.aliyuncs.com/v1`) 은 대화형 코딩 도구 전용. 잘못된 base URL 이면 401 | MS/base-url, MS/get-api-key | [R] |
| 키 발급 페이지·배치 문서는 여전히 `dashscope-intl` URL 을 보여 줌 (문서 간 불일치) | MS/get-api-key, MS/batch-… | [R] |
| 새 DashScope Python SDK 스타일: `dashscope.Client(api_key=…, workspace="{WorkspaceId}", region="ap-southeast-1")` 후 `client.embeddings.create(model, input, dimension)` | MS/embedding | [R] (설치 버전에서 재검증 필요) |
| DashScope 네이티브 HTTP: `POST …/api/v1/services/aigc/text-generation/generation`(텍스트), `…/multimodal-generation/generation`(멀티모달) | MS/qwen-api-via-dashscope | [R] |
| 지역별 모델 지원 차이: `qwen3-vl-embedding`, `qwen3-vl-rerank`, `gte-rerank-v2` 는 베이징 전용 | MS/model-pricing, MS/text-rerank-api | [R] |

### 4.A 세 가지 호환 계층 비교

| 계층 | 경로 | 좋은 점 | 차이/주의 | 출처 | 라벨 |
|---|---|---|---|---|---|
| OpenAI 호환(Chat Completions) | `/compatible-mode/v1/chat/completions` | LangChain `ChatOpenAI`·OpenAI SDK 그대로 사용 | 비표준 파라미터(`enable_thinking`, `thinking_budget`, `top_k`, `enable_search`, `preserve_thinking`)는 `extra_body`. 미지원 OpenAI 파라미터는 무시되기도 함 | MS/qwen-api-via-openai-chat-completions | [R] |
| OpenAI 호환(Responses) | `/compatible-mode/v1/responses` | 내장 도구(웹 검색·코드 인터프리터·스크레이퍼·이미지·지식베이스), `previous_response_id` 상태, `reasoning.effort`, 헤더 `x-dashscope-session-cache: enable` | 입력이 컨텍스트의 약 80% 를 넘으면 **조용히 잘림**, 나열되지 않은 OpenAI 파라미터는 무시 | MS/qwen-api-via-openai-responses | [R] |
| DashScope 네이티브 | `/api/v1/services/aigc/...` | `result_format`, `incremental_output`, 로컬 파일 경로 입력(SDK), `vl_high_resolution_images`/`max_pixels`, 임베딩 `text_type`/`instruct`/`output_type`(dense/sparse), OCR 내장 작업·회전 보정 | 스트리밍은 헤더 `X-DashScope-SSE: enable`, 사고 모델은 `incremental_output=true` 필수, 도구 사용은 `result_format=message`. 임베딩 차원 파라미터 이름이 `dimension`(OpenAI 는 `dimensions`) | MS/qwen-api-via-dashscope, MS/embedding, MS/qwen-vl-ocr | [R] |
| Anthropic 호환 | `/apps/anthropic/v1/messages` | Claude Code 류 도구 연결 | `/v1/messages` 만 노출(`/v1/models` 404). temperature [0,2). 인증은 `x-api-key` 또는 Bearer. `output_config`(구조화 출력·effort)는 플랫폼 확장. `thinking.budget_tokens` 는 `output_config.effort` 로 대체 예정. 이미지 Base64 32 MiB, 본문 64 MiB. base URL 을 `/v1/` 로 끝내지 말 것 | MS/anthropic-api-messages | [R] |
| 리랭크 OpenAI 호환 | `POST https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-api/v1/reranks` (싱가포르, rerank 페이지 예시) / API 참조 예시는 `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/compatible-api/v1/reranks` | 평평한 본문(query/documents/top_n/instruct/return_documents) | **`/compatible-mode/v1` 이 아니라 `/compatible-api/v1`**. 싱가포르 예시가 rerank 페이지(Oct 27)에 있고 모델 표의 싱가포르 행은 `qwen3-rerank` 하나. `gte-rerank-v2`·`qwen3-vl-rerank` 는 `model_not_supported`(베이징 모델). `qwen3.7-text-rerank` 는 API 참조 한 문장에만 언급(표·열거형·가격표에 없음 → 미확인). 모든 싱가포르 예시가 워크스페이스 호스트를 쓰며 구 `dashscope-intl` 호스트의 `/compatible-api/` 지원 여부는 문서에 없음. 네이티브는 `input`/`parameters` 중첩 | MS/rerank , MS/text-rerank-api | [R]/[U] |

---

## 5. 사고(thinking) 모드

| 주장 | 출처 | 라벨 |
|---|---|---|
| 하이브리드 사고가 **기본 ON**: qwen4-max, qwen3.8-max/flash/27b/omni-flash, qwen3.7-max/plus/flash, qwen3.6-plus/flash, qwen3.5-plus/flash. **기본 OFF**: `qwen-plus`, `qwen-flash` (deep-thinking 페이지 2026-12-17 재확인), `qwen3-vl-plus` (MS/vision 출처, 이번에 재확인하지 못함) | MS/deep-thinking, MS/vision | [R] |
| 사고 전용: `qwen3.8-2.4t-a95b`, `qwen3.7-max-preview`, glm-5.x, MiniMax-M2.5 등 | MS/deep-thinking | [R] |
| 사고 전용 모델에 `enable_thinking=false` → 400 `InvalidParameter`; 사고 스위치가 없는 모델에 `enable_thinking` 전달 → `InvalidParameter.NotSupportEnableThinking` | MS/error-code | [R] |
| 일부 **오픈소스** 사고 모델(예: qwen3.5-27b, qwen3.5-122b-a10b)은 스트리밍 전용: `stream=False` 이면 "parameter.enable_thinking only support stream call". 상용 하이브리드 모델(qwen-plus, qwen-flash, qwen4-max 등)은 사고 ON 이어도 비스트리밍을 지원 (deep-thinking FAQ, 2026-12-19 재확인). 예전 문구 "must be set to false for non-streaming calls" / "This model only support stream mode" 는 현재 deep-thinking 페이지에 없고 error-code 페이지 출처로만 남아 있어 모델별로 다를 수 있음 | MS/deep-thinking, MS/error-code | [R]/충돌 |
| 스위치: `enable_thinking`(bool), 상한 `thinking_budget`(양의 정수, 0 은 무효), 최신 계열은 `reasoning_effort` | MS/deep-thinking | [R] |
| `qwen4-max` 기본값: enable_thinking=true, preserve_thinking=true, reasoning_effort=high, thinking_budget=131072. `reasoning_effort`: low/high/xhigh/none | MS/qwen4-max | [R] |
| `qwen3.8-*`: reasoning_effort 기본 xhigh, low=4096, medium=16384 토큰 | MS/deep-thinking | [R] |
| `thinking_budget` 과 `reasoning_effort` 를 **같이** 주면 오류 (qwen4-max, qwen4-35b-a3b, qwen3.8-*, qwen3.6-flash) | MS/deep-thinking | [R] |
| `preserve_thinking`: 이전 `reasoning_content` 를 다시 보냄(입력으로 과금). 기본 true(qwen4/3.8), false(3.7/3.6) | MS/deep-thinking | [R] |
| 사고 출력은 `reasoning_content`(스트리밍 `delta.reasoning_content`) | MS/deep-thinking | [R] |
| 사고가 `max_completion_tokens` 를 다 쓰면 `content` 가 비고 `finish_reason=length` | MS/deep-thinking, MS/error-code | [R] |
| `max_tokens` 는 `max_completion_tokens` 로 대체 권장. qwen4-max 에서는 응답+CoT 합계의 상한 | MS/qwen-api-via-openai-chat-completions | [R] |
| 사고 끄면 지연이 60~75% 줄어듦 (문서 FAQ — 벤더 주장) | MS/deep-thinking | [R] |
| qwen4-max 한정 CoT 요약: 요약 + 암호화된 전체 사고를 반환, 이후 대화에서 암호문을 그대로 재전송 | MS/cot-summary (Nov 16) | [R] |
| `temperature` [0,2), `temperature` 와 `top_p` 중 하나만 설정 권장. qwen3.8 사고 모드는 0.6 미만을 0.6 으로 보정 | MS/qwen-api-via-openai-chat-completions | [R] |
| 권장 샘플링(qwen4): 사고 T=1.0/top_p 0.95, 비사고 T=0.7/top_p 0.8, top_k 20 | MS/qwen4-max | [R] |

---

## 6. 도구 호출 · 구조화 출력

| 주장 | 출처 | 라벨 |
|---|---|---|
| 주요 모델(qwen4-max, qwen4-35b-a3b, qwen3.8-flash, qwen3.7-plus, qwen3.8-max, qwen3.7-max/flash)은 함수 호출·내장 도구·구조화 출력 모두 "Supported" | MS/text-generation-model | [R] |
| `qwen-max` 도 함수 호출 지원. `qwen3-coder-flash` 는 함수 호출 지원·내장 도구 미지원 | MS/text-generation-model | [R] |
| Qwen-MT, qwen-long, qwen-plus-character 는 도구 호출 미지원 | MS/function-calling 계열 | [R] |
| `tool_choice`: `auto`/`none`/지정 함수 지원. **Qwen 은 `required` 미지원**. 사고 모드에서는 지정 함수 강제·`required` 불가 → 강제하려면 `enable_thinking=false` | MS/qwen-api-via-openai-chat-completions | [R] |
| `parallel_tool_calls` 기본 true. kimi/MiniMax 일부는 이 스위치를 무시 | 동일 | [R] |
| `tool_stream=true`: 배열/객체 인자를 스트리밍 | MS/qwen-function-calling | [R] |
| assistant `tool_calls` 뒤에는 대응하는 `tool` 메시지가 와야 함. 순서가 틀리면 400 | MS/error-code | [R] |
| `response_format={"type":"json_object"}`: 프롬프트에 "JSON" 단어가 없으면 400 | MS/qwen-structured-output | [R] |
| `response_format={"type":"json_schema","json_schema":{name,schema,strict:true}}`: qwen4-max, qwen3.7-plus/flash/max, qwen3.8-max/flash 에서 지원 | MS/qwen-structured-output | [R] |
| **충돌**: 모델별 표는 위 모델 모두 "Supported", 비교표는 "선택된 qwen-plus 만 json_schema". 구 Qwen3.5/3.6·qwen-plus/flash 는 비사고 모드에서만 json_object | MS/qwen-structured-output vs MS/structured-output | [R]/충돌 |
| 구조화 출력과 `max_tokens` 를 함께 쓰지 말 것. 거절되는 스키마 키워드: multipleOf, uniqueItems, contains, patternProperties, propertyNames 등 | MS/qwen-structured-output | [R] |
| 멀티모달 입력이면 json_object 로 폴백, Responses API 는 `text.format` 사용 | 동일 | [R] |
| 모델이 JSON 을 못 지키는 경우에 대비해 코드에서 400 을 잡고 `json_object` + Pydantic 검증으로 폴백하는 설계를 권장 | — | [I] |

---

## 7. 컨텍스트 캐시 · 배치

| 주장 | 출처 | 라벨 |
|---|---|---|
| 명시적 캐시: content 파트에 `cache_control: {"type":"ephemeral"}`. 최소 1,024 토큰, 마커 최대 4개, 20블록 룩백, TTL 5분. qwen4 계열은 `ttl:"1h"` 도 가능(수동 브레이크포인트 또는 `prompt_cache_options.mode` 와 함께) | MS/context-cache, MS/explicit-cache-qwen4 | [R] |
| 명시적 캐시 생성 = 입력가의 125%, 적중 = 10%. 예외: qwen4-max·qwen4-35b-a3b(5분 약 125%, 1시간 약 200%), qwen3.8-max/2.4t(생성 125%·적중 10% 아님), qwen3.8-flash(비율 미적용, 리전별 상이) → **가격 페이지 확인 필요** | MS/context-cache, MS/model-pricing | [R] |
| 암묵적 캐시: 자동, 끌 수 없음, 적중 보장 없음, 적중분 입력가의 20%, 생성 비용 없음. 한 요청에서 명시/암묵은 택일 | MS/context-cache | [R] |
| 적중 확인: `usage.prompt_tokens_details.cached_tokens`, 생성은 `cache_creation_input_tokens` | MS/context-cache | [R] |
| 싱가포르 캐시 지원: qwen4-max, qwen3.8-max/flash, qwen3.7-max/plus/flash, qwen-max/plus/flash, qwen3-coder-flash, qwen4-35b-a3b, qwen3.8-27b/2.4t, qwen3.8-omni-flash, qwen3-vl-plus | MS/context-cache | [R] |
| 배치: OpenAI 호환 파일 워크플로(JSONL 업로드 → 배치 생성 → 폴링 → 결과), `completion_window` 24h~336h, 파일당 50,000건·500 MB, 실시간의 50%, 속도 제한 대상 아님. 무료 테스트 모델 `batch-test-model` (100줄·1 MB) | MS/batch-interfaces-compatible-with-openai | [R] |
| JSONL 본문에서 `enable_thinking` 은 최상위 키 (extra_body 가 아님). 최신 모델은 배치에서 컨텍스트 256K 제한 | 동일 | [R] |
| 싱가포르 배치 지원: qwen3.8-max, qwen-max, qwen3.7-plus, qwen-plus, qwen-flash. 베이징은 더 넓음(text-embedding-v4, qwen-vl-ocr 포함) | 동일 | [R] |

---

## 8. 속도 제한 · 오류

| 주장 | 출처 | 라벨 |
|---|---|---|
| 한도는 **모델별로 계정 단위** 합산 (RAM 사용자·워크스페이스·키 모두 합산). RPM + TPM(입력+출력 토큰), 서비스는 RPS=RPM/60 로 버스트도 제한할 수 있음 | MS/rate-limit (Dec 17) | [R] |
| 월 지출 구간별 동적 TPM(싱가포르): qwen4-max·qwen4-35b-a3b 5M/10M/20M(≤$8k/$8k~140k/>$140k), qwen3.8-max 2M/5M/10M, qwen3.8-flash 2.5M/5M/10M, qwen3.8-omni-flash 2M/5M/10M, qwen3.8-2.4t 5M | 동일 | [R] |
| 정적 한도 RPM/TPM(싱가포르): qwen3.7-max 600/1M, qwen3.7-plus 15,000/5M, qwen3.7-flash 15,000/5M, qwen3.6/3.5 15,000/5M, qwen-plus 600/1M, qwen-flash 600/5M, qwen3-coder-flash 600/5M, qwen3-vl-plus 1,200/1M, qwen-vl-ocr 60,000/30M | 동일 | [R] |
| **스냅샷은 별칭보다 한도가 훨씬 낮음** (예: `qwen3.7-plus-2026-05-26` 60 RPM/1M TPM, `qwen3.8-max-0902` TPM 150k) | 동일 | [R] |
| Global 범위 qwen4-max 30,000 RPM/5M TPM, 버지니아 15,000 RPM/3M TPM | 동일 | [R] |
| 임베딩: qwen3.7-text-embedding 2,000 RPM/1M TPM, text-embedding-v4 1,800/1M, v3 6,000/24M. 리랭크 qwen3-rerank 5,400 RPM | MS/rate-limit | [R] |
| 429 종류: RPM("Requests rate limit exceeded", Throttling.RateQuota/limit_requests), TPM("Allocated quota exceeded", Throttling.AllocationQuota/insufficient_quota), 버스트("Request rate increased too quickly", Throttling.BurstRate), 플랫폼 부하("Too many requests", 과금 안 됨), 동시성(Throttling.Concurrency, "Running requests reach the limit") | MS/rate-limit, MS/error-code | [R] |
| 완화책: 요청 평탄화, 지수 백오프, 폴백 모델(예 qwen-plus → qwen-flash), 별칭 사용, 한도 증설 요청 | MS/rate-limit | [R] |
| 401 InvalidApiKey(키 오타·`os.getenv("sk-xxx")` 오용·리전 불일치), 403(AccessDenied·Arrearage·BudgetLimitExceeded·AllocationQuota.FreeTierOnly), 404(model_not_found·model_not_supported), 400(InvalidParameter·data_inspection_failed·context_length_exceeded·image_size_exceeded) | MS/error-code | [R] |
| 5xx: 500 cuda_error/not_implemented, 502 `internal_error.data_inspection`(출력 검열 서비스 장애), 503 ServiceUnavailable(+부하 제한), 504 `timeout.data_inspection` → 모두 재시도 | MS/error-code | [R] |

---

## 9. 임베딩 · 리랭크

| 주장 | 출처 | 라벨 |
|---|---|---|
| `qwen3.7-text-embedding`: 차원 2560/2048/1536/1024(기본)/768/512/256, 배치 20개·배치당 128K 토큰, 201개 언어(한국어 포함), `instruct`·희소 벡터·`text_type` 지원. 문서 주장: v4 대비 지시 따르기 +16.4%, 희소 +8.4% (**벤더 주장**) | MS/embedding (Nov 10) | [R] |
| `qwen3.7-text-embedding-flash` 언급은 있으나 표·가격표에 없음 | MS/embedding | [U] |
| `text-embedding-v4`: 차원 2048/1536/1024(기본)/768/512/256/128/64, 배치 10개, 텍스트당 8,192 토큰, 100+ 언어(한국어 포함). v3: 1024/768/512, 50+ 언어 | MS/embedding | [R] |
| 임베딩·리랭크 가이드 페이지(Nov 2)는 여전히 text-embedding-v4 + qwen3-rerank 를 권장. **충돌**: 임베딩 페이지(Nov 10)는 qwen3.7-text-embedding 우선 | MS/embedding-rerank-model vs MS/embedding | [R]/충돌 |
| `qwen3-rerank`: 문서 500개, 요청당 120,000 토큰, 100+ 언어(한국어 포함). 항목당 한도는 **충돌**: text-rerank-api 페이지 4,000 토큰 vs rerank 페이지 32,768 토큰(이 랩은 더 엄격한 4,000 가정). 비용 = 질의 토큰 × 문서 수 + 문서 토큰. 초과하면 **400**(자르지 않음). 점수는 0~1, **한 요청 안에서만** 상대적. 싱가포르 $0.1/1M, 무료 100만 토큰 | MS/text-rerank-api (Nov 15), MS/rerank (Oct 27) | [R]/충돌 |
| `qwen3.7-text-rerank` 는 API 참조 한 문장에만 언급되고 모델 표·열거형·가격표에 없음 → 제공 여부·리전·가격 미확인 | MS/text-rerank-api | [U] |
| 한국어 검색 품질(임베딩 MTEB-ko 등)에 대한 독립 벤치마크 | 찾지 못함 | [U] |

---

## 10. 멀티모달 입력

| 주장 | 출처 | 라벨 |
|---|---|---|
| 이미지: `image_url` 파트에 URL 또는 `data:image/png;base64,...`. 형식 BMP/JPEG/PNG/TIFF/WEBP/HEIC (4K 초과는 JPEG/PNG 만), 가로세로비 ≤200:1, 짧은 변 >10px | MS/vision (Dec 18) | [R] |
| 용량: URL 200 MiB, Base64 50 MiB, 요청 본문 128 MiB. 이미지 수 최대 2048장(qwen4-max/3.8-max/3.8-flash/3.7-plus), 구 모델 256장, Base64 최대 250장 | MS/vision | [R] |
| 이미지 토큰 = h×w/(32×32)+2 (Qwen3.x). `vl_high_resolution_images=true` 면 최대 16,384 토큰(16,777,216 px). 기본 `max_pixels` 2,621,440 | MS/vision | [R] |
| 비디오: URL(≤2GB, qwen3.8/3.7 은 2초~2시간) 또는 이미지 리스트(4~8000장), Base64 <10 MB, 최대 64개, `fps` [0.1,10] 기본 2, **비디오에서 오디오 이해는 안 됨** | MS/vision | [R] |
| 오디오: `input_audio`(mp3/wav) 는 Omni 모델 | MS/omni | [R] |
| 공개 URL 은 `Content-Length`·`Content-Type` 응답 필요, 사내 OSS URL 불가, 로컬 파일 경로는 DashScope SDK 만 | MS/vision | [R] |
| OCR 기본 최대 출력 4096 토큰(요청 시 8192). 이미지 10 MB(qwen3.5-ocr 20 MB) | MS/qwen-vl-ocr | [R] |

---

## 11. 스트리밍

| 주장 | 출처 | 라벨 |
|---|---|---|
| SSE. 스트리밍 응답은 `choices[0].delta.content`, 비스트리밍은 `choices[0].message.content`, 끝은 `data: [DONE]` | MS/stream (Dec 11) | [R] |
| `stream_options={"include_usage": True}` 는 `stream=True` 일 때만. 마지막 청크는 `choices=[]` 이고 `usage` 포함 | MS/qwen-api-via-openai-chat-completions | [R] |
| 비스트리밍 요청에 `stream_options` 를 넣으면 오류 | 동일 | [R] |
| DashScope HTTP 스트리밍은 헤더 `X-DashScope-SSE: enable` | MS/qwen-api-via-dashscope | [R] |

---

## 12. 한국어 품질 근거 (벤더 vs 독립)

| 주장 | 출처 | 구분 | 라벨 |
|---|---|---|---|
| **독립(서드파티)**: 오픈웨이트 `Qwen4-35B-A3B`(BF16, B200 1장, 자체 하네스, 0-shot, 추론 OFF, 선택지 확률 채점 — **Max API 가 아님**). 한국어 문항 59,463개. KMMLU(35,030문항) 60.95%, KoBEST COPA 96.70%, BoolQ 94.16%, HellaSwag 69.20%, KLUE NLI 89.77%, WiC 59.13%(같은 의미로 편향, 다른 의미 재현율 22%, 보기 순서를 바꾸면 판정 69.5% 변동) | https://core.today/blog/qwen4-korean-language-benchmark-2026 (2026-12-16) | 독립 | [R] |
| 같은 매체 비교: KMMLU Qwen4-35B-A3B 60.95% vs Raon-1-mini 58.22% vs Nemotron 3.5 63.95% (0-shot, 논문의 5-shot 설정과 다름) | https://core.today/blog/korean-llm-qwen4-raon-nemotron-comparison-2026 | 독립 | [R] |
| KMMLU 원 논문: 35,030문항·45개 과목, 약 1/5 이 한국 문화 지식 필요 | https://aclanthology.org/2025.naacl-long.206.pdf | 학술 | [R] |
| qwen4-max: 16개 벤치 중 15개에서 qwen3.8-max 상회, 4개(DeepSWE, Agents' Last Exam, HLAB-Vals, BioMysteryBench)에서 1위 | 공식 발표를 옮긴 서드파티 요약 | **벤더 주장** | [R] |
| Artificial Analysis Intelligence Index: qwen4-max 43, qwen3.8-max 34, Kimi K3.1 Pro 46, Claude Opus 5.5 59 (offloop 보도, artificialanalysis.ai 원문은 확인 못 함). Vals Index v2.2 63.20%(11위), WebDev Arena 1,750 Elo | apidog/datacamp/apiyi/offloop 등 | 서드파티 재인용 | [R]/[U] |
| qwen4-max·qwen3.7-plus·qwen3.8-flash 의 **한국어 전용 독립 벤치마크** | 찾지 못함 | — | [U] |
| 한글 토큰 효율(글자당 토큰 수)·한국어 지시문 따르기 비교 | 찾지 못함 | — | [U] |
| 임베딩·리랭크·OCR 이 한국어를 지원 언어로 명시 | MS/embedding, MS/text-rerank-api, MS/qwen-vl-ocr | 벤더 | [R] |

해석 [I]: 한국어 지식 시험(KMMLU)에서 중형 오픈 모델이 60% 안팎이라는 독립 근거는 있으나, 챕터에서 쓰는 호스팅 상용 모델(Plus/Flash/Max)에 대한 한국어 독립 수치는 없다. → 챕터에서는 "직접 평가하라"는 연습문제로 연결한다.

---

## 13. 추천 기본값 (한국인 학습자, 품질 대비 저비용)

| 용도 | id | 근거 |
|---|---|---|
| chat | `qwen3.7-plus` | 문서 기본 권장, 1M 컨텍스트, 15,000 RPM, $0.4/$1.6 (정가; 별도 "기간 한정 할인" 표기는 참고용) [R] |
| cheap | `qwen3.8-flash` | 문서의 "비용 우선" 모델, $0.15/$0.47 [R]. `qwen3.7-flash` 는 ≤32K 에서 더 싸나($0.03/$0.13) 출력 64k |
| reasoning | `qwen4-max` | 플래그십, 하이브리드 사고·effort 제어 [R] |
| coder | `qwen3-coder-flash` | 가격표에 남은 Coder id. 단, 문서는 범용 모델 사용을 권장 → 랩은 `qwen3.7-plus` 로 대체 가능 [R]/[I] |
| vision | `qwen3.7-plus` | 별도 VL 불필요 [R] |
| ocr | `qwen-vl-ocr` | $0.07/$0.16, 속도 한도 60,000 RPM [R] |
| embedding | `text-embedding-v4` (대안: `qwen3.7-text-embedding`) | 둘 다 $0.07, 가장 넓은 문서·리전 커버리지 vs 문서가 최신 우선 권장 [R]/[I] |
| rerank | `qwen3-rerank` | 싱가포르 가격이 있는 유일한 텍스트 리랭크, OpenAI 호환 경로 있음 [R] |

---

## 14. 열린 질문 (코드 작성자·검토자 주의)

1. `{WorkspaceId}` 도메인과 `dashscope-intl` 도메인 중 어느 쪽을 기본으로 할지 — 코드는 환경변수로 받고, 없으면 싱가포르·베이징은 구 도메인으로 폴백한다. 버지니아(`us`)는 공유 도메인이 문서화되어 있지 않아 워크스페이스 ID 또는 전체 base URL 을 요구한다 [I]/충돌.
2. `qwen3.7-plus` 가격표 숫자는 정가(Original prices)이며 "기간 한정 20% 할인" 은 별도 표기다. 할인은 참고용이고 실제는 청구서 기준이므로 정가로 예산을 잡는다 [R].
3. `json_schema` 지원 범위가 문서마다 다르다 → 400 폴백 필수 [R]/충돌.
4. 사고 모드 + `tool_choice` 강제는 불가 → 도구를 강제해야 하면 `enable_thinking=false` [R].
5. 리랭크: 싱가포르 예시는 rerank 페이지에 있고 `qwen3-rerank` 만 싱가포르 모델 표에 있다. `qwen3.7-text-embedding-flash`/`qwen3.7-text-rerank` 존재 여부, 구 `dashscope-intl` 호스트의 `/compatible-api/` 지원 여부는 확인되지 않음 [U].
6. 가격·모델 id 는 자주 바뀐다 (이 문서 기준일 2026-12-19). 폐기 공지를 주기적으로 확인한다 [I].
7. 서울(한국) 리전 부재 → 개인정보·데이터 국외 이전 이슈를 챕터에 명시 [R]/[I].
