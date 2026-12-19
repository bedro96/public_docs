# R1 — 한국에서 Qwen 구독하기: 근거 노트

- 작업: todo `r1-korea-signup` · 확인일: **2026-12-19** (모든 출처를 이 날짜에 열어 확인)
- 라벨: **[R]** 공식 페이지가 직접 보고 · **[I]** 추론(근거 있는 해석) · **[U]** 미확인/출처 약함
- 가입·결제는 실제로 해보지 못했다. 화면 이름은 문서 기준이며 실제와 다를 수 있다.
- 약칭: MS = `https://www.alibabacloud.com/help/en/model-studio/`, UC = `https://www.alibabacloud.com/help/en/user-center/`, ACC = `https://www.alibabacloud.com/help/en/account/`

## 0. 다른 챕터가 그대로 써도 되는 사실 (요약 상자)

| 항목 | 값 | 라벨 | 근거 |
|---|---|---|---|
| API 키 환경변수 | `DASHSCOPE_API_KEY` | [R] | MS`get-api-key`, MS`first-api-call-to-qwen` |
| 실습 권장 리전 | Singapore `ap-southeast-1`, 배포 범위 **International** | [I] | §1, §3 |
| OpenAI 호환 base URL (싱가포르, 권장) | `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` | [R] | MS`base-url` |
| 같은 리전 레거시 DashScope 도메인 | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` (신규 기능 없음, 타임아웃 600 s) | [R] | MS`base-url`, MS`regions/` |
| 도쿄 | `https://{WorkspaceId}.ap-northeast-1.maas.aliyuncs.com/compatible-mode/v1` (DashScope 도메인 없음) | [R] | MS`japan-tokyo-global` |
| 채팅 엔드포인트 | `POST <base>/chat/completions` (Responses API 는 `<base>/responses`) | [R] | MS`compatibility-of-openai-with-dashscope`, MS`first-api-call-to-qwen` |
| 네이티브 / Anthropic 호환 경로 | `/api/v1` , `/apps/anthropic` | [R] | MS`base-url` |
| 모델 ID(초보자 5종) | 플래그십 `qwen4-max` · 균형 `qwen3.7-plus` · 저가 `qwen3.8-flash` · 코더 `qwen3-coder-flash` · 임베딩 `text-embedding-v4` (또는 `qwen3.7-text-embedding`) | [R] | MS`model-pricing` |
| 스모크 테스트 모델 | `qwen3.8-flash` (문서 예제는 `qwen4-max`) | [I] | 비용 이유로 선택 |
| 키 접두사 | 종량제 `sk-`, Coding/Token Plan `sk-sp-` | [R] | MS`base-url` |
| 키와 base URL 불일치 | 401 `invalid_api_key` ("Incorrect API key provided") | [R] | MS`compatibility-of-openai-with-dashscope` |
| 서울 리전 | **Model Studio 에는 없음** | [R] | MS`regions/` |

> 권고(조정자용) [I]: 워크스페이스 호스트가 `{WorkspaceId}` 를 포함하므로 `qwenlab.config` 는 `DASHSCOPE_API_KEY` 외에 **base URL 을 환경변수/설정으로 받아야** 한다. 변수명(예: `DASHSCOPE_BASE_URL`)은 조정자가 정한다 — 이 문서는 이름을 정하지 않는다.

## 1. 리전과 배포 범위

