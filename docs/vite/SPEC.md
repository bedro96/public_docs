# SPEC — "Vite 완전 가이드: Next.js 16 개발자를 위한 기술 문서" (KO pptx)

기준일 **2026-12-20**. 산출물: `../Vite_Guide_for_Nextjs_Developers_KO_v1.pptx` (표지 + 약 80장 본문 + 참고문헌 + 마무리). 위치: `docs/vite/` (ROOT). 작성: **Microsoft Korea STU**.

## 0. 청중과 목표
- 청중: **Next.js(App Router, RSC)를 이미 잘 아는** 시니어 프론트엔드/풀스택 개발자·아키텍트. React, TypeScript, 번들러 기본 개념은 설명하지 않는다. Next.js 개념을 **기준점**으로 삼아 "Next.js 의 X 는 Vite 세계에서 무엇인가" 로 설명한다.
- 목표: Vite 가 **무엇이고(overview)**, **어떻게 동작하며(architecture)**, **Next.js 16 과 무엇이 어떻게 다른지(코드 수준)**, **Vite 위에서 Next.js 같은 앱을 어떻게 만드는지**, **언제 어느 쪽을 고르고 어떻게 옮기는지**를 end-to-end 로 설명한다.
- 언어: **한국어 + 영어 기술 용어 그대로**. 모호한 번역 금지(예: "module graph", "HMR", "plugin container", "dependency pre-bundling", "Server Components", "Cache Components", "proxy.ts", "loader", "adapter" 는 영어 그대로). 문장은 한국어 합니다체, 짧고 평이하게. 코드·식별자·명령어·파일명은 영어.
- 이 문서는 **공정한 기술 비교**다. 어느 한쪽을 홍보하지 않는다. 판단은 "작성자 평가·제안" 으로 표시하고, 각 선택이 **얻는 것과 직접 책임지는 것**을 함께 쓴다.

## 1. 정확성 원칙 (모든 작성자 필수 — 어기면 QA 에서 P0)
1. 기준 버전: **Vite 8.4.x (Rolldown + Oxc), Next.js 16.x (Turbopack 기본, Cache Components, proxy.ts), React 19.2, Node 24**. **Next.js 는 npm `latest` 가 16.5.x 이고 validation 앱은 16.4.6 에 고정**했다(R2 실측: 두 버전의 route table 은 동일). 슬라이드에는 "16.4.6 [실측], 최신 16.5.3" 처럼 버전을 정확히 쓰고 '16.4' 로 뭉뚱그리지 않는다. Next.js 가 번들한 React 는 설치된 `react` 패키지와 다른 canary 일 수 있다(R2 §findings). 실제 설치된 버전은 `validation/` 의 lock 파일이 정답이다. 기억에 의존하지 말고 공식 문서·릴리스 노트·**설치된 소스 코드**(`node_modules/vite`, `node_modules/next`, `node_modules/rolldown`)를 열어 확인한다.
2. **태그**(슬라이드 하단 출처 줄 또는 본문에 표기): **[문서]** 공식 문서 원문 확인 · **[실측]** 이 저장소에서 실제 실행해 확인(`validation/` 의 파일·로그를 가리킬 것; 실행 안 했으면 금지) · **[추정]** 문서에서 도출한 해석 · **[미검증]** 확인 못 함(확인 시도와 결과를 노트에).
3. 성능 수치(시작 시간, HMR, 빌드 시간, 번들 크기)는 **vendor 주장([문서])과 이 저장소 실측([실측])을 분리**해 쓴다. 실측에는 환경(CPU/Node/버전/앱 크기)을 붙이고 "작은 앱 한 개의 결과이며 일반화 금지" 라고 쓴다. 벤치마크 배수(예: "10–30x")는 출처와 비교 대상을 함께 쓴다.
4. 코드 블록은 **실제로 돌아가는 코드**여야 한다. 슬라이드에 싣는 모든 코드는 `validation/` 아래 실제 파일에서 발췌하고(출처 줄에 `validation/<경로>:<줄>`), 해당 앱이 빌드/실행되는지 확인한다. 의사코드는 `// pseudo` 로 표시.
5. 법적·상표: Vite, Next.js, React 등 이름은 사실 기술로만 사용. 로고를 임의로 그리지 않는다(Microsoft 로고만 규칙대로 사용).
6. 외부 서비스·유료 리소스 생성 금지. 네트워크는 npm 레지스트리와 공식 문서 조회만. 비밀값 출력 금지.

