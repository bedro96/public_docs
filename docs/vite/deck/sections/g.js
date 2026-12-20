// Section g: 치트시트·부록 (g01-g07). 모든 행은 설치된 vite 8.4.4 / next 16.4.6 에서 확인했다 (validation/g/*.mjs, run_all.sh).
// Facts re-checked 2026-12-20: `--help` 출력, vite/dist/node/chunks/node.js (resolveConfig 등), @next/env, vite.dev·nextjs.org 문서.
const L = require("../lib");
const { C, M, B } = L;
const SEC = "치트시트·부록";

// Blank boxes of each generated panel as [x0, y0, x1, y1] fractions (measure_boxes.py; g04 measured by fill colour because of the outer frame).
// g01 order: left column rows 1-3, then right column rows 1-3 (same as prompts/g.json boxes).
const GEO = {
  g01: [[0.046, 0.18, 0.398, 0.377], [0.046, 0.406, 0.398, 0.603], [0.046, 0.632, 0.398, 0.829], [0.601, 0.18, 0.953, 0.377], [0.602, 0.406, 0.953, 0.604], [0.602, 0.632, 0.953, 0.829]],
  g02: [[0.047, 0.137, 0.41, 0.441], [0.589, 0.137, 0.95, 0.441], [0.048, 0.558, 0.41, 0.862], [0.589, 0.558, 0.952, 0.862]],
  g03: [[0.045, 0.108, 0.487, 0.332], [0.512, 0.109, 0.954, 0.332], [0.045, 0.375, 0.954, 0.606], [0.045, 0.649, 0.954, 0.885]],
  g04: [[0.089, 0.067, 0.657, 0.259], [0.168, 0.29, 0.743, 0.482], [0.25, 0.514, 0.83, 0.705], [0.34, 0.737, 0.91, 0.928]],
  g05: [[0.168, 0.113, 0.873, 0.289], [0.168, 0.32, 0.873, 0.495], [0.168, 0.526, 0.873, 0.701], [0.168, 0.732, 0.873, 0.908]],
  g06: [[0.105, 0.119, 0.894, 0.327], [0.106, 0.401, 0.893, 0.61], [0.106, 0.685, 0.894, 0.893]],
  g07: [[0.071, 0.043, 0.928, 0.232], [0.071, 0.281, 0.928, 0.469], [0.071, 0.518, 0.928, 0.706], [0.071, 0.754, 0.928, 0.943]],
};
// Label in the upper part of box i; every box keeps its pictogram in the lower-right corner, so only the top (1 - b) of the box is used.
const on = (id, i, t, { tone = "light", b = 0.42, px = 0.012, py = 0.012, fs = 12 } = {}) => {
  const [x0, y0, x1, y1] = GEO[id][i];
  const w = x1 - x0, h = y1 - y0;
  return { x: x0 + px, y: y0 + py, w: w - 2 * px, h: h * (1 - b) - 2 * py, t, tone, fs };
};
const HI = (t, mono) => ({ t, b: true, c: C.clay, mono });
const ROW = 0.3;

