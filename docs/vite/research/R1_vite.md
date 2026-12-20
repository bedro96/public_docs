# R1 — Vite 8.4.x 기술 레퍼런스 (섹션 a 개요 · b 아키텍처 · d 비교의 Vite 컬럼용)

> 작성: v-r1 · 확인일: **2026-12-20** · 대상: `vite@8.4.4` (npm `latest`), `rolldown@1.5.1`, `@vitejs/plugin-react@6.3.1`, `lightningcss@1.33.0`
> 실측 환경: Linux, 2 vCPU Xeon Platinum 8272CL @2.6GHz / 16 GB, Node v24.22.3, npm 11.19.1, **작은 앱 1개(약 22 모듈)** — 성능 수치는 일반화 금지.
> 실측 스크래치: `SCR=/home/azureuser/.copilot/session-state/d50db3cb-7209-4910-9d14-5bf339674282/files/v-r1` (`SCR/app`, `SCR/ssr`, 설치본 `SCR/node_modules`).

## 0. 읽는 법

### 0.1 근거 태그
| 태그 | 의미 |
|---|---|
| **[문서 Sn]** | 공식 페이지(아래 §0.2 표의 URL) 열람, 확인일 2026-12-20. docs는 `main` 브랜치 raw markdown + vite.dev 대응 페이지 |
| **[실측]** | 내가 실행. 경로는 `SCR/…` 로 표기 |
| **[소스]** | 설치본 `SCR/node_modules/vite/dist/node/chunks/node.js`(이하 `node.js`) 등을 직접 읽음. 줄 번호는 8.4.4 설치본 기준 |
| **[추정] / [미검증]** | 직접 확인 못 함. 본문에서 이유 명시 |

`main` 브랜치 문서가 8.4.4보다 앞설 수 있어, 동작 주장은 가능하면 [소스]/[실측]으로 교차 확인했다.

### 0.2 출처 표 (R1.json의 `n`과 동일)
| n | URL | 용도 |
|---|---|---|
| S1 | https://vite.dev/guide/why | 역사·왜 Vite |
| S2 | https://vite.dev/guide/ | Node 요구 버전·시작 |
| S3 | https://vite.dev/guide/features | TS/CSS/glob/worker/빌드 최적화 |
| S4 | https://vite.dev/guide/migration | 7→8 변경 목록 |
| S5 | https://vite.dev/guide/env-and-mode | `.env` 규칙 |
| S6 | https://vite.dev/guide/build | 빌드·target·legacy |
| S7 | https://vite.dev/guide/ssr | SSR 가이드 |
| S8 | https://vite.dev/guide/api-hmr | `import.meta.hot` |
| S9 | https://vite.dev/guide/api-plugin | 플러그인 API |
| S10 | https://vite.dev/guide/api-environment | Environment API 개요 |
| S11 | https://vite.dev/guide/api-environment-frameworks | 프레임워크용 |
| S12 | https://vite.dev/guide/api-environment-runtimes | ModuleRunner |
| S13 | https://vite.dev/guide/api-environment-instances | 환경 인스턴스 |
| S14 | https://vite.dev/guide/api-environment-plugins | `hotUpdate` 등 |
| S15 | https://vite.dev/guide/api-javascript | `createServer` 등 |
| S16 | https://vite.dev/guide/dep-pre-bundling | 사전 번들링 |
| S17 | https://vite.dev/guide/assets | 에셋 |
| S18 | https://vite.dev/guide/cli | CLI |
| S19 | https://vite.dev/guide/performance | 성능 |
| S20 | https://vite.dev/guide/backend-integration | 백엔드 연동 |
| S21 | https://vite.dev/guide/philosophy | 철학 |
| S22 | https://vite.dev/config/ | 설정 개요 |
| S23 | https://vite.dev/config/shared-options | 공통 옵션 |
| S24 | https://vite.dev/config/server-options | server.* |
| S25 | https://vite.dev/config/build-options | build.* |
| S26 | https://vite.dev/config/dep-optimization-options | optimizeDeps |
| S27 | https://vite.dev/config/ssr-options | ssr.* |
| S28 | https://vite.dev/config/worker-options | worker.* |
| S29 | https://vite.dev/blog/announcing-vite8 | 8.0 (2026-03-12) |
| S30 | https://vite.dev/blog/announcing-vite8-1 | 8.1 (2026-06-23) |
| S31 | https://vite.dev/blog/announcing-vite8-4 | 8.4 (2026-11-26) |
| S32 | https://vite.dev/blog/announcing-vite8-beta | 8 beta |
| S33 | https://vite.dev/blog/announcing-vite7 | 7.0 |
| S34 | https://vite.dev/blog/announcing-vite6 | 6.0 (Environment API 소개) |
| S35 | https://vite.dev/releases | 릴리스 주기·지원 정책 |
| S36 | https://rolldown.rs/guide/introduction | Rolldown 목적 |
| S37 | https://rolldown.rs/guide/getting-started | Rolldown 설치·플랫폼 |
| S38 | https://oxc.rs/docs/guide/introduction | Oxc 구성 |
| S39 | https://voidzero.dev/posts/announcing-vite-plus | Vite+ 발표 + 라이선스 정정 |
| S40 | https://voidzero.dev/posts/announcing-vite-plus-1-0 | Vite+ 1.0 |
| S41 | https://registry.npmjs.org/vite (`npm view`) | dist-tag·릴리스 시각 |
| S42 | https://api.npmjs.org/downloads/point/last-week/vite | 주간 다운로드 |
| S43 | https://api.github.com/repos/vitejs/vite/releases | 패치 릴리스 날짜 |
| S44 | https://vite.dev/guide/static-deploy | `vite preview`는 프로덕션 서버가 아님 |
| S45 | `node_modules/vite@8.4.4`·`rolldown@1.5.1`·`@vitejs/plugin-react@6.3.1` 설치본 (`dist/node/chunks/node.js`, `index.d.ts`, `define-config-*.d.mts`) | [소스]로 표기한 근거 — 웹 문서가 아니라 설치 패키지 열람 |

---

## 1. 개요 (섹션 a)

### 1.1 Vite가 존재하는 이유
- 배경: 브라우저가 native ES module을 지원하게 되자 "번들 먼저, 서빙 나중" 모델 대신 **의존성은 한 번만 사전 번들(pre-bundle), 소스는 요청 시 변환해 native ESM으로 서빙**하는 모델을 택했다. [문서 S1]
- 두 파트 분리: ① dependencies(잘 안 바뀜) → 빠른 네이티브 툴로 사전 번들 ② source(자주 바뀜) → 브라우저가 요청한 파일만 변환. HMR도 native ESM 위에서 해당 모듈만 교체. [문서 S1]
- 계보: Snowpack(unbundled dev, pre-bundling 영감), WMR(dev/build 공용 플러그인 API 영감), @web/dev-server. [문서 S1]
- 프로덕션은 여전히 번들링: 중첩 import의 네트워크 왕복 때문에 unbundled 배포는 비효율. [문서 S1]
- Vite 7까지의 이중 파이프라인: dev=**esbuild**(pre-bundle·transform), build=**Rollup**. 변환 동작 불일치가 문제라 Rolldown으로 통합. [문서 S1][문서 S29]
- 버전 연표 (npm `time`, [실측] `npm view vite time`, 확인 2026-12-20):

| 버전 | 릴리스 시각(UTC) | 비고 |
|---|---|---|
| 2.0.0 | 2021-02-16 | |
| 3.0.0 | 2022-07-13 | |
| 4.0.0 | 2022-12-09 | |
| 5.0.0 | 2023-11-16 | |
| 6.0.0 | 2024-11-26 | Environment API 최초 공개 [문서 S34] |
| 7.0.0 | 2025-06-24 | [문서 S33] |
| 8.0.0-beta.0 | 2025-12-03 | `rolldown-vite` 기술 프리뷰를 거쳐 통합 [문서 S32] |
| **8.0.0** | **2026-03-12** | Rolldown 통합 번들러 [문서 S29] |
| 8.1.0 | 2026-06-23 | experimental bundled dev [문서 S30] |
| 8.2.0 | 2026-07-30 | |
| 8.3.0 | 2026-09-10 | |
| **8.4.0** | **2026-11-26** | `server.fs.strict: 'extended'` [문서 S31] |
| 8.4.4 | 2026-12-15 | 현재 `latest` [실측 `npm view vite dist-tags`; 패치 날짜 S43] |

- Vite 1.x(2020년)·최초 공개 시점은 npm 시각 grep에서 확인하지 못했다 → "2020년 Evan You가 시작"은 **[미검증]**(문서 S1은 연도를 명시하지 않음).
- 8.4.x 패치 날짜 [실측 GitHub releases API, S43]: 8.4.1=12-02, 8.4.2=12-08, 8.4.3=12-14, 8.4.4=12-15. 8.4.0 beta.1=11-16, beta.2=11-25. 동일 주(11-09)에 7.3.8 / 6.4.6 / 8.2.6 / 8.1.7 백포트.

### 1.2 Vite 8 마일스톤 (2026-03-12) [문서 S29][문서 S4]
| 영역 | Vite 7 | Vite 8 | 근거 |
|---|---|---|---|
| 번들러 | dev: esbuild(pre-bundle) / build: Rollup | **Rolldown 하나** | [문서 S29] |
| TS/JSX 변환 | esbuild | **Oxc** (`config.oxc`, `transformWithOxc`) | [소스] `oxcPlugin` node.js:7137 |
| JS minify | esbuild | **Oxc minifier** (`build.minify` 기본 `'oxc'`, SSR은 `false`) | [소스] `_buildEnvironmentOptionsDefaults` |
| CSS minify | esbuild | **Lightning CSS** (`build.cssMinify` 기본 `'lightningcss'`) | [소스] 동일 |
| `css.transformer` | `'postcss'` | 여전히 `'postcss'` 기본. Lightning CSS는 옵트인(다음 major 후보) | [소스] defaults, [문서 S23] |
| 번들 옵션 이름 | `build.rollupOptions` | **`build.rolldownOptions`** (구 이름은 deprecated alias) | [문서 S4][실측: `rollupOptions.output.manualChunks` 빌드 경고 없이 동작 — `SCR/app/vite.config.manual.ts`] |
| worker | `worker.rollupOptions` | `worker.rolldownOptions` | [문서 S28] |
| dep 최적화 | `optimizeDeps.esbuildOptions` | `optimizeDeps.rolldownOptions` (자동 변환) | [문서 S4] |
| `esbuild` 옵션 | 사용 | `oxc`로 자동 변환(deprecated). 둘 다 지정하면 oxc 우선 + 경고 | [소스] node.js:38883-38887 |
| `build.target` 기본 | `'baseline-widely-available'`(Chrome107/Safari16.0 …) | 같은 키워드, 값이 갱신됨: `chrome111, edge111, firefox114, safari16.4, ios16.4` | [문서 S6][문서 S25] |
| `build.commonjsOptions` | 유효 | no-op | [문서 S4] |
| `manualChunks` | 객체/함수 | **객체형 제거, 함수형 deprecated** → `output.codeSplitting` | [문서 S4], [소스] rolldown d.mts |
| 에러 | Rollup 에러 | `build()`가 `BundleError`(`.errors`) throw | [문서 S4] |
| `transformWithEsbuild` | 정식 | deprecated → `transformWithOxc`; esbuild는 optional peer | [문서 S4], [실측] `esbuildVersion` 상수만 export |
| Node | 20.19+ / 22.12+ | 동일 | [문서 S2], 아래 |
| 패키지 크기 | — | 약 +15 MB (lightningcss ≈10 MB, Rolldown ≈5 MB) | [문서 S29]; [실측] `npm view vite@8.4.4 dist.unpackedSize`=2.6 MB (본체만, 의존성 별도) |