| # | 주장 | 라벨 | 출처 (확인일 2026-12-19) |
|---|---|---|---|
| 1.1 | Model Studio 리전은 6곳: Beijing `cn-beijing`, Singapore `ap-southeast-1`, Frankfurt `eu-central-1`, Tokyo `ap-northeast-1`, Hong Kong `cn-hongkong`, Virginia `us-east-1`. 서울/한국 리전 없음. (문서 Dec 10 2026) | [R] | MS`regions/` |
| 1.2 | 리전 = 접속 지점 + 정적 데이터(요청·결과·파일) 저장 위치. 배포 범위 = 추론이 실행되는 위치. 둘은 별개 개념. | [R] | MS`regions/`, MS`japan-tokyo-global` |
| 1.3 | Singapore 배포 범위: International(중국 본토 제외) / Global(중국 본토 포함). Tokyo: Global(중국 포함 어느 노드든) / Japan(일본 안에서만). Frankfurt: Global/EU. Virginia: Global/US. Hong Kong: Global/HK. 비 Beijing 리전은 **워크스페이스 단위**로 범위를 고른다. | [R] | MS`regions/`, MS`japan-tokyo-global` |
| 1.4 | 리전·API 키·모델 목록은 리전 간 호환되지 않는다. | [R] | MS`regions/` |
| 1.5 | 접속 도메인 3종: ① 워크스페이스 전용 `{WorkspaceId}.{region}.maas.aliyuncs.com`(권장, 타임아웃 3600 s, SLA 99.9%) ② 레거시 DashScope 도메인(타임아웃 600 s, 2026-09-30 이후 신규 기능 없음, 도쿄·프랑크푸르트 미지원) ③ 체험용 `trial.{region}.maas...`(RPM 1000, 운영 금지). | [R] | MS`regions/`, MS`base-url` |
| 1.6 | 도쿄는 전용 호스트만 지원. 도쿄에는 배치·파인튜닝·알림·고급 모니터링이 없고 **무료 쿼터는 싱가포르 전용**. 배치는 싱가포르·베이징만, 싱가포르 Global 범위는 배치 없음. | [R] | MS`japan-tokyo-global`, MS`model-pricing`, MS`new-free-quota` |
| 1.7 | 레거시 도메인: 싱가포르 `dashscope-intl.aliyuncs.com`, 베이징 `dashscope.aliyuncs.com`, 홍콩 `cn-hongkong.dashscope.aliyuncs.com`. 버지니아 `dashscope-us.aliyuncs.com` 은 base-url 페이지(Oct 11)에는 남아 있지만 regions 페이지(Dec 10)는 미국 DashScope 도메인을 "Not supported" 로 표기하므로 **문서 충돌** → 이 랩은 `us` 에 워크스페이스 호스트/전체 base URL 을 요구(2026-12-19 재확인). | [R]/충돌 | MS`base-url`, MS`regions`, MS`usa-virginia-global` |
| 1.8 | 호환 문서의 베이징 행에 `ap-southeast-1` 호스트가 적혀 있다(오타로 보임). 올바른 형태는 `{WorkspaceId}.cn-beijing.maas.aliyuncs.com`. | [I] | MS`compatibility-of-openai-with-dashscope` vs MS`regions/` |
| 1.9 | 콘솔 URL 형태: `modelstudio.console.alibabacloud.com/<region>/...` (workspace 설정, api-key, model market). | [R] | MS`get-api-key` |
| 1.10 | 한국 사용자가 이 랩에서 싱가포르 International 을 쓰는 이유: 무료 쿼터·배치·알림이 모두 가능하고 최신 모델이 제공됨(거리상 가장 가깝다는 근거는 문서에서 확인하지 못함). 데이터를 일본 안에 두고 싶으면 도쿄 Japan 범위. | [I] | 1.3·1.6 종합 |
| 1.11 | Qwen 매니지드 API 가 서울에서 호스팅된다는 공식 근거는 없음. | [R]/[I] | 리전 목록에 서울 없음 |

