# R2 — Next.js 16.4.x 기술 레퍼런스 (섹션 c, 그리고 a·d의 Next.js 열)

> 작성: Microsoft Korea STU · todo `v-r2` · 확인일 **2026-12-20** (시스템 날짜, UTC)
> 대상 독자: Next.js 13–15는 아는 개발자. **16에서 바뀐 것**과 **Vite와 대비되는 내부 구조**에 집중한다.
> 태그: **[문서]** 공식 URL(출처 ID → §0 표, 확인일 2026-12-20) · **[실측]** 직접 실행(스크래치 경로) · **[추정]** 근거 있는 추론 · **[미검증]** 확인 못 함.

## 0. 먼저 읽을 것 (버전 · 환경 · 출처)

| 항목 | 내용 |
|---|---|
| 이 문서가 측정한 버전 | **next@16.4.6** (16.4 라인의 마지막 패치, 2026-11-09) [실측 `npm view next time`] |
| npm `latest` (확인일) | **16.5.3** (2026-12-17) — SPEC은 "16.4.x"를 요구하지만 `npm i next`는 이미 16.5.x를 준다. 16.5.3도 같은 앱으로 빌드해 비교함(§3.6) [실측] |
| React | 설치본 `react`/`react-dom` **19.2.9** (19.2 라인 마지막). 단, App Router는 `next/dist/compiled/react`의 **vendored canary `19.3.0-canary-278794d7-20261002`**를 쓴다 [실측 `…/compiled/react/cjs/react.production.js:565`]. 즉 "16.4 = React 19.2"가 아니라 **16.4의 App Router는 19.3 canary 기반** [문서 S5] |
| 엔진/최소 요건 | Node `>=20.9.0`(engines 필드) [실측 `npm view next engines`], TypeScript ≥5.1, 브라우저 Chrome/Edge/Firefox 111+, Safari 16.4+ [문서 S7] |
| 측정 VM | 2 vCPU, 15 GB RAM, Node v24.22.3, npm 11.19.1, Linux. **tiny 앱**이므로 시간 수치는 일반화 금지 |
| 설치된 TypeScript | npm이 `typescript@7.1.2`를 해석함(16.3부터 `next build`가 TS7 CLI로 타입체크 가능 [문서 S4]) — 빌드 로그 "Finished TypeScript in 4.0s" [실측] |
| 스크래치 | `ROOT_SCRATCH=/home/azureuser/.copilot/session-state/d50db3cb-7209-4910-9d14-5bf339674282/files/v-r2/` (`app164/`=16.4.6, `app165/`=16.5.3). 이하 `v-r2/…`로 표기 |

**출처 ID** (모두 확인일 2026-12-20; 전체 URL 목록은 `deck/refs/R2.json`)

| ID | URL |
|---|---|
| S1 | https://nextjs.org/blog/next-16 (2025-10-21) |
| S2 | https://nextjs.org/blog/next-16-1 (2025-12-18) |
| S3 | https://nextjs.org/blog/next-16-2 (2026-03-18) |
| S4 | https://nextjs.org/blog/next-16-3 (2026-08-03) |
| S5 | https://nextjs.org/blog/next-16-4 (2026-10-06) |
| S6 | https://nextjs.org/blog/next-16-5 (2026-12-02) |
| S7 | https://nextjs.org/docs/app/guides/upgrading/version-16 (lastUpdated 2026-12-15) |
| S8 | https://nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents |
| S9 | https://nextjs.org/docs/app/api-reference/directives/use-cache |
| S10/S11 | …/directives/use-cache-private · …/use-cache-remote |
| S12–S16 | …/functions/cacheLife · cacheTag · updateTag · revalidateTag · refresh |
| S17/S18 | …/file-conventions/proxy · https://nextjs.org/docs/app/getting-started/proxy |
| S19/S20 | …/next-config-js/adapterPath · …/next-config-js/output |
| S21/S22 | …/next-config-js/turbopack · …/next-config-js/turbopackFileSystemCache |
| S23 | …/next-config-js/partialPrefetching |
| S24/S25 | …/route-segment-config/instant · …/route-segment-config/ensureStatic |
| S26 | https://nextjs.org/docs/app/getting-started/caching |
| S27/S34 | …/guides/self-hosting · …/guides/deploying-to-platforms |
| S28/S33 | …/next-config-js/reactCompiler · …/next-config-js/typedRoutes |
| S29/S30 | …/api-reference/config/next-config-js (index) · …/api-reference/cli/next |
| S31/S32 | …/guides/environment-variables · …/guides/mcp |
| S35 | https://nextjs.org/docs/app/guides/instant-navigation |
| S36 | https://react.dev/blog/2025/10/01/react-19-2 |
| S37 | https://registry.npmjs.org/next (`npm view next time versions engines`) |
| S38 | GitHub Releases API `repos/vercel/next.js/releases/tags/v16.{1..5}.0` (`v-r2/rel/*.json`) |
| SRC | 설치된 소스 `v-r2/app164/node_modules/next/dist/**` (버전 일치) — 파일 경로를 본문에 명시 |

> 문서 팁 [실측]: `curl -sL -H 'Accept: text/markdown' https://nextjs.org/docs/<slug>` 가 깨끗한 마크다운을 준다. 설치본에는 버전 일치 문서가 `node_modules/next/dist/docs/`로 포함된다(16.3 신규 [문서 S4], 존재 [실측]).

---

## 1. 릴리스 라인 16.0 → 16.5

날짜는 npm publish [실측 S37] / 블로그 날짜 [문서].

| 버전 | npm 게시 | 핵심 변화 | 출처 |
|---|---|---|---|
| **16.0** | 2025-10-22 (블로그 10-21) | Turbopack **dev·build 기본**(안정) · `cacheComponents` · `proxy.ts` · 비동기 request API 완전 강제 · `revalidateTag(tag, profile)` · `updateTag`/`refresh` · Build Adapters(alpha) · `reactCompiler` 안정(기본 off) · 레이아웃 중복 제거 + 증분 prefetch · React 19.2 · DevTools MCP · AMP/`next lint`/`serverRuntimeConfig` 제거 | S1 S7 |
| **16.1** | 2025-12-18 | **Turbopack 파일시스템 캐시 `next dev` 안정·기본 on** · 실험적 번들 분석기(`next experimental-analyze`) · `next dev --inspect` · `serverExternalPackages` 개선 | S2 S22 |
| **16.2** | 2026-03-18 | dev 시작(time-to-URL) 약 87% 단축, 렌더 25–60% 빠름(RSC 역직렬화 수정) · **Adapters 안정화** · `experimental.strictRouteTypes` · `images.maximumResponseBody` · Server Function 로깅 · hydration diff · `Link transitionTypes` · PPR가 cacheComponents 아키텍처로 흡수 · `create-next-app`에 `AGENTS.md` | S3 |
| **16.3** | 2026-08-03 (프리뷰 06-25) | dev 메모리 최대 90%↓ · **`next build` FS 캐시 기본 on**(docs version history `v16.3.0`) · TS7 타입체크 · **Turbopack `import.meta.glob`(Vite 호환 API)** · **root params**(`next/root-params`) · 커스텀 error boundary · **Instant Navigations**(`export const instant`, Instant Insights, `@next/playwright`) · **Partial Prefetching**(`partialPrefetching: true`) | S4 S22 S23 |
| **16.4** | 2026-10-06 (16.4.6=11-09) | **Cache Components를 모든 앱에 권장**, `create-next-app` 기본 on, **Next.js 17에서 기본값**(`partialPrefetching`도 17에서 전면 on) · `export const ensureStatic = 'navigation'\|'prefetch'\|'shell'` · 디스크 캐시 20–25%↓(Zstd+LZ4) · lazy server HMR · shared runtime chunk · CSS Module 클래스명 단축 · **React 19.3**(안정 View Transitions, Fragment Refs) · `next upgrade --agent` | S5 |
| **16.5** | 2026-12-02 (16.5.3=12-17) | Turbopack 콜드 컴파일 ≈4.2× 빠름·메모리 38%↓(vercel.com 183s→44s), 프로덕션 풀 빌드 325s→159s · **`'use cache: remote'` 배포 간 재사용** · `next build --analyze` · Turbopack GC 기본 on · `<Link prefetch="navigation">` · 실험적 **Go Route Handlers / Go Proxy**(`goRoutes`, Go ≥1.24) | S6 |

**16.0 변경 세부** [문서 S1 S7]