추가(8.0 신규): `devtools` 옵션, `resolve.tsconfigPaths`(기본 `false`), `emitDecoratorMetadata`, Wasm SSR, `server.forwardConsole`; plugin-react v6은 Oxc로 Fast Refresh, Babel 의존 제거(React Compiler는 별도 preset). [문서 S29]
기타 breaking: 일관된 CJS interop(`legacy.inconsistentCjsInterop` 탈출구), `browser`/`module` 포맷 스니핑 휴리스틱 제거, `system`/`amd` 출력 포맷 미지원, `shouldTransformCachedModule`/`resolveImportMeta`/`renderDynamicImport` 훅 미지원, `import.meta.hot.accept(url)` 형태 제거, Oxc는 native decorator 다운레벨 불가(Babel/SWC 우회). [문서 S4]

Rolldown 성능 수치는 **벤더 주장**이다: "esbuild와 동급, Rollup 대비 10~30배" [문서 S36], Linear 빌드 46s→6s [문서 S29]. 본 문서의 [실측]은 §5.6 한 곳뿐이며 비교 대상 없음.

### 1.3 8.1 / 8.4 요점
**8.1 (2026-06-23)** [문서 S30]
- **Bundled dev mode (experimental)**: `experimental.bundledDev: true` 또는 `vite --experimentalBundle`(구 "Full Bundle Mode"). 벤더 수치: 10,000 컴포넌트 앱에서 시작 ≈15×, 전체 리로드 ≈10× 빠름; Linear 사례 cold render 3×, 요청 수 1/10.
- **[실측]** `SCR/app/exp-bundled.mjs`: 켜면 HTML이 `<meta name="vite-bundled-dev-generation" content="0">` + `/bundledDevClient.mjs` + 단일 `/assets/index.js`(1.57 MB, 이 앱 기준)를 서빙한다 — 모듈별 요청이 아닌 **번들 1개**. HMR payload에 `bundled-dev-update`(`changedIds`, `staleIds`, `gen`, `seq`) 타입이 추가됨 [소스 `types/hmrPayload.d.ts`].
- `build.chunkImportMap`(experimental, import map으로 chunk hash 연쇄 무효화 방지, `import.meta.resolve` 필요) [문서 S3 "Chunk Import Map Optimization"]. 기본 `false` [소스 defaults].
- Wasm ESM integration, `import.meta.glob`의 `caseSensitive: false`, `html.additionalAssetSources`.

**8.4 (2026-11-26)** [문서 S31]
- `server.fs.strict: boolean | 'extended'`. `'extended'`는 **플러그인이 로드하는 모듈에도** 접근 검사를 적용(`\0` 접두 id 제외) → `fs.allow: []`와 결합하면 allow-list 방식. 다음 major에서 기본값 후보. 플러그인은 `this.environment.addSafeModule(id)`로 예외 등록. 실측은 §8.1.
- 동적 import 재시도(refetch) 지원(preload helper가 CSS도 재요청; 브라우저 지원은 Chrome 156+/Firefox 155+로 문서화), CSS `url()`에서 subpath imports, CLI 중복 프로세스 감지 + `--bypass-lock`, Wasm source-phase import, SSR용 bundled dev(매우 실험적).

### 1.4 VoidZero 툴체인 (2026-12-20 현재)
| 도구 | 역할 | 최신(npm `latest`, [실측]) | 라이선스/비고 |
|---|---|---|---|
| **Vite** | dev server + 앱 빌드 | 8.4.4 | MIT, 저작권 "VoidZero Inc. and Vite contributors" [문서: 공개 LICENSE 검색결과 — 전문 직접 미열람, **[미검증]**] |
| **Rolldown** | Rust 번들러(Rollup 호환 플러그인 API) | 1.5.1 | Vite의 의존성(`rolldown ~1.5.0`). 플랫폼별 prebuilt 바이너리/Wasm fallback [문서 S37] |
| **Oxc** | parser/transformer/minifier/resolver + Oxlint/Oxfmt | `oxc-parser` 0.163.0, `oxlint` 1.98.0 | [문서 S38] |
| **Vitest** | 테스트 러너 | 5.1.2 | (본 조사에서 vitest.dev 미열람) |
| **tsdown** | 라이브러리 번들러(Rolldown 기반) | 0.23.11 | [문서 S39] |
| **Vite+** (`vp` CLI) | 런타임·패키지매니저·lint/fmt/test/build/pack/run 통합 진입점 | `vite-plus` 1.11.1 | **MIT, 무료·오픈소스**. 최초 발표(`announcing-vite-plus`)의 "상업 라이선스·연간 요금" 계획은 **공개 전 폐기**되었다고 해당 글 상단에 정정 [문서 S39]. 1.0 stable·MIT·"주간 다운로드 200만에 근접" [문서 S40] |
- Vite+ 는 "Vite의 대체물이 아님"(Vite 8 + Rolldown 위에서 동작) [문서 S40]. 상업 모델이 있다면 현재 문서상 확인되지 않음 → "추가 유료 티어 가능성" 류의 서술은 **[미검증]**(제3자 리뷰 글만 존재).

### 1.5 릴리스 주기와 지원 정책 [문서 S35]
- patch: 대체로 매주. minor: 필요 시, 베타 단계를 거쳐 약 2개월 간격(실제 8.1→8.4가 6/23→7/30→9/10→11/26). major: 약 연 1회, Node EOL 일정과 연동. [실측 §1.1 표가 정합]
- 지원: 현재 minor 전체 지원 / 직전 major의 최신 minor + 직전 minor는 중요 수정·보안 패치 / 그 이전 minor는 보안만. (11-09 백포트가 7.x·6.x·8.1·8.2에 동시 발생 = 정책과 정합) [문서 S35][실측 S43]
- Node 지원: `vite@8.4.4` `engines.node` = `^20.19.0 || >=22.12.0` [실측 설치본 package.json]; 가이드 문구 "20.19+, 22.12+" [문서 S2].

### 1.6 다운로드 수치 (출처 분리)
| 출처 | 수치 | 태그 |
|---|---|---|
| Vite 8.0 블로그(2026-03) | "주 6,500만 다운로드" 수준 | [문서 S29] |
| Vite 8.1 블로그(2026-06) | Vite **8 단독** 주 4,160만 | [문서 S30] |
| npm downloads API, 2026-12-12~12-18 | vite **322,824,744**/주; rolldown 217,097,431; vitest 210,677,823; @vitejs/plugin-react 157,845,946; oxc-parser 137,590,590; next 96,225,500; webpack 78,079,363 | [실측 S42] |
| npm API 최근 30일(11-19~12-18) | vite 1,297,742,488 | [실측 S42] |
- ⚠ **불일치**: 블로그의 6,500만(3월) → 3.2억(12월)은 9개월 만에 약 5배. 레지스트리 수치는 CI·미러·lockfile 재설치·의존성 전이 설치(예: 다른 패키지의 transitive 의존)가 모두 포함되므로 "사용자 수"가 아니다. 증가 원인 분해는 **[추정]** — 확정할 수 없음. 덱에서는 "npm 레지스트리 집계 기준"을 반드시 병기하고 next(9,622만)와의 직접 우열 비교는 피할 것(둘 다 CI·transitive 포함 수치).

---

## 2. Dev server 내부 (섹션 b)

### 2.1 요청 흐름: `GET /src/main.tsx`
미들웨어 체인 [소스 `_createServer` node.js:26062~, 체인 ≈26370-26411] 순서:

`timeMiddleware(debug)` → `rejectInvalidRequestMiddleware` → **`cors`** → **`hostValidationMiddleware`**(`allowedHosts`) → `cachedTransformMiddleware`(304 단축, bundledDev에서는 제외) → **`proxyMiddleware`**(`server.proxy`) → `baseMiddleware`(`base≠'/'`) → `/__open-in-editor` → HMR ping → `servePublicMiddleware`(`public/`) → **`transformMiddleware`** → `serveRawFsMiddleware`(`/@fs/`) → `serveStaticMiddleware` → `htmlFallbackMiddleware`(spa/mpa) → **`indexHtmlMiddleware`** → `notFoundMiddleware` → `errorMiddleware`.

`transformMiddleware`(node.js:19528) 핵심 [소스]:
```js
// vite/dist/node/chunks/node.js — viteTransformMiddleware
if (req.method !== "GET" && req.method !== "HEAD" || knownIgnoreList.has(req.url)
    || isDocumentFetchDest(req.headers["sec-fetch-dest"])) return next();
...
const result = await environment.transformRequest(url);
const isDep = DEP_VERSION_RE.test(url) || depsOptimizer?.isOptimizedDepUrl(url);
return send(req, res, result.code, type, {
  etag: result.etag,
  cacheControl: isDep ? "max-age=31536000,immutable" : "no-cache", ...
```
- `sec-fetch-dest: document`(주소창 이동)는 변환 미들웨어를 건너뛰고 HTML 쪽으로. `.map` 요청은 모듈의 `transformResult.map`에서 응답. 에러 코드 매핑: `ERR_OPTIMIZE_DEPS_PROCESSING_ERROR`/`ERR_OUTDATED_OPTIMIZED_DEP`/`ERR_CLOSED_SERVER` → 504, `ERR_FILE_NOT_FOUND_IN_OPTIMIZED_DEP_DIR` → 404. [소스]
- `environment.transformRequest(url)` → `loadAndTransform`(node.js:19307): 플러그인 컨테이너의 `resolveId` → `load` → `transform` 순으로 실행, 결과를 `EnvironmentModuleNode.transformResult`에 캐시. [소스]
- 이후 `vite:import-analysis`(node.js:27979)가 import 문을 재작성하고 모듈 그래프 엣지를 만든다.

**[실측]** `SCR/app/exp-dev.mjs` (`createServer` + `fetch`), 포트 5199:
1. `GET /` → HTML에 ① `<script type="module" src="/@vite/client">` ② plugin-react preamble(`import { injectIntoGlobalHook } from "/@react-refresh"; … window.$RefreshReg$ = () => {}`) 주입.
2. `GET /src/main.tsx` → 응답 본문 선두에 `import.meta.env = {"BASE_URL":"/","DEV":true,"MODE":"development","PROD":false,"SSR":false,"VITE_APP_NAME":"Bookshelf"}`, JSX는 `jsxDEV`, bare import는 `/node_modules/.vite/deps/react-dom_client.js?v=<hash>`로 재작성(+ `__vite__cjsImportN_…` interop), 에셋 import는 `/src/logo.svg?import`, 끝에 inline base64 sourcemap. 헤더 `cache-control: no-cache`, weak ETag, `vary: Origin`; `If-None-Match` 재요청은 **304**.
3. 의존성 URL `/node_modules/.vite/deps/*.js?v=…` → `cache-control: max-age=31536000,immutable` + ETag, 304 확인.