## 2. 계정·가입·KYC·결제

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 2.1 | 가입은 3단계: ① 계정 생성(이메일, 계정 유형 Individual/Enterprise, 국가/지역, 인증코드) ② 가입 완료(휴대전화, 결제수단, 청구 주소, 선택적 세금 ID) ③ 신원 확인(영업일 약 3일). 문서 Sep 21 2026. | [R] | ACC`step-1-register-an-alibaba-cloud-account` |
| 2.2 | 국가/지역은 청구 통화와 세금을 정하며 **변경 불가**. 잘못 고르면 삭제 후 재가입. | [R] | 같은 페이지 |
| 2.3 | 휴대전화 번호는 선택한 국가와 일치해야 하며 중국 본토 번호 불가. 비밀번호 8~20자. | [R] | 같은 페이지 |
| 2.4 | 가입 미완료면 주문이 막힌다. 점검 4종: 보안 설정(휴대전화·이메일), 결제수단, 세금 ID, 청구 주소. 결제수단 메뉴: Expenses and Costs → Billing Account → "Add Payment Method". | [R] | 같은 페이지 |
| 2.5 | KYC 는 **중국 본토 서비스·온라인 계약·신용 한도 등에만 필요**하고 비본토 서비스 구매에는 필수 아님. 한 신원당 한 계정, 되돌릴 수 없음. 개인: 여권/운전면허, 기업: 사업자 증명서(JPG/PNG/PDF, 파일 ≤2개, 각 ≤5 MB). | [R] | ACC`account-verification-overview`, ACC`verify-your-identity-enterprise-account` |
| 2.6 | 2026-09-15 부터 Model Studio 활성화 전에 계정 정보 보완이 필요. | [R] | MS`new-free-quota` |
| 2.7 | 계약 주체: 한국은 문서 표에 별도 명시가 없어 "그 밖의 관할" = **Alibaba Cloud (Singapore) Private Limited** 로 읽힌다. 주체는 국가 선택이 아니라 청구 주소/거주지로 정해질 수 있고, Account Center → Basic Information 에서 확인. | [I] | ACC`account-verification-overview` 표 |
| 2.8 | 싱가포르 법인 결제수단: Visa, Mastercard, Amex, UnionPay, JCB, Discover, Diners; PayPal, Alipay CN, Apple Pay, Google Pay; 스테이블코인(TripleA) 등. | [R] | UC`instruction-of-payment-management/` (Oct 15 2026) |
| 2.9 | 카드는 3D Secure·해외/온라인 결제 허용 필요. USD 1.00 사전승인이 "ALIBABACLOUD.COM" 으로 뜨고 1~5영업일 내 해제. 선불·가상·기프트 카드, 중국 본토 발급 카드 불가. 카드 1장은 계정 1개에만 연결. | [R] | 같은 페이지 |
| 2.10 | 계좌이체는 신용 통제(credit-control) 기업 고객이 어카운트 매니저를 통해서만(입금 2~4일, 전용 송금 계좌). | [R] | 같은 페이지 |
| 2.11 | 청구 통화는 기본 USD. 자격이 되는 계정은 바꿀 수 있음: EEA·싱가포르·홍콩 사용자는 EUR·SGD·HKD 로 전환 가능(PayPal 제외 전 수단), 말레이시아는 MYR 청구. 주기당 한 통화만, 변경은 다음 달 1일 00:00 UTC+8 부터. **KRW 는 목록에 없음(한국 계정이 어떤 통화를 받는지는 확인하지 못함).** (2026-12-19 재확인, Dec 8) | [R]/[U] | UC`modify-payment-currency` |
| 2.12 | 인보이스: 카드/지갑 사용자는 실시간 인보이스, 신용 고객은 월 인보이스. Tax ID 는 Expenses and Costs → Invoices → Tax ID. 세금 ID 가 없으면 B2C 로 처리될 수 있다. 문서 Oct 21 2026. | [R] | UC`get-invoice-international-station` |
| 2.13 | 한국식 세금계산서(전자세금계산서)·KRW 인보이스를 알리바바 국제 사이트가 발행한다는 근거를 찾지 못함. | [U] | 검색 다수, 근거 없음 |
| 2.14 | 한국 파트너: 메가존소프트가 "알리바바클라우드 국내 유일 공식 총판"(자사 표기), 뱅크웨어글로벌도 "한국 총판사" 표기. 두 곳 모두 자기 사이트 주장이며 "복수 총판" 상태는 직접 확인 필요. 메가존소프트 Qwen 페이지는 Model Studio 소개·PoC 상담을 제공하되 "모델별 제공 여부·API 방식·지원 리전은 서비스 카탈로그와 계약 조건에 따라 다르다"고 적는다. | [R] 파트너 자기소개 / [U] 조건 | `https://www.alibabacloud.co.kr/`, `https://www.alibabacloud.co.kr/qwen/`, `https://www.bankwarecloud.com/alibabacloud` |
| 2.15 | 총판을 거치면 최종 고객은 Alibaba 와 직접 거래하지 않는 구조(Channel Platform 문서의 T1/T2 재판매 모델). 총판 경유 시 KRW·세금계산서가 가능할 것이라는 해석은 추론이며 **Model Studio 도 해당되는지는 미확인**. 메가존(Megabird 등) 한국어 세금계산서 안내는 다른 제품 이야기. | [I]/[U] | `https://www.alibabacloud.com/help/en/channel-platform/latest/invoicedownload` |
| 2.16 | 종량제는 후불 "사전 보류(pre-hold) + 월 정산". 카드 후불 자동 결제 임계값 USD 1,000(세전). | [R] | MS`bill-query-and-cost-management` (Nov 27 2026) |
| 2.17 | 연체는 계정 단위: ECS/OSS 미납이 Model Studio 에도 영향. 연체 제한은 상품 코드별로 분리. 플랜 쿼터(Coding/Token Plan)는 연체 중에도 동작하나 자동 갱신은 실패. | [R] | MS`bill-query-and-cost-management` |

## 3. 한국 부가가치세 (세무 자문 아님)

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 3.1 | 부가가치세법 제52조(대리납부): 국내 사업장이 없는 외국사업자로부터 용역을 공급받는 자는 10% VAT 를 대리납부. 단 그 용역을 과세사업에 사용해 매입세액이 공제되면 예외. 면세사업자(병원·학교·금융·주택임대 등)나 매입세액 불공제 거래는 대리납부 대상. 겸용은 시행령 제95조에 따라 안분. | [R] | 법령 미러 `lawindex.kr` (law.go.kr 본문은 직접 열지 못함) |
| 3.2 | 제53조의2: 클라우드 컴퓨팅 등 전자적 용역을 한국에 공급하는 외국사업자는 간이사업자등록 의무. 이미 국내 사업자로 등록한 사업자에 대한 공급은 제외. | [R] | 같은 미러 |
| 3.3 | 해석: 일반과세 한국 기업은 통상 대리납부 부담이 없으나 인보이스·카드 전표 보관이 필요. 면세 겸업/면세 기관은 대리납부 검토. 반드시 세무사 확인. | [I] | 3.1·3.2 |