| 영역 | 16에서 | 비고 |
|---|---|---|
| 번들러 | Turbopack이 `next dev`/`next build` 기본. 커스텀 `webpack` 설정이 있으면 `--webpack`/`--turbopack` 없이는 **build 실패** | `--webpack`으로 opt-out, `--custom-webpack`은 프로젝트 설치 webpack [문서 S30] |
| 설정 | `experimental.turbopack` → 최상위 `turbopack`. `experimental.ppr`/`experimental_ppr`/`dynamicIO` → **`cacheComponents: true`** | |
| 캐시 API | `unstable_cacheLife`/`unstable_cacheTag` → `cacheLife`/`cacheTag` | `import { cacheLife, cacheTag, updateTag, refresh, revalidateTag } from 'next/cache'` |
| `revalidateTag` | 두 번째 인자(cacheLife profile 또는 `{expire}`) **필수화**; 1-인자는 deprecated, `{expire:0}`처럼 동작 | SWR은 `revalidateTag(tag, 'max')` [문서 S15] |
| 미들웨어 | `middleware.ts` → **`proxy.ts`**, `export function proxy`, **Node 런타임 전용**, `runtime` 옵션 설정 시 에러. Edge가 필요하면 `middleware.ts`(deprecated) 유지 | `skipMiddlewareUrlNormalize`→`skipProxyUrlNormalize`. codemod `npx @next/codemod@canary middleware-to-proxy .` [문서 S17] |
| request API | `params`, `searchParams`, `cookies()`, `headers()`, `draftMode()` **동기 접근 완전 제거** | 타입 헬퍼 `PageProps<'/x/[id]'>`, `LayoutProps<'/'>`, `RouteContext` 는 `next typegen`이 생성(15.5 도입) |
| 제거 | AMP, `next lint`(ESLint flat config가 기본), `serverRuntimeConfig`/`publicRuntimeConfig`, `devIndicators` 일부 옵션, `unstable_rootParams`, 자동 `scroll-behavior: smooth` | |
| 병렬 라우트 | 모든 slot에 `default.js` 필수 | |
| 이미지 기본값 | `minimumCacheTTL` 4h(14400), `imageSizes`에서 16 제거, `qualities` `[75]`, `dangerouslyAllowLocalIP:false`, `maximumRedirects:3`, 로컬 src의 쿼리스트링은 `images.localPatterns` 필요; `images.domains`·`next/legacy/image` deprecated | 기본값은 설치 소스로 재확인 [실측 SRC `shared/lib/image-config.js:81-121`: `minimumCacheTTL:14400`, `imageSizes:[32…384]`, `formats:['image/webp']`, `maximumRedirects:3`, `maximumResponseBody:50000000`] |
| dev 출력 | `next dev`는 **`.next/dev`**에 출력 → dev와 build 동시 실행 가능(lockfile) | [문서 S30] [실측 `.next/dev/{lock,logs,cache}`] |
| Adapters | `experimental.adapterPath` alpha(16.0) → 16.2 안정 | `NEXT_ADAPTER_PATH` env로 zero-config [문서 S19] |
| React Compiler | 최상위 `reactCompiler`, 기본 off, `babel-plugin-react-compiler` 필요 [문서 S28] | SWC가 "관련 파일에만" 컴파일러를 적용해 빌드 영향 최소화 |
| React 19.2 | View Transitions, `useEffectEvent`, `<Activity>` [문서 S36] | Next는 canary 번들 사용 |
| DevTools MCP | dev 서버가 **`/_next/mcp`** 엔드포인트 노출, `next-devtools-mcp` | [문서 S32] [미검증: 내 dev 서버에서 호출은 안 해봄] |

**`--turbopack` 플래그 정정** [문서 S30]: 브리프의 "`next dev --turbopack` removal"은 부정확하다. 문서상 `--turbopack`(별칭 `--turbo`)은 **"Force enable (enabled by default)"** 로 남아 있고, opt-out이 `--webpack`이다. 빌드 헤더가 `▲ Next.js 16.4.6 (Turbopack)` 으로 번들러를 표시 [실측 `v-r2/app164/build164.log`].

---

## 2. 아키텍처

### 2.1 Turbopack — 번들러가 dev와 prod를 모두 담당

| 항목 | Turbopack (Next 16) | Webpack (Next ≤15) | Vite 8 (Rolldown + Oxc) 대비 — Vite 쪽 사실은 다른 리서치 문서가 검증, 여기는 [추정] |
|---|---|---|---|
| 구현 | Rust, **함수 단위 증분 계산·캐시** [문서 S1] | JS | dev=번들 없이 요청 시 변환해 ESM 제공, prod=Rolldown 번들 → **dev와 prod 경로가 다름** [추정] |
| 개발/프로덕션 | **둘 다 Turbopack** | 둘 다 webpack | Next 쪽은 dev/prod 모듈 그래프가 같은 번들러 → dev-prod 불일치 위험이 구조적으로 낮음 [추정] |
| 그래프 | server(Node) / client(browser) **별도 그래프**를 한 번에 컴파일, `'use client'`가 그래프 경계 [실측: server-only 위반 빌드 에러의 import trace가 "App Route / Server Component / Client Component Browser / Client Component SSR" 4개 그래프를 구분, §3.7]. Edge 그래프는 [미검증] | 동일 개념 | Vite는 SSR 환경과 client 환경을 `environments`로 분리(별도 섹션) |
| 영속 캐시 | `.next/cache/turbopack`(build), `.next/dev/cache/turbopack`(dev) | `.next/cache/webpack` | Vite는 `node_modules/.vite` 의존성 사전번들 캐시만 있고 변환 결과 영속 캐시는 없음 [추정; Vite 쪽은 다른 섹션에서 검증] |
| Webpack 로더 | `turbopack.rules`로 일부 로더 지원(babel-loader, @svgr/webpack, sass-loader 자동 …), `loadModule`/`emitFile` 미지원 [문서 S21] | 전체 | Vite는 Rollup 플러그인 |
| 별칭 | `turbopack.resolveAlias` | `resolve.alias` | `resolve.alias` |
| `import.meta.glob` | **16.3부터 내장**(Vite 호환), Server Component에서 로컬 파일 읽기 HMR [문서 S4 라인 293-300] | 없음 | Vite 원조 API |

**FS 캐시 [문서 S22 + S7 + 실측]** — 설정 키와 기본값(설치 소스 `server/config-shared.js:293-294`):
`experimental.turbopackFileSystemCacheForDev: true`, `experimental.turbopackFileSystemCacheForBuild: true`. 컨테이너 빌드에서는 `.next/cache`를 영속화하지 않으면 캐시가 사라진다 [문서 S22].

**[실측] 콜드 vs 웜 빌드 (app164, 같은 앱)**

| 빌드 | `Compiled successfully` | TypeScript | 정적 페이지 생성 | 벽시계 |
|---|---|---|---|---|
| ① 콜드(`.next` 없음) | 44 s | 4.8 s | 1574 ms (10/10) | 59.8 s |
| ② 웜(`.next/cache` 존재) | **2.9 s** | 4.0 s | 1849 ms | 18.0 s |
| ③ 16.5.3, 새 `node_modules`(page cache 웜) | 11.3 s | 1.4 s | — | — |

→ ①→② 로 컴파일이 약 15× 단축 = FS 캐시 효과의 직접 증거. ③은 다른 버전·다른 디스크 상태라 **①과 비교 불가**(16.5의 "4.2×" 주장은 [문서 S6]이고 내 데이터로 검증하지 못함: [미검증]). 로그: `v-r2/app164/build164.log`, `build164b.log`, `v-r2/app165/build165.log`.

**dev 컴파일은 라우트 단위 지연(lazy)** [실측 `v-r2/app164/dev164.log`]: `▲ Next.js 16.4.6 (Turbopack)` → `✓ Ready in 4.2s` → 첫 요청에서 `○ Compiling / ...` → `GET / 200 in 1649ms (next.js: 587ms, application-code: 1062ms)`. 요청 로그가 `next.js` / `application-code` / `generate-params` 시간으로 분해된다. 같은 요청을 curl로 쟀을 때 벽시계는 25 s였다(2 vCPU VM, 로그 값과 불일치 — 원인 [미검증]; 두 수치를 함께 보고하고 인용 시 VM 사양을 밝힐 것).

### 2.2 App Router 렌더 파이프라인과 RSC(Flight) payload

