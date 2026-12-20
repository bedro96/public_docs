// Section b: Vite 아키텍처 (b01–b16). Facts: vite.dev guide/config pages (checked 2026-12), vite 8.4.4 source
// (validation/b/node_modules/vite/dist/node/chunks/node.js), and real runs in validation/b/ (results/01..10-*.txt).
// Every code block / output below is pasted (and only shortened with "…") from those runs.
const L = require("../lib");
const { M, B } = L;
const SEC = "Vite 아키텍처";
const R = "validation/b/results/";
const NODE = "validation/b/node_modules/vite/dist/node/chunks/node.js";

// Boxes of each MAI panel measured from the generated PNGs with PIL (outer outline, fractions of the 4.1x6.1in panel),
// in the order of deck/prompts/b.json "boxes". [x0, y0, x1, y1]
const GEO = {
  b01_one_line_dev_flow: [[0.05, 0.207, 0.441, 0.401], [0.558, 0.207, 0.949, 0.401], [0.05, 0.47, 0.442, 0.665], [0.555, 0.469, 0.952, 0.665]],
  b02_dev_request_flow: [[0.113, 0.074, 0.839, 0.256], [0.113, 0.296, 0.839, 0.477], [0.113, 0.517, 0.839, 0.698], [0.113, 0.739, 0.839, 0.922]],
  b03_module_graph: [[0.065, 0.125, 0.483, 0.291], [0.516, 0.125, 0.933, 0.291], [0.17, 0.334, 0.827, 0.593], [0.064, 0.635, 0.484, 0.862], [0.516, 0.636, 0.933, 0.86]],
  b04_transform_oxc: [[0.103, 0.091, 0.897, 0.295], [0.102, 0.34, 0.895, 0.566], [0.102, 0.611, 0.486, 0.901], [0.51, 0.611, 0.891, 0.901]],
  b05_dep_prebundling: [[0.046, 0.067, 0.467, 0.266], [0.046, 0.285, 0.467, 0.481], [0.046, 0.498, 0.467, 0.686], [0.551, 0.066, 0.953, 0.686], [0.046, 0.732, 0.953, 0.933]],
  b06_hmr_protocol: [[0.065, 0.061, 0.713, 0.249], [0.285, 0.295, 0.933, 0.484], [0.065, 0.53, 0.713, 0.716], [0.285, 0.754, 0.933, 0.936]],
  b07_hmr_boundary: [[0.062, 0.062, 0.482, 0.336], [0.517, 0.063, 0.937, 0.336], [0.062, 0.391, 0.937, 0.621], [0.062, 0.686, 0.937, 0.935]],
  b08_plugin_container: [[0.041, 0.134, 0.483, 0.336], [0.517, 0.134, 0.959, 0.336], [0.041, 0.381, 0.959, 0.599], [0.041, 0.641, 0.959, 0.863]],
  b09_plugin_example: [[0.113, 0.087, 0.885, 0.208], [0.113, 0.23, 0.885, 0.355], [0.113, 0.366, 0.886, 0.496], [0.113, 0.507, 0.886, 0.636], [0.113, 0.647, 0.886, 0.776], [0.113, 0.788, 0.886, 0.913]],
  b10_build_rolldown: [[0.093, 0.068, 0.907, 0.257], [0.086, 0.294, 0.914, 0.482], [0.085, 0.519, 0.914, 0.708], [0.085, 0.745, 0.914, 0.934]],
  b11_chunking_output: [[0.068, 0.379, 0.435, 0.611], [0.568, 0.124, 0.931, 0.356], [0.567, 0.379, 0.931, 0.611], [0.567, 0.635, 0.931, 0.866]],
  b12_config_env_modes: [[0.067, 0.106, 0.431, 0.284], [0.067, 0.308, 0.431, 0.488], [0.067, 0.511, 0.431, 0.69], [0.067, 0.714, 0.432, 0.893], [0.579, 0.347, 0.932, 0.652]],
  b13_assets_css_glob: [[0.086, 0.138, 0.478, 0.343], [0.521, 0.138, 0.914, 0.343], [0.086, 0.398, 0.478, 0.602], [0.521, 0.398, 0.914, 0.602], [0.086, 0.657, 0.478, 0.861], [0.521, 0.658, 0.912, 0.861]],
  b14_environment_api: [[0.079, 0.074, 0.92, 0.297], [0.079, 0.357, 0.478, 0.614], [0.521, 0.357, 0.92, 0.614], [0.079, 0.665, 0.478, 0.92], [0.521, 0.665, 0.92, 0.919]],
  b15_ssr_mechanics: [[0.098, 0.059, 0.472, 0.317], [0.526, 0.059, 0.902, 0.317], [0.098, 0.369, 0.473, 0.628], [0.526, 0.369, 0.902, 0.628], [0.098, 0.68, 0.473, 0.938], [0.526, 0.68, 0.902, 0.938]],
  b16_security_bundled_dev: [[0.048, 0.133, 0.479, 0.47], [0.52, 0.133, 0.949, 0.47], [0.05, 0.548, 0.479, 0.867], [0.52, 0.548, 0.949, 0.868]],
};
// One white pill per drawn box. Boxes >= 1.0in tall: the label hangs from the top over the full width (the pictogram sits in
// the lower right); thinner boxes: label centred vertically and stopped left of the pictogram.
const SMALL = new Set(["b05_dep_prebundling", "b11_chunking_output", "b12_config_env_modes", "b13_assets_css_glob", "b14_environment_api", "b15_ssr_mechanics"]); // narrow boxes: 10pt labels
const on = (img, texts, o = {}) => {
  const g = GEO[img], fs = o.fs ?? 12;
  if (texts.length !== g.length) throw new Error(`${img}: ${texts.length} labels for ${g.length} boxes`);
  return g.map(([x0, y0, x1, y1], i) => {
    const bh = y1 - y0, h = (texts[i].split("\n").length * fs * 1.25 / 72 + 0.1) / 6.1, tall = bh * 6.1 >= 1.0;
    const y = tall ? y0 + 0.012 : y0 + (bh - h) / 2;
    const rx = tall ? x1 - 0.014 : x1 - 0.1;
    return { x: +(x0 + 0.014).toFixed(3), y: +y.toFixed(3), w: +(rx - x0 - 0.014).toFixed(3), h: +h.toFixed(3), t: texts[i], tone: o.tone || "light", fs };
  });
};
const CY = 5.62, CH = 0.8; // bottom callout: Vite vs Next.js/Turbopack one-liner

