# Next.js 16 검증 결과 — Bookshelf (`validation/nextjs16-app`)

태그: **[실측]** 이 머신에서 직접 측정 · **[문서]** 설치된 `node_modules/next/dist/docs` 근거 · **[추정]** 해석 · **[미검증]** 확인 못 함.
원자료: `nextjs16.json`(38개 check 전체 + 수치), `nextjs16-build.log`, `nextjs16-start.log`, `nextjs16-dev.log`, `nextjs16-next-tree.txt`, 벤치: `bench-nextjs16-app.json`.
재현: `cd validation/nextjs16-app && ./verify.sh` (→ 38/38 PASS, 마지막 실행 05:23 UTC).

## 0. 환경과 측정 신뢰도 (중요)

| 항목 | 값 |
|---|---|
| 머신 | Intel Xeon Platinum 8272CL @2.6GHz, **2 vCPU**, 15.6 GiB, Ubuntu 24.04.5, Linux 7.0.0-azure |
| 런타임 | Node v24.22.3, npm 11.19.1, Chrome 158.0.8127.88 (headless), playwright-core 1.66.1 |
| 앱 | next **16.4.6** (SPEC 기준선 16.4.x의 최신 패치; 작성 시점 npm `latest`는 16.5.3 — [미검증] 16.5.x 동작), react/react-dom 19.2.9, TypeScript 5.9.3, Turbopack(기본) |
| 설치 | `node_modules` **368 MiB / 10,654 files**, lockfile 패키지 **60개**(루트 제외 prod+dev 전체; `npm install`이 추가한 패키지는 28개) [실측] |

**⚠ 시간 측정은 거의 전부 오염되었다.** 이 머신을 다른 에이전트 여러 개가 동시에 쓰고 있어 load1 이 3.5 ~ **27** 사이에서 움직였다(2코어). 하네스의 load 게이트(≤3)는 한 번도 충족되지 않았다.
기능(PASS/FAIL), 헤더, 크기(바이트)는 load 와 무관해 신뢰할 수 있지만, **ms 단위 수치는 "상대 비교 불가 / 재측정 필요"** 로 취급할 것. 같은 코드의 `next build`가 load 3.5→9→27 에서 **22 s → 79 s → 300 s** 로 변했다.
깨끗한 재측정: 머신이 조용할 때 `cd validation/bench && node bench.mjs nextjs16-app --n=5`.

## 1. `next build` (Next 16.4.6, Turbopack) [실측]

```
▲ Next.js 16.4.6 (Turbopack)
- Environments: .env.local, .env
✓ Running next.config.ts took 235ms
- Cache Components enabled
- Partial Prefetching enabled

  Creating an optimized production build ...
✓ Compiled successfully in 41s
  Running TypeScript ...
  Finished TypeScript in 21.0s ...
  Collecting page data using 1 worker ...
  Generating static pages using 1 worker (21/21) in 7.5s
  Finalizing page optimization ...

Route (app)             Revalidate  Expire
┌ ◐ /                           1m      1h
├ ○ /_not-found
├ ○ /about
├ ◐ /admin
├ ○ /api/books
├   /books/[id]
│ ├ ◐ /books/[id]
│ ├ ○ /books/1                  1m      1h
│ ├ ○ /books/2                  1m      1h
│ └ ◐ [+10 more paths]
├ ○ /icon.svg
└ ○ /login

ƒ Proxy (Middleware)

○  (Static)             prerendered as static content
◐  (Partial Prerender)  prerendered as static HTML with dynamic server-streamed content
```