```
요청 ─► (proxy.ts) ─► app router
          │
          ├─ 정적 셸/캐시 hit ─► prerendered .html + RSC 스트림 재사용
          └─ 동적 구멍(Suspense) ─► 서버에서 React 렌더 ─► Flight 스트림
                                         │  (Server Component = 직렬화된 트리, Client Component = 모듈 참조 `I[...]`)
                                         ├─► SSR: Flight → HTML (fizz) 로 변환, HTML 안에 flight를 self.__next_f.push 로 인라인
                                         └─► 클라이언트: HTML 하이드레이션 + 이후 내비게이션은 text/x-component fetch
```

[실측 — `curl` 결과, `next start`, app164]

| 관찰 | 값 |
|---|---|
| RSC 응답 | `RSC: 1` 헤더(+`?_rsc=<hash>`)로 요청 → `Content-Type: text/x-component`. `_rsc` 해시가 틀리면 **307으로 올바른 `_rsc`로 교정**(curl `-L` 필요). 상수: `NEXT_RSC_UNION_QUERY='_rsc'` [SRC `client/components/app-router-headers.js`] |
| Flight 행 형식 | `1:"$Sreact.fragment"` · `I[39756,["$2"],"default"]`(클라이언트 모듈 참조: 모듈 id + 청크) · `0:{"P":null,"c":["","about"],…}`(루트 행, 라우트 세그먼트 경로) |
| HTML에 인라인 | `self.__next_f.push([1,"…flight chunk…"])` 형태로 HTML 문서 말미에 삽입 |
| 세그먼트 prefetch | 헤더 `Next-Router-Prefetch: 1` + `Next-Router-Segment-Prefetch: /_tree` → `0:{"b":"<buildId>","t":{"t":{"s":"","h":49234,"c":"$Q1"}}}` 와 `x-nextjs-postponed: 2` |
| 헤더 상수 (SRC) | `rsc`, `next-router-state-tree`, `next-router-prefetch`, `next-router-segment-prefetch`, `next-hmr-refresh`, `next-action`, 응답 `x-nextjs-stale-time`, `x-nextjs-postponed`, `x-nextjs-prerender`, `x-nextjs-action-not-found`, `x-action-revalidated` |
| 프리렌더 산출 | `.next/server/app/<route>.html`, `.rsc`, `.meta`, `<route>.segments/{__PAGE__,_full,_tree}.segment.rsc` — 즉 **세그먼트 단위로 쪼개진 RSC payload를 빌드 때 미리 만든다**(= 16의 incremental prefetch/layout dedup의 저장 형태) |

**Vite와의 대비**: Vite SPA는 번들=클라이언트 JS 한 가지 산출물이고 서버 렌더는 별도 구성(SSR entry)이다. Next는 **Flight 직렬화 포맷을 프레임워크가 소유**하고 라우터·캐시·액션이 모두 이 포맷 위에서 동작한다. (RSC 자체는 React 기능이고 Vite용 RSC 플러그인 생태계가 별도로 존재 — 다른 에이전트 담당.)

### 2.3 Router 캐시 · 세그먼트 캐시 · prefetch (16의 변화)

| 개념 | 설명 | 출처 |
|---|---|---|
| **레이아웃 중복 제거** | 같은 레이아웃을 공유하는 여러 `<Link>`를 prefetch할 때 공유 레이아웃은 한 번만 다운로드 | [문서 S1] |
| **증분 prefetch** | 캐시에 없는 부분만 요청, 뷰포트 이탈 시 취소, hover/뷰포트 재진입 시 우선순위 상향, 데이터 무효화 시 재 prefetch | [문서 S1] |
| `staleTimes` 기본값 | `{ dynamic: 0, static: 300 }` (초) | [실측 SRC `server/config-shared.js` `experimental.staleTimes`] |
| 응답 헤더 | `.meta`에 `x-nextjs-stale-time: 300`; 클라이언트 라우터는 **최소 30 s** stale time을 강제 | [실측 `.next/server/app/index.meta`] [문서 S8] |
| **Partial Prefetching** (16.3) | 라우트당 하나의 재사용 가능한 **App Shell** prefetch; `<Link prefetch={true}>`로 링크별 prefetch, 16.5에서 `prefetch="navigation"` | [문서 S4 S6 S23] |
| 필수 선행 | `partialPrefetching: true`는 `cacheComponents` 없으면 **config 검증에서 throw**; 미설정 시 경고 후 false처럼 동작 | [문서 S23] [실측: 첫 빌드에서 경고 "`cacheComponents` is enabled without a corresponding `partialPrefetching` option…" 출력, `v-r2/app164/build164.log`] |
| `<Activity>` | Cache Components에서는 이전 라우트를 `hidden`으로 유지(상태 보존) | [문서 S8] |
| prefetch in dev | **dev에서는 prefetch가 일어나지 않는다**(검증은 `next start` 기준) | [문서 S24] |

### 2.4 Cache Components — 모델과 규칙

**켜기**: `next.config.ts`의 `cacheComponents: true` (기본 `false` [실측 SRC `config-shared.js:146`]). 빌드 헤더에 `- Cache Components enabled` [실측].

**캐싱 계층 (16)** [문서 S8 S9 S26]

| 계층 | Cache Components **off**(레거시) | Cache Components **on** |
|---|---|---|
| `fetch` 캐시 / Data Cache | `fetch(url,{cache,next:{revalidate,tags}})` | 서술 모델이 **`'use cache'`** 로 이동. 가이드는 "caching-without-cache-components"를 별도 문서로 분리 [문서 인덱스 `llms.txt`] |
| Full Route Cache | 라우트 전체 정적/동적 이분법 | **정적 셸 + 스트리밍 동적 구멍**(PPR 흡수). 빌드 심볼 `◐` |
| Router Cache | `staleTimes` | 동일 + 세그먼트 prefetch/App Shell |
| 서버 캐시 | `cacheHandler`(ISR) | `cacheHandlers: { default, remote, static }` 도 지원, 기본 메모리 [실측 SRC `config-shared.js:179-183`] |

**디렉티브 3종** [문서 S9 S10 S11]
- `'use cache'` — 함수/컴포넌트는 **async** 필수. 캐시 키 = 함수 ID 해시 + 직렬화 가능한 인자 + 구현 해시(모듈 그래프+Next 버전; Turbopack prod 한정) + 런타임 env 해시(dev는 +HMR 해시). **클로저 변수는 자동 캡처**.
- `'use cache: private'` — `cookies()`/`headers()`/`searchParams` 접근 허용. 요청 간 서버 캐시에 저장되지 않으며 **정적 셸에서 제외**. 커스텀 핸들러 불가.
- `'use cache: remote'` — 플랫폼 캐시 핸들러(공유 캐시). 16.5부터 배포 간 재사용(키는 코드+env에서 도출) [문서 S6].

**`cacheLife` 프로파일** — 문서값 [문서 S12]과 설치 소스값 [실측 SRC `server/config-shared.js:150-176`]이 **일치**:

| 프로파일 | stale | revalidate | expire |
|---|---|---|---|
| `default` | 5m(클라 기본) | 15m | 무제한 |
| `seconds` | 30s | 1s | 1m |
| `minutes` | 5m | 1m | 1h |
| `hours` | 5m | 1h | 1d |
| `days` | 5m | 1d | 1w |
| `weeks` | 5m | 1w | 30d |
| `max` | 5m | 30d | 1y |

**무효화 API** [문서 S14 S15 S16]

| API | 호출 위치 | 의미 |
|---|---|---|
| `updateTag(tag)` | **Server Action 전용** | 태그 즉시 만료 + 같은 응답에서 현재 라우트 재렌더(read-your-writes) + 클라이언트 라우터 캐시 비움 |
| `revalidateTag(tag, 'max')` | Action/Route Handler | stale-while-revalidate; `{expire:0}`는 웹훅/라우트 핸들러용 즉시 만료 |
| `refresh()` | Server Action | **캐시되지 않은** 데이터만 갱신(캐시 건드리지 않음) |

**규칙과 에러 (정적 셸 모델)** — Cache Components에서 요청 시점 데이터는 **Suspense 안**이어야 한다. 아래는 dev에서 실제로 본 에러 [실측 `v-r2/app164/dev164.log`, 이후 라우트 삭제]:

| 코드 | 에러 요지 | 처방(에러 메시지 그대로) |
|---|---|---|
| `await cookies()`를 Suspense 밖에서 | "encountered runtime data during prerendering… (`blocking-prerender-runtime`)" | Suspense로 감싸기 / `'use cache: private'` |
| `Date.now()`를 렌더에서 | "encountered the unstable value `Date.now()` while prerendering… (`blocking-prerender-current-time`)" | `await connection()` · `'use cache'` · client로 이동 · `performance.now()` |
| `params`를 Suspense 밖에서 await (`/books/[id]`) | "`params` or `searchParams` accessed outside of `<Suspense>`… (`instant-shell-url-data`)" — **dev 검증 메시지**이며 `next build`는 성공(`◐`) | `[stream]` Suspense 제공 / `[block]` `export const instant = false` |