### 2.2 특수 URL
| URL 형태 | 의미 | 근거 |
|---|---|---|
| `/@vite/client` | HMR 클라이언트(`vite/dist/client/client.mjs`) — WebSocket 연결·오버레이·`import.meta.hot` 구현. `/@fs/…/client/env.mjs`를 import해 `define`을 `globalThis`에 주입 | [실측] 응답 + [소스] `client/env.mjs` |
| `/@id/<id>` | URL로 표현 불가한 id(예: `\0virtual:…` → `/@id/__x00__virtual:…`)를 브라우저가 요청 가능하게 하는 래핑 | [소스] `NULL_BYTE_PLACEHOLDER` 사용 (transformMiddleware에서 복원) |
| `/@fs/<abs path>` | 프로젝트 root 밖 파일 접근. `server.fs`로 허용 검사 | [실측 §8.1] |
| `?import` | "JS 모듈로 import 중인 비-JS 에셋" 표시. 미들웨어가 쿼리 제거 후 처리 | [소스], [실측] `logo.svg?import` |
| `?t=<timestamp>` | HMR 시 브라우저 캐시 우회용. 서버는 `removeTimestampQuery`로 제거 | [소스] |
| `?v=<hash>` | 최적화된 의존성의 browserHash(캐시 무효화) | [실측] |
| `?direct` | CSS를 `text/css` 그대로 응답(`<link>` 용). `accept: text/css`인 요청에 자동 부여 | [실측] |
| `?raw` / `?url` / `?inline` / `?worker` | 에셋·CSS·워커 접미사 (§2.7) | [문서 S17][문서 S3] |

### 2.3 Module graph
- Environment API 이후 그래프는 **환경별**이다: `server.environments.client.moduleGraph` / `server.environments.ssr.moduleGraph`. 구 `server.moduleGraph`는 `future.removeServerModuleGraph` 경고 대상(호환 레이어). [소스 index.d.ts `future`][문서 S13]
- **[실측]** `urlToModuleMap`의 노드는 `EnvironmentModuleNode`; 소유 프로퍼티: `environment, url, id, file, type, info, meta, importers, importedModules, acceptedHmrDeps, acceptedHmrExports, importedBindings, isSelfAccepting, transformResult, ssrModule, ssrError, lastHMRTimestamp, lastHMRInvalidationReceived, lastInvalidationTimestamp, invalidationState, staticImportedUrls`.
- `moduleGraph.getModuleByUrl()`은 **async**(Promise 반환). 변환 전 모듈은 그래프에 없고(예: `lazy.ts`는 요청 전까지 없음), 분석 전 `isSelfAccepting`은 `undefined` → HMR 전파가 "분석 안 됨"으로 멈춘다(§3.3).
- 필드 의미: `importers`(나를 import하는 모듈 집합), `importedModules`(내가 import하는 모듈), `acceptedHmrDeps`(내가 `accept(dep)`한 직접 의존성), `isSelfAccepting`(`import.meta.hot.accept()` 자기 수락), `transformResult`(`{code, map, etag, deps…}` 캐시), `lastHMRTimestamp`(마지막 HMR 시각 → `?t=` 값).
- SSR 그래프 **[실측]**: `ssr/` 앱에서 `/src/entry-server.tsx`, `/src/App.tsx` 2개만 존재(외부 의존성은 externalize). client 그래프는 4.

### 2.4 TS/JSX 변환 = Oxc
- `vite:oxc` 플러그인 [소스 `oxcPlugin` node.js:7137]: 기본 필터 `include=/\.(m?ts|[jt]sx)$/`, `exclude=/\.js$/`.
```js
const filter = createFilter$1(include || /\.(m?ts|[jt]sx)$/, exclude || /\.js$/);
...
const result = await transformWithOxc(code, id, getModifiedOxcTransformOptions(...), void 0, config, server?.watcher);
return { code: result.code, map: result.map, moduleType: "js" };
```
- `transformWithOxc` → `rolldown/utils`의 `transformSync(filename, code, {sourcemap:true, ...options, lang})`, tsconfig 해석 캐시, tsconfig 변경 감시(`ensureWatchedFile`). `config.oxc.jsx`의 기본: `development: !isProduction`. [소스 node.js:38917]
- **타입 체크는 하지 않는다**(transpile only): `tsc --noEmit` / vite-plugin-checker 별도. [문서 S3]
- **[실측]** `SCR/app/exp-misc.mjs`: `transformWithOxc('const x: number = 1; export const C = () => <b>{x}</b>','a.tsx',{jsx:{runtime:'automatic'}})` →
```js
import { jsx as _jsx } from "react/jsx-runtime";
const x = 1;
export const C = () => /* @__PURE__ */ _jsx("b", { children: x });
```
- `build` 시(`isBundled`)에는 같은 변환이 Rolldown 내장 `viteTransformPlugin`(Rust)으로 대체된다 — `applyToEnvironment`가 `environment.config.isBundled`로 분기. [소스 node.js:7163]

### 2.5 의존성 pre-bundling
- 목적: CJS/UMD → ESM 변환 + 수백 개 내부 모듈을 가진 패키지를 한 파일로 합쳐 요청 수 절감. [문서 S16]
- 트리거: (a) 서버 시작 시 entries 스캔(`[optimizer] scanning dependencies...` → `bundling dependencies...` 로그 [실측]) (b) 요청 중 **새 bare import 발견**(on-the-fly) (c) 캐시 무효화(`--force`, lockfile/config 변경).
- 캐시 위치 `node_modules/.vite/deps/` [문서 S16]. **[실측]** 구성: `_metadata.json`(`hash, configHash, lockfileHash, browserHash, optimized, chunks`), `package.json`, `react.js`, `react-dom_client.js`, `react_jsx-dev-runtime.js`, `*.map`, 공유 chunk(`react-CtSWVglQ.js`).
- 해시 [소스 `getDepHash` node.js:30650]:
```js
function getDepHash(environment) {
  const lockfileHash = getLockfileHash(environment.config.root);
  const configHash = getConfigHash(environment);
  return { hash: getHash(lockfileHash + configHash), lockfileHash, configHash };
}
```
  lockfile 후보: `node_modules/.pnpm/lock.yaml`, **`node_modules/.package-lock.json`(npm)**, `node_modules/.yarn-state.yml`, `bun.lock`, `.rush/temp/shrinkwrap-deps.json`, `aube-lock.yaml`, `nub.lock`, `.pnp.cjs`/`.pnp.js`, `node_modules/.yarn-integrity`, `bun.lockb`, 폴백 `yarn.lock`; patches 디렉터리도 해시에 포함. configHash는 define/NODE_ENV/root/tsconfig/resolve/assetsInclude/플러그인 이름/optimizeDeps 값. [소스; 문서 S16은 `NODE_ENV`·patches 폴더 mtime 명시]
- **[실측] on-the-fly 발견**: 스캔에 잡히지 않는 `/src/late.ts`(`import ms from 'ms'`)를 요청 → 로그 `(client) dependency optimized: ms` → `optimized dependencies changed. reloading` → WebSocket으로 `{"type":"full-reload","path":"*"}` 전송. 즉 **새 dep 발견 = 전체 새로고침**. 회피: `optimizeDeps.include`.
- **[실측]** config 변경 시 `Re-optimizing dependencies because vite config has changed` 로그. 최적화 완료 전 서버를 닫으면 `deps_temp_*` 디렉터리 잔존(24h 후 정리 [소스]).
- 옵션(기본값 [소스 defaults]): `optimizeDeps.include: []`, `exclude: []`, `entries`(미지정=root의 `**/*.html` 등 자동), `needsInterop: []`, `rolldownOptions: {}`, `holdUntilCrawlEnd: true`, `force: false`, `noDiscovery`(SSR 환경 기본 `true` [실측]), `disabled: 'build'`(deprecated). [문서 S26]
- CLI `vite optimize` 는 **deprecated: "pre-bundle 과정이 자동 실행"** [실측 `vite optimize --help`].
- 8.x에서 엔진은 **Rolldown**(구 esbuild). plugin-react는 `optimizeDeps.include`에 react 관련 의존성을 추가하고 `optimizeDeps.rolldownOptions.transform.jsx.runtime='automatic'`을 설정 [소스 plugin-react dist/index.js].

### 2.6 캐싱 헤더 · 소스맵
| 대상 | `Cache-Control` | 검증 | 근거 |
|---|---|---|---|
| 소스 모듈 | `no-cache` | weak ETag → 304 | [실측][소스] |
| 최적화 의존성 / `?v=` URL | `max-age=31536000,immutable` | ETag, 304 | [실측][소스] |
| `vite preview`로 서빙한 빌드 산출물 | `no-cache` (immutable 아님) | ETag/Last-Modified | [실측 `SCR/app/preview.out` + curl] |
- 소스맵: dev는 모듈 응답 끝에 inline base64, `.map` 요청은 `transformResult.map`에서 서빙. `dev.sourcemap`/`css.devSourcemap`(기본 `false`)로 CSS 소스맵 선택. [소스 defaults `dev:{sourcemap:{js:true}}`]

### 2.7 CSS · 에셋 · glob
- **CSS**: JS에서 import한 CSS는 dev에서 JS 모듈(`__vite__updateStyle(id, css)` 호출 + 기본 export)로 변환되어 `<style>` 주입 — 업데이트 시 `css-update` 메시지로 `<link>`/style 교체 [실측 `app.module.css` 응답]. `<link rel=stylesheet>`로 요청되면 `accept: text/css` → `?direct`로 `text/css` 응답 [실측]. CSS Modules(`*.module.css`)는 빌드 시 `_box_pcd60_1` 형태 클래스명 [실측 빌드 산출물].
- `?inline`: CSS를 문자열로 import(스타일 주입 안 함) [문서 S3]. Lightning CSS: `css.transformer: 'lightningcss'` 옵트인, **minify는 기본이 Lightning CSS** — 실측: `rebeccapurple` → `#639` [실측 빌드 CSS].
- **에셋**: `import url from './a.svg'`(빌드 시 해시 파일 또는 `assetsInlineLimit`(기본 4096 B) 이하면 data URI — 10 B SVG가 `data:image/svg+xml,…`로 인라인 [실측]), `?url`, `?raw`(문자열 인라인 [실측]), `?worker`, `public/`(그대로 복사, `/robots.txt`로 접근 [실측 빌드에 복사됨]), `new URL('./x', import.meta.url)`(dev에서는 data URI/경로로 재작성 [실측 `globs.ts`]). [문서 S17]
- **`import.meta.glob`** [실측 `SCR/app/src/globs.ts`, dev 변환 결과]:
```js
export const lazyMods = Object.assign({"./g/a.ts": () => import("/src/g/a.ts"),"./g/b.ts": () => import("/src/g/b.ts")});
export const eagerMods = Object.assign({"./g/a.ts": __vite_glob_1_0, "./g/b.ts": __vite_glob_1_1});
export const worker = new Worker(new URL(/* @vite-ignore */ "/src/w.ts?worker_file&type=module", '' + import.meta.url), { type: "module" });
```
  즉 glob은 **정적 분석으로 import 객체로 전개**되며 `import.meta.glob`이 dev/build 동일하게 동작(Rolldown 쪽에서는 `viteImportGlobPlugin`). Worker는 `?worker_file` 요청으로 별도 모듈. [소스 `resolvePlugins`]