* 기호: `○` Static, `◐` Partial Prerender(정적 셸 + 스트리밍 동적 구멍), `ƒ Proxy (Middleware)`. **Next 16 빌드 표에는 라우트별 First Load JS 크기 열이 없다** (15 이전 표와 다름). 라우트별 크기는 `.next/diagnostics/route-bundle-stats.json` 에 있다(아래).
* 빌드 시간(같은 코드, 다른 load): 22 s(load≈3.5), 79 s(≈9), 300 s(≈27) — 컴파일 41 s / 2.2 min, TypeScript 21 s / 100 s, 정적 페이지 21개 7.5 s / 30.7 s. (위에 붙인 출력은 run2(load≈9); `nextjs16-build.log` 는 마지막 run3 출력이라 숫자가 다름.) 낮은 load 의 run1 전체 로그: `nextjs16-verify-run1-lowload.log`.
* 라우트별 첫 로드 JS(비압축, route-bundle-stats.json): `/` 467,239 B · `/books/[id]` 468,399 B · `/about` 481,508 B. 공통 청크 8개(framework+react-dom ≈ 229 KB 청크 포함).
* `/` 진입 HTML이 참조하는 자산(벤치 `size`): JS 9개 **raw 579,833 B / gzip 178,396 B**, CSS 2개 raw 1,137 B / gzip 715 B, HTML raw 27,797 B (인라인 `<script>`(RSC payload) 22,859 B 포함, gzip 4,741 B). `.next/static` 전체 20 files = 620,995 B.

### 1.1 Cache Components 를 켠 뒤 build 를 통과시키려고 한 일 [실측]
1. 런타임 데이터(`connection()`, `cookies()`)는 `<Suspense>` 안에서만 읽는다: `/` 의 `RequestClock`, `/admin` 의 `AdminContent`.
2. `/books/[id]` 는 `generateStaticParams` 필수(없으면 params 가 런타임 데이터가 됨). `app/books/[id]/page.tsx` 의 `await params` 도 `<Suspense>` 안으로 옮겼다(아래 1.3).
3. 캐시되는 컴포넌트는 `'use cache'` + `cacheLife()` + `cacheTag()`.
4. `next.config.ts`: `cacheComponents: true`, `partialPrefetching: true`(미지정이면 경고).
5. 라우트 세그먼트 설정(`dynamic`/`revalidate`/`fetchCache`/`dynamicParams`/`runtime`)은 쓰지 않는다 — Cache Components 와 비호환, `'use cache'`/`cacheLife`/Suspense 로 대체 [문서: `migrating-to-cache-components.md`].

### 1.2 음성 테스트: Suspense 를 빼면 build 가 실패한다 [실측]
`/` 에서 `<Suspense>` 만 제거한 사본을 빌드(Next 16.4.6):
```
Error: Route "/": Next.js encountered uncached or runtime data during prerendering.

`fetch(...)`, `cookies()`, `headers()`, `params`, `searchParams`, or `connection()` accessed outside of `<Suspense>`
prevents the route from being prerendered, blocking the page load and leading to a slower user experience.

Ways to fix this:
  - [stream] Provide a placeholder with `<Suspense fallback={...}>` around the data access
  - [cache] For uncached data (`fetch`, database calls): cache the access with `"use cache"` (does not apply to `connection()`)
  - [block] Set `export const instant = false` to allow a blocking route

Learn more: https://nextjs.org/docs/messages/blocking-prerender-dynamic
Error occurred prerendering page "/". Read more: https://nextjs.org/docs/messages/prerender-error
Export encountered an error on /page: /, exiting the build.
```
(Compiled → TypeScript 까지 통과하고 **정적 페이지 생성 단계에서** 실패. 즉 `tsc`/컴파일러는 이 규칙을 못 잡는다.)

### 1.3 dev 전용 "instant navigation" 검증 [실측, 수정함]
`partialPrefetching` 이 켜진 상태에서 `await params` 를 Suspense 밖에서 하면 **빌드는 통과하지만 `next dev` 로그에** `Error: Route "/books/[id]": Next.js encountered URL data during prerendering or a navigation ... (instant-shell-url-data)` 가 나온다 [문서: `instant.md` — level 'warning' = dev 전용, build 영향 없음]. `BookDetails` 서버 컴포넌트를 Suspense 로 감싸 해결했고, verify 에 "dev 서버 로그에 Error/Warning 없음" check 를 추가했다.

