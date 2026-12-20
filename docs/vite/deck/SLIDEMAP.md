# SLIDEMAP — 슬라이드 id·제목·핵심 (섹션 작성자는 자기 섹션만 쓰고, 다른 섹션은 "→ b05" 처럼 id 로 참조)

제목은 24pt 한 줄(≤26자). 부제는 16pt 한 줄. 아래는 **계획**이며 내용상 필요하면 담당자가 조정하고 오케스트레이터에게 보고한다.

## a 개요·멘탈 모델 (9)
a01_one_line — 한 줄로 이해하기: Vite = 개발 서버+번들러+플러그인 시스템 / Next.js = 프레임워크. 층위가 다르다(비유: 주방 설비 vs 레스토랑), 흔한 오해 2개
a02_history_why — Vite 가 만들어진 이유: bundle-first dev 의 한계 → native ESM, esbuild pre-bundling, Rollup 빌드, 타임라인
a03_vite8_rolldown_oxc — Vite 8: Rolldown 통합 번들러 + Oxc, 무엇이 바뀌었나(설정 이름·기본값·호환성), 벤더 주장 vs 실측 분리
a04_voidzero_toolchain — VoidZero 도구 체인: Vite·Vitest·Rolldown·Oxc·Vite+ 의 위치와 관계(표)
a05_versions_state — 버전·릴리스 현황: Vite 8.x, 주요 기능 타임라인(8.0/8.1/8.4), Node 요구사항, 다운로드·채택 수치(출처)
a06_next16_bundle — Next.js 16.4 는 무엇을 번들로 주는가: Turbopack, App Router/RSC, Cache Components, proxy.ts, 서버 런타임, 이미지/폰트/메타데이터
a07_layer_matrix — 층위 매트릭스: 번들러·dev server·라우팅·렌더링·데이터·캐시·서버 런타임·배포를 누가 제공하나(Vite / Vite+RR7 / Vite+TanStack Start / Next.js 16)
a08_concept_map — Next.js 개념 → Vite 세계 대응표(≥15행)
a09_when_how_to_read — 언제 어느 쪽이 맞나 한눈에 + 이 문서 읽는 법·검증 방법(`validation/`)

## b Vite 아키텍처 (16)
b01_one_line_dev_flow — 한 줄로 이해하기: 브라우저가 import 할 때 서버가 그 파일만 변환한다(주문 즉시 조리). 섹션 지도·오해
b02_dev_request_flow — dev server 요청 흐름: `/src/main.tsx` 요청 → transform middleware → plugin container → 응답(URL 형태 `/@vite/client`, `/@id/`, `/@fs/`)
b03_module_graph — module graph: ModuleNode(importers/importedModules/acceptedHmrDeps/transformResult), 무엇에 쓰이나
b04_transform_oxc — transform pipeline: TS/JSX 를 Oxc 로, 타입 검사는 하지 않는다(`tsc`), CSS·JSON·asset 변환
b05_dep_prebundling — dependency pre-bundling(`optimizeDeps`): 왜, 언제, `.vite/deps`, include/exclude, 재발견·full reload
b06_hmr_protocol — HMR 프로토콜: WebSocket 메시지 종류, 파일 변경 → 서버 계산 → 클라이언트 적용 순서
b07_hmr_boundary — HMR boundary 와 `import.meta.hot` API, React Fast Refresh 와의 관계(plugin-react), full reload 조건
b08_plugin_container — plugin container: Rollup 호환 hook 이 dev 에서 도는 방식, Vite 전용 hook, `enforce`/`order`/`apply`
b09_plugin_example — 실제 plugin 25줄: resolveId·load·transform·virtual module·configureServer·handleHotUpdate 실행 순서(실측 로그)
b10_build_rolldown — production build: config → Rolldown bundle → generate, Rollup/esbuild 시절과의 차이, 설정 이름
b11_chunking_output — code splitting·chunking·출력 구조: dynamic import, `modulepreload`, CSS split, hashed assets, manifest, 청크 옵션
b12_config_env_modes — 설정 해석과 환경 변수: `defineConfig`, mode, `.env*` 순서, `import.meta.env`, `define`, `envPrefix`
b13_assets_css_glob — asset/CSS/`import.meta.glob`: `?url ?raw ?inline ?worker`, public/, CSS Modules, Lightning CSS
b14_environment_api — Environment API: `environments`(client/ssr/custom), module runner, `builder`, 무엇이 달라졌나
b15_ssr_mechanics — SSR 지원 구조: middlewareMode, entry-server/client, `ssr.noExternal`, dev 에서의 externalization, production SSR build
b16_security_bundled_dev — 보안(`server.fs.strict` 8.4)·bundled dev mode(8.1 experimental)·library mode·legacy·preview·CLI

## c Next.js 16 아키텍처 (9)  — 독자는 Next.js 를 안다: "Vite 와 대조되는 지점" 중심
c01_one_line — 한 줄로 이해하기: Next.js = 컴파일러+라우터+렌더러+캐시+서버 런타임의 번들. 16 에서 달라진 것 한눈에
c02_turbopack — Turbopack: dev/build 기본, incremental·persistent cache, Vite/Rolldown 과 구조적 차이
c03_rsc_flow — App Router 렌더 흐름: Server Components → RSC payload(Flight) → HTML stream → hydration, `'use client'` 경계
c04_cache_components — Cache Components: static shell + dynamic holes, PPR 대체, Suspense 규칙
c05_use_cache_api — `'use cache'`·`cacheLife`·`cacheTag`·`updateTag`·`revalidateTag`·`refresh` (실제 코드)
c06_proxy_ts — `proxy.ts`(middleware 대체): 네트워크 경계, Node runtime, matcher, 코드
c07_actions_handlers — Server Actions·route handlers: 전송 방식, 보안 모델(encrypted closure), 코드
c08_build_output_runtime — build output(`.next`)·route 표 기호·standalone/export·adapters·`next start`
c09_config_async_apis — `next.config.ts` 핵심·async request APIs(`params`/`cookies`)·React 19.2·React Compiler·제거된 것