### 2.8 환경 변수 · `define`
- `.env` 로딩 순서 [소스 `getEnvFilesForMode` node.js:8196]: `.env` → `.env.local` → `.env.[mode]` → `.env.[mode].local` (뒤가 우선). 이미 존재하는 `process.env` 값이 파일보다 우선하고, **`envPrefix`(기본 `'VITE_'`) 접두 변수만 `import.meta.env`로 노출**. `envPrefix: ''`는 throw. `mode === 'local'`도 금지. [소스 `loadEnv`, `resolveEnvPrefix`][문서 S5]
- **[실측]** `.env`(`VITE_APP_NAME=Bookshelf`, `SECRET_TOKEN=do-not-leak`) + `.env.production`(`VITE_APP_NAME=BookshelfProd`): `vite build`(mode=production) 번들에 `BookshelfProd`만 존재, `SECRET_TOKEN`/`do-not-leak` 미포함. dev 응답의 `import.meta.env`에도 `VITE_*`만. (`loadEnv('development','.', '')`는 prefix `''` 지정 시 **process.env 전체**가 반환되므로 서버 코드 전용으로만 사용 — 실측 중 확인.)
- 내장: `import.meta.env.{MODE, BASE_URL, PROD, DEV, SSR}`. `NODE_ENV`는 `.env`에서 `development`만 허용(그 외 경고). [소스 node.js:38811]
- **`define` dev vs build** [소스 `definePlugin` node.js:18295 + `client/env.mjs`, 실측]:
  - build: 번들러 transform 단계에서 **정적 치환** → `console.log(mode, "1.2.3")` [실측 `dist-def`], `import.meta.env.*`도 값 치환, `import.meta.hot`은 `undefined`.
  - dev(client): 치환하지 않고 `/@vite/env`가 `globalThis[key] = value`로 **전역 주입**(`const defines = __DEFINES__; … target[segment] = defines[key]`). dev(server consumer)는 transform에서 Oxc `define`으로 치환. 따라서 `define` 값은 dev에서 전역 변수처럼 보이며, `typeof` 등 구문 의존 코드는 dev/build가 달라질 수 있다 [추정, 소스 근거는 위 두 경로].

### 2.9 proxy · server.fs
- `server.proxy`: `http-proxy` 옵션(문자열 단축/객체). 체인에서 `proxyMiddleware`가 변환 미들웨어보다 앞. [문서 S24][소스 체인] (본 조사에서 프록시 실행 실험은 하지 않음 → 동작 예시는 **[미검증]**)
- `server.fs`: `strict`(기본 `true`), `allow`(기본 workspace root), `deny`(기본 `['.env','.env.*','*.{crt,pem,key,p12,pfx,cer,der}','.npmrc','.yarnrc.yml','**/.git/**']`), `public/`에는 deny 미적용. 실측 §8.1.

---

## 3. HMR (섹션 b)

### 3.1 프로토콜 (WebSocket) [실측 `SCR/app/exp-hmr.mjs` + 소스 `types/hmrPayload.d.ts`]
- 연결: `/@vite/client`가 `const wsToken = "…"`를 포함. 클라이언트는 `ws://host:port/?token=<token>` 로 서브프로토콜 **`"vite-hmr"`**로 접속(서버는 `vite-ping` 서브프로토콜도 허용 — 서버 기동 확인용 ping [소스 node.js:25886]); 토큰 불일치 거부(`legacy.skipWebSocketTokenCheck` 기본 `false`). 첫 메시지 `{"type":"connected"}`.
- Payload 타입 [소스 `HotPayload`]: `connected`, `ping`, `update`, `bundled-dev-update`, `full-reload`, `custom`, `error`, `prune`.

| type | 형태 | 실측 |
|---|---|---|
| `update` | `{updates:[{type:'js-update'\|'css-update', path, acceptedPath, timestamp, explicitImportRequired?, isWithinCircularImport?, firstInvalidatedBy?, invalidates?}]}` | `{"type":"update","updates":[{"type":"js-update","timestamp":…,"path":"/src/Counter.tsx","acceptedPath":"/src/Counter.tsx","explicitImportRequired":false,"isWithinCircularImport":false}]}` (Counter.tsx 수정) |
| `full-reload` | `{path?, triggeredBy?}` | `main.tsx`(경계 없음) 수정 → `{"type":"full-reload","triggeredBy":"<abs>","path":"*"}` + 서버 로그 `page reload src/main.tsx` |
| `custom` | `{event, data}` | 플러그인 `hotUpdate`에서 `this.environment.hot.send({type:'custom',event:'txt-changed',data})` → 그대로 수신 |
| `prune` | `{paths}` | (소스 확인) 더 이상 import되지 않는 모듈 정리 |
| `error` | `{err:{message,stack,id,frame,plugin,loc}}` | (소스) 오버레이 표시 |
- 클라이언트 처리 [소스 `client.mjs` `handleMessage`/`HMRClient.fetchUpdate`/`queueUpdate`]: `js-update`는 `queueUpdate`로 직렬화 → 먼저 `dispose` 콜백 실행(`data` 전달) → `import(path?t=timestamp)`로 새 모듈 fetch → accept 콜백 호출. `css-update`는 기존 `<link>`를 복제해 `?t=` 붙인 새 `<link>`를 삽입 후 load 시 구 `<link>` 제거. 클라이언트 이벤트: `vite:beforeUpdate`, `vite:afterUpdate`, `vite:beforeFullReload`, `vite:beforePrune`, `vite:error`, `vite:invalidate`, `vite:ws:connect/disconnect`. [소스 `types/customEvent.d.ts`]

### 3.2 `import.meta.hot` API [문서 S8] + 타입 [소스 `types/hot.d.ts`]
```ts
interface ViteHotContext {
  readonly data: any
  accept(): void                                     // self-accept
  accept(cb: (mod: ModuleNamespace | undefined) => void): void
  accept(dep: string, cb): void;  accept(deps: readonly string[], cb): void
  acceptExports(names: string | readonly string[], cb?): void   // partial accept (설치본 타입에 존재)
  dispose(cb: (data: any) => void): void
  prune(cb: (data: any) => void): void
  invalidate(message?: string): void
  on<T>(event, cb): void;  off<T>(event, cb): void;  send<T>(event, data?): void
}
```
- 반드시 `if (import.meta.hot) { … }`로 감싸 프로덕션에서 tree-shake. `import.meta.hot.accept(` 문자열은 **정적 분석 대상**이라 공백까지 정확해야 함. 모듈이 `accept`하면 **HMR boundary**. [문서 S8]
- Vite의 HMR은 원래 import된 모듈을 바꿔치기하지 않는다 — 경계 모듈이 재-export를 갱신할 책임(`let` 사용). [문서 S8]
- `hot.data`: `dispose`→새 모듈 사이 상태 전달. `invalidate()`: 경계가 업데이트를 처리할 수 없을 때 부모로 전파/풀 리로드. `acceptExports`+`importedBindings`: export 단위 수락(`experimental.hmrPartialAccept`, 기본 `false` [소스]).
- 커스텀 이벤트: 서버→클라 `server.ws.send`/`environment.hot.send`, 클라→서버 `import.meta.hot.send` + 서버 `environment.hot.on`. [문서 S9]

### 3.3 전파 알고리즘 [소스 `handleHMRUpdate` node.js:26729, `updateModules` :26867, `propagateUpdate` :26930]
```js
function propagateUpdate(node, traversedModules, boundaries, currentChain = [node]) {
  if (traversedModules.has(node)) return false;
  traversedModules.add(node);
  if (node.id && node.isSelfAccepting === void 0) return false;   // 분석 안 된 모듈 → 중단
  if (node.isSelfAccepting) { boundaries.push({boundary: node, acceptedVia: node, ...}); return false; }
  if (node.acceptedHmrExports) { boundaries.push(...) } else if (!node.importers.size) return true; // dead end → full reload
  for (const importer of node.importers) {
    if (importer.acceptedHmrDeps.has(node)) { boundaries.push({boundary: importer, acceptedVia: node}); continue; }
    ...
    if (!currentChain.includes(importer) && propagateUpdate(importer, ...)) return true;
  }
  return false;
}
```
1. 파일 변경(chokidar) → `handleHMRUpdate`: **설정 파일/`.env*`/ 클라이언트 디렉터리 변경이면 서버 재시작 또는 full-reload**(`isConfig`, `isConfigDependency`, `isEnv`). 아니면 환경별로 `hotUpdate` 훅을 순서대로(client 먼저) 호출. [소스]
2. 훅이 `modules`를 좁히거나 `[]`을 반환해 직접 처리 가능. 플러그인에 `hotUpdate`가 없고 구 `handleHotUpdate`만 있으면 호환 호출(+`future.removePluginHookHandleHotUpdate` 경고). [소스]
3. `updateModules` → 각 변경 모듈에서 `propagateUpdate`. **importer 쪽으로 거슬러 올라가며** ① self-accepting ② 부모의 `acceptedHmrDeps` ③ `acceptedHmrExports`+`importedBindings` 로 경계 탐색. importers가 없는 모듈에 도달(`return true`)하면 **dead end → `full-reload`**. 순환 import는 `isWithinCircularImport` 표시 → 클라이언트가 리로드.
4. 결과 경계들을 `update` payload로 브로드캐스트. [실측 Counter.tsx 수정 로그 `hmr update /src/Counter.tsx`]
- Full reload 케이스 요약: 경계 없이 루트 도달(`main.tsx` [실측]), `.html` 변경, 순환 import 내 경계, 새 의존성 발견 후 re-optimize [실측], 설정/`.env` 변경(서버 재시작), 클라이언트 `invalidate()`가 전파 후에도 못 받을 때.

### 3.4 plugin-react의 Fast Refresh (v6.3.1) [소스 `@vitejs/plugin-react/dist/index.js`] + [실측 Counter.tsx 변환 결과]
- 구성 플러그인: `vite:react-babel`(`enforce:'pre'`, 이름은 유지되나 **Babel 아님** — `config()`에서 `oxc.jsx = {runtime:'automatic', importSource, refresh: command==='serve' && !opts.compiler}` 설정), `vite:react:refresh-wrapper`(`apply:'serve'`, client 환경만, `vite/internal`의 `reactRefreshWrapperPlugin`), `vite:react-refresh`(가상 모듈 `/@react-refresh` resolve/load + **`transformIndexHtml`로 preamble `<script type="module">` 주입** + `optimizeDeps.include`에 react deps 추가), `vite:react:config-post`(`NODE_ENV=production`/`build`/`server.hmr:false`면 `refresh:false`).
- preamble: `import { injectIntoGlobalHook } from "/@react-refresh"; injectIntoGlobalHook(window); window.$RefreshReg$ = () => {}; window.$RefreshSig$ = () => (type) => type;` [실측 HTML 응답].
- 컴포넌트 파일에는 `$RefreshReg$`/`$RefreshSig$` 등록 + `RefreshRuntime.registerExportsForReactRefresh` + `import.meta.hot.accept(...)`(경계 검증 후 `validateRefreshBoundaryAndEnqueueUpdate`, 실패 시 `import.meta.hot.invalidate()`)이 **Oxc 변환 단계에서 삽입**된다 [실측 `Counter.tsx` 응답].
- 즉 "컴포넌트만 export하는 파일 = 자동 경계, 그 외 export가 섞이면 invalidate → 부모 전파/리로드".
- bundled dev 모드에서는 preamble 주입을 건너뛰고 `viteReactRefreshBundledDevMode` 플러그인 사용 [소스].
- 옵션: `jsxImportSource`, `jsxRuntime: 'classic'|'automatic'`, `include/exclude`, `refreshInclude/refreshExclude`, `compiler`(React Compiler, `boolean | options`; peer `oxc-transform-react`/`babel-plugin-react-compiler` 선택) — 6.3.1 `index.d.ts`에서 확인.