## 2. `next start` 라우트별 확인 [실측] (curl + Playwright)

| 요청 | 결과 |
|---|---|
| `GET /` | 200. **부분 프리렌더**: `x-nextjs-prerender:1`, `x-nextjs-postponed:1`, `Cache-Control: private, no-cache, no-store, max-age=0, must-revalidate`. HTML = 정적 셸 + 스트리밍된 `request-clock`; 책 링크 12개, `self.__next_f.push`(RSC payload) 2개, CSS Module 클래스 `E0kJGG_card` 형태(해시+로컬명) |
| `GET /about` | 200, **완전 정적**: `x-nextjs-cache: HIT`, `Cache-Control: s-maxage=31536000`, postponed 없음 |
| `GET /login`, `GET /api/books` | 정적 HIT (`s-maxage=31536000`); `/api/books` = JSON 12권 + 서버 서명 헤더 |
| `POST /api/books` | **405** (GET 만 export) |
| `GET /books/1` | 200, `x-nextjs-cache: HIT`, `Cache-Control: s-maxage=60, stale-while-revalidate=3540`; 요청마다 동일한 "cached render" 타임스탬프 → `'use cache'` 결과가 셸에 포함. 60 s 후 `STALE` 보고 |
| `GET /books/999` (generateStaticParams 에 없음) | **HTTP 200** + not-found UI + `<meta name="robots" content="noindex">` (스트리밍이 시작된 뒤 `notFound()` 가 실행되어 상태 코드를 못 바꿈 [문서: `not-found.md`]) |
| `GET /does-not-exist` | 404 |
| `/admin` (쿠키 없음) | **307 → `/login`** (proxy.ts) |
| `/admin` (`session` 쿠키) | 200 (스트리밍). 로그인 흐름: `/admin`→`/login`→Server Action 이 httpOnly 쿠키 설정→`/admin` |
| `next/image` (`/about`) | `/_next/image?url=%2F_next%2Fstatic%2Fmedia%2Fshelf.<hash>.png&w=3840&q=75` → 200 `image/webp` 6,326 B (원본 PNG 7,834 B), `Cache-Control: public, max-age=315360000, immutable` |
| 브라우저 콘솔 | hydration 등 console/page error 0 |

### RSC payload / prefetch
* HTML 안: `self.__next_f.push(...)` 2회 (인라인 22.9 KB).
* `<Link>` prefetch 요청: 헤더 `rsc:1`, `next-router-prefetch:1`, `next-router-segment-prefetch:/_tree` (또는 `/__PAGE__`) → 200 `text/x-component`, `x-nextjs-cache: HIT`, 본문이 `:HL["/_next/static/chunks/….css","style"]` 로 시작 (flight 포맷).
* curl 로 `RSC: 1` 만 보내면 307(`?_rsc=` 해시 + 클라이언트 헤더 필요) — 플라이트는 브라우저 prefetch 에서 캡처했다.
* **함정**: headless Chrome 에서 reload 뒤 오래된 `/?_rsc=…` prefetch 2건이 pending 으로 남아 `networkidle` 에 도달하지 못했다(원인 [미검증]; 같은 헤더의 curl 은 5 ms). → `waitUntil:'load'` + 요소 대기를 쓸 것.