주의: 위 3번은 "dev 오버레이의 instant-navigation 검증"이고 빌드 실패가 아니었다. 기본 `experimental.instantInsights.validationLevel='warning'`: 모든 Page/Default 세그먼트를 **dev에서만** 암묵 검증 [문서 S24]. 빌드 시점에 정적이어야 함을 *강제*하려면 16.4의 `export const ensureStatic = 'navigation'|'prefetch'|'shell'`(위반 시 빌드 실패) [문서 S25 S5].

그 외 [문서 S8 S9]: `cacheComponents`는 **Node 런타임만**, 세그먼트 `runtime` 설정 미지원. 중첩 `'use cache'`가 짧은 수명이면서 명시적 `cacheLife`가 없으면 빌드 실패. `experimental.ppr`/`experimental_ppr`는 불필요(PPR이 기본 동작), 나머지 레거시 세그먼트 설정의 이전 방법은 "Migrating to Cache Components" 가이드 참조 [문서 S8]; 어떤 세그먼트 설정이 정확히 에러가 되는지의 전수 검증은 [미검증].

### 2.5 Instant Navigation / `instant` (16.3+)

| 항목 | 내용 | 출처 |
|---|---|---|
| 이름 | **`export const instant`** (`unstable_` 접두 없음) — `true` / `false` / 객체(`level`) | [문서 S24] |
| 의미 | "이 세그먼트로의 내비게이션이 즉시 UI를 그릴 수 있는지"를 검증. 막는 코드를 dev 오버레이에 표시 | S24 |
| 제약 | cacheComponents 필수, **Client Component에서 export 불가**(throw) | S24 |
| opt-out | `instant = false` (레이아웃에 두어도 자식 페이지 검증은 끄지 않음 — 페이지에서 직접 export) | S24 |
| 테스트 | `@next/playwright`의 `instant()` 헬퍼, Navigation Inspector | [문서 S4 S35] |
| ISR | "Better ISR with Cache Components" — 첫 방문자는 셸을 받음 | [문서 S4] |

### 2.6 `'use client'` / `'use server'` 경계, Server Actions 전송

[실측: 설치 소스 `dist/server/app-render/action-handler.js`, `encryption.js`, `encryption-utils.js`; 폼 HTML과 POST 재현 app164]

| 항목 | 사실 | 근거 |
|---|---|---|
| 호출 방식 | **현재 라우트 URL로 POST**. fetch 호출은 헤더 **`next-action: <actionId>`**, 인자는 React `decodeReply`로 역직렬화. 별도 `/api` 라우트가 아님 | SRC `action-handler.js:376-631`, `ACTION_HEADER='next-action'` |
| 진행적 향상(MPA) | `<form action={fn}>` → `<form … encType="multipart/form-data" method="POST"><input type="hidden" name="$ACTION_ID_<hash>">`. JS 없이도 POST 가능, 서버가 `decodeAction(formData)`로 복원 | [실측 렌더된 HTML] SRC `action-handler.js:581,727,1005-1075` |
| 응답 | 액션 실행 후 **같은 응답에 갱신된 RSC 트리를 포함**(fetch 액션) 또는 MPA면 갱신된 HTML | [실측: MPA POST가 200 HTML + 새 리뷰 + 인라인 flight 반환] |
| 클로저 암호화 | 액션이 캡처한 변수는 **AES-GCM**으로 암호화되어 클라이언트에 전달; 키는 `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY` 또는 빌드별 `serverActionsManifest.encryptionKey`. 복호화 후 `actionId` 접두 일치로 체크섬 | SRC `encryption.js:45-72`, `encryption-utils.js:63-82` |
| 다중 서버 | 서버가 여러 대면 **같은 암호화 키**를 지정해야 한다(Rolling deploy 포함) | [문서 S27 "Server Functions encryption key"] |
| CSRF/본문 제한 | `Origin`↔`Host` 검사(`experimental.serverActions.allowedOrigins`), 본문 기본 **1 MB**(`bodySizeLimit`), 초과 시 413 | SRC `action-handler.js:446,514-540` (설정 키는 `experimental.serverActions` — SRC `config-schema.js:266`) |
| Proxy와 관계 | Server Function은 **별도 라우트가 아니라 해당 페이지로의 POST** → proxy matcher가 그 경로를 제외하면 액션 호출도 proxy를 건너뛴다. 인증은 각 액션 안에서 다시 검사 | [문서 S17] |

### 2.7 Route Handlers · proxy.ts

| 항목 | 16.4 사실 | 출처 |
|---|---|---|
| Route Handler | `app/**/route.ts`, `export async function GET()`. Cache Components 하에서 GET은 **정적으로 프리렌더될 수 있음** — `/api/books`가 `○`, `cache-control: s-maxage=31536000` | [실측 route 표/curl] |
| `proxy.ts` | 프로젝트 루트(또는 `src/`), `export function proxy(request)` — 파일은 default export **또는** named `proxy` 하나만 허용 [문서 S17], `export const config = { matcher }` | [문서 S17] [실측 `v-r2/app164/proxy.ts`] |
| 런타임 | **Node.js 고정**. `runtime` 옵션 설정 시 에러. Edge 불가 → Edge 필요 시 deprecated `middleware.ts` | [문서 S17 S1] |
| 실행 순서 | `headers` → `redirects` → **Proxy** → `beforeFiles` rewrites → 파일시스템 라우트 → `afterFiles` → 동적 라우트 → `fallback` | [문서 S17] |
| 빌드 산출 | proxy는 **여전히 `.next/server/middleware.js`** 로 내보내지고 표에 `ƒ Proxy (Middleware)` 로 표시 | [실측 + SRC `build/utils.js:499`] |
| 동작 확인 | 쿠키 없이 `/admin` → **307 → /login**; 쿠키 있으면 200 + `x-nextjs-postponed: 1` | [실측 `start164.log`/curl] |
| 16.5 실험 | Go Route Handlers(`route.go`) · Go Proxy, `goRoutes` 플래그, Go ≥1.24 | [문서 S6] [미검증: 실행 안 함] |

### 2.8 기타 내장 기능 요약

| 기능 | 16.4에서의 핵심 | 근거 |
|---|---|---|
| Metadata API | `export const metadata` / `generateMetadata`, `title.template`. 템플릿 적용 확인: `<title>Bookshelf` | [실측 HTML] |
| `next/image` | `/_next/image?url=…&w=640&q=75` 최적화 엔드포인트. 응답 `Cache-Control: public, max-age=14400, must-revalidate`, `X-Nextjs-Cache: MISS`, `Content-Security-Policy: script-src 'none'; frame-src 'none'; sandbox;`, `Content-Disposition: attachment`; Accept 없이 요청하면 원본 PNG 반환(포맷 협상은 Accept 기반) | [실측 `curl -D -`] |
| `next/font/local` | 폰트 파일이 `.next/static/media/DejaVuSans-s.p.<hash>.ttf` 로 자기호스팅, `<html class="R2SdKW_variable">` 로 CSS 변수 클래스 부여, 외부 요청 없음 | [실측] |
| `next/script` | 전략(`afterInteractive` 등) — 설치 문서 `docs/01-app/02-guides/scripts.md` 존재 | [실측 ls] [미검증: 동작 실행 안 함] |
| i18n | App Router에는 `i18n` 라우팅 설정 없음(Pages 전용 `i18n: null` 기본). 16.3 **root params**(`import { lang } from 'next/root-params'`)로 `[lang]` 세그먼트 값을 어디서나 읽음. `next typegen`이 `.next/types/root-params.d.ts` 생성 | [문서 S4] [실측 `ls .next/types`] [SRC `config-shared.js` `i18n:null`] |
| `generateStaticParams` | `[{id:'1'},{id:'2'}]` → 빌드 표에 `/books/1`,`/books/2`(`○`, 1m/1h) + fallback 셸 `/books/[id]`(`◐`). 미열거 id(`/books/5`)는 런타임 렌더(`x-nextjs-postponed: 1`) | [실측] |
| View Transitions | `<ViewTransition>` 가이드 존재, React 19.3 포함, 설정 불필요 | [문서 `docs/app/guides/view-transitions` → 설치본 `docs/01-app/02-guides/view-transitions.md:50`] |

---

## 3. 빌드 산출물과 런타임