### 3.5 `handleHotUpdate` → `hotUpdate` [문서 S9][문서 S14]
- `handleHotUpdate(ctx: {file, timestamp, modules, read, server})`: 구 API, 환경 구분 없음(client 기준). `hotUpdate({modules, timestamp, file, type, read})`: **환경별**로 호출(`this.environment`), `server.environments` 순서대로 직렬. 8.x에서 둘 다 존재, 구 훅은 future 경고 단계.
- **[실측]** `my-plugin.ts`의 `hotUpdate`가 `.txt` 변경을 가로채 `return []` + `this.environment.hot.send({type:'custom', …})` → 클라이언트가 custom 이벤트만 수신, 모듈 교체 없음.

---

## 4. 플러그인 시스템 (섹션 b)

### 4.1 구조
- 개발 중 **plugin container**가 Rolldown(Rollup 호환) 훅을 직접 흉내 낸다: 서버 시작 시 `options`·`buildStart`, **모듈 요청마다** `resolveId`·`load`·`transform`, 종료 시 `buildEnd`·`closeBundle`. `moduleParsed`와 output 생성 훅(`renderChunk` 등)은 dev에서 호출되지 않는다(전체 AST 파싱 회피). 모든 Rolldown 훅은 per-environment. [문서 S9]
- **Vite 전용 훅**: `config`, `configResolved`, `configureServer`, `configurePreviewServer`, `closeServer`, `transformIndexHtml`, `handleHotUpdate`/`hotUpdate`, `applyToEnvironment`, `buildApp`(앱 빌드 오케스트레이션), `resolveId`·`load`·`transform`의 `options.ssr`. [문서 S9][문서 S14]
- 가상 모듈 관례: 사용자-facing id `virtual:xxx` → resolveId에서 `\0` 접두 id로 변환(다른 플러그인이 건드리지 않게). 브라우저에는 `/@id/__x00__…`로 노출. [문서 S9]

### 4.2 순서 [문서 S9] + [소스 `resolvePlugins` node.js:34857]
Alias → **user `enforce:'pre'`** → Vite core(`vite:oxc`, `vite:json`, `vite:asset`, `vite:css`, `vite:resolve`…) → **user 일반** → Vite build 플러그인(`vite:define`, `vite:css-post`, `vite:build-html`, `vite:worker-import-meta-url`, `vite:asset-import-meta-url`, `vite:dynamic-import-vars`, `vite:import-glob`) → **user `enforce:'post'`** → Vite post(minify·manifest·reporter) → dev 전용 `vite:client-inject`, `vite:css-analysis`, **`vite:import-analysis`**. 훅 단위 순서는 `{order:'pre'|'post', handler}` 객체형으로 추가 조정(`getSortedPluginsByHook`). `apply: 'serve'|'build'|fn(config,{command})`로 조건부 적용.
- **[실측 훅 순서]** (`SCR/app/exp-hooks.mjs`, 첫 호출 기준) dev: `config → configResolved → options → configureServer → buildStart → transformIndexHtml → load → transform → (종료)closeBundle/buildEnd`; build: `config → configResolved → options → buildStart → load → transform → resolveId → moduleParsed → buildEnd → renderStart → renderChunk → augmentChunkHash → generateBundle → transformIndexHtml → writeBundle → closeBundle`. 핵심 관찰 2개: ① dev에서 일반 순서 사용자 플러그인의 `resolveId`는 `vite:resolve`가 이미 해결한 id에는 호출되지 않는다("first" 훅 의미론). ② **build에서 HTML은 `generateBundle` 시점에 build-html 플러그인이 처리**하므로 `transformIndexHtml`이 그 뒤에 나온다.

### 4.3 Hook filter와 Rolldown 호환 [문서 S9] + [소스 plugin-react]
- 훅 객체형 `{ filter: { id, code }, handler }` — Rust↔JS 호출 오버헤드를 줄이기 위해 **Rolldown이 filter를 Rust에서 선평가**. Rollup 4.38+/Vite 6.3+도 지원. 구버전 호환을 위해 handler 내부에서 중복 검사 권장. 유틸: `exactRegex`, `prefixRegex`, `makeIdFiltersToMatchWithQuery`(`vite`가 `rolldown/filter`에서 re-export), `withFilter`. [문서 S9][소스 node.js:23]
- plugin-react 실제 사용: `resolveId: { filter: { id: exactRegex('/@react-refresh') }, handler(id) {…} }`.
- Rolldown 전용 개념: **moduleType 힌트**(`load`/`transform`이 비-JS를 JS로 변환하면 `moduleType:'js'` 반환 필요 — `vite:oxc`가 그렇게 함), `transform.inject`(Vite 호환 아님), 번들 전용 플러그인은 `build.rolldownOptions.plugins`(= `enforce:'post'`+`apply:'build'`와 동일). [문서 S9][문서 S4]
- Rolldown/Rollup 플러그인 그대로 동작 조건: `moduleParsed` 미사용, Rolldown 전용 옵션 비의존, bundle-phase↔output-phase 강결합 없음. [문서 S9]
- 컨벤션: Rolldown 호환이면 `rolldown-plugin-` 접두, Vite 전용이면 `vite-plugin-` 접두 + `vite-plugin` 키워드. [문서 S9]

### 4.4 예제 플러그인 (실행함: `SCR/app/my-plugin.ts` — 아래는 실제 파일 전문, 28줄)
```ts
import type { Plugin } from 'vite'

const virtualId = 'virtual:build-info'
const resolvedId = '\0' + virtualId

export function buildInfo(): Plugin {
  return {
    name: 'build-info',
    enforce: 'pre',
    config: () => ({ define: { __APP_VERSION__: JSON.stringify('1.2.3') } }),
    resolveId(id) {
      if (id === virtualId) return resolvedId
    },
    load(id) {
      if (id === resolvedId)
        return `export const mode = ${JSON.stringify(this.environment.name)}`
    },
    transformIndexHtml: () => [
      { tag: 'meta', attrs: { name: 'built-by', content: 'v-r1' }, injectTo: 'head' },
    ],
    configureServer(server) {
      server.middlewares.use('/ping', (_req, res) => res.end('pong'))
    },
    hotUpdate({ file, modules }) {
      if (file.endsWith('.txt')) {
        this.environment.hot.send({ type: 'custom', event: 'txt-changed', data: { file } })
        return []
      }
    },
  }
}
```
**[실측]** dev: `/ping`→`pong`, `import { mode } from 'virtual:build-info'`가 `"client"`로 해석, HTML에 `<meta name="built-by">` 주입, `.txt` 수정 시 custom 이벤트. build: `<meta name="built-by" content="v-r1">`이 `dist/index.html`에 포함, 번들 내 `__APP_VERSION__`→`"1.2.3"` 정적 치환 [실측 `dist-def`].
- 설정 로더 경고 **[실측]**: `vite.config.ts`에서 확장자 없는 `import "./my-plugin"` 사용 시 `configLoader: 'native'` 관련 경고가 나올 수 있음 → `VITE_CONFIG_NATIVE_IGNORE_WARNING=true`로 억제. 기본 `--configLoader`는 `bundle`(설정을 Rolldown으로 번들). [실측 CLI help]

---

## 5. 빌드 (섹션 b)

### 5.1 파이프라인
`vite build` → `resolveConfig` → (`builder`가 설정되면 `createBuilder`, 아니면 client 환경만) → 환경마다 `buildEnvironment()` → **`rolldown(rolldownOptions)`** → `bundle.write(output)`. 기본 입력은 `index.html`(`rolldownOptions.input ?? 최상위 input ?? resolve('index.html')`), lib면 `lib.entry`, `--ssr <entry>`면 그 파일(SSR에서 html 입력은 에러). [소스 `resolveRolldownOptions` node.js:35470~]

Vite가 Rolldown에 넘기는 옵션 조립(발췌, node.js:35484~35530):
```js
const rolldownOptions = {
  preserveEntrySignatures: ssr ? "allow-extension" : libOptions ? "strict" : false,
  ...options.rolldownOptions,
  input, plugins,                                    // environment.plugins (Vite + 사용자)
  transform: { target: options.target === false ? void 0 : options.target,
               define: { ..., "process.env.NODE_ENV": "process.env.NODE_ENV" } },
  moduleTypes: { ...options.rolldownOptions.moduleTypes, ".css": "js" },
  experimental: { ..., viteMode: true, chunkImportMap: options.chunkImportMap ? {...baseUrl: base} : … }
}
// output 기본값
entryFileNames: ssr ? `[name].${jsExt}` : path.posix.join(options.assetsDir, `[name]-[hash].${jsExt}`),
chunkFileNames / assetFileNames: path.posix.join(options.assetsDir, `[name]-[hash].…`),
codeSplitting: output.codeSplitting ?? (umd|iife|webworker-단일입력 ? false : void 0),
generatedCode: { preset: "es2015" }, topLevelVar: true, exports: "auto",
minify: options.minify === "oxc" ? true : options.minify === false ? "dce-only" : false
```
- `viteMode: true` = Rolldown이 Vite 호환 동작(CSS를 JS 모듈 타입으로 처리 등)을 켜는 내부 플래그. `output.file`은 throw, `output.sourcemap` 직접 지정은 경고(→ `build.sourcemap` 사용). [소스]
- 사용자 `rolldownOptions.output.output`(구 중첩 형태)는 경고. 구 `build.rollupOptions`는 deprecated alias(§1.2).

### 5.2 `rolldownOptions` · 코드 스플리팅 (이름 확정)
- 옵션 경로: **`build.rolldownOptions`**(= `rollupOptions` 후속). Rolldown의 `OutputOptions` 중 **`codeSplitting`**이 현행 이름: `boolean | { minSize?, groups: [{name, test, …}] }`. `manualChunks`(함수형만)와 `advancedChunks`는 **둘 다 `@deprecated`** — `codeSplitting`과 같이 주면 앞의 둘은 무시. 객체형 `manualChunks`는 미지원. [소스 `rolldown/dist/shared/define-config-*.d.mts` L808-914]
```ts
// SCR/app/vite.config.split.ts (실행함)
build: { outDir: 'dist-split', rolldownOptions: { output: {
  codeSplitting: { groups: [{ name: 'vendor', test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ }] } } } }
```
- **[실측]** 같은 앱 3가지 빌드 (`SCR/app`, 22 modules transformed):

| 설정 | 산출물 (minified, gzip) | 빌드 시간(로그) |
|---|---|---|
| 기본 | `index-*.js` 220.96 kB (69.13) + `lazy-*.js` 0.05 kB + `index-*.css` 0.07 kB | 1.40 s(첫 빌드) / 256–601 ms(이후 5회) |
| `output.codeSplitting.groups[vendor]` | `index-CxSYtHW4.js` 3.29 kB (1.58) + **`vendor-DS1AYi9h.js` 217.82 kB (67.87)** | 268 ms |
| `rollupOptions.output.manualChunks: id => id.includes('node_modules') ? 'vendor' : undefined` | **위와 바이트·해시까지 동일** (`vendor-DS1AYi9h.js`) — 경고 없이 동작 | 325 ms |
→ 함수형 `manualChunks`는 내부적으로 `codeSplitting.groups[{name(id){…}}]`로 변환됨(타입 주석에도 명시)을 해시 동일성으로 재확인. `build.rollupOptions` alias도 여전히 먹힌다.
- `codeSplitting: false` = 모든 동적 import 인라인(= 구 `inlineDynamicImports`). UMD/IIFE 포맷 기본값. [소스 위 발췌]