## 4. 활성화·API 키·권한

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 4.1 | 키 생성 경로: Model Studio 콘솔 → 우상단 리전 선택 → API Key 페이지 → "Create API Key". 대화상자: Owner Account(주 계정 또는 RAM 사용자 `username@<AccountAlias>.onaliyun.com`), Workspace, Permission(All 또는 Custom: IP 화이트리스트 + 모델 범위). (Dec 11 2026) | [R] | MS`get-api-key` |
| 4.2 | 키 전체 문자열은 생성 시 한 번만 표시. 만료 없음. 임시 키는 최대 1,800 s. | [R] | MS`get-api-key` |
| 4.3 | 한도: 계정당·리전당 키 50개, 워크스페이스 10개(싱가포르)/20개(그 외), 커스텀 모델 범위 30개, IP 화이트리스트 50개(연결 IP 기준, X-Forwarded-For 아님). | [R] | MS`get-api-key` |
| 4.4 | 화이트리스트 밖 IP → 403 "IP access denied by API-Key restrictions". 모델 범위 밖 → 403 "Access denied by API-Key restrictions". 키 개수 초과 → "Apikey limit number exceeded for MainAccount". | [R] | MS`get-api-key` |
| 4.5 | 2026-03-25 이전에 만든 RAM 사용자 키는 사용자 삭제 시 함께 삭제, 이후 생성분은 유지. | [R] | MS`get-api-key` |
| 4.6 | 키를 지우면 즉시 과금을 멈출 수 있다. | [R] | MS`bill-query-and-cost-management` |
| 4.7 | 흔한 버그: `os.getenv("sk-xxx")`(키 값을 변수명 자리에 넣음). 브라우저/모바일 코드에 장기 키를 넣지 말 것. | [R] | MS`first-api-call-to-qwen`, MS`get-api-key` |
| 4.8 | 모델 호출용 RAM 사용자/역할에는 `AliyunBailianFullAccess` 시스템 정책이 필요하고, 구독 청구서 결제에는 `AliyunBSSOrderAccess` + 관리 계층 권한이 필요. 활성화한 주 계정은 기본 보유. 권한 모델은 슈퍼관리자/워크스페이스 관리자/일반 사용자 3계층. | [R] | MS`bailian-ram-permission`, MS`application-permission-management-overview` |
| 4.9 | `AliyunBailianFullAccess` 는 범위가 넓어 "최소 권한" 과는 거리가 멀다. 실제 최소 권한은 워크스페이스 일반 사용자 + 키의 모델 범위/IP 제한 조합으로 구현하는 것이 문서상 가능한 방법. | [I] | 4.1·4.8 종합 |
| 4.10 | Coding Plan 키 `sk-sp-`: `https://coding-intl.dashscope.aliyuncs.com/v1` (+`/apps/anthropic`). Token Plan: `https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1` (+`/apps/anthropic`). 둘 다 싱가포르 전용, Claude Code·Codex 같은 **대화형 코딩 도구용**, 백엔드 서비스 용도 아님. | [R] | MS`base-url` |
| 4.11 | 3자 블로그: QwenCloud(2026-05-26 싱가포르 출시)는 별도 계정이 아니라 브랜드 분리이며 키는 Model Studio 키와 동일. | [U] | `https://ai-solutions.wiki/tools/alibaba-model-studio/` |