### 3.1 `next build` 출력 형식과 라우트 심볼

**[실측] 헤더/단계** (`v-r2/app164/build_e2.log`, 16.4.6, 웜 캐시)

```
▲ Next.js 16.4.6 (Turbopack)
- Environments: .env
✓ Running next.config.ts took 74ms
- Cache Components enabled
- Partial Prefetching enabled

  Creating an optimized production build ...
✓ Compiled successfully in 1494ms
  Running TypeScript ...
  Finished TypeScript in 2.0s ...
  Collecting page data using 1 worker ...
✓ Generating static pages using 1 worker (11/11) in 1452ms
  Finalizing page optimization ...
```

(Next 15 출력 대비 [추정]: 단계가 "Compiled → TypeScript → Collecting page data → Generating static pages → Finalizing"로 분리되어 보이고 `Revalidate`/`Expire` 열이 있다.)

**[실측] 라우트 표** (cacheComponents + partialPrefetching + Bookshelf 부분 구현)

```
Route (app)           Revalidate  Expire
┌ ○ /                         1h      1d
├ ○ /_not-found
├ ○ /about
├ ◐ /admin
├ ○ /api/books
├   /books/[id]
│ ├ ◐ /books/[id]
│ ├ ○ /books/1                1m      1h
│ └ ○ /books/2                1m      1h
└ ○ /login

ƒ Proxy (Middleware)
○  (Static)             prerendered as static content
◐  (Partial Prerender)  prerendered as static HTML with dynamic server-streamed content
```

**심볼 규칙 — 소스로 확인** [실측 SRC `dist/build/utils.js:301-327`, 범례 `:514-535`]

| 심볼 | 범례 | 조건 |
|---|---|---|
| `○` | (Static) | 정적. **PPR 경로(cacheComponents on)에서는 "postpone이 없으면"** |
| `●` | (SSG) | `generateStaticParams` 사용 + **PPR 비활성** 일 때만. 이 앱처럼 cacheComponents on이면 `○`/`◐`로 표시되어 **`●`는 나타나지 않는다** [실측] |
| `◐` | (Partial Prerender) | PPR 경로에서 정적 셸 + 동적 postpone이 있는 라우트 |
| `ƒ` | (Dynamic) | Edge 런타임, PPR 경로에서 **빈 정적 셸**(= 사실상 동적), 또는 non-PPR 동적 |
| `ƒ Proxy (Middleware)` | — | `.next/server/middleware.js` 존재 시 |

→ **섹션 a/c 주의**: 15 시절 "○/●/ƒ" 3분류 설명은 cacheComponents on 앱에서 틀리다. 16.4의 기본 mental model은 `○`(전부 정적) · `◐`(셸 + 구멍) · `ƒ`(빈 셸)이다.

### 3.2 `.next/` 구조 [실측 `v-r2/app164/.next`, 43 MB]

| 경로 | 내용 |
|---|---|
| `BUILD_ID` | 빌드 ID (`Next-Router-Segment-Prefetch` 응답의 `"b"` 필드와 동일 계열) |
| `server/app/<route>.{html,rsc,meta}` + `<route>.segments/*.segment.rsc` | 프리렌더 산출(§2.2). `.meta`에 `x-next-cache-tags`(예: `_N_T_/layout,_N_T_/page,_N_T_/,_N_T_/index,books`), `x-nextjs-stale-time: 300`, `segmentPaths`, `prefetchHints`, `routeCache` |
| `server/chunks/`, `server/middleware.js`, `server/middleware-manifest.json`(proxy여도 이름 유지, 내용 비어 있음), `server/prefetch-hints.json`, `server/server-reference-manifest.json`(Server Action id↔모듈), `server/next-font-manifest.json` | 서버 번들·매니페스트 |
| `static/chunks/*.js,*.css`, `static/media/*` | 클라이언트 자산(불변, 해시 파일명). `next/font` 자기호스팅 폰트 포함 |
| `cache/turbopack/`(32 MB 중 대부분), `cache/.tsbuildinfo`, `.rscinfo`, `.previewinfo` | **Turbopack 영속 캐시** + TS 증분 정보 |
| `prerender-manifest.json`, `routes-manifest.json`, `app-path-routes-manifest.json`, `build-manifest.json`, `images-manifest.json`, `required-server-files.json` | 런타임/어댑터가 읽는 매니페스트 |
| `types/{cache-life.d.ts,link.d.ts,routes.d.ts,validator.ts}` (+ typegen 후 `root-params.d.ts`) | `typedRoutes`/`PageProps` 등 생성 타입 |
| `diagnostics/`, `trace`, `trace-build`, `turbopack`(0바이트 파일) | 진단 |
| `dev/{lock,logs,cache}` | **`next dev` 전용 디렉터리**(build와 분리) |

**함정 [실측]**: `tsconfig.json`이 `.next/dev/types/**/*.ts`를 include하므로, dev 중 만든 라우트를 지운 뒤 `next build`를 하면 **stale 타입 때문에 "Failed to type check" 로 빌드 실패**한다 (`.next/dev/types/validator.ts(109,39): Cannot find module '../../../app/err1/page.js'`). `.next/dev`를 지우고 재빌드하면 통과 (`v-r2/app164/build_e1.log` → `build_e2.log`). 또 `next build`가 처음 실행될 때 `tsconfig.json`을 **자동 생성/수정**한다(`strict:false`, `next` 플러그인, include `.next/dev/types/**/*.ts`).

### 3.3 `output` 모드 [실측 + 문서]

| 모드 | 결과 | 근거 |
|---|---|---|
| (기본) | `next start`로 서빙 | [실측] "Ready in 318–944ms" |
| `'standalone'` | `.next/standalone/{server.js,package.json,node_modules,.next/…}` 41 MB(`node_modules/next` 18 MB + `@img`(sharp) 19 MB). **cacheComponents+proxy 앱도 빌드 성공**. `server.js`는 `next/dist/server/lib/start-server`의 `startServer`를 직접 호출(env `PORT`, `HOSTNAME`, `KEEP_ALIVE_TIMEOUT`). **`public/`과 `.next/static`은 복사되지 않음** → CDN 또는 `cp -r public .next/standalone/ && cp -r .next/static .next/standalone/.next/` | [실측 `v-r2/app164/build_standalone.log`] [문서 S20] |
| `'export'` | cacheComponents on + route handler `/api/books`에서 **빌드 실패**: `export const dynamic = "force-static"/export const revalidate not configured on route "/api/books" with "output: export"` → `Failed to collect page data for /api/books`. 문서상 `use cache`/`proxy`는 static export에서 미지원 | [실측 `build_export.log`] [문서 S34] |

추적은 `@vercel/nft`로 하며 `.next/next-server.js.nft.json`을 남긴다. Turbopack `.nft.json`은 `fileHashes`/`symlinks`/`additionalRoots` 확장을 가진다 [문서 S20].

### 3.4 Adapters API (16.2 안정)

`adapterPath: require.resolve('./my-adapter.js')` 또는 env `NEXT_ADAPTER_PATH`(플랫폼 zero-config) [문서 S19; 기본값 `process.env.NEXT_ADAPTER_PATH || undefined` — 실측 SRC `config-shared.js:185`]. 레퍼런스 구현은 `nextjs/adapter-vercel`. 문서는 Configuration / Creating an Adapter / API Reference / Testing / `@next/routing` / "Implementing PPR in an Adapter" / Runtime Integration / Output Types 로 구성 [문서 S19]. → **Vite 대비**: Vite에는 "배포 어댑터" 개념이 코어에 없고 SSR 프레임워크(SvelteKit·Nitro 등)가 각자 정의한다 [추정].

### 3.5 배포 형태와 자가 호스팅 [문서 S27 S34]

| 기능 | Streaming | Shared Cache | 비고 |
|---|---|---|---|
| Server Components | 필수 | 불필요 | |
| ISR (시간/온디맨드) | 불필요 | 권장 | 다중 인스턴스에서 태그 전파는 공유 캐시 필요 |
| Partial Prerendering / Cache Components | **필수** | 권장 | PPR resume 위해 CDN edge stitching 선택 |
| Server Actions | 필수 | 불필요 | 스트리밍 응답 POST |
| Proxy / Middleware | — | — | 플랫폼 가이드 표는 "Runs at edge or origin"로 기술; 코드상 `proxy`는 Node 전용(§2.7) |
| `after()` | — | — | graceful shutdown 필요 |