module.exports = (pptx, state) => {
  // ---------------------------------------------------------------- g01 CLI
  {
    const s = L.base(pptx, state, {
      title: "CLI 치트시트: Vite ↔ Next.js", sub: "같은 작업을 하는 명령·플래그를 나란히",
      img: "g01_cli_cheatsheet", section: SEC,
      labels: [
        on("g01", 0, "next dev\n(Turbopack)"), on("g01", 1, "next build\n(.next/)"), on("g01", 2, "next start\n(Node 서버)"),
        on("g01", 3, "vite\n(dev 서버)"), on("g01", 4, "vite build\n(dist/)"), on("g01", 5, "preview\n(정적 확인)"),
      ],
      source: "출처: vite --help·vite.dev/guide/cli·static-deploy, next --help·nextjs.org/docs/app/api-reference/cli/next [문서] · validation/g/cli-help.mjs 10항목 PASS [실측] · 확인 2026-12-20",
      notes: "Next.js 와 Vite 의 CLI 를 같은 작업끼리 나란히 놓은 표입니다. 모든 플래그는 설치된 next 16.4.6 [실측] (npm latest 는 16.5.3) 과 vite 8.4.4 의 --help 출력과 대조했고, validation/g/cli-help.mjs 가 10개 항목을 자동으로 확인합니다. 가장 흔한 착각은 Next.js 에도 --mode, --base, --force 가 있다고 생각하는 것인데, Next.js 는 환경을 NODE_ENV 로 정하고 basePath 는 설정 파일에서만 바꿉니다. 16 에서는 next lint 명령이 없고 타입 생성은 next typegen 이 맡습니다. vite preview 는 빌드 결과를 로컬에서 확인하는 용도이며 공식 문서도 운영 서버로 쓰지 말라고 안내합니다. Vite 8.x 는 같은 프로젝트에서 두 번째 프로세스를 lock 으로 막고, --bypass-lock 으로 우회합니다.",
    });
    L.table(s, [
      ["작업", "Next.js 16.4.6", "Vite 8.4.4"],
      ["개발 서버", M("next dev  (= next)"), M("vite  (= dev | serve)")],
      ["프로덕션 빌드", M("next build"), M("vite build")],
      ["빌드 결과 실행", M("next start"), M("vite preview")],
      ["포트 (기본값)", M("-p 3000  (env PORT)"), M("--port 5173 (preview 4173)")],
      ["호스트 (기본값)", M("-H <host>  (0.0.0.0)"), M("--host [host]  (localhost)")],
      ["번들러 선택", M("--webpack | --turbopack"), M("--experimentalBundle")],
      ["모드·환경", "없음 (NODE_ENV 자동)", M("-m, --mode <mode>")],
      ["base 경로", "CLI 없음 (basePath 설정)", M("--base <path>")],
      ["최적화 캐시 무시", "플래그 없음 (.next 삭제)", M("--force")],
      ["디버그·프로파일", M("build -d | dev --inspect"), M("-d [feat] | --profile [name]")],
      ["타입 생성·검사", M("next typegen [--webpack]"), "없음 (tsc --noEmit 별도)"],
    ], { y: 1.45, colW: [1.7, 3.0, 3.15], fs: 12, rowH: ROW, headH: 0.34 });
    L.callout(s, "next 만 입력하면 next dev 와 같습니다. Next.js 에는 --mode, --base, --force 가 없고 16.4.6 에는 next lint 도 없습니다. vite preview 는 로컬 확인용이며 운영 서버가 아닙니다.", { y: 5.4, h: 0.95, tone: "vite", fs: 13, label: "실측" });
  }

  // ---------------------------------------------------------------- g02 config I
  {
    const s = L.base(pptx, state, {
      title: "vite.config.ts 옵션 기본값 (1/2)", sub: "공통·resolve·css·env 15개, 설치본에서 읽은 값",
      img: "g02_config_core", section: SEC,
      labels: [
        on("g02", 0, "공통\nroot·base·mode"), on("g02", 1, "resolve\nalias·dedupe"),
        on("g02", 2, "css·json\nmodules", { tone: "dark" }), on("g02", 3, "env\ndefine·envPrefix", { tone: "dark" }),
      ],
      source: "출처: validation/g/config-defaults.mjs (resolveConfig 32항목 PASS) [실측] · vite/dist/node/chunks/node.js configDefaults·resolveConfig [실측] · vite.dev/config/shared-options [문서] · 확인 2026-12-20",
      notes: "vite.config.ts 옵션 30개의 기본값을 두 장으로 나눈 첫 번째 표이며, 값은 문서를 옮긴 것이 아니라 설치된 vite 8.4.4 에서 resolveConfig 를 실제로 호출해 읽었습니다. resolve.tsconfigPaths 의 기본값은 false 입니다. 이 기본값에서 vite build 는 tsconfig 의 paths 별칭을 해석하지만 dev 서버는 해석하지 못해 실패하고, true 로 켜거나 resolve.alias 를 쓰면 둘 다 동작합니다. 변환은 esbuild 가 아니라 oxc 가 맡고, 예전 esbuild 옵션은 deprecated 로 oxc 옵션으로 변환됩니다. mode 는 CLI 가 serve 에는 development, build 에는 production 을 넣어 주지만 resolveConfig 를 직접 부르면 기본이 development 입니다. envPrefix 와 define 은 최상위가 아니라 environments.client 아래에 풀려 있습니다.",
    });
    L.table(s, [
      ["옵션", "기본값", "의미"],
      [M("root"), M("process.cwd()"), "프로젝트 루트"],
      [M("base"), M("'/'"), "공개 base 경로"],
      [M("mode"), M("development | production"), "dev | build 기본"],
      [M("plugins"), M("[]"), "플러그인 배열"],
      [M("publicDir"), M("'public'"), "정적 자산 폴더"],
      [M("cacheDir"), M("node_modules/.vite"), "pre-bundle 캐시"],
      [M("appType"), M("'spa'"), "spa·mpa·custom"],
      [M("envPrefix"), M("'VITE_'"), "노출 변수 접두사"],
      [M("define"), M("{}"), "전역 상수 치환"],
      [M("resolve.alias"), M("[]"), "경로 별칭"],
      [M("resolve.conditions"), M("['module','browser',…]"), "exports 조건"],
      [M("resolve.dedupe"), M("[]"), "중복 패키지 병합"],
      [HI("resolve.tsconfigPaths", true), HI("false", true), HI("dev 미해석 (build 는 됨)")],
      [M("css.transformer"), M("'postcss'"), "CSS 변환기"],
      [HI("oxc", true), HI("{ jsx: { development } }", true), HI("esbuild 대체 변환")],
    ], { y: 1.45, colW: [2.45, 2.8, 2.6], fs: 12, rowH: ROW, headH: 0.34 });
  }

  // ---------------------------------------------------------------- g03 config II
  {
    const s = L.base(pptx, state, {
      title: "vite.config.ts 옵션 기본값 (2/2)", sub: "server·build·optimizeDeps·ssr 15개",
      img: "g03_config_server_build", section: SEC,
      labels: [
        on("g03", 0, "server (dev)\nport·proxy·fs", { tone: "dark" }), on("g03", 1, "build (prod)\noutDir·target", { tone: "dark" }),
        on("g03", 2, "optimizeDeps\ninclude·exclude", { b: 0.45 }), on("g03", 3, "ssr·preview\nnoExternal·port", { tone: "dark", b: 0.45 }),
      ],
      source: "출처: validation/g/config-defaults.mjs, vite/dist/node/chunks/node.js resolveServerOptions·resolveBuildEnvironmentOptions [실측] · vite.dev/config/server-options·build-options [문서] · 확인 2026-12-20",
      notes: "두 번째 표는 server, build, optimizeDeps, ssr, environments 의 기본값이며, 모두 설치된 vite 8.4.4 에서 resolveConfig 로 읽었습니다. server.host 를 지정하지 않으면 localhost 에만 바인딩되고, allowedHosts 가 빈 배열이므로 다른 호스트 이름으로 접근하면 DNS rebinding 방어에 막힙니다. build.target 의 baseline-widely-available 은 chrome111, edge111, firefox114, safari16.4, ios16.4 로 풀리고, build.minify 는 클라이언트에서 oxc, SSR 빌드에서는 false 입니다. build.rolldownOptions 가 실제 옵션이며 rollupOptions 는 같은 객체를 가리키는 호환 별칭입니다. build.assetsInlineLimit 은 4096 바이트 미만 자산만 data URL 로 인라인하고(설치본의 content.length < limit 로 확인), 4096 바이트 이상은 별도 파일로 냅니다. ssr.noExternal 은 빈 배열이고 ssr.target 은 node 이며, environments 는 client 가 항상 있고 ssr 은 dev 서버와 --ssr 빌드에서 추가됩니다.",
    });
    L.table(s, [
      ["옵션", "기본값", "의미"],
      [M("server.host"), M("'localhost'"), "바인딩 호스트"],
      [M("server.port"), M("5173"), "사용 중이면 +1"],
      [M("server.proxy"), M("undefined"), "프록시 규칙"],
      [M("server.fs.strict"), M("true"), "허용 밖 파일 차단"],
      [M("server.allowedHosts"), M("[]"), "허용 Host 헤더"],
      [M("build.target"), M("'baseline-widely-available'"), "트랜스파일 타깃"],
      [M("build.outDir"), M("'dist'"), "출력 폴더"],
      [HI("build.minify", true), HI("client 'oxc', ssr false", true), HI("압축기 선택")],
      [M("build.sourcemap"), M("false"), "소스맵 출력"],
      [M("build.rolldownOptions"), M("{}"), "Rolldown 직접 설정"],
      [M("build.assetsInlineLimit"), M("4096"), "4096 B 미만 인라인"],
      [M("build.manifest"), M("false"), "manifest.json 출력"],
      [M("optimizeDeps.include"), M("[]"), "강제 pre-bundle"],
      [M("ssr.noExternal"), M("[]"), "SSR 번들에 포함"],
      [M("environments"), M("client (+ssr: dev·--ssr)"), "실행 환경 정의"],
    ], { y: 1.45, colW: [2.6, 3.05, 2.2], fs: 12, rowH: ROW, headH: 0.34 });
  }

  // ---------------------------------------------------------------- g04 plugin hooks
  {
    const s = L.base(pptx, state, {
      title: "plugin hook 표: 언제 무엇을", sub: "hook 별 시점·용도·dev/build 적용 여부",
      img: "g04_plugin_hooks_table", section: SEC,
      labels: [
        on("g04", 0, "설정 단계\nconfig 계열", { tone: "dark", b: 0.4 }), on("g04", 1, "서버 단계\n서버·HTML", { tone: "dark", b: 0.4 }),
        on("g04", 2, "모듈 단계\nresolve·load", { b: 0.4 }), on("g04", 3, "HMR 단계\nhot update", { tone: "dark", b: 0.4 }),
      ],
      source: "출처: vite.dev/guide/api-plugin·api-environment-plugins [문서] · vite/dist/node/index.d.ts Plugin 인터페이스, validation/checks/f-plugin-hooks.mjs·results/checks.md [실측] · 확인 2026-12-20",
      notes: "plugin hook 을 단계별로 정리한 표입니다. config, configResolved, configureServer, transformIndexHtml, handleHotUpdate 는 Vite 전용이고 resolveId, load, transform, buildStart, generateBundle, closeBundle 은 Rolldown 호환 hook 입니다. 아래 두 줄은 validation/checks/f-plugin-hooks.mjs 가 플러그인에 로그를 심어 기록한 실행 순서로, dev 에서는 configureServer 와 handleHotUpdate 가 돌고 build 에서는 돌지 않으며 generateBundle 은 build 에서만 호출됩니다. 같은 hook 안의 우선순위는 alias, enforce pre, Vite core, 일반, Vite build, enforce post, Vite post 순서입니다. 8.x 에서는 hotUpdate 가 환경별 신규 API 이고 handleHotUpdate 는 기존 API 입니다. apply 와 applyToEnvironment 로 dev 또는 build, 특정 환경에만 plugin 을 적용할 수 있습니다.",
    });
    L.table(s, [
      ["hook", "시점", "용도", "적용"],
      [M("config"), "설정 병합 전", "설정 수정·반환", "dev+build"],
      [M("configResolved"), "설정 확정 후", "최종 설정 읽기", "dev+build"],
      [M("configureServer"), "dev 서버 생성 시", "미들웨어 추가", "dev"],
      [M("buildStart"), "서버·빌드 시작", "초기화 작업", "dev+build"],
      [M("transformIndexHtml"), "HTML 서빙·생성", "HTML 변환·주입", "dev+build"],
      [M("resolveId"), "import 해석마다", "id 해석·가상 모듈", "dev+build"],
      [M("load"), "resolveId 직후", "모듈 내용 제공", "dev+build"],
      [M("transform"), "load 직후", "코드 변환", "dev+build"],
      [M("handleHotUpdate"), "파일 변경 시", "HMR 대상 조정", "dev"],
      [M("hotUpdate"), "환경별 파일 변경", "신규 HMR 훅", "dev"],
      [M("generateBundle"), "번들 산출 직전", "산출물 조작", "build"],
      [M("closeBundle"), "서버 종료·빌드 끝", "정리 작업", "dev+build"],
    ], { y: 1.45, colW: [2.1, 2.25, 2.4, 1.1], fs: 12, rowH: 0.29, headH: 0.34 });
    L.callout(s, "dev: config → configResolved → configureServer → buildStart → transformIndexHtml → transform → resolveId → load → transform → handleHotUpdate → closeBundle\nbuild: config → configResolved → buildStart → transform → resolveId → load → transform → generateBundle → closeBundle", { y: 5.33, h: 1.17, tone: "moss", fs: 12, label: "실측" });
  }

  // ---------------------------------------------------------------- g05 env/mode
  {
    const s = L.base(pptx, state, {
      title: "환경 변수·모드: Vite vs Next.js", sub: ".env 로딩 우선순위와 노출 규칙",
      img: "g05_env_modes_table", section: SEC,
      labels: [
        on("g05", 0, "파일 최우선 (공통)\n.env.[mode].local", { tone: "dark", b: 0.4 }), on("g05", 1, "Vite: .env.[mode]\nNext: .env.local", { b: 0.4 }),
        on("g05", 2, "Vite: .env.local\nNext: .env.[env]", { b: 0.4 }), on("g05", 3, ".env\n(둘 다 최하위)", { b: 0.4 }),
      ],
      source: "출처: vite.dev/guide/env-and-mode, nextjs.org/docs/app/guides/environment-variables [문서] · validation/g/env-order.mjs (loadEnv vs @next/env loadEnvConfig, 13항목 PASS) [실측] · 확인 2026-12-20",
      notes: "두 도구의 환경 변수 규칙을 나란히 비교한 표이고, 오른쪽 그림의 가운데 두 칸에는 도구별 파일 이름을 따로 적었습니다. 이 장에서 가장 중요한 발견은 가운데 두 파일의 우선순위가 반대라는 점입니다. Vite 의 loadEnv 는 .env, .env.local, .env.[mode], .env.[mode].local 순서로 읽어 나중 것이 이기므로 .env.[mode] 가 .env.local 보다 우선합니다. Next.js (설치본 16.4.6, npm latest 는 16.5.3) 의 loadEnvConfig 는 process.env, .env.[env].local, .env.local, .env.[env], .env 순서로 첫 정의가 이기므로 .env.local 이 .env.[env] 보다 우선하고 test 환경에서는 .env.local 을 건너뜁니다. 두 순서 모두 validation/g/env-order.mjs 가 임시 폴더에 파일을 만들고 설치된 loadEnv 와 @next/env 를 호출해 확인했습니다. 브라우저 노출은 Vite 가 VITE_ 접두사, Next.js 가 NEXT_PUBLIC_ 접두사이며, Vite 클라이언트에서 process.env 는 빈 객체로 치환되고 Next.js 는 동적 키를 inline 하지 못합니다.",
    });
    L.table(s, [
      ["항목", "Vite 8.4.4", "Next.js 16.4.6"],
      ["1순위 (최우선)", "셸에 이미 설정된 변수", "process.env 의 기존 변수"],
      ["2순위", M(".env.[mode].local"), M(".env.[env].local")],
      ["3순위", HI(".env.[mode]", true), HI(".env.local  (test 제외)")],
      ["4순위", HI(".env.local", true), HI(".env.[env]", true)],
      ["5순위", M(".env"), M(".env")],
      ["브라우저 노출", M("VITE_  (envPrefix)"), M("NEXT_PUBLIC_")],
      ["코드에서 읽기", M("import.meta.env.VITE_X"), M("process.env.NEXT_PUBLIC_X")],
      ["치환 방식", "client 의 process.env 는 {}", "빌드 시 값을 inline"],
      ["기본 제공 값", M("MODE BASE_URL DEV PROD SSR"), "NODE_ENV 만 자동 설정"],
      ["모드 선택", M("--mode <m>  → .env.<m>"), "없음 (NODE_ENV 가 결정)"],
      [".env 변경 시", "dev 서버 자동 재시작", "next dev 가 다시 로드"],
    ], { y: 1.45, colW: [1.7, 3.0, 3.15], fs: 12, rowH: ROW, headH: 0.34 });
    L.callout(s, ".env.local 과 .env.[mode] 의 우선순위가 반대입니다. Vite 는 .env.[mode] 가, Next.js 는 .env.local 이 이깁니다. 같은 키를 두 파일에 두면 두 도구의 값이 달라집니다.", { y: 5.45, h: 1.0, tone: "clay", fs: 12, label: "핵심 차이" });
  }

  // ---------------------------------------------------------------- g06 glossary I
  {
    const s = L.base(pptx, state, {
      title: "용어집 (1/2): Vite 와 번들링", sub: "영어 용어 ↔ 한 줄 설명, 상세 슬라이드 id",
      img: "g06_glossary_terms", section: SEC,
      labels: [
        on("g06", 0, "영어 용어\n코드·문서 표기", { b: 0.4 }), on("g06", 1, "한국어 설명\n한 줄 정의", { tone: "dark", b: 0.4 }),
        on("g06", 2, "상세 슬라이드\nb05 등 id", { tone: "dark", b: 0.4 }),
      ],
      source: "출처: vite.dev/guide/api-plugin·api-environment-plugins·env-and-mode [문서], research/R1_vite.md 요약 · 상세 id 는 deck/SLIDEMAP.md 기준(번호가 바뀌면 달라질 수 있음) · 확인 2026-12-20",
      notes: "Vite 쪽 용어 15개를 영어 표기와 한 줄 설명으로 정리했습니다. 마지막 열은 그 용어를 자세히 다루는 슬라이드 id 이고, id 는 SLIDEMAP 기준이므로 편집 과정에서 번호가 바뀌면 달라질 수 있습니다. native ESM, module graph, dependency pre-bundling, HMR 은 dev server 의 핵심 개념이고, plugin container 와 virtual module 은 plugin 이 dev 에서 돌아가는 방식과 연결됩니다. Rolldown 과 Oxc 는 Vite 8 에서 Rollup 과 esbuild 를 대체한 Rust 도구입니다. Environment API 와 ModuleRunner 는 SSR 과 다중 환경의 기반이고 아직 release candidate 단계입니다. envPrefix, middlewareMode, manifest, modulepreload 는 설정과 배포에서 자주 만나는 이름입니다.",
    });
    const g = (a, b, c) => [B(a), b, c];
    L.table(s, [
      ["용어", "한국어 설명", "상세"],
      g("native ESM", "브라우저가 import 를 직접 해석하는 모듈", "b01"),
      g("module graph", "모듈 간 import 관계와 변환 결과 그래프", "b03"),
      g("dependency pre-bundling", "node_modules 를 미리 묶어 요청 수 감소", "b05"),
      g("HMR", "새로고침 없이 바뀐 모듈만 교체", "b06"),
      g("HMR boundary", "갱신을 받아 처리하는 모듈 (hot.accept)", "b07"),
      g("plugin container", "dev 에서 Rollup 호환 hook 을 실행", "b08"),
      g("virtual module", "디스크에 없고 plugin 이 만들어 주는 모듈", "b09"),
      g("Rolldown", "Vite 8 의 Rust 기반 통합 번들러", "a03"),
      g("Oxc", "Rust 기반 parser·transformer·minifier", "a03"),
      g("Environment API", "client·ssr 등 실행 환경을 설정 단위로 분리", "b14"),
      g("ModuleRunner", "서버 쪽에서 변환된 모듈을 실행하는 런타임", "b14"),
      g("envPrefix", "import.meta.env 로 노출할 변수 접두사", "b12"),
      g("middlewareMode", "Vite 를 외부 서버의 미들웨어로 붙이는 모드", "b15"),
      g("manifest", "원본 파일과 해시 출력 파일의 매핑 JSON", "b11"),
      g("modulepreload", "필요한 chunk 를 미리 받게 하는 link 힌트", "b11"),
    ], { y: 1.45, colW: [2.3, 4.7, 0.85], fs: 12, rowH: ROW, headH: 0.34 });
  }

  // ---------------------------------------------------------------- g07 glossary II + how-to
  {
    const s = L.base(pptx, state, {
      title: "용어집 (2/2)와 검증 재실행", sub: "Next.js·SSR 용어 10개, validation 실행 순서",
      img: "g07_glossary_howto", section: SEC,
      labels: [
        on("g07", 0, "용어집 (2/2)\nNext.js·SSR", { b: 0.4 }), on("g07", 1, "npm ci\n(lock 기준)", { tone: "dark", b: 0.4 }),
        on("g07", 2, "checks/\nrun_all.sh", { tone: "dark", b: 0.4 }), on("g07", 3, "results/\n*.json 확인", { tone: "dark", b: 0.4 }),
      ],
      source: "출처: nextjs.org/docs/app/api-reference/cli/next [문서], research/R2_next16.md 요약 · validation/*/README.md 의 실행 방법 [실측] · 상세 id 는 SLIDEMAP 기준 · 확인 2026-12-20",
      notes: "앞 슬라이드에 이어 Next.js 와 SSR 용어 10개를 정리했고, 모두 합치면 용어는 25개입니다. 아래 세 단계는 이 문서의 [실측] 항목을 다시 확인하는 순서이며, 먼저 각 폴더에서 npm ci 로 lock 파일 기준의 설치를 합니다(checks 는 postinstall 이 fixture 까지 설치). 다음으로 checks/run_all.sh 가 a부터 k까지 11개 검사를 돌려 results/checks.json 과 checks.md 를 쓰고, vite-spa/verify.mjs 는 43개 항목을, nextjs16-app/verify.sh 는 build 와 start 와 dev 검사를 합니다. verify 스크립트는 Python Playwright 또는 bench 의 playwright-core 와 시스템 Chrome 이 필요하고, bench.mjs 는 Node 22 이상이 필요합니다. 마지막으로 results 폴더의 PASS 와 FAIL 을 확인하고, 이 장의 표는 bash validation/g/run_all.sh 로 다시 확인할 수 있습니다. 실행 순서는 validation/README.md 와 각 폴더의 README 를 따랐습니다.",
    });
    const g = (a, b, c) => [B(a), b, c];
    L.table(s, [
      ["용어", "한국어 설명", "상세"],
      g("Turbopack", "Next.js 16 기본 Rust 번들러 (dev·build)", "c02"),
      g("RSC", "서버에서만 실행되는 React 컴포넌트", "c03"),
      g("RSC payload", "RSC 렌더 결과를 직렬화한 스트림", "c03"),
      g("hydration", "서버 HTML 에 이벤트·상태를 연결", "c03"),
      g("SSR", "요청 시 서버에서 HTML 을 생성", "b15"),
      g("Cache Components", "정적 shell + 동적 구멍 캐시 모델", "c04"),
      g("proxy.ts", "요청 앞단 처리 파일 (middleware 후속)", "c06"),
      g("Server Action", "서버에서 실행되는 mutation 함수", "c07"),
      g("route handler", "app/ 아래 Request→Response API", "c07"),
      g("standalone output", "최소 파일로 묶은 Node 서버 배포", "c08"),
    ], { y: 1.4, colW: [2.1, 4.9, 0.85], fs: 12, rowH: ROW, headH: 0.34 });
    L.steps(s, [
      ["설치", "validation/ 하위 각 폴더에서 npm ci (checks 는 fixture 도 자동 설치)"],
      ["실행", "bash checks/run_all.sh → node vite-spa/verify.mjs → bash nextjs16-app/verify.sh"],
      ["확인", "results/*.json·checks.md 의 PASS/FAIL, 이 장은 bash g/run_all.sh"],
    ], { y: 4.95, rowH: 0.52, fs: 12, tone: "vite" });
  }
};