## d1 코드 비교 I (11) — 모든 슬라이드: 좌 Next.js | 우 Vite(필요 시 Vite+프레임워크) 코드, `validation/` 발췌
d01_one_line_same_app — 한 줄로 이해하기: 같은 Bookshelf 앱을 두 스택으로(기능 목록 → 어디에 구현되나 표)
d02_project_structure — 프로젝트 구조 비교(트리)
d03_entry_html — 엔트리와 HTML(`app/layout.tsx` vs `index.html`+`main.tsx`)
d04_routing — 라우팅(file-based vs React Router/TanStack Router 설정)
d05_layouts_params — nested layout·dynamic params(async params vs `useParams`/loader params)
d06_data_fetching — 데이터 fetching(async Server Component vs loader + TanStack Query)
d07_mutations — mutation(Server Action vs action/fetch/server function)
d08_route_handlers_api — route handler vs 별도 API 서버·resource route
d09_proxy_vs_guard — `proxy.ts` vs 서버 가드·클라이언트 가드·middleware
d10_caching — caching(`'use cache'` vs HTTP cache·Query cache·직접)
d11_env_vars — 환경 변수와 서버/클라이언트 경계(`NEXT_PUBLIC_` vs `VITE_`, 유출 검증 실측)

## d2 코드 비교 II (12)
d12_config — `next.config.ts` vs `vite.config.ts`(대응 옵션 표)
d13_ts_alias — TypeScript·alias·`paths`(Vite 는 tsconfig paths 를 자동 해석하나? 실측)
d14_css_tailwind — CSS/CSS Modules/Tailwind 처리 방식
d15_images_fonts — 이미지·폰트(`next/image`, `next/font` vs asset import·plugin)
d16_metadata_seo — metadata/SEO(`generateMetadata` vs 직접/프레임워크)
d17_errors_streaming — error/loading boundary·Suspense streaming
d18_auth_i18n — 인증 패턴·i18n 라우팅
d19_dev_experience — dev 경험: Fast Refresh vs HMR(차이·한계·실측)
d20_build_chunking — build·chunking 비교(출력 구조, 실측 크기)
d21_deploy_shapes — 배포 형태(Node server/standalone/export vs static SPA/SSR server/Nitro)
d22_measured_results — 실측 비교: cold start·HMR·build·size (`validation/results`, 환경·한계 명시)
d23_compare_summary — 코드 수준 비교 종합표(≥12 관점) + "작성자 평가·제안"

## e Vite 위의 프레임워크 (11)
e01_one_line — 한 줄로 이해하기: Vite 는 서버 프레임워크가 아니다 → 그 위에 프레임워크가 얹힌다
e02_landscape_table — 지형도 표: RR7 framework / TanStack Start / Vike / Astro / Waku / plugin-rsc / Nitro (≥8 관점)
e03_rr7_routes_loader — React Router framework mode (v8) I: `routes.ts`·loader·SSR (코드)
e04_rr7_actions_build — React Router framework mode (v8) II: action·middleware·build/serve (코드)
e05_tanstack_start — TanStack Start: file route·`createServerFn`·SSR (코드, 상태 명시)
e06_handrolled_ssr — 직접 만드는 SSR I: server.js(middlewareMode)·entry-server/client (코드)
e07_ssr_env_api — 직접 만드는 SSR II: Environment API runner·production build·streaming (코드)
e08_rsc_plugin — RSC on Vite: `@vitejs/plugin-rsc`(entries·environments·코드, 성숙도)
e09_streaming_hydration — streaming SSR·hydration 비교(Next.js vs 이 스택들)
e10_deploy_adapters — 배포 어댑터(Nitro presets, adapter 비교, 서버리스/엣지/정적)
e11_get_vs_own — 각 선택의 "얻는 것 / 직접 책임지는 것" 표

## f 마이그레이션·선택 (11)
f01_one_line — 한 줄로 이해하기: 옮기는 것은 번들러가 아니라 서버 경계다
f02_migration_paths — 세 가지 경로: SPA 전환 / framework 전환 / 점진(strangler)
f03_playbook_spa — 단계별 플레이북(SPA): 순서·명령·코드
f04_api_mapping — API 대응표(≥20행)
f05_before_after_code — 전/후 코드 6패턴(실측)
f06_pitfalls — 흔한 함정(SSR 환경 차이, env 경계, CSS 순서, alias, `process.env`, ESM/CJS, Image)
f07_gain_lose — 잃는 것과 얻는 것(공정 비교)
f08_decision_matrix — 의사결정 매트릭스(시나리오 ≥10)
f09_team_org — 팀·조직 관점(역량·운영·벤더·채용)
f10_risks_unknowns — 위험과 미확인 항목([미검증] 목록)
f11_checklist_faq — 체크리스트 + Next.js 개발자 FAQ 10

## g 치트시트·부록 (5)
g01_cli_cheatsheet — CLI·명령 치트시트(Vite / Next.js 나란히)
g02_config_reference — `vite.config.ts` 핵심 30 옵션(기본값)
g03_plugin_hooks_table — plugin hook 표(순서·시점·용도)
g04_env_modes_table — 환경변수·모드 표
g05_glossary_howto — 용어집(영어 용어 ↔ 한국어 설명) + validation 재현 순서