자가 호스팅 체크리스트 [문서 S27]: (1) 리버스 프록시 권장, (2) `next/image`는 `next start`에서 무설정 동작(glibc Linux는 sharp 메모리 설정 필요), (3) **다중 서버면 `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`(base64, 16/24/32 바이트) 통일**, (4) `deploymentId`로 version skew 방어, (5) 기본 캐시는 **인스턴스 메모리**(공유하려면 `'use cache: remote'` + `cacheHandlers`), (6) 컨테이너 빌드는 `.next/cache` 영속화, (7) CDN 가이드(Cloudflare·Akamai·CloudFront·Fastly·Azure·GCP 표 제공). 플랫폼 문서는 Node 서버/Docker/static export/어댑터 4가지 배포 옵션을 비교 [문서 S34].

### 3.6 16.4.6 vs 16.5.3 [실측 `v-r2/app165/build165.log`]

같은 Bookshelf 앱을 npm `latest`(16.5.3)로 빌드: 헤더 `▲ Next.js 16.5.3 (Turbopack)`, **라우트 표·심볼이 16.4.6과 동일**. `.next`에는 `export-marker.json`, `fallback-build-manifest.json`, `next-minimal-server.js.nft.json`, `required-server-files.js`가 추가로 보임(16.4.6 산출에서는 확인 못 함). → 덱의 코드·출력은 16.4/16.5 어느 쪽 기준이어도 동일하게 재현된다. 다만 16.5의 성능 주장(§1)은 tiny 앱으로 재현 불가.

### 3.7 환경 변수 · server-only

| 항목 | 사실 | 근거 |
|---|---|---|
| 로드 순서 | `process.env` → `.env.$(NODE_ENV).local` → `.env.local`(test에서는 제외) → `.env.$(NODE_ENV)` → `.env` | [문서 S31] |
| 빌드 로그 | `- Environments: .env` 로 어떤 env 파일을 읽었는지 표시 | [실측] |
| `NEXT_PUBLIC_*` | **빌드 시** 클라이언트 번들에 문자열로 인라인. 클라이언트 컴포넌트의 `process.env.NEXT_PUBLIC_APP_NAME` → 청크에 `["name=","Bookshelf"," secret="…]` 리터럴로 치환됨 | [실측 `.next/static/chunks/0unptzao5w0et.js`] [문서 S31] |
| 비공개 env를 클라이언트 코드에서 읽기 | 청크에는 **치환되지 않고** `t.default.env.SECRET_TOKEN??"undefined"` 로 남음 → 브라우저에선 undefined. 빌드 산출 `.next/static`에서 시크릿 문자열 grep 결과 **없음** | [실측] |
| **함정**: 같은 클라이언트 컴포넌트가 **서버에서 SSR/프리렌더**될 때 Node의 `process.env`를 읽으므로 비공개 값이 **HTML에 렌더**된다 | `.next/server/app/leak.html` 에 `secret=<!-- -->s3cr…` (가짜 값, 앞 6자만 확인) | [실측 `v-r2/app164` 임시 `app/leak`, 이후 삭제] |
| 런타임 vs 빌드 | `NEXT_PUBLIC_*`은 빌드 후 변경 불가(이미지 한 개로 환경별 배포 불가). 서버 env는 런타임 읽기 | [문서 S31] |
| `server-only` | 클라이언트 모듈 그래프에서 import하면 **빌드 에러**: `Error: 'server-only' cannot be imported from a Client Component module … It should only be used from a Server Component.` + import trace(App Route / Server Component / Client Component Browser / Client Component SSR). 첫 에러 문구는 "…using it in the Pages Router"라는 **부정확한 일반 문구**(실제는 App Router) | [실측 `build_e3.log`] |

`@next/env`의 `loadEnvConfig(projectDir)`로 테스트/스크립트에서 동일한 로드를 재현 [문서 S31].

---

## 4. 개발 경험

| 항목 | 16.4 사실 | 근거 |
|---|---|---|
| 시작/컴파일 | `next dev` = Turbopack, 라우트 첫 요청 시 컴파일(`○ Compiling / ...`). `Ready in 4.2s` | [실측] |
| 요청 로그 | `GET / 200 in 1649ms (next.js: 587ms, application-code: 1062ms)` — 프레임워크 vs 앱 코드 시간 분리 | [실측 `dev164.log`] |
| 출력 디렉터리 | `.next/dev` (build와 동시 실행 가능, `lock` 파일) | [실측] [문서 S30] |
| Fast Refresh | 컴포넌트만 export하는 파일은 해당 파일만 갱신, 비-컴포넌트 export가 섞이면 import한 파일도 재실행, React 트리 밖에서 import되면 전체 리로드. 클래스 컴포넌트는 상태 보존 안 함. 렌더 에러 시 오버레이 + 수정하면 자동 복구 | [문서 설치본 `dist/docs/03-architecture/fast-refresh.md`] |
| 서버 컴포넌트 HMR | 16.4: lazy server HMR. `experimental.serverComponentsHmrCache: true` 기본 → dev에서 `fetch` 응답을 HMR 간 캐시 | [문서 S5] [실측 SRC `config-shared.js`] |
| dev 검증 오버레이 | §2.4의 Suspense/`instant` 검증 메시지, hydration diff(16.2), Server Function 로깅(`logging.serverFunctions: true` 기본) | [문서 S3] [실측 SRC] |
| 번들러 선택 | `next dev` 기본 Turbopack. `--webpack`(번들 내장) / `--custom-webpack`(프로젝트 설치). `--turbopack`/`--turbo` 플래그는 "기본값을 명시" 용도로 남아 있음 | [문서 S30] |
| 인스펙터 | `next dev --inspect`(16.1), `next start --inspect`(16.2), `--experimental-cpu-prof` | [문서 S2 S3 S30] |
| MCP | dev 서버 `/_next/mcp`; `experimental.mcpServer: true` 기본 | [문서 S32] [실측 SRC `config-shared.js` `mcpServer:true`] [미검증: 엔드포인트 호출] |
| `typedRoutes` | `typedRoutes: true` → `.next/types/routes.d.ts`·`link.d.ts` 생성, `<Link href>` 타입 검사. 기본 `false` | [실측 SRC `config-shared.js:96`] [문서 S33] |
| `next typegen` | 풀 빌드 없이 routes/page/layout/route-handler 타입 생성 → `✓ Types generated successfully`, 출력 `cache-life.d.ts link.d.ts root-params.d.ts routes.d.ts validator.ts` | [실측] [문서 S30] |
| CLI 목록 | `dev build start info telemetry typegen upgrade analyze experimental-request-insights` (`next lint` **없음**) | [문서 S30] |
| 번들 분석 | `next build --analyze`(16.5), `next analyze` (Turbopack 전용) | [문서 S6 S30] |
| 업그레이드 | `next upgrade [--agent \| --ci]`, 에이전트용 `AGENTS.md`·버전 문서 동봉 | [문서 S3 S5 S6] |
| React Compiler | `reactCompiler: true`(또는 `{compilationMode:'annotation'}`); Babel 플러그인 설치 필요, SWC가 관련 파일만 선별 적용 | [문서 S28] [미검증: 이 스크래치 앱에서 실행 안 함] |

**Vite 대비 핵심**: Next dev 서버도 이제 Turbopack(번들러)이지만 **라우트 단위 lazy 컴파일**이라 "전체 번들 없이 시작"이라는 점은 Vite와 같다. 차이는 (a) Next는 서버/클라이언트/Flight를 한 번에 관리하고 `.next/dev`에 영속 캐시를 둔다는 점, (b) 코드 분할·라우팅이 프레임워크 규약이라는 점이다.

---

## 5. 설정 레퍼런스 — `next.config.ts` 핵심 25 (기본값은 16.4.6 설치 소스로 검증)

[실측 SRC `dist/server/config-shared.js` `defaultConfig` (L88–L380), 스키마 `config-schema.js`] — 문서 요약은 [문서 S29].