### 5.3 preload · CSS code split · 해시
- 빌드 HTML [실측]: `<script type="module" crossorigin src="/assets/index-….js">` + `<link rel="stylesheet" crossorigin href="/assets/index-….css">`; vendor를 분리하면 `<link rel="modulepreload" crossorigin href="/assets/vendor-DS1AYi9h.js">`가 자동 추가.
- 번들에 `// \0vite/modulepreload-polyfill.js`(`relList.supports('modulepreload')` 체크)가 포함됨 [실측 `dist-nomin`]. `build.modulePreload` 기본 `true`(`{polyfill:true}`) [소스].
- 동적 import는 preload 헬퍼로 재작성되어 공통 chunk를 **병렬 fetch**(Entry→(A+C)). 비동기 chunk의 CSS는 별도 파일로 분리, chunk 로드 시 `<link>` 삽입 (`build.cssCodeSplit` 기본 `true`). [문서 S3 "Build Optimizations"]
- `build.chunkImportMap`(8.1+, experimental): import map으로 chunk 해시 연쇄 무효화 차단. [문서 S3]

### 5.4 minify · target
- `build.minify`: 기본 `'oxc'`(client), SSR은 `false`; `'terser'`는 `terser` 설치 필요(optional peer); `false` → Rolldown `"dce-only"`. lib `es` 포맷은 `{compress:true, mangle:true, codegen:false}`(공백 보존으로 tree-shake 친화). [소스 발췌 + defaults]
- Oxc minifier 벤더 주장: terser 대비 30–90× 빠르고 압축률 0.5–2 % 열세 [문서 S25] — **본 조사에서 terser와 비교 측정은 하지 않음**.
- `build.cssMinify` 기본 `'lightningcss'`(`'esbuild'`는 esbuild 설치 시) [소스 defaults; §2.6 실측: 빌드 CSS에서 `rebeccapurple`→`#639`].
- `build.target` 기본 `'baseline-widely-available'` = `['chrome111','edge111','firefox114','safari16.4','ios16.4']`; `false`면 변환 타겟 없음. 같은 키워드지만 **major마다 기준일이 바뀐다**("Baseline Widely Available as of 2026-01-01"). [소스 defaults][문서 S6][문서 S25]
- 빌드 산출 구조 [실측]: `dist/index.html`(0.28 kB), `dist/assets/{index,lazy}-<hash>.{js,css}`, `public/*`는 `dist/`로 복사. 작은 에셋(<`assetsInlineLimit`=4096 B)은 data URI 인라인.

### 5.5 lib · ssr · manifest · base · legacy · worker · preview
| 항목 | 동작/근거 |
|---|---|
| `build.lib` | `{entry, name, formats, fileName}`. `formats` 기본 `['es','umd']`(엔트리 여러 개면 `['es','cjs']`), `lib.entry`/최상위 input 없으면 throw, `preserveEntrySignatures:'strict'`. 확장자는 package `type`에 따라 `.js/.mjs/.cjs`. [소스 `resolveRolldownOptions`, `resolveLibFilename`] |
| `build.ssr` / `--ssr [entry]` | 파일명 `[name].js`(해시 없음), 의존성 external, minify 기본 off. **[실측]** `SCR/ssr/dist/server/entry-server.js` 0.53 kB, 비최소화, `import … from "react-dom/server"` 유지, `import('./dist/server/entry-server.js')`로 실행 성공 |
| `build.manifest` | `true` 또는 파일명. **[실측]** `dist/.vite/manifest.json` — 항목 키 `file, name, src, isEntry, dynamicImports, css`; `--sourcemap`은 `.map` 생성 |
| `build.ssrManifest` | `.vite/ssr-manifest.json`(client 빌드에서 module id→파일 매핑, preload 힌트용). [문서 S7] 플래그 존재 [실측 CLI help], 산출물은 미실행 → 내용 **[미검증]** |
| `base` | `'/'`(기본), `'./'`·`''`(빌드에서 상대경로, dev/SSR 빌드에서는 `'/'`로 취급 [소스 resolveConfig node.js:38812]), 절대 URL. 세밀한 제어는 `experimental.renderBuiltUrl` |
| `@vitejs/plugin-legacy` | 최신 8.2.5 [실측 npm]. nomodule legacy chunk + 폴리필을 `import.meta`/native ESM 미지원 브라우저용으로 조건 로드 [문서 S6]. **본 조사에서 실행 안 함 → 8.x 동작 [미검증]** |
| Worker | `new Worker(new URL('./w.ts', import.meta.url), {type:'module'})`, `?worker`/`?sharedworker`. dev 변환 결과 `…/src/w.ts?worker_file&type=module` [실측 globs.ts]. `worker.format` 기본 `'iife'`. 빌드 산출 확인은 **[미검증]**(미실행) |
| `vite preview` | `build.outDir`를 정적 서빙. 기본 포트 4173. **[실측]** `/`·`/robots.txt` 200, 존재하지 않는 `/nope/route`도 `200 text/html`(SPA fallback), 에셋 응답 `Cache-Control: no-cache`(immutable 아님). "로컬 확인용이며 프로덕션 서버가 아님" [문서 S44] |
| 에러 | 8.x `build()`는 플러그인이 던진 원본 에러 대신 Rolldown **`BundleError`**를 throw [문서 S4] |

### 5.6 실측: 작은 빌드 (벤더 수치와 분리)
- 환경: 위 헤더. 앱: React 19.3.1 `createRoot` + `Counter`(useState) + CSS Module + 동적 import 1개 + svg/txt 에셋, **22 modules**.
- `npx vite build`: 로그 `✓ 22 modules transformed … ✓ built in 1.40s`; 이후 반복 5회 256–601 ms(로그의 "built in" 값; Node 기동·설정 번들 시간은 불포함). 번들 220.96 kB / gzip 69.13 kB (대부분 react-dom).
- SSR 앱(`builder:{}`): client 1.57 s(218.87 kB, `dist/client/assets/index-CzDk1ezH.js`), ssr 168 ms(`dist/server/entry-server.js`).
- ⚠ 단일 소형 앱·2 vCPU 공유 VM·반복 편차 큼(256–601 ms). **다른 도구와 비교한 수치가 아니며 일반화 금지.**
- dev 시작 [실측 `exp-startup.mjs`, 5회, 모듈 11개]: `createServer` 289–1399 ms, `listen` 153–577 ms, 첫 `/` 227–841 ms, 첫 `/src/main.tsx` 467–1606 ms(첫 변환+의존성 처리), 같은 모듈 재요청 22–150 ms(캐시·304 경로). `.vite` 삭제 후 첫 실행은 이 범위 안에 들어와 소형 앱에서는 캐시 유무 차이가 노이즈에 묻힘.

---

## 6. Environment API (섹션 b)

### 6.1 상태 [문서 S10][문서 S34]
- 6.0에서 experimental 도입. 현재 문서 배너: **"Release Candidate"** — major 사이 API 안정성은 유지하되 [일부 API는 여전히 experimental]. 즉 "stable"이라 부르면 안 된다. 최상위 `ssr` 옵션은 Environment API가 안정화되면 deprecated 예정. [문서 S10]
- 핵심 변화: "client / ssr 2종" 모델 → `environments: { client, ssr, …custom }`. 환경마다 자체 `resolve.conditions`, `optimizeDeps`, 플러그인 셋, 모듈 그래프, `consumer`('client'|'server'), 빌드 옵션.

### 6.2 설정과 인스턴스 [실측 `SCR/ssr`]
```ts
// SCR/ssr/vite.config.ts (실행함)
export default defineConfig({
  plugins: [react()], appType: 'custom',
  environments: {
    client: { build: { outDir: 'dist/client', rolldownOptions: { input: 'index.html' } } },
    ssr:    { build: { outDir: 'dist/server', rolldownOptions: { input: 'src/entry-server.tsx' } } },
  },
  builder: {},
})
```
- `createServer()` 후 `server.environments.client` = 일반 `DevEnvironment`, `server.environments.ssr` = **`RunnableDevEnvironment`**(`isRunnableDevEnvironment(env)===true`) — `env.runner` 보유. [실측]
- **[실측]** ssr 환경 설정: `consumer='server'`, `resolve.conditions=['module','node','development|production']`, `externalConditions=['node','module-sync']`, `noExternal=[]`, `external=[]`, `optimizeDeps.noDiscovery=true`; 플러그인 수 ssr 26 vs client 32(HMR/CSS-post/client-inject 등 제외).
- 환경 통신 3단계 [문서 S11]: `RunnableDevEnvironment`(같은 런타임에서 `runner.import`), `FetchableDevEnvironment`(`dispatchFetch(Request)`, workerd 등 — `createFetchableDevEnvironment`), raw `DevEnvironment`(커스텀 transport).
- 공개 API(설치본 `index.d.ts`/`module-runner`) [소스]: `DevEnvironment`, `BuildEnvironment`, `createRunnableDevEnvironment`, `createFetchableDevEnvironment`, `isRunnableDevEnvironment`, `isFetchableDevEnvironment`, `createServerModuleRunner`, `createServerHotChannel`, `createBuilder`, `perEnvironmentPlugin`, `perEnvironmentState`, `fetchModule`(@experimental), `moduleRunnerTransform`, `isFileServingAllowed`/`isFileLoadingAllowed`, `withFilter`, `esmExternalRequirePlugin`, `transformWithOxc`, `loadEnv`, `mergeConfig`, `defaultAllowedOrigins`, `rolldownVersion`. `vite/module-runner` 엔트리: `ModuleRunner`, `ESModulesEvaluator`, `EvaluatedModules`, `createWebSocketModuleRunnerTransport`.
- `runnerImport<T>(moduleId, inlineConfig?) → Promise<{module, dependencies}>` — **`@experimental`**, 서버를 만들지 않고 모듈 하나를 Vite 파이프라인으로 로드(설정 파일 로딩과 같은 메커니즘). [소스 index.d.ts]

### 6.3 `ssrLoadModule` 상태 (정확히)
- 8.4.4 타입에서 `server.ssrLoadModule`은 **`@deprecated` 태그가 없다**. 그러나 `future.removeSsrLoadModule` 플래그(기본 undefined)로 "Environment Runner로 대체" 예정, 같은 패턴이 `server.moduleGraph`, `server.hot`, `server.transformRequest`, `server.pluginContainer`, `server.warmupRequest`, `server.reloadModule`에도 있다. [소스 index.d.ts `future` L3686]
- 공식 SSR 가이드(main)의 예제는 **여전히 `vite.ssrLoadModule('/src/entry-server.js')`** 를 사용 [문서 S7]. 반면 프레임워크용 가이드는 `environment.runner.import(...)` 를 정식 경로로 제시 [문서 S11]. → "ssrLoadModule 제거됨"이라고 쓰면 오류; "대체 예정(future flag), 문서도 혼재".
- ModuleRunner [문서 S12][소스 `createServerModuleRunner` node.js:15906]: Vite가 변환한 코드를 `ModuleEvaluator`(기본 `ESModulesEvaluator`)가 `new AsyncFunction`으로 실행, 모듈 캐시는 `EvaluatedModules`. 서버 엔트리에 `if (import.meta.hot) import.meta.hot.accept()`를 두면 서버 전체 그래프 무효화 대신 부분 갱신 [실측: 경계 설정 상태로 동작, `entry-server.tsx` 마지막 줄].