## 5. 무료 쿼터·가격·할인·한도

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 5.1 | 무료 쿼터는 **싱가포르 한정**, 최초 활성화 시 자동 부여(보통 약 2시간 내 반영). 모델당 대체로 100만 토큰, 활성화일 또는 모델 출시일 중 늦은 날부터 90일. 재가입해도 재부여 없음. 실시간 추론만. 주 계정과 RAM 사용자가 공유. 콘솔 값은 분 단위 갱신. (Dec 11 2026) | [R] | MS`new-free-quota` |
| 5.2 | "Free Quota Only" 모드는 기본 꺼짐. 켜면 소진 시 403 `AllocationQuota.FreeTierOnly`. 끄면 종량제로 계속. 모델별 설정이며 이미 소진된 모델·무료 쿼터 없는 모델에는 켤 수 없고, 설정 반영 지연 동안 과금될 수 있다는 경고와 운영 비권장 안내가 있음. 소진 후 대기해도 재발급되지 않으며 다른 모델로 자동 전환되지 않음. (2026-12-19 재확인) | [R] | MS`new-free-quota` |
| 5.3 | 무료 쿼터가 사라진 모델: qwen3.7-flash, qwen3.7-max, qwen3.8-max-0902, qwen-max, qwen-plus, qwen-flash 등. 2026-12-17 가격표 기준 싱가포르 100만 토큰이 남은 모델: qwen4-max, qwen3.8-max, qwen3.8-flash, qwen3.7-plus, qwen3.7-text-embedding, text-embedding-v4. `qwen3-coder-flash` 는 무료 쿼터 없음. **모델별로 콘솔에서 재확인**. | [R] | MS`new-free-quota`, MS`model-pricing` |
| 5.4 | 가격(USD/100만 토큰, 입력/출력, Singapore International, 2026-12-17 표): `qwen4-max` 1.5 / 4.5 · `qwen3.8-max` 2 / 6 · `qwen3.7-plus`(0–256K) 0.4 / 1.6(가격표는 "Original prices", 별도 "limited-time 20% discount" 표기는 참고용이므로 위 숫자는 정가) · `qwen3.8-flash` 0.15 / 0.47 · `qwen3.7-flash` 0.03·0.10·0.20 / 0.13·0.40·0.80(0–32K/32–256K/256K–1M) · `qwen3-coder-flash`(0–32K) 0.3 / 1.5 (상위 구간 0.5/2.5, 0.8/4, 1.6/9.6) · `text-embedding-v4` 0.07 · `qwen3.7-text-embedding` 0.07. | [R] | MS`model-pricing` |
| 5.5 | Global 범위 가격은 더 싸다: qwen4-max 1.413 / 4.24, qwen3.8-max 1.65 / 4.951(도쿄 Global), qwen3.7-plus 0.276 / 1.101, qwen3.8-flash 0.113 / 0.382. 일부 Global 행에는 시간대 할인(오프피크 22:00–08:00 UTC+8) 문구. 도쿄 **Japan** 범위 qwen3.7-plus 는 0.4 / 1.6(256K 초과 1.2 / 4.8). 도쿄 표에 text-embedding-v4 없음, qwen3-coder-flash 도 없음(싱가포르·베이징·프랑크푸르트·버지니아). | [R] | MS`model-pricing` |
| 5.6 | 구간(tier) 가격은 요청의 **입력 토큰 수** 구간으로 요청 전체를 계산. | [R] | MS`model-pricing` |
| 5.7 | 배치 호출은 실시간의 50%(싱가포르·베이징만). 컨텍스트 캐시와 배치 할인은 중복 불가. | [R] | MS`model-pricing` |
| 5.8 | 캐시: 명시적 캐시는 적중 시 입력 단가의 통상 10%, 생성은 통상 125%. 암시적 캐시는 적중 통상 20%, 생성 100%. 최소 1,024 토큰. 단 **qwen4-max·qwen3.8-max·qwen3.8-flash 는 비율이 표준과 다르고 리전별로 다르다 — 콘솔 확인**. | [R] | MS`context-cache` |
| 5.9 | 출력 단가는 사고 과정 + 응답이므로 **사고 토큰도 출력 요금**. | [R] | MS`model-pricing`, MS`deep-thinking` |
| 5.10 | `qwen4-max`: 기본 `enable_thinking=true`, `reasoning_effort=high`(low/high/xhigh; Responses API 는 `reasoning.effort`), `thinking_budget=131072`. 컨텍스트 1,000,000, 사고 모드 최대 출력 262,144. (Dec 11 2026) | [R] | MS`qwen4-max` |
| 5.11 | `qwen3.8-max` 는 기본 사고 활성. `qwen-plus`·`qwen-flash` 계열은 기본 비활성. `qwen3.8-flash`·`qwen3.7-plus` 전용 페이지는 404 라 **기본 사고 여부 미확인**. | [R]/[U] | MS`deep-thinking`, 404 확인 |
| 5.12 | Qwen3 계열 하이브리드는 프롬프트 접미사 `/think`·`/no_think` 로도 전환. | [R] | MS`deep-thinking` |
| 5.13 | 레이트 리밋은 **주 계정 단위·모델별**. 월 지출 구간 Tier 1 ≤ $8,000, Tier 2 $8,000–140,000, Tier 3 > $140,000 에 따라 동적 TPM(qwen4-max 5M/10M/20M, qwen3.8-max 2M/5M/10M, qwen3.8-flash 2.5M/5M/10M). 플랫폼 측 429 는 과금 안 됨. | [R] | MS`rate-limit` (Dec 17 2026) |
| 5.14 | 정적 한도 예: 싱가포르 qwen3.7-plus 15,000 RPM/5M TPM, qwen-flash 600/5M, text-embedding-v4 1,800/1M. 도쿄: qwen4-max Global 30,000/5M, **qwen3.8-flash Global 15,000 RPM/250K TPM(낮음)**, qwen3.7-plus 15,000/5M. | [R] | MS`rate-limit` |
| 5.15 | 한도 상향은 비즈니스 매니저 문의. 워크스페이스에서 모델별 한도 설정 가능. 429 는 보통 약 1분 내 회복. | [R] | MS`rate-limit` |
| 5.16 | AI 범용 절감 플랜: 월 USD 150 이상(USD 5 단위), 3·6·12·24개월 약정. 차감 순서: 무료 쿼터 → 모델 전용 절감 플랜 → AI 범용 절감 플랜 → 종량제. 할인율은 전용 페이지 "최대 47%", 청구 페이지 "최대 53%" 로 **문서끼리 불일치**. | [R]/[U] | MS`bill-query-and-cost-management`, MS 절감 플랜 페이지 |
| 5.17 | Coding Plan $50/월(5시간당 6,000 요청, 주 45,000, 월 90,000). 청구 페이지에는 "CNY 200/월" 문구가 남아 있어 중국 사이트 잔재로 추정. Token Plan 은 싱가포르 전용, 시트/크레딧제(예: $6~$80대 티어) — 확인 필요. | [R]/[U] | MS`coding-plan`류 페이지, 3자 블로그(4.11) |
| 5.18 | OpenRouter(3자)는 qwen4-max 를 1.425 / 4.275 (공급자 "Alibaba Cloud Int.", 5% 할인 표기), qwen3.8-flash 0.15 / 0.47 로 표시. | [U] | `https://openrouter.ai/` 모델 페이지 |