| # | 옵션 | 기본값 | 비고 |
|---|---|---|---|
| 1 | `cacheComponents` | `false` | **16.4 권장·`create-next-app` 기본 on, 17에서 기본값** [문서 S5] |
| 2 | `partialPrefetching` | `undefined`(경고 후 false 취급) | `cacheComponents` 필요, 없으면 throw [문서 S23] [실측] |
| 3 | `turbopack` | `{}` | `rules`, `resolveAlias`, `root` 등 [문서 S21] (`experimental.turbopack`에서 이동) |
| 4 | `output` | `undefined`(env `NEXT_PRIVATE_STANDALONE` 시 standalone) | `'standalone' \| 'export'` |
| 5 | `typedRoutes` | `false` | |
| 6 | `reactCompiler` | off | 최상위, `babel-plugin-react-compiler` |
| 7 | `cacheLife` | 프로파일 7종(§2.4) | 커스텀 프로파일 추가 가능 |
| 8 | `cacheHandlers` | `{default,remote,static}` = env `NEXT_*_CACHE_HANDLER_PATH` | `'use cache'` 저장소 교체 |
| 9 | `cacheMaxMemorySize` | `52428800` (50 MB) | 인메모리 캐시 한도 |
| 10 | `experimental.staleTimes` | `{dynamic:0, static:300}` | 클라이언트 라우터 캐시 |
| 11 | `experimental.serverActions` | `{bodySizeLimit:'1 MB'(코드 기본), allowedOrigins}` | 키 위치는 `experimental` [SRC `config-schema.js:266`] |
| 12 | `adapterPath` | env `NEXT_ADAPTER_PATH` \|\| `undefined` | |
| 13 | `distDir` | `'.next'` (dev는 `.next/dev`) | |
| 14 | `images` | `formats:['image/webp']`, `minimumCacheTTL:14400`, `imageSizes:[32…384]`, `deviceSizes:[640…3840]`, `qualities:[75]`(문서), `maximumRedirects:3`, `maximumResponseBody:50000000`, `dangerouslyAllowLocalIP:false`, `remotePatterns:[]`, `contentDispositionType:'attachment'` | `domains`·`next/legacy/image` deprecated |
| 15 | `basePath` / `assetPrefix` | `''` / `''` | |
| 16 | `trailingSlash` | `false` | |
| 17 | `typescript.ignoreBuildErrors` | `false` | |
| 18 | `env` | `{}` | 빌드 시 인라인 |
| 19 | `compress` / `poweredByHeader` | `true` / `true` | |
| 20 | `productionBrowserSourceMaps` | `false` | |
| 21 | `reactStrictMode` | `null` | |
| 22 | `expireTime` | `31536000` (1y) | stale-while-revalidate 만료 |
| 23 | `logging` | `{serverFunctions:true}` | |
| 24 | `experimental.turbopackFileSystemCacheForDev` / `…ForBuild` | `true` / `true` | [문서 S22] |
| 25 | `devIndicators` | `{position:'bottom-left'}` | 이전 하위 옵션 다수 제거 |
| 보너스 | `allowedDevOrigins`(`undefined`), `pageExtensions`(`tsx ts jsx js`), `i18n`(`null`, Pages 전용), `experimental.mcpServer`(`true`), `experimental.instantInsights.validationLevel`(`'warning'`), `experimental.proxyClientMaxBodySize`(10 MiB), `htmlLimitedBots`(`undefined`) | |

**16에서 사라지거나 이동한 키**: `experimental.ppr`/`dynamicIO` → `cacheComponents` · `experimental.turbopack` → `turbopack` · `serverRuntimeConfig`/`publicRuntimeConfig` 삭제 · `skipMiddlewareUrlNormalize` → `skipProxyUrlNormalize` · `eslint` 옵션/`next lint` 삭제 · `images.domains` deprecated [문서 S1 S7].

**`next.config.ts` 자체**: 16.4.6에서 TS 설정이 그대로 로드되고 빌드 로그에 `✓ Running next.config.ts took 74ms` 로 소요 시간이 찍힌다 [실측]. 타입은 `import type { NextConfig } from 'next'`.

---

## 6. 실행해 본 최소 코드 (Bookshelf 일부, `v-r2/app164`, Next 16.4.6)

모든 파일은 위 §3.1 빌드(10–11개 라우트)와 `next start` curl 검증을 통과했다. 파일 경로는 `app164/` 기준.

### 6.1 `next.config.ts`
```ts
import type { NextConfig } from 'next'

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  typedRoutes: true,
}
export default nextConfig
```

### 6.2 루트 레이아웃 + `next/font` + Metadata + env (`app/layout.tsx`)
```tsx
import type { Metadata } from 'next'
import localFont from 'next/font/local'
import './globals.css'

const sans = localFont({ src: '../fonts/DejaVuSans.ttf', variable: '--font-sans' })

export const metadata: Metadata = {
  title: { default: process.env.NEXT_PUBLIC_APP_NAME!, template: '%s | Bookshelf' },
}

export default function RootLayout({ children }: LayoutProps<'/'>) {
  return (
    <html lang="ko" className={sans.variable}>
      <body>{children}</body>
    </html>
  )
}
```
확인 [실측]: `<html lang="ko" class="R2SdKW_variable">`, `<title>Bookshelf`, 폰트는 `.next/static/media/DejaVuSans-s.p.*.ttf`.
**`LayoutProps<'/'>`는 전역 타입**(import 없음) — `next typegen`/빌드가 `.next/types`에서 공급.

### 6.3 `'use cache'` + `cacheLife` + `cacheTag` + `next/image` (`app/page.tsx`)
```tsx
import Image from 'next/image'
import Link from 'next/link'
import { cacheLife, cacheTag } from 'next/cache'
import { listBooks } from '../lib/books'
import { LikeButton } from './like-button'   // 'use client'

async function BookList() {
  'use cache'
  cacheLife('hours')
  cacheTag('books')
  const books = await listBooks()
  return <ul>{books.map((b) => (
    <li key={b.id}><Link href={`/books/${b.id}`}>{b.title}</Link> — {b.author}</li>
  ))}</ul>
}

export default function Home() {
  return (
    <main>
      <h1>{process.env.NEXT_PUBLIC_APP_NAME}</h1>
      <Image src="/cover.png" alt="cover" width={320} height={200} priority />
      <BookList />
      <LikeButton />
    </main>
  )
}
```
확인 [실측]: 라우트 표 `○ /  1h  1d`; `next start` 응답 `x-nextjs-cache: HIT`, `Cache-Control: s-maxage=3600, stale-while-revalidate=82800`, `x-nextjs-prerender: 1`; `<img … srcSet="/_next/image?url=%2Fcover.png&w=384&q=75 1x, …w=640&q=75 2x">`.

### 6.4 async params + 동적 라우트 + Suspense + 캐시 태그 (`app/books/[id]/page.tsx`)
```tsx
import { Suspense } from 'react'
import { notFound } from 'next/navigation'
import { cacheLife, cacheTag } from 'next/cache'
import { getBook, listReviews } from '../../../lib/books'
import { addReview } from '../../actions'

export async function generateStaticParams() { return [{ id: '1' }, { id: '2' }] }

async function Reviews({ id }: { id: string }) {
  'use cache'
  cacheLife('minutes')
  cacheTag(`reviews-${id}`)
  const reviews = await listReviews(id)
  return <ul>{reviews.map((r) => <li key={r.id}>{r.text}</li>)}</ul>
}

export default async function BookPage(props: PageProps<'/books/[id]'>) {
  const { id } = await props.params          // 16: 동기 접근 불가
  const book = await getBook(id)
  if (!book) notFound()
  return (
    <main>
      <h1>{book.title}</h1>
      <Suspense fallback={<p>loading reviews…</p>}><Reviews id={id} /></Suspense>
      <form action={addReview}>
        <input type="hidden" name="bookId" value={id} />
        <input name="text" /><button>Add review</button>
      </form>
    </main>
  )
}
```
확인 [실측]: 표에 `/books/1`·`/books/2`가 `○ 1m 1h`, fallback `/books/[id]`가 `◐`; `/books/5`는 런타임 렌더 + `x-nextjs-postponed: 1`.

### 6.5 Server Action + `updateTag` + 쿠키/redirect (`app/actions.ts`)
```ts
'use server'
import { updateTag } from 'next/cache'
import { cookies } from 'next/headers'
import { redirect } from 'next/navigation'
import { addReviewRow } from '../lib/books'

export async function addReview(formData: FormData) {
  const bookId = String(formData.get('bookId'))
  await addReviewRow(bookId, String(formData.get('text')))
  updateTag(`reviews-${bookId}`)             // read-your-writes (Server Action 전용)
}

export async function login() {
  ;(await cookies()).set('session', '1', { httpOnly: true })   // 16: cookies()는 async
  redirect('/admin')
}
```
확인 [실측]: 폼 HTML이 `$ACTION_ID_<hash>` hidden input을 가진 `method="POST"` multipart 폼으로 렌더됨. `curl -F '$ACTION_ID_<hash>=' -F bookId=1 -F text=… /books/1` → **200 HTML에 새 리뷰가 즉시 포함**(updateTag의 read-your-writes). 직후의 일반 GET 한 번은 stale HTML이 나가고 이후 GET에서 갱신된 값이 보였다(stale-then-regenerate) — 즉 "액션 응답"과 "다음 요청의 캐시 서빙"은 별개이며 문서가 말하는 "즉시 만료"는 **캐시 항목** 기준이다(정적 셸 재생성은 비동기) [추정].