### 6.4 빌드: `builder` / `vite build --app`
- `builder`를 설정(빈 객체 `{}` 가능)하면 `vite build`가 **모든 환경을 빌드**(기본 직렬, `environments` 선언 순서). `--app` = `builder: {}`. 향후 major에서 기본 예정. 병렬/순서는 `builder.buildApp(builder)`로 제어, `createBuilder`로 프로그램 호출, `environment.manifest` 접근. [문서 S11] `builder` 기본값 `{sharedConfigBuild:false, sharedPlugins:false}` [소스].
- **[실측]** `builder: {}` 로 `npx vite build` → client(`dist/client`) + ssr(`dist/server`) 순차 빌드 성공(§5.5).

### 6.5 프레임워크의 사용 방식
- 프레임워크 = "Vite 위의 오케스트레이터": 환경 정의(client/ssr/edge), 환경별 `hotUpdate` 로 SSR 전용 모듈 갱신을 client 리로드로 연결(§7 예제), `runner.import`로 서버 엔트리 로드, `builder.buildApp`로 빌드 순서 제어. [문서 S11][문서 S7]
- 실제 프레임워크가 어떤 API를 쓰는지(React Router/SvelteKit/Nuxt/Astro 등 개별 구현)는 본 조사에서 소스 미확인 → **[미검증]**. 문서가 Nuxt/SvelteKit/Astro/React Router 등이 빌드 레이어로 Vite를 채택한다고만 서술. [문서 S1]

---

## 7. SSR 메커니즘 (섹션 b)

### 7.1 구조 [문서 S7]
- 파일: `index.html`(`<!--ssr-outlet-->`) · `src/entry-client.*`(hydrate) · `src/entry-server.*`(`render(url)` export). Vite는 **라우팅·데이터 로딩·스트리밍 전략을 제공하지 않는다** — 직접 구성하거나 프레임워크 사용.
- 개발: Vite를 **middlewareMode**로 띄워 자신의 서버(express/Hono/srvx/Node http)에 `app.use(vite.middlewares)`로 끼운다. `appType:'custom'`으로 Vite의 HTML 서빙 비활성. 요청마다: ① `index.html` 읽기 ② **`vite.transformIndexHtml(url, html)`** (HMR 클라이언트·플러그인 주입, 8.x에서도 동일) ③ 서버 엔트리 로드 ④ `render` 결과를 outlet에 치환. [문서 S7]
- **[실측]** `SCR/ssr/server.mjs` (Node `http`, 실행함):
```js
const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom' })
const ssr = vite.environments.ssr                         // RunnableDevEnvironment
const server = http.createServer((req, res) => {
  vite.middlewares(req, res, async () => {
    let html = fs.readFileSync('index.html', 'utf-8')
    html = await vite.transformIndexHtml(req.url, html)
    const { render } = await ssr.runner.import('/src/entry-server.tsx')
    res.end(html.replace('<!--ssr-outlet-->', render(req.url)))
  })
})
```
  → `GET /books/1` 200 `text/html`, `renderToString` 결과가 outlet에 삽입되고 HMR client가 `<head>`에 주입됨. 로그 `(ssr) connected.` SSR 그래프는 `/src/entry-server.tsx`, `/src/App.tsx` 2개(의존성은 외부화).
- SSR 전용 모듈 갱신: 기본적으로 **SSR-only 모듈 변경은 브라우저를 리로드하지 않는다**. 가이드는 `hotUpdate: {order:'post', handler}` 플러그인으로 client 그래프에 없는 모듈이면 `server.environments.client.hot.send({type:'full-reload'})` 하는 예를 제시. [문서 S7]

### 7.2 externals / target / conditions
- 기본: **의존성은 SSR 변환 시스템에서 externalize**(dev/build 모두 빠름) — **[실측]** `react-dom/server`가 그래프에 변환 모듈로 없음. 변환이 필요한 패키지(Vite 기능 사용·ESM 미지원)는 `ssr.noExternal`, 링크(workspace) 패키지는 기본적으로 externalize 안 됨(HMR 이점), 강제 외부화는 `ssr.external`. `ssr.noExternal: true` = 전부 번들(+Node 내장 import 시 에러) → webworker/edge용. [문서 S7][문서 S27]
- `ssr.target`: `'node'`(기본) | `'webworker'`(패키지 엔트리 해석 규칙 상이; 단일 입력이면 `codeSplitting:false` 자동 [소스 발췌]). `ssr.resolve.conditions/externalConditions/mainFields`. [문서 S27]
- SSR 인식 플러그인: `resolveId/load/transform`의 세 번째 인자 `options.ssr`. (Environment API 이후엔 `this.environment.config.consumer`) [문서 S7][문서 S14]
- Preload directive: `vite build --ssrManifest` → `dist/client/.vite/ssr-manifest.json`; 렌더 중 사용된 모듈 id를 수집해 매니페스트로 `<link rel=modulepreload>`를 생성(Vue 플러그인은 자동 수집, 그 외는 프레임워크 책임). [문서 S7] SSG/pre-render는 같은 `render`를 빌드 후 스크립트로 호출. [문서 S7]

### 7.3 프로덕션 SSR [문서 S7] + [실측 §5.5]
1. `vite build --outDir dist/client` (client) 2. `vite build --outDir dist/server --ssr src/entry-server.js` (SSR). `builder: {}`면 한 번에.
3. 서버 코드: 템플릿은 `dist/client/index.html`(해시된 에셋 링크 포함)을 읽고, `ssrLoadModule` 대신 `import('./dist/server/entry-server.js')`, Vite dev 서버 생성은 dev 분기로 격리, `dist/client`는 정적 파일 미들웨어(사용자 선택)로 서빙.
- Hono/srvx 구체 예제는 가이드 본문이 아니라 별도 예제 저장소 링크 → 본 조사에서 미확인 **[미검증]**; 위 Node `http` 실측이 프레임워크 중립 증거.
- `vite dev`/`vite preview` CLI도 SSR 앱에서 `configureServer`/`configurePreviewServer`로 미들웨어를 붙여 사용 가능. [문서 S7]

---

## 8. 보안 · 운영 (섹션 b/d)

### 8.1 `server.fs` · `allowedHosts` · CORS — **[실측 `SCR/app/exp-sec.mjs`, `exp-sec2.mjs`]**
기본값 [소스 `_serverConfigDefaults`]: `port 5173`, `strictPort false`, `host 'localhost'`, `allowedHosts []`, `cors {origin: defaultAllowedOrigins}`(localhost/127.0.0.1/::1), `fs.strict true`, `fs.deny ['.env','.env.*','*.{crt,pem,key,p12,pfx,cer,der}','.npmrc','.yarnrc.yml','**/.git/**']`, `preTransformRequests true`, `middlewareMode false`, `warmup {clientFiles:[], ssrFiles:[]}`.

아래 요청은 모두 `127.0.0.1`에 직접 보냈고, "Host/Origin/raw" 행의 대상 경로는 `GET /src/main.tsx`(extended 열은 **그 서버에서 첫 요청**이라 아직 도달 이력 없음)이다.

| 요청 | 기본 설정 | `fs:{strict:'extended', allow:[]}` | `allowedHosts:['evil.example']` |
|---|---|---|---|
| `GET /@fs/<root 밖 파일>?raw` | **403 Restricted** | 403 | 403 |
| `GET /.env`, `/@fs/<root>/.env?raw` | **403** (deny 목록) | 403 | 403 |
| `Host: evil.example` | **403** "Blocked request. This host ("evil.example") is not allowed" | 403 | **200** (허용 목록에 추가됨) |
| `Host: localhost:<port>` | 200 | **403** | 200 |
| `Origin: https://evil.example` | 200 (ACAO 헤더 없음) | 403 | 200 |
| `Origin: http://localhost:3000` | 200 + `access-control-allow-origin: http://localhost:3000` | 403 (+ACAO) | 200 + ACAO |
| `GET /src/main.tsx?raw` (root 안) | 200 | **403** | 200 |
- `'extended'` + `allow: []` 에서는 root 안 소스도 allow-list에 없으면 막힌다. **[실측 순서 효과]** `exp-sec2.mjs`: `/src/Counter.tsx` 최초 요청 **403**, `/`(HTML)과 `/src/main.tsx` 요청 후엔 **200**, 어디서도 import되지 않는 `/src/orphan.ts`는 **403** → allow-list는 "HTML 진입점에서 import 그래프로 도달한 모듈"로 동적으로 확장됨(문서의 "plugins가 로드한 모듈 포함 검사 + `addSafeModule`" 설명과 일치) — 정확한 알고리즘은 소스 미정독 → 설명은 **[추정]**, 관측 결과는 [실측].
- 목적: 개발 서버가 `localhost`에서만 의미 있는 서비스인데 **임의 웹 페이지(DNS rebinding·크로스 오리진)가 소스·비밀을 읽는 것**을 차단. `allowedHosts: true`/`cors: true`는 위험(DNS rebinding) — 보안 권고 GHSA-vg6x-rcgg-rjx6는 `server.allowedHosts` 문서가 직접 인용 [문서 S24]; 권고문 원문은 미열람 **[미검증]**. 환경변수 `__VITE_ADDITIONAL_SERVER_ALLOWED_HOSTS`로 호스트 추가 가능(소스 확인).
- `server.host`: 기본 `localhost`; `--host`/`0.0.0.0`으로 네트워크 노출 시 `allowedHosts` 검사 대상. 호스트 검사 미들웨어는 `allowedHosts !== true && !server.https`일 때만 등록된다 [소스 node.js:26374; preview는 :36597].
- **Host 검사 규칙** [소스 `isHostAllowedInternal` node.js:17231]: `file:`/`*-extension:` 프로토콜 허용, **IPv4/IPv6 리터럴 Host는 항상 허용**, `localhost`·`*.localhost` 허용, 그 외는 `allowedHosts` 정확 일치 또는 앞이 `.`인 항목(`.example.com` → 서브도메인 전체). 형식 불량 Host는 403. 위 실측에서 `curl 127.0.0.1`이 통과한 이유이며, DNS rebinding(이름 Host)만 막는 설계다.
- 8.4 블로그: allow-list 방식(`strict:'extended'` + `allow:[]`)은 "엔트리포인트에서 (전이적으로) 참조된 파일만 허용"하며 **다음 major에서 기본값으로 전환 예정** [문서 S31]. 위 [실측]과 일치.
- 기타: WebSocket 토큰 검사(`legacy.skipWebSocketTokenCheck: false`), 설정/`.env*` 변경 시 서버 재시작, `server.forwardConsole`(8.0, 브라우저 console→터미널) [문서 S29].

### 8.2 CLI (설치본 `vite --help` 실측)
| 명령 | 비고 |
|---|---|
| `vite` / `vite dev` / `vite serve` | 플래그: `--host --port --open --cors --strictPort --force --experimentalBundle -c/--config --base -l/--logLevel --clearScreen --configLoader -d/--debug -f/--filter -m/--mode --bypass-lock --profile` |
| `vite build` | `--target --outDir --assetsDir --assetsInlineLimit --ssr [entry] --sourcemap --minify --manifest --ssrManifest --emptyOutDir -w/--watch --app` |
| `vite preview` | `--host --port --strictPort --open --outDir` 등. 기본 포트 4173 |
| `vite optimize` | **deprecated** — "pre-bundle 과정이 자동 실행" |
- `--force`: dep 캐시 무시 후 재번들, `--mode`: `.env.[mode]` 선택(기본 dev=`development`, build=`production`), `--base`: 공개 base, `--debug [feat]`: `DEBUG=vite:*` 로그(예: `vite:hmr`, `vite:transform`).
- Node: `^20.19.0 || >=22.12.0` (§1.5). `vite`/`build`/`preview`는 `cacheDir/lock`에 프로세스 락을 만들고, 같은 프로젝트에서 다른 프로세스가 돌면 `Pass --bypass-lock to bypass this check.` 에러 → `--bypass-lock`으로 우회 [문서 S18][문서 S31: 8.4 "Duplicate CLI Process Detection"][소스 cli.js:751].
- 서버 재시작 시 `vite.middlewares` 레퍼런스 유지 [문서 S7].