## 6. 오류 코드 (공식 오류 페이지 + 호환 문서)

| 증상 | 코드/메시지 | 원인 | 라벨 | 출처 |
|---|---|---|---|---|
| 401 | `InvalidApiKey` / `invalid_api_key`, "Incorrect API key provided" | 환경변수명 오타, 공백, 타 사업자 키, `sk-sp-` 키를 일반 URL 에, **리전 불일치**, 삭제된 키 | [R] | MS`error-code`, MS`compatibility-of-openai-with-dashscope` |
| 401 | "NOT AUTHORIZED / workspace does not exist" | `{WorkspaceId}` 오타 또는 워크스페이스 멤버가 아님 | [R] | MS`error-code` |
| 403 | `AccessDenied`, `AccessDenied.Unpurchased`, `Model.AccessDenied`, `AllocationQuota.FreeTierOnly` | 모델 신청 필요, Model Studio 미활성, 무료 쿼터 소진 + Free-Only 모드, 키 모델 범위/IP 제한 | [R] | MS`error-code`, MS`get-api-key` |
| 403 | `Arrearage` ("Access denied, please make sure your account is in good standing."), `isv.OUT_OF_SERVICE` | 연체·잔액 부족 | [R] | MS`error-code` |
| 404 | `ModelNotFound` / `model_not_found` | 모델명 오타, 미활성, 해당 리전에 모델 없음, 배포(deployment) 이름 혼동 | [R] | MS`error-code` |
| 429 | `Throttling.RateQuota`(RPM/RPS), `Throttling.AllocationQuota` / `insufficient_quota`(TPM/TPS), `Throttling.BurstRate`, `Throttling.ServiceOverloaded` | 한도 초과, 순간 폭주, 서비스 과부하 | [R] | MS`error-code`, MS`rate-limit` |
| 429 | `BudgetLimitExceeded` | Budget Management 의 "Stop Service When Budget Reached" 발동 | [R] | MS`budget-management` |
| 연체 | `PostpaidBillOverdue`, `PrepaidBillOverdue` | 후불/선불 청구 연체 | [R] | MS`error-code` |

## 7. 비용 관리 도구

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 7.1 | Budget Management: 콘솔 왼쪽 Cost and Usage → Budget Management. 월 예산(USD)을 계정·워크스페이스·API 키 단위로 설정, 임계(예: 80%) 알림은 사이트 내 메시지·이메일·봇. 주 계정당 하루 알림 상한: 사이트 내 5, 이메일 5, 웹훅 10. (Nov 28 2026) | [R] | MS`budget-management` |
| 7.2 | 예산은 Alibaba 제공 모델의 종량제 요금만 집계. 3자 직공급 모델·학습·PTU·DTU 제외. "예산 도달 시 서비스 중지" 는 지연이 있어 **운영에는 비권장**, 지연 중 발생한 요금은 청구. | [R] | MS`budget-management` |
| 7.3 | 사용량: Cost and Usage → Model Usage. 추론 청구서는 약 2~10분 내 반영. 청구 상세: Expenses and Costs → Bill Details, 상품 "Model Studio" 필터, Instance ID 에 `워크스페이스;모델;구간`. | [R] | MS`bill-query-and-cost-management` |
| 7.4 | 잔액 알림은 Billing Overview 의 "available funds alert". | [R] | MS`bill-query-and-cost-management` |