## 2. 쉽게 쓰기 + 깊이
- 섹션 첫 슬라이드 = **"한 줄로 이해하기"** (비유 1개 + 섹션 지도 + 흔한 오해 1–2개).
- 한 슬라이드에 새 용어 3개 이하. 개념 슬라이드에는 **실제 코드나 설정 일부**를 넣는다.
- **비교표 필수 규칙**: 비교는 반드시 **표**로, **최소 5개 관점(행 또는 열)** 을 다룬다. 코드 비교는 **좌우 또는 상하 2단 코드 블록**(Next.js | Vite)으로 한다.
- 슬라이드마다 서로 다른 정보(중복 금지). 표·카드·단계·코드를 섞는다(텍스트만 슬라이드가 연속 2장을 넘지 않게).
- 위험·주의는 `callout`(amber/clay), 해야 할 일은 moss.
- 밀도는 유지하되 문장은 짧게. 한 슬라이드에 코드 + 설명 + 출처가 들어가므로 **본문 12pt 이상을 지키려면 코드는 20줄 이하**(길면 슬라이드를 나눈다).

## 3. 섹션 / 담당 파일 / 슬라이드
| id | 섹션 (footer 라벨) | 슬라이드 | 내용 |
|---|---|---|---|
| a | 개요·멘탈 모델 | a01–a09 | **한 줄로 이해하기**(Vite = 개발 서버+번들러+플러그인 시스템, Next.js = 프레임워크: 층위가 다르다). Vite 역사·왜 만들어졌나(native ESM, no-bundle dev), Vite 8 + **Rolldown/Oxc**(VoidZero 도구 체인: Vite·Vitest·Rolldown·Oxc·Vite+ 의 위치), 버전·릴리스 현황(8.4.x, 다운로드 수치는 출처 확인), **Next.js 16.4 가 무엇을 번들로 주는가**(Turbopack, App Router/RSC, Cache Components, proxy.ts, 서버 런타임, 이미지/폰트/메타데이터), **층위 매트릭스**(번들러 / 개발 서버 / 라우팅 / 렌더링 / 데이터 / 캐시 / 서버 런타임 / 배포: 누가 제공하나), **Next.js 개념 → Vite 세계 대응표**(최소 15행), 언제 어느 쪽이 맞나 한눈에, 이 문서 읽는 법·검증 방법 |
| b | Vite 아키텍처 | b01–b16 | dev server 요청 흐름(native ESM, transform on demand), **module graph**, transform pipeline(Oxc 로 TS/JSX), **dependency pre-bundling (optimizeDeps)**, **HMR**(import.meta.hot, boundary, WebSocket 프로토콜), **plugin container와 hooks**(resolveId·load·transform·handleHotUpdate·config·configResolved·configureServer·transformIndexHtml, enforce/order, Rollup 호환), **build pipeline**(Rolldown, chunking/code splitting, tree shaking, minify, 출력 구조), config 해석(`defineConfig`, mode, `.env`, `import.meta.env`, `define`), asset/CSS 처리(`?url ?raw ?inline`, public, CSS Modules, Lightning CSS), `import.meta.glob`, **Environment API**(client/ssr 등 environments, ModuleRunner), **SSR 지원 구조**(middlewareMode, `ssrLoadModule` 에서 Environment API 로), library mode·worker·legacy, **bundled dev mode(8.1 experimental)**, 보안(`server.fs.strict`, allow-list; 8.4), CLI·proxy·preview, Vitest 와의 관계 |
| c | Next.js 16 아키텍처 | c01–c09 | **한 줄로 이해하기**(기준점 복습: 독자는 이미 안다 → "Vite 와 대조되는 지점"만 정리). **Turbopack**(dev/build 기본, filesystem caching), **App Router + RSC payload 흐름**(서버 렌더 → RSC payload → hydration), rendering 모드(static/dynamic/PPR→**Cache Components**), `'use cache'`·`cacheLife`·`cacheTag`·`updateTag`, **`proxy.ts`** (middleware 대체), route handlers·**Server Actions**, build output(`.next`, standalone/export), **async request APIs**(`params`/`cookies` async), `next.config.ts`·React Compiler, 배포 모델(Node/adapter/Vercel/self-host). 모든 항목에서 "Vite 에는 이것이 없다/이렇게 대응한다" 를 한 줄씩 붙인다 |
| d1 | 코드 비교 I | d01–d11 | **같은 기능을 두 스택으로 구현한 코드 비교**: 프로젝트 구조, 엔트리·HTML(`app/layout.tsx` vs `index.html`+`main.tsx`), 라우팅(file-based vs React Router/TanStack Router), nested layout, dynamic route params, 데이터 fetching(async Server Component vs loader/TanStack Query), mutation(Server Actions vs API+fetch/action), route handlers vs 별도 API(Hono 등), `proxy.ts` vs 서버 미들웨어/가드, caching(`'use cache'` vs HTTP cache·Query cache), env 변수(`NEXT_PUBLIC_` vs `VITE_`, 서버 전용 값 경계) |
| d2 | 코드 비교 II | d12–d22 | config(`next.config.ts` vs `vite.config.ts`), alias·TypeScript 설정, CSS/Tailwind/CSS Modules, 이미지·폰트(`next/image`, `next/font` vs plugin·asset), metadata/SEO(`generateMetadata` vs `<title>`·react-helmet·framework head), error/loading boundary & Suspense streaming, auth 패턴, i18n, dev 경험(Fast Refresh vs HMR 차이점), build·chunking 비교(출력 구조·manualChunks/codeSplitting), static export / SPA fallback / 배포 형태, testing(Jest/Vitest), **실측 비교(`validation/results/`: cold start·HMR·build·bundle size, 환경 명시)**, 비교 종합 표 |
| e | Vite 위의 프레임워크 | e01–e11 | 왜 "프레임워크 on Vite" 가 존재하나(Vite 는 서버 프레임워크가 아니다), 지형도 표(**React Router framework mode (v8)**, **TanStack Start**, **Vike**, **Astro**, **Waku**, **@vitejs/plugin-rsc**, **Nitro**; 각 항목: 렌더링·라우팅·데이터·배포·성숙도·Next.js 와의 거리), **React Router framework mode (v8) 코드**(routes.ts·loader·action·SSR·`react-router build`), **TanStack Start 코드**(createServerFn·route loader), **직접 만드는 SSR**(Vite middlewareMode + `entry-server`/`entry-client`, Environment API runner), **RSC on Vite**(`@vitejs/plugin-rsc` 코드 수준), streaming SSR·hydration 비교, deployment adapter(Nitro presets 등), 각 선택의 "얻는 것 / 직접 책임지는 것" |
| f | 마이그레이션·선택 | f01–f11 | Next.js → Vite **마이그레이션 단계별 플레이북**(SPA 전환 / framework 전환 / 점진 전환), **API 대응표**(`next/link`, `next/navigation`, `next/image`, `next/font`, `next/head`, `next/dynamic`, `Image`, `redirect()`, `notFound()`, `revalidatePath`, `headers()`, `cookies()`...), 코드 전/후, 잃는 것과 얻는 것, 흔한 함정(SSR 환경 차이, env 경계, CSS 순서, alias, `process.env`, ESM/CJS), 의사결정 매트릭스(시나리오 10개 이상), 팀·조직 관점, 위험과 미확인 항목, 체크리스트, FAQ(Next.js 개발자가 묻는 질문 10개) |
| g | 치트시트·부록 | g01–g05 | CLI·명령 치트시트, `vite.config.ts` 옵션 레퍼런스(핵심 30개), plugin hook 표, 환경변수·모드 표, 용어집(영어↔한국어 설명), 검증 방법(`validation/` 재현 순서) |
| z | 참고문헌 | 자동 | `refs/*.json` 에서 자동 생성 (작성자는 z 를 만들지 않는다) |