### 6.6 Route Handler (`app/api/books/route.ts`)
```ts
import { listBooks } from '../../../lib/books'
export async function GET() { return Response.json(await listBooks()) }
```
확인 [실측]: 표 `○ /api/books`, 응답 `cache-control: s-maxage=31536000`(프리렌더됨).

### 6.7 `proxy.ts`
```ts
import { NextResponse, type NextRequest } from 'next/server'

export function proxy(request: NextRequest) {
  if (!request.cookies.has('session')) {
    return NextResponse.redirect(new URL('/login', request.url))
  }
}
export const config = { matcher: ['/admin/:path*'] }
```
확인 [실측]: 쿠키 없이 `/admin` → `307 /login`; 쿠키 있으면 200. 빌드 표 `ƒ Proxy (Middleware)`.

### 6.8 쿠키를 읽는 동적 구멍 (`app/admin/page.tsx`)
```tsx
import { Suspense } from 'react'
import { cookies } from 'next/headers'
async function Who() { return <p>session={(await cookies()).get('session')?.value}</p> }
export default function Admin() {
  return <main><h1>Admin</h1><Suspense fallback={<p>…</p>}><Who /></Suspense></main>
}
```
확인 [실측]: `◐ /admin`(셸 정적 + `Who`만 요청 시점). `<Suspense>` 를 제거하면 §2.4 첫 에러가 재현됨.

### 6.9 서버 전용 모듈 (`lib/books.ts` 첫 줄)
```ts
import 'server-only'
export const SECRET = process.env.SECRET_TOKEN
```
확인 [실측]: 서버 컴포넌트/라우트 핸들러에서 import → 정상. 클라이언트 컴포넌트에서 import → §3.7의 빌드 에러.

---

## 7. Next.js가 "기본으로" 주는 것 vs 구속하는 것

### 7.1 Vite가 기본으로 주지 않는 것 (Next 16.4 번들)

| # | 기능 | Next 16.4 | 근거 |
|---|---|---|---|
| 1 | 파일 시스템 라우팅 + 중첩 레이아웃 + loading/error/not-found | App Router | [실측 라우트 표] |
| 2 | 서버 렌더링 + RSC + 스트리밍 + Server Actions | 내장(Flight 포맷 소유) | §2.2 §2.6 |
| 3 | 데이터 캐시·재검증 모델(`'use cache'`, `cacheLife`, 태그, `updateTag`) | 내장 | §2.4 |
| 4 | 정적 셸 + 동적 구멍(PPR) 프리렌더 | 내장(`◐`) | §3.1 |
| 5 | 라우터 prefetch/세그먼트 캐시/레이아웃 dedup | 내장 | §2.3 |
| 6 | 이미지 최적화 서버(`/_next/image`) | 내장 | §2.8 |
| 7 | 폰트 자기호스팅(`next/font`) | 내장 | §2.8 |
| 8 | 요청 전 단계 훅(`proxy.ts`) + 라우트 핸들러 | 내장 | §2.7 |
| 9 | Metadata API, 타입 라우트, `PageProps` 타입 생성 | 내장 | §4 §6 |
| 10 | `next build` 라우트별 렌더 전략 리포트(○◐ƒ) | 내장 | §3.1 |
| 11 | 배포 산출 최소화(`standalone`) + 어댑터 | 내장 | §3.3 §3.4 |
| 12 | dev MCP 서버, 서버 함수 로깅, hydration diff | 내장 | §4 |

### 7.2 Next.js가 구속하는 것

| # | 제약 | 근거 |
|---|---|---|
| 1 | **Cache Components**: 요청 시점 데이터/`Date.now()`/랜덤은 Suspense 또는 `'use cache'`/`connection()` 안에서만. 위반은 dev 에러(+`ensureStatic` 시 빌드 에러) | [실측 §2.4] |
| 2 | `cacheComponents`는 **Node 런타임 전용**, 세그먼트 `runtime` 설정 불가 | [문서 S8] |
| 3 | `proxy.ts`는 Node 고정(Edge 불가), Server Function은 proxy와 별도 라우트가 아니라 POST라 matcher 제외 시 우회됨 | [문서 S17] |
| 4 | `output: 'export'`는 route handler/`use cache`/proxy와 충돌 → 정적 호스팅은 순수 SPA형만 | [실측 §3.3] [문서 S34] |
| 5 | **`server-only`/`'use client'` 경계**가 번들 그래프를 가른다. 경계 위반은 빌드 에러(문구가 부정확할 수 있음) | [실측 §3.7] |
| 6 | 비공개 env가 SSR되는 클라이언트 컴포넌트에서 HTML로 새어 나갈 수 있음 | [실측 §3.7] |
| 7 | 다중 인스턴스: 서버 액션 암호화 키·`deploymentId`·공유 캐시를 **직접** 구성해야 함 | [문서 S27] |
| 8 | 빌드 산출이 `.next` 규약에 묶여 있음. `standalone`도 `public/`·`static`은 수동 복사 | [실측 §3.3] |
| 9 | `.next/dev/types` stale 타입으로 빌드 실패 가능(tsconfig include) | [실측 §3.2] |
| 10 | 커스텀 `webpack` 설정이 있으면 Turbopack 빌드 실패(`--webpack` 필요), Webpack 로더는 서브셋만 | [문서 S1 S21] |
| 11 | 프레임워크 업그레이드 주기에 종속: 16.0→16.5 사이 1년 동안 캐시 API·prefetch·config 키가 계속 이동. 17에서 `cacheComponents`·`partialPrefetching` 기본값 전환 예고 | [문서 S1–S6] |
| 12 | 선택적 최적화는 Vercel 플랫폼에서 가장 매끄러움(어댑터 필요 플랫폼 다수) — 정량 근거는 없음 | [추정] |

---

## 8. 미검증 · 한계 · 덱 작성자 메모

| 항목 | 상태 |
|---|---|
| React Compiler 실행 | [미검증] (문서만) |
| `/_next/mcp` 호출, `next-devtools-mcp` | [미검증] |
| Go Route Handlers / Go Proxy (16.5) | [미검증] (문서만, 실험적) |
| Fast Refresh 상태 보존 실험 | [미검증] — 설치본 문서만 인용 |
| 브라우저 내비게이션(클라이언트 라우터 prefetch)의 실제 네트워크 | [미검증] — curl로 헤더·페이로드만 확인(브라우저 미사용) |
| raw `Next-Action` 헤더 POST | 내가 본문 인코딩을 잘못 보내 500 → **결론 없음** |
| 16.5의 4.2× 컴파일 가속, 16.3의 5.5× CI 빌드 | [문서] 주장만, tiny 앱 재현 불가 |
| 콜드 `next build` 44 s vs 웜 2.9 s | 2 vCPU VM · tiny 앱 한정 |
| `next dev` 첫 curl 25 s(로그는 1.6 s) | 원인 [미검증] |
| `webpack` 캐시 경로 `.next/cache/webpack` | [추정](Next ≤15 지식) |

**덱 작성자 체크**
1. 버전 문구: "Next.js 16.4.x"는 16.4.6까지, npm `latest`는 16.5.3. **App Router의 React는 vendored 19.3 canary** — "React 19.2"라고만 쓰면 부정확하다. 설치된 `react` 패키지(19.2.9)와 Next가 쓰는 React가 다름.
2. 라우트 표 심볼 설명은 `○ ◐ ƒ` 기준(§3.1). `●`는 cacheComponents off일 때만.
3. 15 독자를 위한 "바뀐 것" 한 장: `middleware→proxy`(Node), `ppr/dynamicIO→cacheComponents`, `unstable_cache*`→`cacheLife/cacheTag`, `revalidateTag` 2-인자, `updateTag`/`refresh`, async request API, `next lint` 삭제, Turbopack 기본, `.next/dev`.
4. 코드 비교 좌측(Next) 예제로 §6 스니펫을 그대로 재사용 가능(모두 실행 검증됨). 우측 Vite 쪽 대응물은 다른 리서치/`validation/`이 담당.
5. 재현 로그 위치: `v-r2/app164/{build164.log,build164b.log,build_e1..e3.log,build_standalone.log,build_export.log,build_final.log,start164.log,dev164.log}`, `v-r2/app165/build165.log`.