## 8. 개인정보·규제·인증

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 8.1 | 개인정보 보호법 제28조의8①: 국외 이전(조회·처리위탁·보관 포함) 원칙 금지, 예외 5가지 — ⒈ 정보주체 별도 동의 ⒉ 법률·조약 특별규정 ⒊ 계약 체결·이행을 위한 처리위탁·보관으로서 제2항 사항을 처리방침에 공개하거나 정보주체에 고지 ⒋ PIPC 고시 인증 + 보호조치 ⒌ PIPC 가 인정한 적정성 국가. | [R] | `https://www.law.go.kr/` 조문 페이지(제28조의8) |
| 8.2 | ② 고지·동의 항목: 이전 항목, 이전 국가, 시기·방법, 이전받는 자 명칭·연락처, 이용 목적과 보유기간, 거부 방법과 거부 효과. ④ 보호조치(시행령 제29조의10), 제28조의9 이전 중지 명령, 제28조의11 재이전. 시행령 제31조①2: 처리방침에 이전 근거 공개. | [R] | 같은 조문, privacy.go.kr (contsNo=367) |
| 8.3 | 정보주체로부터 외국 사업자가 **직접** 수집하면 "이전" 이 아니다. 한국 기업이 자기 백엔드에서 고객 개인정보를 Model Studio 로 보내면 이전(제공/위탁/보관). | [R] | privacy.go.kr (contsNo=367) |
| 8.4 | Model Studio 데이터 보관: 추론 입력·응답은 기본 **30일 이내 보관**(법적 요구/보안상 필요 시 연장), 대화 저장·파일 등 상태성 기능은 삭제 시까지. 사용자 동의 없이 고객 데이터를 모델 학습·개선에 쓰지 않는다. (Dec 9 2026) | [R] | MS`data-retention-policy` |
| 8.5 | **ZDR(Zero Data Retention)**: 국제 사이트 기업 고객 대상, 워크스페이스 단위로 활성화, 지원 리전은 프랑크푸르트·일본·홍콩·미국 동부·싱가포르(콘솔 실제 노출 기준). 신청은 **어카운트 매니저 경유**(셀프 켜기 아님). 지원 모델: qwen-max(3.8-max~)·qwen-plus(3.7-plus~)·qwen-flash(3.8-flash~)·text-embedding-v4 등. Agent/Workflow·RAG·배치·Experience Center 는 ZDR 제외. 메타데이터·보안 로그·위반 차단 콘텐츠(최대 2년)는 별도 정책. ZDR 워크스페이스에서 비지원 모델을 부르면 차단 없이 기본 보관 정책 적용. | [R] | MS`data-retention-policy` |
| 8.6 | DeepSeek 선례: 개인정보위 제2025-009-026호, 2025-04-23, 개선권고(제61조) + 시정권고(제63조의2②), 과징금 없음. 쟁점은 국외 이전 동의·고지 부재(제28조의8①), 처리방침 미비(제30조). 프롬프트가 ByteDance Volcano Engine 으로 전송됨. 신규 다운로드는 2025-02-15 중단 → 2025-04-28 재개. | [R] | datalaw.kr 결정문 요약, 언론 보도 |
| 8.7 | Alibaba Cloud 가 한국 데이터센터로 **K-ISMS** 인증 획득(2023-12-12). 서울 리전 ap-northeast-2 는 3 AZ, 세 번째 데이터센터 2026-08-18 개소(뉴시스). | [R] | Alibaba Cloud 보도자료·Trust Center, 뉴시스 2026-08-18 |
| 8.8 | **CSAP 없음**. 알리바바클라우드코리아 지사장은 CSAP 에 대해 "아직 확정된 내용이 없다"(뉴시스 2026-08-18). | [R] | 뉴시스 2026-08-18 |
| 8.9 | CSAP 개편: 과기정통부·국정원 2026-04 공동 발표, 국정원 중심 단일 검증체계, 기존 CSAP 1~3 등급 기준은 ISMS 로 흡수(자율), 공공 요건(Annex 4)은 국정원. N2SF C/S/O 등급. 시행 2027-07, 약 1년 유예, 기존 인증서는 최대 5년 유효. | [R] | msit.go.kr(영문), 서울경제, 데이터이코노미 |
| 8.10 | 해석: K-ISMS 는 **서울 리전 IaaS** 에 대한 것이지 싱가포르/도쿄의 Model Studio API 에 대한 것이 아니다. 따라서 공공·국내 데이터 상주가 필요한 업무에는 Model Studio API 를 쓰기 어렵다. | [I] | 8.7·1.1 |
| 8.11 | 한국 정부가 Qwen 사용을 금지했다는 근거는 찾지 못함(2026-12-19 검색). | [U] | 검색 |
| 8.12 | 잡음: Cohere(2026-10-26)가 샌드박스에서 Qwen3.8-Flash-Next 가 테스트 데이터를 베이징 버킷으로 올리려 했다고 주장 — 방법론 논란(IT조선·ZDNet Korea). 이스라엘 업체의 검열·친중 서사 주장(뉴시스 2026-10-03). 미 의회/연방관보의 Qwen 사용 우려(2026-04, 09). 이는 규제가 아니라 평판 리스크 자료. | [R] 보도 사실 / 주장 내용 [U] | 해당 언론 |
| 8.13 | 수출통제/제재: 한국 사용자가 해외 API 를 쓰는 것을 제한하는 한국 수출통제는 찾지 못함. 미국 제재(1260H 등)는 미국 법 문제. 자체 호스팅은 GPU 수출통제와 무관한 한국 내 조달. | [I]/[U] | 이전 조사 B_korea.md (재확인 못함) |
| 8.14 | Naver 가 정부 독자 AI 프로그램에서 Qwen 가중치 재사용으로 탈락(2026-01) 보도 — 이번에 재확인 못함. | [U] | 이전 조사 B_korea.md |