module.exports = (pptx, state) => {
  // ───────────────────────── b01 한 줄로 이해하기
  {
    const s = L.base(pptx, state, {
      title: "한 줄로 이해하기",
      sub: "요청된 소스 module을 변환해 ESM으로 응답합니다",
      img: "b01_one_line_dev_flow",
      labels: on("b01_one_line_dev_flow", ["브라우저\nimport 요청", "dev server\n요청 받음", "ESM 응답\n→ 실행", "그 파일만\n변환"]),
      section: SEC,
      source: "출처: https://vite.dev/guide/why · https://vite.dev/guide/features · 2026-12 확인 [문서] · 이 섹션의 [실측] = validation/b/ (vite 8.4.4)",
      notes:
        "이 섹션은 Vite 가 내부에서 무엇을 하는지 16장에 걸쳐 설명합니다. 비유는 주문 주방입니다. 개발 서버는 주문이 들어올 때 그 요리 하나만 조리하고, 빌드는 코스 전체를 미리 만들어 포장하는 케이터링과 같습니다. 모든 코드와 출력은 validation/b 폴더에서 vite 8.4.4 로 실제 실행한 결과이고, 슬라이드마다 맨 아래에 Next.js 와 Turbopack 은 어떻게 다른지를 한 줄로 적었습니다. 흔한 오해 두 가지를 먼저 짚습니다. dev 에서 번들하지 않는다고 build 도 번들하지 않는 것은 아니며, pre-bundle 은 build 와 전혀 다른 단계입니다.",
    });
    L.callout(s, "Vite dev: 요청된 소스 module 을 변환해 ESM 으로 응답합니다. Next.js(Turbopack)는 라우트 단위로 서버·클라이언트 그래프를 함께 컴파일합니다.", { y: 1.45, h: 0.72, tone: "vite", fs: 12 });
    L.table(
      s,
      [
        ["단계", "Vite 가 하는 일", "슬라이드"],
        [B("dev 요청"), "URL → plugin 파이프라인 → module graph → Oxc 변환", "b02–b04"],
        [B("의존성"), "bare import 를 pre-bundle 해 .vite/deps 에 캐시", "b05"],
        [B("HMR"), "WebSocket 프레임 → boundary 까지 거슬러 올라감", "b06–b07"],
        [B("plugin"), "Rollup 호환 hook + Vite 전용 hook", "b08–b09"],
        [B("build"), "Rolldown 번들 · chunk 분리 · manifest", "b10–b11"],
        [B("env·asset"), ".env 우선순위 · ?raw ?url · glob", "b12–b13"],
        [B("Environment·SSR·보안"), "client/ssr 환경 · runner · fs.strict · CVE", "b14–b16"],
      ],
      { y: 2.3, colW: [2.1, 4.75, 1.0], fs: 12, rowH: 0.34, headH: 0.3 }
    );
    L.callout(s, "dev 에서 번들 안 하니 build 도 안 한다? 아닙니다. build 는 Rolldown 으로 전체를 번들합니다 (b10) [실측]", { x: L.LX, y: 5.2, w: 3.85, h: 0.95, tone: "clay", fs: 12, label: "오해 1" });
    L.callout(s, "pre-bundle 이 곧 build 다? 아닙니다. 서드파티 dep 만 .vite/deps 로 미리 묶는 별개 단계입니다 (b05) [실측]", { x: L.LX + 4.0, y: 5.2, w: 3.85, h: 0.95, tone: "amber", fs: 12, label: "오해 2" });
  }

  // ───────────────────────── b02 dev 요청 흐름
  {
    const s = L.base(pptx, state, {
      title: "dev 서버의 요청 흐름",
      sub: "브라우저가 요청한 URL 이 plugin 파이프라인을 거쳐 응답됩니다",
      img: "b02_dev_request_flow",
      labels: on("b02_dev_request_flow", ["브라우저 요청\n/src/main.tsx", "transform\nmiddleware", "plugin\ncontainer", "file system\n→ 응답"]),
      section: SEC,
      source: `출처: ${R}01-dev-flow.txt:1-100 [실측] · ${NODE}:19528 transformMiddleware [소스] · https://vite.dev/guide/features · 2026-12 확인`,
      notes:
        "브라우저가 index.html 을 받으면 Vite 는 먼저 react-refresh 프리앰블과 /@vite/client 스크립트를 head 에 끼워 넣습니다. 이후 브라우저가 module 을 하나씩 요청하면 transformMiddleware 가 그 URL 하나를 plugin container 에 통과시켜 변환합니다. 소스 module 은 cache-control 이 no-cache 이고 ETag 가 붙어 있어서 If-None-Match 로 다시 물으면 304 가 돌아옵니다. 응답 본문을 보면 bare import 는 pre-bundle 경로로, JSX 는 jsxDEV 호출로 바뀌어 있습니다. URL 모양이 /@id, /@fs, /@vite 처럼 여러 가지인 이유도 아래 표에서 확인합니다.",
    });
    L.table(
      s,
      [
        ["요청 URL", "의미", "실측 응답"],
        [M("/src/main.tsx"), "소스 변환", "200 no-cache · ETag · 304"],
        [M("/@vite/client"), "HMR 클라이언트", "200 text/javascript"],
        [M("/@id/__x00__virtual:…"), "가상 module (\\0 → __x00__)", "200 export const env"],
        [M("/@fs/<abs>/src/books.ts"), "절대경로 요청 (root 안 파일)", "200 (allow-list 안)"],
        [M("/node_modules/.vite/deps/…"), "pre-bundle 결과", "200 immutable (b05)"],
      ],
      { y: 1.45, colW: [2.85, 2.55, 2.45], fs: 12, rowH: 0.34, headH: 0.3 }
    );
    L.code(
      s,
      [
        ["// GET /src/main.tsx 응답 — 일부를 …로 축약", "c"],
        'import __vite__cjsImport0_reactDom_client from "/node_modules/.vite/…";',
        ['import { App } from "/src/App.tsx";', "h"],
        'createRoot(document.getElementById("root")).render(',
        "  /* @__PURE__ */ _jsxDEV(App, {}, void 0, false, {",
        "    fileName: _jsxFileName, lineNumber: 4, columnNumber: 53 }, this));",
        "//# sourceMappingURL=data:application/json;base64,…",
      ],
      { y: 3.62, h: 1.7 }
    );
    L.callout(s, "Vite: transformMiddleware 가 요청된 URL 하나만 변환합니다. Next.js(Turbopack): 라우트 단위로 서버·클라이언트 그래프를 함께 컴파일하고 .next 캐시에 남깁니다 [문서 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b03 module graph
  {
    const s = L.base(pptx, state, {
      title: "module graph",
      sub: "요청된 module 이 노드, import 관계가 간선이 됩니다",
      img: "b03_module_graph",
      labels: on("b03_module_graph", ["importers\n(나를 import)", "imported\nModules", "ModuleNode\n(module graph)", "acceptedHmr\nDeps", "transform\nResult"]),
      section: SEC,
      source: `출처: ${R}01-dev-flow.txt:40-61 [실측] · https://vite.dev/guide/api-environment-instances · 2026-12 확인 · 경로·imports 일부 …로 축약`,
      notes:
        "module graph 는 서버가 가진 지도입니다. 브라우저가 요청한 module 마다 노드가 하나씩 생기고, 변환된 module 의 import 를 분석하는 과정에서 아직 요청되지 않은 module 의 노드도 만들어집니다. 노드는 자신을 import 하는 importers 와 자신이 import 하는 importedModules 를 기억합니다. 요청 전에는 노드가 0개였고 크롤 뒤에는 17개가 되었습니다. React.lazy 로 불러오는 Details.tsx 는 import 분석으로 노드만 생겼고 transformed 가 n 으로 아직 변환되지 않았습니다. App.tsx 와 LikeButton.tsx 의 importers 에 자기 자신이 들어 있는 것은 plugin-react 가 Fast Refresh 용으로 자기 import 를 주입하기 때문입니다.",
    });
    L.code(
      s,
      [
        ["// client moduleGraph.urlToModuleMap 덤프 (17개 노드 중 7개, 축약)", "c"],
        "/src/main.tsx      transformed=Y selfAccept=false imports=[…react-dom…]",
        ["/src/App.tsx       transformed=Y selfAccept=true  imports=[…, books.ts]", "h"],
        ["/src/LikeButton.tsx transformed=Y selfAccept=true  imports=[…react.js…]", "h"],
        "/src/books.ts      transformed=Y selfAccept=false imports=[]",
        "/src/App.module.css transformed=Y selfAccept=false imports=[]",
        ["/src/Details.tsx  transformed=n selfAccept=-     imports=[]  ← lazy·분석 발견", "bad"],
        ["/src/content/hello.md?raw transformed=n selfAccept=- imports=[]", "bad"],
        ["graph size: 요청 전 0 → browser-like crawl 후 17", "c"],
      ],
      { y: 1.45, h: 2.1 }
    );
    L.table(
      s,
      [
        ["EnvironmentModuleNode 속성", "실측에서 보인 값"],
        [M("importers"), "App.tsx ← main.tsx 와 자기 자신"],
        [M("importedModules"), "App.tsx → books.ts, LikeButton.tsx …"],
        [M("isSelfAccepting"), "App·LikeButton true / main·books false"],
        [M("acceptedHmrDeps"), "accept(dep) 선언한 의존 (b07 에서 사용)"],
        [M("transformResult"), "변환 캐시 — 요청된 module 만 채워짐"],
      ],
      { y: 3.68, colW: [2.9, 4.95], fs: 12, rowH: 0.33, headH: 0.3 }
    );
    L.callout(s, "Vite: 그래프 노드는 요청되거나 import 분석에서 발견될 때 생기고 변환은 요청 때 합니다. Turbopack: 서버·클라이언트 module 을 함수 단위 증분 계산 그래프에 함께 둡니다 [문서].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b04 transform / Oxc
  {
    const s = L.base(pptx, state, {
      title: "Oxc 변환과 타입 검사",
      sub: "Oxc는 타입 표기를 제거하지만 타입을 검사하지 않습니다",
      img: "b04_transform_oxc",
      labels: on("b04_transform_oxc", ["TS·JSX·CSS\n소스 파일", "Oxc·plugin\n요청 시 변환", "순수 JS\n(ESM)", "타입 검사\n안 함 → tsc"]),
      section: SEC,
      source: `출처: ${R}10-oxc.txt:1-19 [실측] · ${NODE}:7161 vite:oxc [소스] · https://vite.dev/guide/features#typescript · 2026-12 확인 [문서]`,
      notes:
        "개발 서버는 TypeScript 와 JSX 를 Oxc 로 변환하지만 타입은 검사하지 않습니다. 일부러 타입 오류가 있는 파일을 만들어 요청했더니 200 으로 그대로 내려왔고, 타입 표기와 interface 는 지워진 순수 JS 였습니다. 그래서 타입 검사는 tsc --noEmit 같은 별도 단계가 필요합니다. 변환에는 vite:oxc 한 개만 관여하는 것이 아니라 react 계열 plugin 과 css, import-analysis 가 순서대로 참여합니다. 이 캡처 설정에서 client 환경의 plugin 은 모두 33개였습니다.",
    });
    L.code(
      s,
      [
        ["// src/_bad.ts (원본) — 타입 오류 + interface + 타입 표기", "c"],
        "export const n: number = 'not a number'",
        "export interface Gone { x: 1 }",
        "export const f = (a: string): number => a.length",
        ["// GET /src/_bad.ts -> 200 text/javascript   (실측)", "c"],
        ["export const n = \"not a number\";", "ok"],
        ["export const f = (a) => a.length;", "ok"],
      ],
      { y: 1.45, h: 1.7 }
    );
    L.code(
      s,
      [
        ["// TS/JSX/CSS 에 관여한 client plugin 12개 (전체 33개 중, 실측 순서)", "c"],
        "vite:react-babel  vite:react-refresh-fbm  vite:react-refresh  vite:css",
        ["builtin:oxc-runtime  vite:oxc   ← TS·JSX 변환", "h"],
        "builtin:vite-react-refresh-wrapper  vite:react-virtual-preamble",
        "vite:css-post  vite:react:config-post  vite:css-analysis",
        "vite:import-analysis",
      ],
      { y: 3.28, h: 1.5 }
    );
    L.bullets(
      s,
      [
        [`타입 검사:`, "tsc --noEmit 별도 실행 (Vite 는 dev·build 모두 검사 안 함) [문서]"],
        [`Next.js 16:`, "next build 가 타입 검사 실패 시 빌드를 중단 [실측 R2]"],
      ],
      { y: 4.88, h: 0.7, fs: 12, gap: 3 }
    );
    L.callout(s, "Vite: 변환만 하고 타입 오류는 모릅니다(tsc 병행). Next.js: build 단계에서 타입 검사를 내장 수행하고 실패하면 빌드가 중단됩니다 [실측 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b05 dep pre-bundling
  {
    const s = L.base(pptx, state, {
      title: "의존성 pre-bundling",
      sub: "bare import 를 미리 ESM 으로 묶어 강한 캐시로 내보냅니다",
      img: "b05_dep_prebundling",
      labels: on("b05_dep_prebundling", ["react\n(bare import)", "lodash-es\n(다수 module)", "CJS 패키지\n(ESM 아님)", "pre-bundle\n.vite/deps", "재작성된 URL\n+ 강한 캐시"]),
      section: SEC,
      source: `출처: ${R}02-prebundle.txt:1-60 [실측] · ${NODE}:36822 needsReload [소스] · https://vite.dev/guide/dep-pre-bundling · 2026-12 확인`,
      notes:
        "bare import 인 react 나 lodash-es 는 브라우저가 그대로 읽을 수 없고, lodash-es 는 module 이 수백 개라 요청이 폭증합니다. 그래서 Vite 는 서드파티 의존성만 미리 하나의 ESM 으로 묶어 node_modules/.vite/deps 에 캐시합니다. 콜드 캐시에서 listen 은 119ms 만에 반환되었고 lodash-es 의 module 644개는 502,932바이트 파일 하나가 되었습니다. 이 응답은 max-age 31536000 과 immutable 이 붙고, 소스 module 은 no-cache 입니다. 정정할 점은, react-dom/server 를 뒤늦게 import 하자 서버가 최적화를 다시 돌렸지만 full-reload 프레임은 오지 않았습니다. 다만 Vite 소스의 needsReload 는 lockfile·config hash, interop 불일치, 기존 파일의 fileHash 변화를 함께 보므로 새 dep 가 항상 reload 를 피한다고 일반화할 수는 없습니다.",
    });
    L.code(
      s,
      [
        ["$ ls node_modules/.vite/deps   (콜드 캐시, 실측)", "c"],
        ["lodash-es.js              502,932 B   ← module 644개 → 파일 1개", "h"],
        "react-dom_client.js       820,623 B",
        "react-DBXyscYJ.js          38,279 B   (공유 chunk)",
        "react_jsx-dev-runtime.js    10,386 B",
        "_metadata.json  package.json",
      ],
      { y: 1.45, h: 1.5 }
    );
    L.table(
      s,
      [
        ["확인 항목", "실측 값"],
        [M("needsInterop"), "lodash-es=false · react, react-dom=true"],
        ["dep 응답 헤더", "cache-control: max-age=31536000,immutable"],
        ["소스 module 헤더", "cache-control: no-cache (b02)"],
      ],
      { y: 3.05, colW: [2.3, 5.55], fs: 12, rowH: 0.32, headH: 0.3 }
    );
    L.card(s, {
      x: L.LX, y: 4.35, w: 7.85, h: 1.2, tone: "amber", title: "late dep: 새 dep 가 항상 reload 를 부르지는 않음",
      items: ["react-dom/server 를 뒤늦게 import → reload 프레임 0개 [실측 1건]", "needsReload 는 hash·interop·fileHash 를 함께 판정 [소스 :36822]"],
      fs: 12,
    });
    L.callout(s, "Vite: 서드파티 dep 만 Rolldown 으로 pre-bundle 해 캐시합니다. Turbopack: pre-bundle 단계 없이 Rust 증분 그래프와 디스크 캐시(.next)로 처리합니다 [문서 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b06 HMR protocol
  {
    const s = L.base(pptx, state, {
      title: "HMR 프로토콜",
      sub: "WebSocket 메시지(JSON)가 다시 받을 module 을 알려 줍니다",
      img: "b06_hmr_protocol",
      labels: on("b06_hmr_protocol", ["서버: 변경 감지\n+ graph 갱신", "WebSocket\nupdate 메시지", "client: 새\nmodule import", "accept 콜백\n상태 유지 교체"]),
      section: SEC,
      source: `출처: ${R}03-hmr.txt:1-34 [실측] · vite 8.4.4 node.js:26729 handleHMRUpdate [소스] · vite.dev/guide/api-hmr · nextjs.org/docs/architecture/fast-refresh [문서] · 2026-12 확인`,
      notes:
        "클라이언트는 vite-hmr 라는 서브프로토콜로 WebSocket 을 열고 첫 프레임으로 connected 를 받습니다. 파일을 고치면 서버는 module graph 를 갱신한 뒤 JSON 프레임 하나를 보냅니다. 컴포넌트 파일을 고치면 js-update 가 그 파일 경로로 가고, 데이터 파일인 books.ts 를 고치면 경로가 App.tsx 로 바뀌어 위로 전파됩니다. 엔트리인 main.tsx 는 full-reload 였고, 링크된 styles.css 는 css-update 였습니다. 한 번도 요청되지 않은 Details.tsx 는 프레임이 아예 없었습니다.",
    });
    L.code(
      s,
      [
        ["// client: new WebSocket(`${socketProtocol}://${socketHost}?token=…`,", "c"],
        ['//                        "vite-hmr")   → 첫 프레임 {"type":"connected"}', "c"],
        ['{"type":"update","updates":[{"type":"js-update","path":"/src/App.tsx",', "h"],
        ' "acceptedPath":"/src/App.tsx","explicitImportRequired":false, …}]}',
        '{"type":"full-reload","triggeredBy":"…/src/main.tsx","path":"*"}',
      ],
      { y: 1.45, h: 1.4 }
    );
    L.table(
      s,
      [
        ["수정한 파일 (실측)", "프레임", "path / event"],
        ["LikeButton.tsx (컴포넌트)", M("js-update"), M("/src/LikeButton.tsx")],
        ["books.ts (데이터)", M("js-update"), M("/src/App.tsx ↑ 전파")],
        ["App.module.css", M("js-update"), M("/src/App.tsx")],
        ["styles.css (link 태그)", M("css-update"), M("/src/styles.css?direct")],
        ["main.tsx (엔트리)", M("full-reload"), M("*")],
        ["hello.md (plugin hotUpdate)", M("custom"), M("note-changed")],
        ["Details.tsx (미로드)", "프레임 없음", "—"],
      ],
      { y: 2.95, colW: [3.0, 1.6, 3.25], fs: 12, rowH: 0.3, headH: 0.3 }
    );
    L.callout(s, "Vite: 바뀐 module 의 ESM 만 다시 import 하고 상태를 유지합니다. Next.js: React Fast Refresh 를 씁니다. 컴포넌트만 export 하면 그 파일만, 아니면 importer 까지 다시 실행합니다 [문서].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b07 HMR boundary
  {
    const s = L.base(pptx, state, {
      title: "HMR boundary 전파",
      sub: "boundary 를 찾을 때까지 importer 를 거슬러 올라갑니다",
      img: "b07_hmr_boundary",
      labels: on("b07_hmr_boundary", ["boundary 발견\nHMR 적용", "없으면\nfull reload", "importer 체인을\n위로 전파", "수정된 module\n(Button.tsx)"]),
      section: SEC,
      source: `출처: vite 8.4.4 node.js:26930-26972 propagateUpdate [소스] · ${R}03-hmr.txt [실측] · vite.dev/guide/api-hmr · nextjs.org/docs/architecture/fast-refresh · 2026-12 확인`,
      notes:
        "고친 module 이 스스로 accept 하면 거기서 멈추고, 아니면 importers 를 따라 위로 올라갑니다. 소스 코드의 propagateUpdate 가 정확히 이 일을 합니다. isSelfAccepting 인 노드를 만나면 boundary 로 기록하고 멈추고, importers 가 하나도 없으면 true 를 반환해 full reload 로 이어집니다. 앞 슬라이드의 실측 결과와 그대로 일치합니다. books.ts 는 App.tsx 에서 멈추었고, main.tsx 는 올라갈 곳이 없어서 full-reload 였습니다. plugin-react 는 컴포넌트 파일을 자기 수용 module 로 만들어 줍니다.",
    });
    L.code(
      s,
      [
        ["// vite 8.4.4 node.js:26930 propagateUpdate (축약)", "c"],
        "function propagateUpdate(node, traversedModules, boundaries, chain) {",
        "  if (node.id && node.isSelfAccepting === void 0) return false;",
        ["  if (node.isSelfAccepting) {", "h"],
        ["    boundaries.push({ boundary: node, acceptedVia: node, … });", "h"],
        ["    return false;                    // boundary 발견: 여기서 멈춤", "ok"],
        "  }",
        "  if (node.acceptedHmrExports) { boundaries.push({ … }); }",
        ["  else if (!node.importers.size) return true;  // → full reload", "bad"],
        "  for (const importer of node.importers) {",
        "    if (importer.acceptedHmrDeps.has(node)) {",
        "      boundaries.push({ boundary: importer, acceptedVia: node }); continue }",
        "    if (propagateUpdate(importer, traversedModules, boundaries, sub))",
        "      return true",
        "  }",
        "  return false",
        "}",
      ],
      { y: 1.45, h: 3.52 }
    );
    L.bullets(
      s,
      [["실측 (03-hmr):", "books.ts → boundary = App.tsx · main.tsx → importers 없음 → true → full-reload"]],
      { y: 5.02, h: 0.5, fs: 12, gap: 3 }
    );
    L.callout(s, "Vite: boundary 는 import.meta.hot.accept 로 module 이 선언하고 plugin-react 가 주입합니다. Next.js: 고친 파일을 React 트리 밖 module 도 import 하면 full reload 로 돌아갑니다 [문서].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b08 plugin container
  {
    const s = L.base(pptx, state, {
      title: "plugin container",
      sub: "Rollup 호환 hook 에 Vite 전용 hook 이 더해진 한 파이프라인",
      img: "b08_plugin_container",
      labels: on("b08_plugin_container", ["Rollup 호환\nhook", "Vite 전용\nhook", "plugin\ncontainer", "enforce·order\n·apply 제어"]),
      section: SEC,
      source: `출처: ${R}04-hooks.txt:1-45 [실측] · https://vite.dev/guide/api-plugin · 2026-12 확인 [문서] · hook 호출 여부는 실제 실행 기록`,
      notes:
        "Vite plugin 은 Rollup plugin 의 hook 을 그대로 쓰고 거기에 Vite 전용 hook 을 더한 구조입니다. resolveId, load, transform 은 dev 와 build 양쪽에서 불리지만 configureServer 와 hotUpdate 는 dev 에서만, renderChunk 와 generateBundle 은 build 에서만 불립니다. 이 표의 호출 여부는 문서가 아니라 실제로 hook 마다 로그를 남겨 확인한 결과입니다. 실행 순서는 enforce 값으로 정해지며 pre 는 코어 앞, post 는 코어 뒤에 놓입니다. apply 로 serve 나 build 에서만 쓰도록 제한할 수도 있습니다.",
    });
    L.table(
      s,
      [
        ["hook", "출처", "dev", "build", "용도"],
        [M("config"), "Vite", "✓", "✓", "설정 변경 (define 등)"],
        [M("configResolved"), "Vite", "✓", "✓", "확정된 설정 읽기"],
        [M("configureServer"), "Vite", "✓", "—", "middleware 추가"],
        [M("hotUpdate"), "Vite", "✓", "—", "환경별 HMR 가로채기"],
        [M("transformIndexHtml"), "Vite", "✓", "✓", "HTML 태그 주입"],
        [M("resolveId·load·transform"), "Rollup", "✓", "✓", "id 해석 · 소스 · 변환"],
        [M("renderChunk·generateBundle"), "Rollup", "—", "✓", "chunk 후처리"],
      ],
      { y: 1.45, colW: [2.85, 0.85, 0.6, 0.7, 2.85], fs: 12, rowH: 0.31, headH: 0.3 }
    );
    L.code(
      s,
      [
        ["// 실행 순서 (enforce / order)", "c"],
        "Alias → user enforce:'pre' → Vite core → user(보통) → Vite build",
        "      → user enforce:'post' → Vite post (dev: import-analysis 등)",
        ["hook: { order: 'pre'|'post', handler } · apply: 'serve'|'build'|fn", "h"],
      ],
      { y: 4.1, h: 1.2 }
    );
    L.callout(s, "Vite: plugin 하나가 dev·build 양쪽에서 같은 hook 으로 동작합니다. Next.js: 이런 plugin container 가 없고 turbopack.rules(webpack loader 일부)·resolveAlias 로 확장합니다 [문서 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b09 plugin example
  {
    const s = L.base(pptx, state, {
      title: "plugin 예제와 호출 순서",
      sub: "virtual module plugin 한 개의 실제 hook 호출 기록",
      img: "b09_plugin_example",
      labels: on("b09_plugin_example", ["config\nconfigResolved", "configure\nServer", "resolveId\n(가상 id 해석)", "load\n(가상 module 소스)", "transform\n(코드 변환)", "hotUpdate\n(.md 수정 시)"]),
      section: SEC,
      source: `출처: validation/b/plugins/build-info.ts:1-34 · ${R}04-hooks.txt:1-45 [실측] · https://vite.dev/guide/api-plugin#virtual-modules-convention · https://vite.dev/changes/hotupdate-hook · 2026-12 확인`,
      notes:
        "이 plugin 은 34줄짜리이고 virtual:build-info 라는 가상 module 을 만듭니다. resolveId 가 앞에 널 문자를 붙인 id 를 돌려주고 load 가 그 id 의 소스를 만들어 줍니다. 그래서 브라우저 주소는 /@id/__x00__virtual:build-info 로 보였습니다. load 안에서 this.environment.name 을 쓰기 때문에 client 환경에서는 client, ssr 환경에서는 ssr 이 들어갑니다. 호출 순서는 실제 기록이고, build 에서는 transformIndexHtml 이 generateBundle 직후에 호출되었습니다. 참고로 이 슬라이드의 hotUpdate 는 handleHotUpdate 의 환경별 후속 hook 이며, 문서상 handleHotUpdate 는 아직 deprecated 가 아닙니다.",
    });
    L.code(
      s,
      [
        ["// plugins/build-info.ts 발췌 (enforce: 'pre')", "c"],
        "resolveId(id) { if (id === 'virtual:build-info') return '\\0' + id },",
        "load(id) {",
        "  if (id === '\\0virtual:build-info')",
        "    return `export const env = ${JSON.stringify(this.environment.name)}`",
        "},",
        "hotUpdate({ file }) { if (file.endsWith('.md')) { hot.send(…); return [] } }",
      ],
      { y: 1.45, h: 1.7 }
    );
    L.table(
      s,
      [
        ["단계", "dev (실측 순서)", "build (실측 순서)"],
        ["시작", "config → configResolved → options", "config → configResolved → options"],
        ["준비", "configureServer → buildStart", "buildStart"],
        ["module", "resolveId → load → transform (요청 시)", "resolveId → load → transform → moduleParsed"],
        ["끝", "hotUpdate (수정 시) → buildEnd → closeBundle", "buildEnd → renderStart → renderChunk → augmentChunkHash → generateBundle → writeBundle"],
      ],
      { y: 3.27, colW: [0.8, 3.1, 3.95], fs: 12, rowH: 0.34, rowHs: [0.34, 0.34, 0.34, 0.6], headH: 0.3 }
    );
    L.callout(s, "Vite: 같은 plugin 이 dev 는 요청마다, build 는 일괄로 resolveId→load→transform 을 부릅니다. Next.js: virtual module 을 만드는 plugin API 가 없어 loader·alias 설정으로 대신합니다 [추정].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b10 build / Rolldown
  {
    const s = L.base(pptx, state, {
      title: "build 는 Rolldown 으로",
      sub: "dev 와 달리 build 는 전체를 한 번에 번들합니다",
      img: "b10_build_rolldown",
      labels: on("b10_build_rolldown", ["config 해석\nmode·env", "Rolldown\nbundle", "chunk 최적화\ntree shaking", "dist/\n정적 asset"]),
      section: SEC,
      source: `출처: ${R}05-build.txt:1-20 [실측] (vite 8.4.4 / rolldown 1.5.1, 작은 앱 1개·shared VM, 일반화 금지) · https://vite.dev/guide/build · 2026-12 확인`,
      notes:
        "vite build 는 설정을 해석한 뒤 Rolldown 으로 전체 module 을 번들하고 chunk 를 최적화해서 dist 에 정적 파일로 내보냅니다. 아래 출력은 이 샘플 앱에서 실제로 실행한 결과이며 665개 module 이 변환되었는데, 대부분이 lodash-es 입니다. 소요 시간은 5.31초로 출력되었지만 작은 앱 하나를 공유 VM 에서 잰 값이므로 일반화하면 안 됩니다. 기본 target, minify, cssMinify 값은 공식 문서의 기본값입니다. 객체 형태의 manualChunks 는 Rolldown 이 거부한다는 것도 직접 확인했습니다.",
    });
    L.code(
      s,
      [
        ["$ vite build --manifest   (vite 8.4.4 / rolldown 1.5.1, Node v24.22.3)", "c"],
        "vite v8.4.4 building client environment for production...",
        ["✓ 665 modules transformed.", "h"],
        "dist/index.html                    0.38 kB │ gzip:  0.26 kB",
        "dist/.vite/manifest.json           0.83 kB │ gzip:  0.29 kB",
        "dist/assets/index-maF2niZn.css     0.15 kB │ gzip:  0.15 kB",
        "dist/assets/Details-D27rB6GX.js   16.57 kB │ gzip:  5.98 kB",
        "dist/assets/index-Ce0CBPVp.js    192.20 kB │ gzip: 60.81 kB",
        ["✓ built in 5.31s       (hello·second 0.06 kB 2개 생략)", "ok"],
      ],
      { y: 1.45, h: 2.1 }
    );
    L.table(
      s,
      [
        ["build 설정", "값", "근거"],
        [M("build.target"), "baseline-widely-available", "[문서]"],
        [M("minify / cssMinify"), "oxc / lightningcss", "[문서]"],
        [M("rollupOptions"), "rolldownOptions 의 deprecated alias", "[문서]"],
        [M("output.manualChunks"), "객체형은 오류로 거부 (b11)", "[실측]"],
      ],
      { y: 3.68, colW: [2.7, 4.0, 1.15], fs: 12, rowH: 0.34, headH: 0.3 }
    );
    L.callout(s, "Vite: dev 는 native ESM, build 는 Rolldown 단일 번들러입니다. Next.js: dev·build 모두 Turbopack 이라 두 경로의 차이가 작습니다 [추정].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b11 chunking / output
  {
    const s = L.base(pptx, state, {
      title: "chunk 분리와 출력물",
      sub: "entry·dynamic·vendor chunk 를 실제 dist 로 확인합니다",
      img: "b11_chunking_output",
      labels: on("b11_chunking_output", ["index.html\nentry", "entry chunk\nhash 파일명", "dynamic\nimport", "vendor\nchunk + CSS"]),
      section: SEC,
      source: `출처: ${R}05-build.txt:21-89 [실측] (작은 앱 1개, 일반화 금지) · https://rolldown.rs/in-depth/manual-code-splitting · https://vite.dev/guide/build · 2026-12 확인`,
      notes:
        "기본 빌드에서는 React.lazy 로 불러온 Details 가 별도 dynamic chunk 가 되고, 나머지는 entry chunk 하나에 들어갑니다. index.html 의 script 는 head 로 옮겨지고 해시가 붙은 파일명으로 바뀝니다. manifest.json 은 entry 와 dynamic 항목의 파일 관계를 담고 있어 백엔드 템플릿과 연결할 수 있습니다. codeSplitting.groups 로 node_modules 를 vendor 로 분리하면 entry 가 192kB 에서 3.89kB 로 줄고 vendor 가 205kB 가 됩니다. 총량은 비슷하며 캐시 분리를 위한 선택입니다. 객체형 manualChunks 는 사용할 수 없다는 점도 확인했습니다.",
    });
    L.code(
      s,
      [
        ["// manifest.json (실측, assets/ 접두 생략)", "c"],
        'index.html      -> index-Ce0CBPVp.js    entry  css=[index-maF2niZn.css]',
        'src/Details.tsx -> Details-D27rB6GX.js  dynamic  imports=["index.html"]',
        ["// vite.config.split.ts", "c"],
        ["build: { rolldownOptions: { output: { codeSplitting: {", "h"],
        ["  groups: [{ name: 'vendor', test: /node_modules/ }] } } } }", "h"],
      ],
      { y: 1.45, h: 1.5 }
    );
    L.table(
      s,
      [
        ["chunk (실측)", "기본", "vendor 분리"],
        ["entry index-*.js", "192.20 kB · gzip 60.81", "3.89 kB · gzip 1.93"],
        ["Details-*.js (lazy)", "16.57 kB · gzip 5.98", "0.21 kB · gzip 0.18"],
        ["vendor-*.js", "—", "205.14 kB · gzip 64.95"],
        ["index-*.css", "0.15 kB", "0.15 kB"],
        ["built in (자체 보고)", "5.31 s", "7.24 s"],
      ],
      { y: 3.08, colW: [2.55, 2.65, 2.65], fs: 12, rowH: 0.33, headH: 0.3 }
    );
    L.callout(s, "Vite: chunk 경계를 build.rolldownOptions 로 직접 정하고 manifest.json 으로 백엔드와 잇습니다. Next.js: 라우트 단위로 자동 분리하며 manifest 는 프레임워크 내부용입니다 [추정].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b12 config / env / modes
  {
    const s = L.base(pptx, state, {
      title: "설정·.env·mode",
      sub: "기본 설정에서 사용자 변수는 VITE_ 접두사로 노출합니다",
      img: "b12_config_env_modes",
      labels: on("b12_config_env_modes", [".env\n공통", ".env.local\ngit 제외", ".env.[mode]\n모드별", ".env.[mode]\n.local", "import.meta\n.env.VITE_*"]),
      section: SEC,
      source: `출처: ${R}06-env.txt:1-50 [실측] · vite.dev/guide/env-and-mode · nextjs.org/docs/app/guides/environment-variables · nextjs.org/docs/app/api-reference/config/next-config-js/env · 2026-12 확인 [문서]`,
      notes:
        "loadEnv 를 production 과 development 로 각각 호출해서 어느 파일의 값이 이기는지 확인했습니다. production 에서는 .env.production.local 이 가장 높고, 그다음 .env.production, .env.local, .env 순서입니다. 셸에 실제로 설정한 VITE_A 는 모든 파일을 이겼습니다. VITE_ 로 시작하지 않는 SECRET_TOKEN 은 dev 의 import.meta.env 에도 빌드 결과물에도 없었고, envPrefix 를 빈 문자열로 두면 오류로 거부됩니다. dev 에서 define 은 전역 할당이지만 build 에서는 값이 정적으로 치환됩니다. Next.js 는 .env.local 이 mode 파일보다 높고, NEXT_PUBLIC_ 값만 inline 하지만 next.config 의 env 값은 접두사 없이도 번들에 포함됩니다.",
    });
    L.code(
      s,
      [
        ["loadEnv('production',  dir, 'VITE_') → {A:\".env\", B:\".env.local\",", "h"],
        ['    C:".env.production", D:".env.production.local"}'],
        ["loadEnv('development', dir, 'VITE_') → {A:\".env\", B:\".env.local\",", "h"],
        ['    C:".env.local", D:".env.local"}'],
        ["process.env.VITE_A (셸 값) → 모든 파일을 이김", "ok"],
        ["envPrefix: '' → Error: envPrefix option contains value ''…", "bad"],
      ],
      { y: 1.45, h: 1.5 }
    );
    L.table(
      s,
      [
        ["항목", "Vite (실측)", "Next.js 16 [문서]"],
        ["우선순위", "mode.local > mode > .local > .env", ".local > NODE_ENV 파일 > .env"],
        ["노출 접두사", "VITE_ (envPrefix)", "NEXT_PUBLIC_"],
        ["dev", "module 머리의 import.meta.env 객체", "process.env.X 그대로"],
        ["build", "BookshelfProd 정적 치환 · 비밀 키 0건", "NEXT_PUBLIC_ inline · env 설정도"],
        ["define", "dev 전역 할당 → build 정적 치환", "next.config env: 접두사 없이 inline"],
      ],
      { y: 3.07, colW: [1.2, 3.65, 3.0], fs: 12, rowH: 0.4, headH: 0.3 }
    );
    L.callout(s, "Vite: import.meta.env.VITE_* 를 dev 는 객체, build 는 정적 치환으로 씁니다. Next.js: NEXT_PUBLIC_* 를 inline 하며 next.config 의 env 값은 접두사 없이도 번들에 들어갑니다 [문서].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b13 assets / CSS / glob
  {
    const s = L.base(pptx, state, {
      title: "asset·CSS·glob",
      sub: "import 뒤의 쿼리가 module 의 모양을 바꿉니다",
      img: "b13_assets_css_glob",
      labels: on("b13_assets_css_glob", ["?url\n해시 URL", "?raw\n문자열", "?inline\n·?worker", "public/\n그대로 복사", "CSS Modules\nLightning CSS", "import.meta\n.glob"]),
      section: SEC,
      source: `출처: ${R}07-assets.txt:1-40 · ${R}05-build.txt:51-58 [실측] · https://vite.dev/guide/assets · https://vite.dev/guide/features#glob-import · 2026-12 확인`,
      notes:
        "dev 서버에 쿼리를 붙여 요청하면 같은 파일이 다른 module 로 돌아옵니다. svg 에 import 쿼리를 붙이면 4kB 미만이라 data URL 문자열이 되고, raw 는 파일 본문 문자열이며, inline 은 CSS 문자열입니다. worker 는 Worker 생성자를 감싼 함수로 바뀌고, CSS Modules 는 해시 클래스 이름 객체와 스타일 갱신 코드로 바뀝니다. import.meta.glob 은 dev 에서 동적 import 객체로 펼쳐지고 build 에서는 파일별 chunk 로 분리됩니다. public 폴더는 변환 없이 루트 경로로 서빙되고 빌드 때 dist 로 복사됩니다.",
    });
    L.table(
      s,
      [
        ["쿼리 (dev, 실측)", "응답 module"],
        [M("cover.svg?import"), M('export default "data:image/svg+xml,…"  (<4 kB)')],
        [M("hello.md?raw"), "200 text/markdown — 파일 본문 문자열"],
        [M("styles.css?inline"), M('export default "body {…}"')],
        [M("work.ts?worker"), M('new Worker("/src/work.ts?worker_file&type=module")')],
        [M("App.module.css"), M('export const shelf = "_shelf_9mxd7_1"')],
        [M("import.meta.glob"), M('"./content/hello.md": () => import("/src/…?import&raw")')],
        [M("public/*"), "변환 없이 / 로 서빙, build 시 dist 로 복사 [문서]"],
      ],
      { y: 1.45, colW: [2.2, 5.65], fs: 12, rowH: 0.39, headH: 0.3 }
    );
    L.code(
      s,
      [
        ["// build 결과 (index-Ce0CBPVp.js, 실측) — glob 이 chunk 로 분리", "c"],
        ['"./content/hello.md":()=>te(()=>import(`./hello-siK0YbRw.js`),[])', "h"],
      ],
      { y: 4.62, h: 0.8 }
    );
    L.callout(s, "Vite: ?raw ?url ?worker 쿼리와 import.meta.glob 이 번들러에 내장돼 있습니다. Next.js: Turbopack 16.3+ 도 import.meta.glob 을 지원하며 쿼리 대신 turbopack.rules 로 설정합니다 [문서 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b14 Environment API
  {
    const s = L.base(pptx, state, {
      title: "Environment API",
      sub: "client·ssr 를 한 dev server 안의 환경으로 다룹니다",
      img: "b14_environment_api",
      labels: on("b14_environment_api", ["environments\n환경별 설정", "client\nenvironment", "ssr\nenvironment", "브라우저\nWebSocket HMR", "ModuleRunner\n환경 내 실행"]),
      section: SEC,
      source: `출처: ${R}08-environments.txt:1-40 [실측] · https://vite.dev/guide/api-environment · https://vite.dev/guide/api-environment-runtimes · 2026-12 확인 [문서]`,
      notes:
        "Environment API 는 client 와 ssr 같은 실행 환경을 한 설정 안에서 따로 정의하는 기능입니다. middlewareMode 로 서버를 만들어 두 환경을 출력했더니 client 는 DevEnvironment 이고 ssr 은 실행 가능한 RunnableDevEnvironment 였습니다. resolve.conditions 도 browser 와 node 로 서로 다릅니다. 앞서 본 plugin 의 this.environment.name 이 client 에서는 client, ssr 에서는 ssr 이었습니다. 다만 이 API 는 아직 Release Candidate 이며 안정 버전이 아닙니다. ssrLoadModule 은 8.4.4 에서 여전히 동작하며 future 플래그로 제거를 예고하는 단계입니다.",
    });
    L.table(
      s,
      [
        ["속성 (실측)", "client", "ssr"],
        [M("class"), M("DevEnvironment"), M("RunnableDevEnvironment")],
        ["consumer · runnable", "client · false", "server · true"],
        ["plugin 수", "32", "27"],
        [M("resolve.conditions"), "module, browser, dev|prod", "module, node, dev|prod"],
        [M("externalConditions"), "—", "node, module-sync"],
        [M("optimizeDeps"), "자동 탐색", "noDiscovery: true"],
        [M("virtual:build-info"), M('env = "client"'), M('env = "ssr"')],
      ],
      { y: 1.45, colW: [2.5, 2.65, 2.7], fs: 12, rowH: 0.36, headH: 0.3 }
    );
    L.callout(s, "Environment API 는 Release Candidate 입니다. ssrLoadModule 은 8.4.4 에서 여전히 동작하며 future.removeSsrLoadModule 로 제거를 예고합니다 [실측].", { y: 4.75, h: 0.72, tone: "amber", fs: 12, label: "상태" });
    L.callout(s, "Vite: 한 설정에서 client·ssr 환경을 선언하고 plugin 이 this.environment 로 구분합니다. Next.js: 'use client' 경계로 서버·클라이언트 그래프를 함께 컴파일하며 환경을 직접 정의하지 않습니다 [문서].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b15 SSR mechanics
  {
    const s = L.base(pptx, state, {
      title: "SSR 동작 원리",
      sub: "dev 는 runner 로 module 을 실행하고 build 는 서버 번들을 만듭니다",
      img: "b15_ssr_mechanics",
      labels: on("b15_ssr_mechanics", ["dev\nmiddleware", "build:\nclient 번들", "ssr runner\nimport 실행", "build --ssr\nserver 번들", "HTML 응답\n+ hydrate", "node server\n실행·stream"]),
      section: SEC,
      source: `출처: validation/vite-ssr/server.js:22-38 · ${R}08-environments.txt:20-60 [실측] · https://vite.dev/guide/ssr · 2026-12 확인 [문서]`,
      notes:
        "SSR 은 dev 와 build 가 다른 길을 갑니다. dev 에서는 Vite 를 middlewareMode 로 서버에 끼우고 ssr 환경의 runner 로 entry-server 를 import 해서 render 를 호출합니다. 실측으로 얻은 HTML 에 Bookshelf ssr v1.2.3 이 들어 있었습니다. build 는 클라이언트 번들과 vite build --ssr 번들 두 개를 만들고, 서버 번들은 react 같은 의존성을 외부로 남기며 11개 module 만 변환했습니다. 한 가지 함정이 있습니다. createServer 가 같은 프로세스의 NODE_ENV 를 development 로 바꿔서 이후 build 가 dev 모드로 번들되었으므로, 빌드는 별도 프로세스에서 NODE_ENV=production 으로 실행하는 편이 안전합니다.",
    });
    L.code(
      s,
      [
        ["// validation/vite-ssr/server.js 발췌", "c"],
        "vite = await createViteServer({",
        "  server: { middlewareMode: true, hmr: { server: httpServer } },",
        "  appType: 'custom' })                // HTML 은 우리가 직접 응답",
        "app.use(vite.middlewares)",
        "async function loadEntry() {",
        "  if (isProd) return import('./dist/server/entry-server.js')",
        "  const ssr = vite.environments.ssr",
        ["  return ssr.runner.import('/src/entry-server.tsx')   // ssrLoadModule 대체", "h"],
        "}",
      ],
      { y: 1.45, h: 2.1 }
    );
    L.table(
      s,
      [
        ["실측", "dev (runner)", "build --ssr"],
        ["결과", "HTML 'Bookshelf (ssr) v1.2.3'", "entry-server.js 2.29 kB · 3.16 s"],
        ["module", "ssr graph 에 9개 URL 열거", "11 modules transformed"],
        ["dep", "ssr: noDiscovery", "react·react-dom/server external"],
      ],
      { y: 3.62, colW: [0.9, 3.35, 3.6], fs: 12, rowH: 0.33, headH: 0.3 }
    );
    L.callout(s, "createServer() 가 NODE_ENV 를 development 로 바꿔 같은 프로세스의 build 가 jsxDEV 로 번들됩니다. 별도 프로세스에서 NODE_ENV=production 으로 빌드 [실측].", { y: 4.98, h: 0.58, tone: "clay", fs: 12, label: "함정" });
    L.callout(s, "Vite: SSR 은 직접 서버에 끼워 쓰는 runner·번들 구성입니다. Next.js: App Router 가 서버 렌더링과 클라이언트 번들을 한 파이프라인으로 처리합니다 [문서 R2].", { y: CY, h: CH, tone: "vite", fs: 12 });
  }

  // ───────────────────────── b16 security / bundled dev
  {
    const s = L.base(pptx, state, {
      title: "보안과 bundled dev",
      sub: "server.fs·Host·Origin 검사와 CVE-2026-140097 을 실측과 함께",
      img: "b16_security_bundled_dev",
      labels: on("b16_security_bundled_dev", ["server.fs\n.strict 보안", "bundled dev\n(8.1 exp.)", "library mode\n·legacy", "preview·CLI\n·proxy"]),
      section: SEC,
      source: `출처: ${R}09-security.txt:1-57 · ${R}cve-2026-140097.txt [실측·문서] · GHSA-p4f5-76q4-ffq7 · CISA KEV catalog · nextjs.org/blog/december-2026-security-release · 2026-12 확인`,
      notes:
        "dev 서버는 localhost 에서 돌더라도 파일을 URL 로 내어주기 때문에 검사가 필요합니다. 기본값에서는 root 밖 파일과 .env 가 403 이고, 허용하지 않은 Host 도 403 입니다. server.fs.strict 를 false 로 바꾸면 deny 목록도 함께 꺼져서 root 밖 파일뿐 아니라 .env 까지 200 으로 열린다는 것을 실측으로 확인했습니다. CVE-2026-140097(GHSA-p4f5-76q4-ffq7)은 critical 등급이며 --host 로 네트워크에 노출한 dev 서버만 영향받는 원격 코드 실행 취약점으로, 8.1.7·8.2.5·8.3.7·7.3.8·6.4.6 에서 고쳐졌고 2026-12-11 CISA KEV 에 등재되었습니다. 설치된 8.4.4 는 영향 범위 밖이지만 공격 코드는 실행하지 않았고, Beazley 의 악용 보고는 추가 정보로만 보았습니다. Next.js 도 12월에 16.5.2 보안 릴리스를 냈으므로 어느 쪽도 위험이 없다고 할 수는 없습니다.",
    });
    L.table(
      s,
      [
        ["요청 (실측)", "기본", "fs.strict:false"],
        [M("/@fs/…/SPEC.md (root 밖)"), "403", { t: "200", c: L.C.clay, b: true }],
        [M("/.env?raw"), "403", { t: "200", c: L.C.clay, b: true }],
        [M("Host: evil.example.com"), "403", "403"],
        ["WS, Origin 있음 + 토큰 없음", "400", "400"],
      ],
      { y: 1.45, colW: [4.3, 1.7, 1.85], fs: 12, rowH: 0.32, headH: 0.3 }
    );
    L.card(s, {
      x: L.LX, y: 3.2, w: 7.85, h: 1.55, tone: "clay", title: "CVE-2026-140097 (GHSA-p4f5-76q4-ffq7, critical)",
      items: [
        "영향: --host 로 네트워크에 노출한 dev server · 원격 코드 실행 [문서]",
        "패치 8.3.7·8.2.5·8.1.7·7.3.8·6.4.6 · CISA KEV 2026-12-11 등재 [문서]",
        "설치본 8.4.4 는 영향 범위 밖 — PoC 는 실행하지 않음 [미검증]",
      ],
      fs: 12,
    });
    L.bullets(
      s,
      [
        ["WS 토큰:", "Origin 헤더가 있을 때만 검사 — curl·node 는 101 통과 [소스 node.js:25865]"],
        ["bundledDev:", "experimental.bundledDev:true 응답에 bundledDevClient.mjs [실측, 실험적]"],
      ],
      { y: 4.85, h: 0.65, fs: 12, gap: 3 }
    );
    L.callout(s, "Vite: dev 서버가 fs.strict·Host·Origin 을 스스로 검사하며 --host 노출은 위험합니다. Next.js: 2026-12 보안 릴리스(16.5.2)가 있었으니 어느 쪽도 위험이 없지는 않습니다 [문서].", { y: CY, h: CH, tone: "amber", fs: 12 });
  }
};