## 3. Server Action `addReview` — `updateTag` / `revalidateTag` [실측]
* `updateTag('reviews-<id>')` (read-your-own-writes, **Server Action 에서만** 호출 가능) + `revalidateTag('recent-reviews','max')` (stale-while-revalidate; 1-인자 형태는 deprecated).
* 결과: 제출 후 **같은 화면에서 리뷰 수 2→3**, "cached render" 타임스탬프가 갱신됨(서버 캐시가 무효화·재생성). 왕복 370 ms(load 3.5) / 1.4–1.8 s(load 9–27).
* **JS 없이도 동작**(form action progressive enhancement): 통과.
* 홈의 "recent reviews"(`revalidateTag(…,'max')`)는 폴링 `[false, true]` — **첫 응답은 stale, 다음은 fresh**.
* **발견**: action 직후 첫 *전체 문서* 요청(F5)은 `x-nextjs-postponed:1`, `private, no-store` 로 **이전 셸(옛 리뷰)** 을 한 번 서빙하고(백그라운드 재생성), 그다음 요청부터 `HIT` + 새 리뷰. `revalidatePath` 를 추가해도 동일(시험함). Action 응답의 in-place 갱신은 항상 최신이다. [추정] 프리렌더 셸(ISR 항목)이 stale 로 표시된 첫 요청은 postponed 재개 렌더로 처리되기 때문.
* 동적 `import()`: 클릭 전에는 히스토그램 청크가 요청되지 않고, 클릭 후 청크가 fetch 됨.

## 4. 환경 변수 / 누출 검사 [실측]
| 검사 | 결과 |
|---|---|
| `APP_SECRET` 값이 `.next/static` 에 있는가 | **0개 파일** (식별자 `APP_SECRET` 도 0) |
| `.next/server` 에 구워졌는가 | 0개 (런타임에 읽음) |
| HTTP 응답 본문 13개에 값이 있는가 | 0개 |
| `NEXT_PUBLIC_APP_NAME` | `.next/static/chunks/*.js` 에 **인라인됨** |
| `/admin` | "APP_SECRET configured on server: true" 만 표시, 값 비노출 |
`lib/secret.ts` 는 `import 'server-only'` 로 클라이언트 번들 반입 시 빌드 실패를 유도한다 [문서].

## 5. `proxy.ts` 런타임 [실측/문서]
`.next/server/functions-config-manifest.json` → `"/_middleware": {"runtime":"nodejs"}`, matcher `/admin/:path*`; `middleware-manifest.json` 은 비어 있음. Next 16 에서 Proxy 는 **기본 Node.js 런타임**이며 `runtime` config 를 두면 오류 [문서: `proxy.md`]. (Edge 가 아님 — Vite 쪽 비교 시 유의.)

## 6. `.next/` 내용 [실측] (2단계, `nextjs16-next-tree.txt` 전체)
```
.next/  (총 45.7 MB, 467 files; 이 중 cache/ 33.5 MB = turbopack 파일시스템 캐시)
  BUILD_ID, app-path-routes-manifest.json, build-manifest.json, images-manifest.json,
  prerender-manifest.json, required-server-files.json, routes-manifest.json, trace, trace-build
  cache/            33,473 KiB  (images/, turbopack/)
  diagnostics/      route-bundle-stats.json 등
  server/           10.4 MB, 400 files  (app/ 663 KiB 190 files, chunks/ 9.4 MB, route-cache/ 225 KiB 60 files, middleware.js ...)
  static/           606 KiB, 20 files   (chunks/ 598 KiB 15 files, media/ 8 KiB, <buildId>/ 3 files)
  turbopack, types/
```
배포 단위는 `.next/`(+`public/`, `node_modules`)이며 `next start` 가 필요하다(정적 export 아님). [실측] `.next/static`(클라이언트 자산)은 620,995 B 뿐이고 나머지는 서버 쪽.

## 7. `next dev` 첫 요청 컴파일 / HMR [실측, load 별 표기]
Next 16 dev 는 `.next/dev` 를 쓰며(verify 는 이것만 지우고 시작) 요청 시점에 라우트를 컴파일한다.

| 지표 | run1 (load ≈ **3.5**) | run3 (load ≈ **25**) |
|---|---|---|
| dev 서버 listen("Ready") | 3.1 s | 26.2 s |
| `/` 첫 요청 / 두 번째 | **12.1 s / 1.0 s** | 54.7 s / 6.7 s |
| `/books/1` 첫 / 두 번째 | 5.2 s / 2.3 s | 44.7 s / 6.5 s |
| Fast Refresh (클라이언트 컴포넌트 편집 ×10) 중앙값 [min–max] | **39 ms** [25–81] | 314 ms [249–973] |
| 서버 컴포넌트 편집 → 화면 반영 (×5) 중앙값 | **187 ms** [147–216] | 2.55 s [1.4–12.3] |
| 상태 유지 / 전체 리로드 | `♥ Like (1)` 유지, 리로드 0회 | 동일 |