---

## 9. 설정 레퍼런스: 핵심 옵션 (기본값은 소스 확인)

기본값 출처: `node.js` — `_serverConfigDefaults`, `_buildEnvironmentOptionsDefaults`(≈35380), `configDefaults`(≈38411), `resolveConfig`(≈38659) + 공식 config 페이지 [문서 S22–S28].

| # | 옵션 | 기본값 | 메모 |
|---|---|---|---|
| 1 | `root` | `process.cwd()` | `index.html` 위치 |
| 2 | `base` | `'/'` | `''`·`'./'`는 빌드에서 상대 경로 |
| 3 | `mode` | serve=`development`, build=`production` | `--mode` |
| 4 | `plugins` | `[]` | 플러그인 배열(중첩·falsy·Promise 허용) |
| 5 | `publicDir` | `'public'` | `false`로 비활성 |
| 6 | `cacheDir` | `<pkg>/node_modules/.vite` | [소스 node.js:38821] |
| 7 | `define` | `{}` | dev=전역 주입, build=정적 치환 (§2.8) |
| 8 | `envDir` / `envPrefix` | `root` / `'VITE_'` | `''` 금지 |
| 9 | `appType` | `'spa'` | `'mpa'`·`'custom'` |
| 10 | `resolve.alias` | `[]` | |
| 11 | `resolve.conditions` | client `['module','browser','development\|production']`, server `['module','node','development\|production']` | `externalConditions ['node','module-sync']` |
| 12 | `resolve.extensions` | `['.mjs','.js','.mts','.ts','.jsx','.tsx','.json']` | |
| 13 | `resolve.dedupe` | `[]` | `preserveSymlinks false` |
| 14 | `resolve.tsconfigPaths` | `false` | 8.0 신규 |
| 15 | `oxc` | `{ jsx: { development: !isProduction } }` (+ plugin 설정) | `false`로 변환 비활성; 구 `esbuild`는 변환·deprecated [소스 :38917] |
| 16 | `css.transformer` | `'postcss'` | `'lightningcss'` 옵트인 |
| 17 | `css.devSourcemap` | `false` | `preprocessorMaxWorkers true` |
| 18 | `json` | `{namedExports:true, stringify:'auto'}` | |
| 19 | `logLevel` / `clearScreen` | `'info'` / `true` | |
| 20 | `server.port` / `strictPort` / `host` | `5173` / `false` / `'localhost'` | |
| 21 | `server.proxy` | `undefined` | http-proxy 옵션 |
| 22 | `server.cors` | `{origin: defaultAllowedOrigins}` | `true`는 위험 |
| 23 | `server.allowedHosts` | `[]` | `true` 위험 |
| 24 | `server.fs` | `{strict:true, allow:[workspace root], deny:[…]}` | 8.4 `'extended'` |
| 25 | `server.hmr` | 활성 | `false`면 plugin-react도 refresh off |
| 26 | `server.warmup` | `{clientFiles:[], ssrFiles:[]}` | 미리 변환 |
| 27 | `optimizeDeps.include/exclude/entries` | `[]/[]/자동` | `holdUntilCrawlEnd true`, `force false` |
| 28 | `build.target` | `'baseline-widely-available'` | chrome111/edge111/firefox114/safari16.4/ios16.4 |
| 29 | `build.outDir` / `assetsDir` | `'dist'` / `'assets'` | `emptyOutDir null`(root 안이면 비움) |
| 30 | `build.assetsInlineLimit` | `4096` | |
| 31 | `build.minify` / `cssMinify` | `'oxc'`(SSR `false`) / `'lightningcss'` | |
| 32 | `build.sourcemap` | `false` | |
| 33 | `build.rolldownOptions` | `{}` | `rollupOptions`는 deprecated alias, `output.codeSplitting` |
| 34 | `build.cssCodeSplit` | `true` | |
| 35 | `build.modulePreload` | `true` (`{polyfill:true}`) | `chunkImportMap false` |
| 36 | `build.manifest` / `ssrManifest` | `false` / `false` | |
| 37 | `build.lib` | `false` | `formats ['es','umd']` |
| 38 | `build.chunkSizeWarningLimit` / `reportCompressedSize` | `500` / `true` | |
| 39 | `ssr` | `{target:'node', optimizeDeps:{}}` | `noExternal/external` |
| 40 | `environments` / `builder` | `{}` / (`sharedConfigBuild:false, sharedPlugins:false`) | §6 |
| 41 | `worker.format` | `'iife'` | `worker.plugins`, `worker.rolldownOptions` |
| 42 | `preview.port` | `4173` | |
| 43 | `experimental` | `{importGlobRestoreExtension:false, renderBuiltUrl, hmrPartialAccept:false, bundledDev:false}` | |
| 44 | `future` | 모두 undefined | `removeSsrLoadModule`, `removeServerModuleGraph`, … |
- 설정 파일 탐색: `vite.config.{js,mjs,ts,cjs,mts,cts}`; 로더 `--configLoader bundle|runner|native`(기본 `bundle`).
- `build.write true`, `copyPublicDir true`, `license false`, `ssrEmitAssets false`. [소스 defaults]

---

## 10. "Vite가 하지 않는 것" (섹션 d의 Vite 컬럼용)
각 항목은 **Vite 자체 범위 밖**이라는 뜻이며 플러그인·프레임워크·외부 서비스로 보완한다. 근거는 철학/가이드 [문서 S21][문서 S1][문서 S7][문서 S20] + 본 실측(§7 SSR 예제는 `render(url)`만 있고 라우터가 없음).
| 영역 | Vite의 범위 | 보완 수단(예, 일반 지식 [추정]) |
|---|---|---|
| 라우팅 | **없음**(파일 라우팅·라우터 없음). dev의 `htmlFallbackMiddleware`가 SPA 폴백만 제공 [소스 체인] | React Router, TanStack Router 등 |
| SSR 프레임워크 | primitive(`middlewareMode`, `runner.import`, `transformIndexHtml`, 환경 API)만. 서버 구조·스트리밍·hydration 전략 없음 [문서 S7] | React Router 프레임워크 모드, TanStack Start 등 |
| 데이터 레이어 | **없음**(fetch/캐싱/mutation 규약 없음) | TanStack Query, SWR |
| 서버 캐시 / ISR | 없음. 정적 산출물 + (SSR 시) 사용자가 만든 서버 | CDN, 자체 구현 |
| 이미지 최적화 | 없음. 에셋 해시·인라인만(`assetsInlineLimit`) [문서 S17] | 플러그인/CDN 변환 |
| API Routes / 서버 함수 | 없음. 단, `configureServer`·`server.proxy`로 dev 미들웨어는 가능 | 별도 백엔드 |
| 타입 체크 | **하지 않음**(transpile only) [문서 S3] | `tsc --noEmit`, vite-plugin-checker |
| 배포 타깃/어댑터 | 없음. `dist/` 정적 산출물만(`vite preview`는 프로덕션 서버 아님) [문서 static-deploy] | 호스팅/어댑터 |
| lint/format/test | 없음(별도 도구; VoidZero 쪽은 Oxlint/Oxfmt/Vitest/Vite+) [문서 S39][문서 S40] | |
| 폰트·메타데이터 API | 없음 | |
| (참고) 백엔드 통합 | `build.manifest`로 서버 템플릿에서 해시 에셋 연결하는 방식을 지원 [문서 S20] | |

---

## 11. 비교(섹션 d) Vite 컬럼 요약 — Next.js 16 대비 기술 관점
(Next 측 사실은 다른 리서처 담당. 아래는 **Vite 쪽만**.)
| 축 | Vite 8.4.x |
|---|---|
| 번들러 | Rolldown 1.5.x 단일(dev pre-bundle + build), 변환·minify = Oxc, CSS minify = Lightning CSS [소스] |
| dev 모델 | native ESM 요청 시 변환 + 의존성 pre-bundle; (experimental) bundled dev [실측 §1.3] |
| HMR | `import.meta.hot` + WS(`update/full-reload/custom/prune/error`), 경계=모듈 단위 [실측] |
| 서버 | 기본은 정적 SPA/MPA. SSR은 직접 구성(Environment API) [§6–7] |
| 설정 | `vite.config.ts` 단일, 플러그인 중심, Rollup/Rolldown 플러그인 호환 [문서 S9] |
| 라우팅/데이터/배포 | 내장 없음(§10) |
| 보안 기본값(dev) | `fs.strict`·`allowedHosts`·CORS localhost 한정 [실측 §8.1] |
| 요구 사항 | Node 20.19+/22.12+ [실측] |
- 도입 의사결정용 한 줄: "Vite = 빌드·dev 도구, Next.js = 프레임워크" — 이는 §10 근거에서 나온 요약이며 비교 결론의 최종 서술은 섹션 d 작성자 몫.

---

## 12. 한계 · 미검증 목록 · 타 에이전트 메모
**실행하지 않았거나 문서만 확인한 것 ([미검증])**: `server.proxy` 동작, `@vitejs/plugin-legacy` 8.x 산출물, worker **빌드** 산출물, `build.ssrManifest` JSON 내용, `?inline` CSS 실행, Hono/srvx 서빙 예제, `Vitest` 5.x 기능 상세(vitest.dev 미열람), Vite 1.x 출시 시점, 프레임워크별 Environment API 사용 코드, 보안 권고(GHSA) 원문.
**정확도 주의**
1. **최신 버전**: vite 8.4.4 / rolldown 1.5.1 / plugin-react 6.3.1 / lightningcss 1.33.0 / vitest 5.1.2 / vite-plus 1.11.1 (npm, 2026-12-20). **React 최신은 19.3.1**(브리프의 19.2와 다름) — 본 실측 앱은 19.3.1 사용.
2. `build.rollupOptions`는 **alias로 동작하지만 deprecated** → 코드 예제는 `rolldownOptions`로 쓸 것. 코드 스플리팅은 `output.codeSplitting`(manualChunks는 함수형만·deprecated).
3. `ssrLoadModule`은 제거되지 않았고 문서도 아직 사용 중 → "대체 예정"으로 서술. `vite optimize` CLI는 deprecated.
4. Environment API는 **Release Candidate**(stable 아님).
5. 다운로드: 블로그 6,500만(3월)/4,160만(8 단독, 6월) vs 레지스트리 3.23억(12월 1주) — 출처 병기 필수, CI·미러·transitive 포함이라 "사용자 수" 금지.
6. `server.fs.strict:'extended'`(8.4)는 **opt-in**, 기본은 `true`. 
7. dev `define`은 client에서 전역 주입(치환 아님), build는 정적 치환.

**실측 자산(재현용)**: `SCR/app/{exp-dev,exp-hmr,exp-hooks,exp-bundled,exp-sec,exp-sec2,exp-misc,exp-startup}.mjs`, `SCR/app/vite.config.{ts,split.ts,manual.ts}`, `SCR/app/my-plugin.ts`, `SCR/ssr/{server.mjs,vite.config.ts}`. 원시 출력: `SCR/app/exp-dev.out`, `exp-hmr.out`.