슬라이드 id 규칙: `<section><nn>_<slug>` (예: `b04_dep_prebundling`). 이미지 이름 = 슬라이드 id. 슬라이드 수는 위 범위를 지키되 내용상 필요하면 ±2 허용(오케스트레이터에게 보고).

## 4. 리포 규칙 (`.github/copilot-instruction.md`, 코드 `lib.js` 가 구현)
- 모든 본문 슬라이드: **왼쪽 텍스트, 오른쪽 인포그래픽 패널**(4.1×6.1in, 세로), **MS 로고 우상단**, 헤드라인 24pt(≤ 26자 한 줄), 소제목 16pt(한 줄), 본문 12–14pt(12pt 미만 금지; 하단 출처·페이지 번호만 10pt), 줄간격 1.2, bullet 은 hanging indent, **한국어 발표자 노트(필수, 3–6문장)**, 하단 출처 줄(**필수**: 근거 URL/파일 + 확인일 + 태그), 하단 `Microsoft Korea STU · <섹션>`.
- 표지·마무리: 풀블리드 배경(오케스트레이터가 `build.js` 에 작성; 작성자는 만들지 않는다).
- 이미지는 **인포그래픽**: 라벨 없는 빈 박스 + 픽토그램(프롬프트가 규정; `gen_images.py` 의 STYLE 이 자동 접두). **글자는 pptx 텍스트 박스**(`labels`)로 박스 위에 올린다. 모호한 추상화 금지 — 슬라이드 텍스트의 **흐름·구조·절차를 문자 그대로** 그린다.
- 코드 블록: `L.code(...)` (Consolas 12pt, 줄 ≤ 78자). 코드 비교는 두 블록을 나란히/위아래로. 표는 `L.table`, 카드는 `L.card`, 단계는 `L.steps`, 강조는 `L.callout`, 소제목은 `L.head`.