* 첫 요청 느림 = 온디맨드 컴파일(두 번째는 캐시) [실측]. run1 이 가장 깨끗한 표본이지만 load 3.5 로 완전한 "조용한" 상태는 아니다.
* HMR 반복 횟수: 클라이언트 10회 / 서버 5회(과제 요구 10×; 서버 컴포넌트는 5회). 첫 편집이 가장 느림(run3: 973 ms vs 중앙값 314 ms).
* Next 16 dev 에서는 서버 컴포넌트 편집도 전체 리로드 없이 반영됨(리로드 0회).

## 8. 요약 — 덱에 쓸 수 있는 사실
1. Next 16 = **Turbopack 기본**, `proxy.ts`(Node 런타임)가 middleware 를 대체, Cache Components(`'use cache'`, `cacheLife`, `cacheTag`, `updateTag`)가 PPR 을 흡수.
2. Cache Components 를 켜면 **런타임 데이터는 Suspense 필수** — 빠뜨리면 컴파일/타입체크가 아니라 *정적 페이지 생성 단계*에서 빌드가 실패(1.2).
3. 클라이언트 번들 첫 로드 JS ≈ 467–481 KB(비압축) / `/` 기준 gzip 178 KB; Vite SPA 대비는 `bench-*.json` 으로 비교.
4. 배포물은 `.next`(45 MB) + 서버 필요; 정적 셸은 `x-nextjs-cache`/`s-maxage` 로 CDN 캐시 가능, 동적 구멍은 `no-store` 스트림.
5. 설치 368 MiB / 60 패키지 (Vite 앱 대비 큼 — `bench-*.json.install` 비교).

## 9. 벤치 하네스 결과 (`bench-nextjs16-app.json`) [실측, **load 오염**]
`validation/bench/bench.mjs` 를 실행했지만 load1 이 20–27 이라 게이트(≤3)가 매번 `loadWarnings` 로 기록됐다. 또한 시간 제약으로 **N=5 가 아니라 dev N=2, build/start/size N=1** (`--merge` 로 합침). **아래 ms 값은 Vite 앱과 비교하면 안 된다** — 조용한 머신에서 `node bench.mjs nextjs16-app --n=5` 재실행 필요.

| 지표 | 값 (load ≈ 20–27) |
|---|---|
| dev cold: listen / 첫 200(`/`) | 22.8 s / 122 s (중앙값 n=2) |
| dev 첫 / 두 번째 페이지 로드 (브라우저 load 이벤트) | 9.7 s / 9.6 s |
| HMR (클라이언트 컴포넌트 편집, 8 sample 중 n=5 유효) | 중앙값 463 ms [78–3012 ms], 전체 리로드 0회 (1건 타임아웃=null) |
| production build 벽시계 | 401 s (n=1) |
| prod 서버 listen / 첫 200 | 18.3 s / 31.9 s (n=1) |
| **크기 (load 무관, 신뢰 가능)** `/` 진입 HTML 참조 자산 | JS 9개 raw **579,833 B** / gzip **178,396 B**; CSS 2개 raw 1,137 B / gzip 715 B; HTML raw 27,797 B (인라인 RSC payload 22,859 B), gzip 4,741 B |
| `.next/static` | 20 files, 620,995 B |

## 10. 한계 / 미검증
* [미검증] 16.5.x(최신) 동작, Windows/macOS, `output: 'export'`/standalone, 다중 인스턴스 캐시 핸들러.
* 시간 수치는 load 오염(§0, §9). 가장 믿을 만한 시간 표본은 낮은 load 의 run1(`nextjs16-verify-run1-lowload.log`, §7).
* verify 의 서버 컴포넌트 HMR 은 5회 측정(요구는 10회).