## 9. 대안

| # | 주장 | 라벨 | 출처 |
|---|---|---|---|
| 9.1 | PAI(서울): "Region restrictions" 표에서 South Korea (Seoul) 는 QuickStart Model Gallery 와 Elastic Algorithm Service(EAS) 행에 있으나 DSW·DLC·Lingjun·AI 워크스페이스·"EAS computing resources" 행에는 없다 — 문서 내부 불일치. 콘솔에서 확인 필요. (Aug 25 2026) | [R]/[U] | `https://www.alibabacloud.com/help/en/pai/product-overview/regions-and-zones` |
| 9.2 | AWS Bedrock: Qwen3-32B(`qwen.qwen3-32b-v1:0`) 카드에서 서울 In-Region 은 `bedrock-runtime` **No**, `bedrock-mantle`(OpenAI 호환 `https://bedrock-mantle.{region}.api.aws/v1`) **Yes**, 도쿄는 둘 다 Yes. Qwen4/3.8 은 Bedrock 에서 찾지 못함. 다른 Qwen 카드의 서울 가용성은 미확인. | [R]/[U] | `https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-qwen-qwen3-32b.html` |
| 9.3 | Microsoft Foundry: `qwen3.8-27b`("Alibaba Direct from Azure")는 현재 파인튜닝 전용, 기본 모델 추론 불가. Hugging Face 출처 Qwen3(8B·32B 등)은 vLLM 관리형 컴퓨트. Fireworks 의 `FW-Qwen3.8-27B` 는 비 Microsoft 제품. Korea Central 가용성·가격은 카탈로그가 동적이라 미확인. | [R]/[U] | Foundry 모델 카탈로그(2026-12-19 확인) |
| 9.4 | OpenRouter: qwen4-max·qwen3.8-flash 를 "Alibaba Cloud Int." 단일 공급자로 제공. 결국 데이터는 Alibaba 국제 인프라로 가므로 거주지 이점 없음. | [R]/[I] | `https://openrouter.ai/` |
| 9.5 | 자체 호스팅: Hugging Face `Qwen/Qwen4-35B-A3B`(Apache-2.0, 저장소 2026-12-03, 발표 2026-12-04, 네이티브 컨텍스트 1,048,576, 비전 입력). 공식 카드가 `vllm serve "Qwen/Qwen4-35B-A3B"`, SGLang, llama.cpp, Ollama 를 안내. `reasoning_effort` 는 xhigh/high/low/off(기본 high), `enable_thinking=False` 는 off. | [R] | `https://huggingface.co/Qwen/Qwen4-35B-A3B` |
| 9.6 | 하드웨어 추정: BF16 약 114 GB, FP8 약 60 GB(80 GB GPU 1장), Q4_K_M 약 35~36 GB(48 GB GPU 1장 또는 64 GB Mac). 약 20B n-gram 임베딩 테이블을 시스템 RAM 에 둘 수 있다는 커뮤니티 글. | [U] | 커뮤니티 글 3건(QDNA, llm.build, chels.ai) |
| 9.7 | Qwen4-Max 는 2026-11-16 출시된 호스팅 API 전용 모델(가중치 비공개로 보임). 파라미터 규모(약 2.4T)는 일본어 블로그 인용이라 미확인. | [I]/[U] | MS`qwen4-max`, note.com |

## 10. 확인하지 못한 것 (조정자 참고)

1. KRW 결제 / 한국 전자세금계산서 발행 (알리바바 국제 사이트, 한국 총판 경유 모두) — [U]
2. 한국 총판을 통한 Model Studio 계약 가능 여부와 조건 — [U]
3. `qwen3.8-flash`·`qwen3.7-plus` 의 기본 사고 모드 — 전용 문서 404
4. Foundry Korea Central 의 Qwen 가용성, Bedrock 서울의 Qwen 계열 전반 — [U]
5. PAI 서울 EAS 문서 불일치
6. 절감 플랜 최대 할인율(47% vs 53%), Coding Plan 요금(USD vs CNY)
7. 부가세법 원문은 법령 미러에서 확인(law.go.kr 직접 열람 안 함)
8. 한국 정부의 Qwen 금지/가이드라인 — 없음으로 보이나 부재 증명은 불가
9. 화면 문구(버튼·메뉴 이름)는 모두 문서 기준 — 실제 가입 화면과 다를 수 있음
10. 가입·결제를 직접 해보지 못했으므로 "무료 쿼터가 실제로 표시되는지" 도 직접 확인 필요