## 5. 작성 방법 (작성자)
1. 읽을 것: 이 SPEC, `research/R1_vite.md`, `R2_next16.md`, `R3_ecosystem.md`(있으면), `validation/README.md`·`validation/SNIPPETS.md`(검증된 코드 목록), 그리고 **선행 덱 구조 예시** `/home/azureuser/docs/healthcare-fhir-dicom/deck/sections/d.js`(슬라이드 작성 패턴·`GEO`/`on()` 라벨 헬퍼)와 `deck/lib.js`.
2. 만들 파일: `deck/sections/<id>.js` (`module.exports = (pptx, state) => {...}`), `deck/prompts/<id>.json` (`{name: {kind:"panel", prompt}}`), `deck/refs/<id>.json`, 필요한 코드·검증 파일은 `validation/<id>/` 아래.
3. **이미지 프롬프트를 가장 먼저(첫 15분 안에) 작성해 저장**한다 — 오케스트레이터가 이미지 생성기를 상시 돌려 `deck/images/<name>.png` 를 만든다(throttled, 장당 ~15s; **작성자는 `gen_images.py` 를 직접 돌리지 않는다**). 프롬프트 요령: 박스 개수·배치·화살표 방향을 정확히 지정(예: "five equal blank rounded boxes stacked vertically, arrows downward"), 색 의미는 STYLE 규정(violet=Vite/클라이언트, slate=Next.js/서버, amber=속도/주의, green=호환/통과, orange=위험), 텍스트 금지는 STYLE 이 이미 포함.
4. 이미지가 생기면 **PIL 로 박스 좌표를 측정**하거나 눈으로 보고 `labels` 를 만든다(`GEO`/`on()` 패턴). 이미지가 아직 없으면 `images_ph/` 자리표시자(`python3 make_placeholders.py`)로 레이아웃만 확인하고, 이미지가 나오면 라벨을 맞춘다.
5. 확인: `node build.js --only <id>` → `out/<id>.pptx`; `python3 qa_check.py out/<id>.pptx`(오류 0); 렌더 확인 `soffice --headless --convert-to pdf` → `pdftoppm -r 80` → **이미지 직접 보고** 겹침·잘림·빈 공간·라벨 정렬을 고친다(스크래치는 `/home/azureuser/.copilot/session-state/d50db3cb-7209-4910-9d14-5bf339674282/files/<agent>/`; repo 안에 렌더 결과를 남기지 않는다).
6. 사실 확인: 슬라이드마다 근거(공식 문서 URL 또는 `validation/` 파일)를 연다. 확신 없으면 [미검증]. **추측 금지.**

## 6. validation (코드 검증) 구조 — `docs/vite/validation/`
- `README.md`: 재현 방법(환경, 순서, 예상 결과), `SNIPPETS.md`: 슬라이드용 발췌 목록(슬라이드 id ↔ 파일:줄 ↔ 검증 결과).
- `nextjs16-app/`: Next.js 16.4 App Router 앱(동일 기능 구현). `vite-spa/`: Vite 8 + React + TS SPA(React Router/TanStack Query). `vite-ssr/`: Vite 8 으로 직접 구성한 SSR(middlewareMode + Environment API). `vite-rr7/`: React Router framework mode (v8). `vite-tanstack-start/`: TanStack Start(최소). `vite-rsc/`: `@vitejs/plugin-rsc` 최소 예제. (공통 기능: 목록/상세 라우트, 서버 데이터 fetch, mutation, env 변수, API/route handler, 미들웨어/proxy, 캐싱, 이미지/CSS.)
- `bench/`: 같은 앱에서 cold start / dev HMR / production build 시간 / bundle size 를 반복 측정(N 회, 중앙값, 환경 기록)하는 스크립트와 `results/*.json`.
- `checks/`: 각 슬라이드 주장(예: "dev 서버는 요청 시 변환한다", "dependency 는 pre-bundling 된다", "`import.meta.env` 는 VITE_ 만 노출") 을 재현하는 **작은 스크립트**와 기대 출력. `run_all.sh` 가 전부 실행해 `results/checks.json` 에 pass/fail 을 쓴다.
- `node_modules`, `.next`, `dist`, 빌드 산출물은 커밋하지 않는다(`.gitignore`). lock 파일은 커밋한다.

## 7. 품질 기준 (QA)
1. 모든 사실에 출처/태그. 거짓 주장·과장·1세대 정보(예: Vite 5/6 시절 설명을 8 에 그대로)가 없다.
2. 모든 코드가 `validation/` 에서 실행·빌드된다. 발췌가 원본과 같다.
3. 모든 슬라이드: 로고, 노트, 출처, 이미지 1개, 12pt 이상, 줄 ≤ 78자 코드, 라벨이 박스에 정렬.
4. 비교는 공정(양쪽의 강점 포함). "작성자 평가·제안" 표시.
5. 한국어는 자연스럽고, 영어 용어는 일관(같은 개념은 같은 표기).
