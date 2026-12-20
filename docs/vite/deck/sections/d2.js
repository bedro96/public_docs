// Section d2: 코드 비교 II (d12-d23). Next.js 16.4.6 (validation/nextjs16-app) vs Vite 8.4.4 stacks (vite-spa, vite-ssr, vite-rr7).
// Facts re-checked 2026-12-20: validation/{nextjs16-app,vite-spa,vite-ssr,vite-rr7} files, validation/results/*, validation/d2/ probes,
// installed Next docs (node_modules/next/dist/docs), vite.dev docs, react.dev <title>, nextjs.org/blog/next-16.
const L = require("../lib");
const { C, M, B } = L;
const SEC = "코드 비교 II";

// Blank boxes of each generated panel as [x0, y0, x1, y1] fractions (measure_boxes.py + contact sheet). Index = order of the prompt `boxes`.
const GEO = {
  d12: [[0.048, 0.088, 0.448, 0.243], [0.048, 0.319, 0.448, 0.505], [0.05, 0.547, 0.448, 0.733], [0.05, 0.766, 0.448, 0.959],
        [0.554, 0.088, 0.954, 0.242], [0.554, 0.32, 0.954, 0.504], [0.554, 0.548, 0.954, 0.733], [0.552, 0.766, 0.954, 0.959]],
  d13: [[0.092, 0.067, 0.907, 0.254], [0.092, 0.297, 0.907, 0.483], [0.092, 0.527, 0.907, 0.716], [0.092, 0.758, 0.907, 0.948]],
  d14: [[0.055, 0.1, 0.513, 0.35], [0.055, 0.373, 0.514, 0.622], [0.055, 0.644, 0.514, 0.896], [0.657, 0.1, 0.943, 0.893]],
  d15: [[0.06, 0.094, 0.452, 0.344], [0.06, 0.372, 0.452, 0.622], [0.547, 0.094, 0.938, 0.344], [0.547, 0.372, 0.938, 0.623], [0.06, 0.669, 0.938, 0.905]],
  d16: [[0.05, 0.056, 0.857, 0.217], [0.301, 0.259, 0.952, 0.473], [0.3, 0.496, 0.952, 0.71], [0.3, 0.733, 0.952, 0.953]],
  d17: [[0.069, 0.154, 0.45, 0.369], [0.069, 0.393, 0.45, 0.607], [0.069, 0.632, 0.45, 0.845],
        [0.548, 0.155, 0.928, 0.368], [0.548, 0.393, 0.928, 0.607], [0.547, 0.63, 0.931, 0.848]],
  d18: [[0.076, 0.137, 0.458, 0.475], [0.076, 0.524, 0.458, 0.863], [0.541, 0.137, 0.923, 0.475], [0.541, 0.524, 0.923, 0.863]],
  d19: [[0.073, 0.088, 0.419, 0.43], [0.073, 0.563, 0.419, 0.906], [0.58, 0.087, 0.929, 0.431], [0.581, 0.563, 0.928, 0.907]],
  d20: [[0.045, 0.305, 0.438, 0.69], [0.539, 0.085, 0.955, 0.347], [0.542, 0.368, 0.955, 0.631], [0.542, 0.652, 0.955, 0.921]],
  d21: [[0.059, 0.123, 0.441, 0.347], [0.058, 0.386, 0.441, 0.61], [0.059, 0.65, 0.441, 0.873],
        [0.558, 0.122, 0.941, 0.347], [0.558, 0.386, 0.941, 0.61], [0.558, 0.65, 0.941, 0.874]],
  d22: [[0.069, 0.177, 0.483, 0.371], [0.069, 0.464, 0.483, 0.656], [0.514, 0.178, 0.928, 0.37], [0.516, 0.464, 0.928, 0.656], [0.069, 0.709, 0.928, 0.863]],
  d23: [[0.149, 0.075, 0.849, 0.214], [0.149, 0.252, 0.849, 0.392], [0.149, 0.43, 0.849, 0.575], [0.149, 0.608, 0.849, 0.746], [0.149, 0.783, 0.849, 0.924]],
};
// Label inside box i of panel id. r / b = share of the box width / height kept free (the icon in the corner).
const on = (id, i, t, { tone = "light", r = 0, b = 0, fs = 12 } = {}) => {
  const [x0, y0, x1, y1] = GEO[id][i], px = 0.012, py = 0.012;
  const w = x1 - x0, h = y1 - y0;
  return { x: x0 + px, y: y0 + py, w: w - 2 * px - r * w, h: h * (1 - b) - 2 * py, t, tone, fs };
};

// ---- bench numbers: the deck reads ONLY validation/results/bench-summary.json (made by validation/bench/summarize.mjs from
// validation/results/bench-<app>.json). A timing with no valid sample (error, load1 at start > gate, < minRuns) prints "미측정".
const fs = require("fs"), path = require("path"), cp = require("child_process");
const RES = path.join(__dirname, "../../validation/results");
const SUM_JS = path.join(__dirname, "../../validation/bench/summarize.mjs");
const SUM_PATH = process.env.BENCH_SUMMARY || path.join(RES, "bench-summary.json"); // env override = synthetic-data test
const mt = (p) => { try { return fs.statSync(p).mtimeMs; } catch { return 0; } };
if (!process.env.BENCH_SUMMARY) { // refresh a stale summary (any bench-*.json newer than it) before reading
  try {
    const newest = Math.max(0, ...fs.readdirSync(RES).filter((f) => /^bench-.+\.json$/.test(f) && f !== "bench-summary.json").map((f) => mt(path.join(RES, f))));
    if (newest > mt(SUM_PATH)) cp.execFileSync(process.execPath, [SUM_JS, "--quiet"], { stdio: "ignore" });
  } catch { /* keep the existing summary */ }
}
let SM = null;
try { SM = JSON.parse(fs.readFileSync(SUM_PATH, "utf8")); } catch { /* no summary: every timing is 미측정 */ }
const APPS = (SM && SM.apps) || {};
const BN = { next: APPS["nextjs16-app"], spa: APPS["vite-spa"], ssr: APPS["vite-ssr"], rr7: APPS["vite-rr7"] };
const GATE = SM ? SM.maxLoadGate : 4, MINRUNS = SM ? SM.minRuns : 3;
const sec = (ms) => (ms >= 10000 ? `${(ms / 1000).toFixed(0)} s` : ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`);
// timing metric -> "median\n[min–max] n=k" (or 미측정)
const tm = (b, key) => {
  const m = b && b.metrics && b.metrics[key];
  if (!m || !m.n || m.median == null) return "미측정";
  const lo = sec(m.min), hi = sec(m.max), u = hi.split(" ")[1];
  return `${sec(m.median)} · n=${m.n}\n[${lo.endsWith(" " + u) ? lo.slice(0, -u.length - 1) : lo}–${hi}]`;
};
// production-size bytes (deterministic, not load-gated); null -> 미측정
const bytes = (n) => (n == null ? "미측정" : n.toLocaleString("en-US") + " B");
const szv = (b, k) => (b && b.size && b.size[k] != null ? b.size[k] : null);
const loadInfo = (b) => (b && b.load && b.load.load1StartMax != null ? { min: b.load.load1StartMin, max: b.load.load1StartMax } : null);
// streaming probe (vite-*.json "streaming": [{ms, bytes}, ...] = shell chunk, late chunk, ...), read at build time
const streaming = (app) => {
  try {
    const st = JSON.parse(fs.readFileSync(path.join(RES, `${app}.json`), "utf8")).streaming;
    return Array.isArray(st) && st.length >= 2 ? st : null;
  } catch { return null; }
};

// Two code columns (Next left, Vite right), each 3.85in wide (<= 35 chars per line). Returns the y below the blocks.
function cmp(s, y, lt, l, rt, r) {
  const n = Math.max(l.length, r.length), h = n * 0.2 + 0.22, w = 3.85, x2 = L.LX + 4.0;
  [[L.LX, lt, C.nxtFill], [x2, rt, C.viteFill]].forEach(([x, t, f]) =>
    s.addText(t, { x, y, w, h: 0.3, shape: "roundRect", rectRadius: 0.05, fill: { color: f }, line: { color: f, width: 0 }, fontFace: L.FONT, fontSize: 12, bold: true, color: C.white, valign: "middle", margin: [0, 0.1, 0, 0.1] }));
  L.code(s, l, { x: L.LX, y: y + 0.34, w, h });
  L.code(s, r, { x: x2, y: y + 0.34, w, h });
  return y + 0.34 + h;
}

module.exports = (pptx, state) => {
  // ---------------------------------------------------------------- d12
  {
    const s = L.base(pptx, state, {
      title: "설정 파일: next.config ↔ vite.config", sub: "옵션 이름은 달라도 대응하는 자리가 있습니다",
      img: "d12_config", section: SEC,
      labels: [
        on("d12", 0, "rewrites\nredirects", { tone: "light", b: 0.3 }), on("d12", 1, "env\n(next.config)", { tone: "light", b: 0.3 }),
        on("d12", 2, "output:\n'export'", { tone: "light", b: 0.3 }), on("d12", 3, "turbopack\n옵션", { tone: "light", b: 0.3 }),
        on("d12", 4, "server.proxy", { tone: "dark", b: 0.3 }), on("d12", 5, "define\nenvPrefix", { tone: "dark", b: 0.3 }),
        on("d12", 6, "build.outDir\nbase", { tone: "dark", b: 0.3 }), on("d12", 7, "plugins[]\nresolve.alias", { tone: "dark", b: 0.3 }),
      ],
      source: "출처: validation/nextjs16-app/next.config.ts:3-8, vite-spa/vite.config.ts:30-37, d2/results/config.json [실측] · nextjs.org/docs/app/guides/static-exports (Cache Components·rewrites 미지원), vite.dev/config/shared-options, server-options [문서] · 확인 2026-12 · output:'export' 는 실행 [미검증] · 대응표는 작성자 평가·제안",
      notes: "왼쪽은 Next.js 16 의 next.config.ts, 오른쪽은 Vite 의 vite.config.ts 입니다. 이 저장소의 Next 앱은 cacheComponents 와 partialPrefetching 두 줄만 설정하고, Vite 앱은 plugin 과 proxy 와 manifest 만 설정합니다. 정적 export 는 Next 공식 문서에서 Cache Components 와 Partial Prefetching 을 끄고 쓰라고 하며 rewrites·redirects·proxy 도 지원하지 않으므로 별도 설정으로 분리했고, 이 저장소에서 export 빌드는 실행하지 않았습니다. rewrites 와 redirects 는 개발과 preview 의 server.proxy 로 일부 대응되지만 운영의 리다이렉트는 호스트나 서버가 맡습니다. 아래 표의 대응은 개념적 대응이며 일대일 치환이 아닙니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · next.config.ts", [
      ["// 앱 실제 L3-8 [실측] (주석 생략)", "c"],
      "const nextConfig: NextConfig = {",
      "  cacheComponents: true,",
      "  partialPrefetching: true,",
      "}",
      ["// [문서] 정적 export 는 별도 설정:", "c"],
      "{ output: 'export' }",
      ["// cacheComponents 는 끄고, rewrites·", "c"],
      ["// proxy 는 쓸 수 없음 (static-exports)", "c"],
    ], "Vite 8 · vite.config.ts", [
      ["// excerpt (adapted: 줄 나눔) L30-37", "c"],
      "const proxy = { '/api':",
      "  `http://127.0.0.1:${API_PORT}` }",
      "export default defineConfig({",
      "  plugins: [react(), bookshelfApi()],",
      "  server: { proxy },",
      "  preview: { proxy },",
      "  build: { manifest: true },",
      "})",
    ]);
    L.table(s, [
      ["Next.js 16", "Vite", "차이 (대응은 개념적)"],
      [M("rewrites·redirects"), M("server.proxy"), "dev·preview 전용 [문서]"],
      [M("env · NEXT_PUBLIC_"), M("VITE_ · define"), "dev 주입/build 치환 [실측]"],
      [M("output:'export'"), M("build.outDir"), "Vite 기본 산출물이 정적 dist/"],
      [M("basePath"), M("base"), "하위 경로 배포용 [문서]"],
      [M("turbopack 옵션"), M("plugins[] · alias"), "plugin 으로 확장 [문서]"],
    ], { y: y + 0.1, colW: [2.4, 2.4, 3.05], fs: 12, rowH: 0.34, headH: 0.3 });
    L.callout(s, "Next 는 설정이 한 파일에 모이지만 export 는 Cache Components 와 함께 쓸 수 없습니다. Vite 는 서버 동작을 직접 둡니다.", { y: 6.0, h: 0.5, tone: "vite", fs: 12, label: "[작성자 평가·제안]" });
  }

  // ---------------------------------------------------------------- d13
  {
    const s = L.base(pptx, state, {
      title: "TypeScript 와 경로 별칭", sub: "paths 는 Next 가 읽고, Vite 는 켜야 합니다",
      img: "d13_ts_alias", section: SEC,
      labels: [
        on("d13", 0, "import 경로\n'@/lib/db'", { tone: "dark", r: 0.2 }), on("d13", 1, "tsconfig.json\npaths (타입용)", { tone: "dark", r: 0.2 }),
        on("d13", 2, "Vite resolver\nalias · paths", { tone: "light", r: 0.2 }), on("d13", 3, "실제 파일\n/src/lib/db.ts", { tone: "dark", r: 0.2 }),
      ],
      source: "출처: validation/d2/probe-alias.mjs, results/alias.json, nextjs16-app/tsconfig.json, vite-spa/package.json [실측] · vite.dev/config/shared-options#resolve-tsconfigpaths [문서] · 확인 2026-12",
      notes: "타입스크립트 별칭은 두 가지를 구분해야 합니다. tsconfig 의 paths 는 타입 검사용이고, 번들러가 실제로 파일을 찾는 규칙은 별개입니다. Next.js 는 tsconfig 의 paths 를 읽어 import 를 해석하므로 설정이 한 곳입니다. Vite 8.4.4 에서 직접 확인한 결과, resolve.tsconfigPaths 의 기본값은 false 이고 설정 없이 vite build 는 성공했지만 개발 서버의 변환은 'Failed to resolve import' 로 실패했습니다. 두 환경의 동작이 다르다는 점이 함정이므로 resolve.tsconfigPaths 를 켜거나 resolve.alias 를 적는 것이 안전합니다. 또 next build 는 타입 검사 단계를 포함하지만 vite build 는 타입 검사를 하지 않으므로, 이 저장소의 vite-spa 는 build 스크립트에 tsc 를 앞에 붙였습니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · tsconfig.json", [
      ['"plugins": [{ "name": "next" }],', ""],
      ['"paths": { "@/*": ["./*"] }', ""],
      ["", ""],
      ["// next dev·build 가 paths 를", "c"],
      ["// 읽어 import 를 해석합니다", "c"],
      ["// → 설정 한 곳 [실측: 앱 빌드]", "c"],
    ], "Vite 8 · vite.config.ts", [
      ["// A: 설정 없음 → build OK, dev 실패", "c"],
      ["// B: tsconfig paths 사용", "c"],
      "resolve: { tsconfigPaths: true }",
      ["// → build OK, dev OK [실측]", "c"],
      ["// C: alias 직접 지정", "c"],
      "resolve: { alias: { '@': '/src' } }",
    ]);
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택"],
      [B("별칭 해석"), "paths 를 Next 가 읽음 [실측]", "미설정: build OK · dev 실패 [실측]"],
      [B("설정 위치"), "tsconfig.json 한 곳 [실측]", "tsconfig + resolve 옵션 [실측]"],
      [B("기본값"), "paths 를 항상 읽음 [실측]", "resolve.tsconfigPaths: false [실측]"],
      [B("타입 검사"), "next build 에 TypeScript 단계 포함 [실측]", "vite build 는 검사 안 함 → tsc 추가 [실측]"],
      [B("TS 변환"), "Turbopack 이 변환 [문서]", "Oxc 가 타입만 제거 [문서]"],
    ], { y: y + 0.1, colW: [1.25, 3.2, 3.4], fs: 12, rowH: 0.44, headH: 0.3 });
    L.callout(s, "Next 는 별칭 설정이 한 곳이라 간편하고 Vite 는 옵션이 명시적입니다. 첫 단계: resolve.tsconfigPaths 켜기 + build 에 tsc --noEmit 추가", { y: 6.0, h: 0.5, tone: "vite", fs: 12, label: "[작성자 평가·제안]" });
  }

  // ---------------------------------------------------------------- d14
  {
    const s = L.base(pptx, state, {
      title: "CSS: Modules · Tailwind · 전역", sub: "문법은 같고 설정 위치만 다릅니다",
      img: "d14_css_tailwind", section: SEC,
      labels: [
        on("d14", 0, "CSS Modules\n*.module.css", { tone: "dark", b: 0.3 }), on("d14", 1, "Tailwind v4\nvite 플러그인", { tone: "dark", b: 0.3 }),
        on("d14", 2, "전역 CSS\n(import)", { tone: "dark", b: 0.3 }), { ...on("d14", 3, "Vite CSS\npipeline", { tone: "dark", fs: 12 }), y: 0.42, h: 0.14 },
      ],
      source: "출처: validation/nextjs16-app/app/page.tsx, vite-spa/src/pages/BookCard.tsx, results/nextjs16.md, d2/results/css.json [실측] · Next docs 01-app/01-getting-started/11-css.md, tailwindcss.com/docs/installation/using-vite, Next docs 03-api-reference/08-turbopack.md [문서] · 확인 2026-12",
      notes: "CSS Modules 와 전역 CSS 는 두 쪽 모두 같은 문법입니다. 확장자가 module.css 이면 지역 클래스가 되고, 해시가 붙은 이름은 Next 에서는 E0kJGG_card, Vite 에서는 _card_1932s_1 처럼 형식이 다릅니다. 클래스 이름 스냅샷 테스트가 있다면 이 차이를 고려해야 합니다. Tailwind v4 는 Next 에서 postcss 플러그인을, Vite 에서는 전용 vite 플러그인을 씁니다. 두 앱 모두 Tailwind 를 쓰지 않으므로 Next 쪽 설정은 공식 문서 기준입니다. Vite 쪽은 validation/d2 의 별도 프로브에서 빌드해 확인했고, postcss 와 tailwind 설정 파일 없이도 사용한 유틸리티 네 개만 CSS 에 생성되었으며 쓰지 않은 유틸리티는 포함되지 않았습니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · Tailwind v4", [
      ["// postcss.config.mjs [문서]", "c"],
      "export default { plugins: {",
      "  '@tailwindcss/postcss': {} } }",
      ["/* app/globals.css */", "c"],
      "@import 'tailwindcss';",
      ["// layout.tsx 에서 import", "c"],
    ], "Vite 8 · Tailwind v4", [
      ["// vite.config.ts [실측 프로브]", "c"],
      "import tailwindcss from",
      "  '@tailwindcss/vite'",
      "plugins: [react(), tailwindcss()]",
      ["/* src/index.css */  @import", "c"],
      "@import 'tailwindcss';",
    ]);
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택"],
      [B("CSS Modules"), "page.module.css → E0kJGG_card [실측]", "BookCard.module.css → _card_1932s_1 [실측]"],
      [B("Tailwind v4"), "@tailwindcss/postcss [문서]", "@tailwindcss/vite · 설정 파일 불필요 [실측]"],
      [B("전역 CSS"), "layout.tsx 에서 import [문서]", "main.tsx 에서 import (styles.css) [실측]"],
      [B("해시 이름 형식"), "E0kJGG_card (hash_class) [실측]", "_card_1932s_1 (_class_hash_n) [실측]"],
      [B("CSS 변환기"), "Turbopack: Lightning CSS 사용 [문서]", "PostCSS 기본, lightningcss 선택 [문서]"],
    ], { y: y + 0.1, colW: [1.45, 3.1, 3.3], fs: 12, rowH: 0.46, headH: 0.3 });
    L.callout(s, "Next 는 CSS 를 번들러가 내장 처리하고, Vite 는 transformer 를 고를 수 있습니다. lightningcss 전환은 이 저장소에서 실행하지 않았습니다 [미검증].", { y: 5.98, h: 0.52, tone: "amber", fs: 12, label: "[작성자 평가·제안]" });
  }

  // ---------------------------------------------------------------- d15
  {
    const s = L.base(pptx, state, {
      title: "이미지·폰트 처리", sub: "next/image 는 요청 시, Vite 는 빌드 시",
      img: "d15_images_fonts", section: SEC,
      labels: [
        on("d15", 0, "next/image\n자동 최적화", { tone: "dark", b: 0.3 }), on("d15", 1, "next/font\nself-host 자동", { tone: "dark", b: 0.3 }),
        on("d15", 2, "asset import\n+ imagetools", { tone: "dark", b: 0.3 }), on("d15", 3, "@fontsource\n또는 @font-face", { tone: "dark", b: 0.3 }),
        on("d15", 4, "리사이즈·포맷 변환은\n빌드 plugin 몫", { tone: "dark", b: 0 }),
      ],
      source: "출처: validation/nextjs16-app/app/about/page.tsx, vite-spa/src/pages/Layout.tsx, results/nextjs16.md, vite-spa.json, d2/results/assets.json [실측] · Next docs images·fonts·static-exports, vite.dev/guide/assets [문서] · 확인 2026-12",
      notes: "이미지 최적화는 두 스택의 구조 차이가 가장 잘 드러나는 곳입니다. next/image 는 서버가 요청 시점에 리사이즈와 webp 변환을 하고 장기 캐시 헤더를 붙입니다. 이 저장소에서 3840 폭을 요청하니 webp 가 6,326 바이트, 원본 PNG 가 7,834 바이트였습니다. 다만 두 파일은 서로 다른 해상도를 담을 수 있어 단순 비교용이 아닙니다. Vite 는 import 한 이미지에 해시 이름만 붙여 내보내고 4 KiB 미만 파일은 data URI 로 인라인합니다. 리사이즈와 변환이 필요하면 vite-imagetools 같은 빌드 plugin 을 추가하며, 별도 프로브에서 814 KB 짜리 PNG 를 폭 300 의 webp 로 바꾸니 12 KB 가 되었습니다. 크기를 줄인 것은 리사이즈의 효과가 함께 들어 있으므로 단순 포맷 비교로 읽으면 안 됩니다. 정적 export 에서 next/image 를 쓰려면 custom loader 가 필요합니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · about/page.tsx", [
      ["// excerpt (adapted: style·줄 나눔)", "c"],
      "import Image from 'next/image'",
      "import shelf from",
      "  '@/assets/shelf.png'",
      "<Image src={shelf} priority",
      "  alt=\"Colorful books on a shelf\" />",
      ["// next/font [문서] (앱 미사용)", "c"],
    ], "Vite 8 · Layout.tsx", [
      ["// excerpt (adapted: 줄 나눔)", "c"],
      "import cover from",
      "  '../assets/cover.png'",
      "<img src={cover}",
      "  alt=\"Bookshelf cover\"",
      "  width={96} height={54} />",
      ["// imagetools: ?w=300&format=webp", "c"],
    ]);
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택"],
      [B("사용 API"), "next/image 컴포넌트 [실측]", "일반 <img src={import}> [실측]"],
      [B("변환 시점"), "요청 시 webp 변환·캐시 (6,326 B vs PNG 7,834 B) [실측]", "빌드 때 해시 이름 (cover-BgdRU4ac.png), 4 KiB 미만은 인라인 [실측]"],
      [B("리사이즈"), "내장 처리 → 설정이 적음 [문서]", "imagetools: PNG 814,193 B → webp 12,064 B (w=300 포함) [실측] · 직접 통제"],
      [B("정적 export"), "next/image 는 custom loader 필요 [문서]", "해당 없음 — 정적 dist/"],
      [B("폰트"), "next/font: 빌드 시 self-host [문서]", "@fontsource-variable/inter: woff2 7개를 해시 이름으로 emit [실측]"],
    ], { y: y + 0.08, colW: [1.15, 3.2, 3.5], fs: 12, rowH: 0.5, headH: 0.3 });
  }

  // ---------------------------------------------------------------- d16
  {
    const s = L.base(pptx, state, {
      title: "메타데이터와 SEO", sub: "<head> 관리는 프레임워크 기능입니다",
      img: "d16_metadata_seo", section: SEC,
      labels: [
        on("d16", 0, "검색 크롤러  <head> 요구", { tone: "dark", b: 0 }), on("d16", 1, "Next.js 서버\nMetadata API", { tone: "light", r: 0.2 }),
        on("d16", 2, "SPA 클라이언트\n<title>·Helmet", { tone: "light", r: 0.2 }), on("d16", 3, "Vite + SSR\nhead API", { tone: "dark", r: 0.2 }),
      ],
      source: "출처: validation/nextjs16-app/app/layout.tsx, app/books/[id]/page.tsx, vite-spa/index.html, vite-rr7/app/root.tsx [실측] · react.dev/reference/react-dom/components/title, reactrouter.com [문서] · 확인 2026-12 · 라우트별 meta 는 앱에서 실행하지 않음 [미검증]",
      notes: "검색 크롤러와 공유 미리보기는 HTML 의 head 를 읽기 때문에 메타데이터 처리 방식이 중요합니다. Next.js 는 metadata 객체와 generateMetadata 함수를 서버에서 평가해 head 를 만들어 줍니다. 이 저장소의 앱도 title 템플릿과 책별 generateMetadata 를 씁니다. Vite SPA 는 index.html 의 정적 title 이 전부이고, React 19 는 어느 컴포넌트에서 렌더한 title 도 head 로 올려 주지만 크롤러가 자바스크립트를 실행해야 합니다. React Router 는 라우트의 meta 함수를 지원하지만 이 저장소 앱은 루트의 title 만 사용하므로 라우트별 meta 는 문서 기준으로만 적었습니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · books/[id]/page.tsx", [
      ["// excerpt (adapted: 줄 나눔) L15-19", "c"],
      "export async function",
      "generateMetadata({ params }: Props)",
      "  : Promise<Metadata> {",
      "  const { id } = await params",
      "  const book = await getBook(id)",
      "  return { title: book?.title",
      "    ?? 'Not found' }",
      "}",
    ], "Vite 8 · vite-rr7 [문서]", [
      ["// 앱 미사용 — reactrouter.com", "c"],
      "export const meta = ({ data }) => [",
      "  { title: data.book.title },",
      "]",
      ["// root.tsx L12-13 [실측]", "c"],
      "<title>{import.meta.env",
      "  .VITE_APP_NAME}</title><Meta />",
    ]);
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택"],
      [B("기본 방식"), "metadata 객체 + title 템플릿 [실측]", "index.html 정적 title [실측]"],
      [B("라우트별"), "generateMetadata 가 책 제목 생성 [실측]", "rr7: meta export [문서] · 앱은 루트 title 만 [실측]"],
      [B("head 생성"), "서버가 head 생성 [실측]", "spa: 브라우저 JS · rr7: SSR [문서]"],
      [B("vite-ssr"), "—", "정적 title, 라우트별 API 없음 [실측]"],
      [B("React 19 <title>"), "해당 없음 (Metadata API 사용)", "컴포넌트에서 렌더해 head 로 호이스트 [문서]"],
    ], { y: y + 0.1, colW: [1.5, 3.1, 3.25], fs: 12, rowH: 0.44, headH: 0.3 });
    L.callout(s, "Next 는 서버에서 head 를 만들어 주는 편의가 강점이고, Vite 는 라이브러리·구성에 자유도가 있습니다. 라우트별 meta 는 앱에서 실행하지 않았습니다 [미검증].", { y: 6.0, h: 0.5, tone: "amber", fs: 12, label: "[작성자 평가]" });
  }

  // ---------------------------------------------------------------- d17
  {
    const s = L.base(pptx, state, {
      title: "에러 경계와 streaming", sub: "error.tsx·loading.tsx ↔ ErrorBoundary·Suspense",
      img: "d17_errors_streaming", section: SEC,
      labels: [
        on("d17", 0, "error.tsx", { tone: "dark", b: 0.3 }), on("d17", 1, "loading.tsx\n+ Suspense", { tone: "dark", b: 0.3 }),
        on("d17", 2, "서버 streaming\n기본 제공", { tone: "dark", b: 0.3 }),
        on("d17", 3, "ErrorBoundary\nerrorElement", { tone: "light", b: 0.3 }), on("d17", 4, "Suspense\nfallback", { tone: "light", b: 0.3 }),
        on("d17", 5, "프레임워크가\nstreaming 제공", { tone: "dark", b: 0.3 }),
      ],
      source: "출처: validation/nextjs16-app/app/books/[id]/page.tsx, vite-rr7/app/root.tsx, routes/book.tsx, results/vite-ssr.json, vite-rr7.json, nextjs16.md [실측] · Next docs 03-file-conventions/error.md, loading.md [문서] · 확인 2026-12",
      notes: "에러 처리와 로딩 상태는 두 스택이 거의 같은 React 기능을 씁니다. Next.js 는 파일 이름 규약으로 error.tsx 와 loading.tsx 를 두면 경계가 자동으로 생기고, 16.3 부터 error 컴포넌트가 retry 속성을 받습니다. Vite 쪽은 React Router 의 ErrorBoundary 내보내기와 Suspense 에 Await 를 직접 씁니다. Cache Components 를 켠 Next 에서는 런타임 데이터를 Suspense 밖에서 읽으면 정적 페이지 생성 단계에서 빌드가 실패한다는 점을 이 저장소에서 실제로 확인했습니다. streaming 시간은 두 Vite 앱에서만 측정했고, 앱마다 시험용 지연이 달라 스택끼리 비교하면 안 됩니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16", [
      ["// error.tsx 'use client' [문서]", "c"],
      "export default function Error(",
      "  { error, retry }) {",
      "  return <button onClick={retry}>",
      "    다시 시도</button> }",
      ["// page.tsx L25-27 (adapted: 줄 나눔)", "c"],
      "<Suspense fallback={",
      "  <p className=\"muted\">",
      "    Loading book...</p>}>",
      "  <BookDetails params={params} />",
      "</Suspense>",
    ], "Vite 8 · vite-rr7", [
      ["// root.tsx L29-31 (축약·줄 나눔)", "c"],
      "export function ErrorBoundary({",
      "  error }: Route.ErrorBoundaryProps)",
      "  const status =",
      "    isRouteErrorResponse(error)",
      "    ? error.status : 500 /* … */",
      ["// book.tsx L54-62 (축약·줄 나눔)", "c"],
      "<Suspense fallback={<p data-testid=",
      "  \"related-fallback\">Loading…</p>}>",
      "  <Await resolve={related}>",
    ]);
    const stRow = (name, app, note) => {
      const st = streaming(app);
      if (!st) return [B(name), "미측정", "미측정", note];
      return [B(name), `${st[0].ms} ms`, `${st[1].ms} ms (Δ${st[1].ms - st[0].ms})`, `chunk ${st.length}개 · ${note}`];
    };
    L.table(s, [
      ["스택", "shell 도착", "늦은 chunk", "비고"],
      stRow("vite-ssr", "vite-ssr", "renderToPipeableStream [실측]"),
      stRow("vite-rr7", "vite-rr7", "React Router [실측]"),
      [B("Next.js 16"), "미측정", "미측정", "Suspense 밖 런타임 데이터는 build 실패 [실측]"],
    ], { y: y + 0.1, colW: [1.3, 1.4, 1.9, 3.25], fs: 12, rowH: 0.4, headH: 0.3 });
    s.addText("시험용 지연·환경이 앱마다 다르고 작은 앱 1개 결과여서 스택 간 비교는 금지합니다.", { x: L.LX, y: 6.0, w: L.LW, h: 0.3, fontFace: L.FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
  }

  // ---------------------------------------------------------------- d18
  {
    const s = L.base(pptx, state, {
      title: "인증과 i18n", sub: "proxy.ts·[locale] ↔ 라우터 가드·i18next",
      img: "d18_auth_i18n", section: SEC,
      labels: [
        on("d18", 0, "인증\nproxy.ts·쿠키", { tone: "light", b: 0.3 }), on("d18", 1, "i18n\n[locale] 세그먼트", { tone: "light", b: 0.3 }),
        on("d18", 2, "인증\n라우터 가드", { tone: "dark", b: 0.3 }), on("d18", 3, "i18n\ni18next 등", { tone: "dark", b: 0.3 }),
      ],
      source: "출처: validation/nextjs16-app/proxy.ts:4-13, vite-spa/src/router.tsx:9-14, vite-rr7/app/routes/admin.tsx, results/nextjs16.md, vite-spa.json, vite-rr7.json [실측] · Next docs 02-guides/authentication.md, internationalization.md [문서] · npm view react-i18next 18.0.4 · 확인 2026-12 · i18n 은 실행 [미검증]",
      notes: "인증은 어디서 막느냐가 핵심입니다. Next.js 16 은 middleware 를 대체한 proxy.ts 에서 쿠키 유무만 보고 리다이렉트하는데, 공식 가이드도 이를 빠른 낙관적 체크로 설명하므로 실제 권한 검증은 데이터 접근이나 Server Action 쪽에서 해야 합니다. Vite SPA 의 라우터 가드는 브라우저에서 도는 코드라서 화면만 보호하고, 실제 경계는 API 서버여야 합니다. 이 저장소의 vite-rr7 앱은 서버에서 실행되는 route middleware 를 쓰며, 세 앱 모두 쿠키 없이 admin 에 가면 login 으로 가는 검사를 통과했습니다. i18n 은 Next 공식 가이드가 proxy 의 로케일 협상과 lang 세그먼트를 안내하고, Vite 쪽은 i18next 같은 라이브러리를 직접 연결해야 하며 이 부분은 실행하지 않았습니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · proxy.ts excerpt", [
      ["// L4-13 (adapted: 줄 나눔·타입 생략)", "c"],
      "export function proxy(request) {",
      "  if (!request.cookies.has(",
      "    'session'))",
      "    return NextResponse.redirect(",
      "      new URL('/login', request.url))",
      "  return NextResponse.next()",
      "}",
    ], "Vite 8 · vite-spa 가드", [
      ["// router.tsx L9-14 (adapted: 줄 나눔)", "c"],
      "function requireSession() {",
      "  const ok = document.cookie",
      "    .split('; ')",
      "    .includes(SESSION_COOKIE)",
      "  if (!ok) throw redirect('/login')",
      "  return null",
      "}",
    ]);
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택"],
      [B("인증 경계"), "proxy.ts: Node 서버에서 요청 전 redirect [실측]", "spa: 브라우저 가드 · rr7: route middleware(서버) [실측]"],
      [B("성격"), "쿠키 유무만 보는 낙관적 체크 — 권한 검증은 data·action 에서 [문서]", "spa 가드는 UI 보호만, 경계는 API 서버 [실측]"],
      [B("적용 범위"), "config.matcher 로 /admin 지정 [실측]", "라우트 loader(spa) · middleware(rr7) [실측]"],
      [B("i18n"), "proxy 로케일 협상 + app/[lang]/ 세그먼트 [문서]", "i18next·react-i18next 직접 연결 [미검증]"],
      [B("쿠키 없이 /admin"), "307 → /login (proxy.ts) [실측]", "vite-spa·vite-rr7 모두 login 으로 이동 [실측]"],
    ], { y: y + 0.08, colW: [1.35, 3.25, 3.25], fs: 12, rowH: 0.5, headH: 0.3 });
  }

  // ---------------------------------------------------------------- d19
  {
    const s = L.base(pptx, state, {
      title: "개발 경험: Fast Refresh ↔ HMR", sub: "저장 → 변환 → boundary 수락 → state 유지",
      img: "d19_dev_experience", section: SEC,
      labels: [
        on("d19", 0, "파일 저장", { tone: "light", b: 0.3 }), on("d19", 1, "화면 갱신\nstate 유지", { tone: "light", b: 0.3 }),
        on("d19", 2, "변경 모듈\n변환·전송", { tone: "dark", b: 0.3 }), on("d19", 3, "HMR boundary\n수락", { tone: "light", b: 0.3 }),
      ],
      source: "출처: validation/results/bench-summary.json (← bench-*.json), nextjs16.md [실측] · validation/checks/e-hmr.mjs, results/checks.md (Vite 8.4.4 WS 프레임) [실측] · vite.dev/guide/api-hmr, Next docs 03-architecture/fast-refresh.md [문서] · 확인 2026-12 · 작은 앱 1개, 시간은 load 게이트(≤" + GATE + ") 통과분만",
      notes: "두 스택 모두 파일을 저장하면 바뀐 모듈만 변환해서 브라우저에 보냅니다. React 컴포넌트만 내보내는 파일을 고치면 해당 파일만 다시 렌더되고 state 가 유지되며, React 트리 밖의 모듈을 고치면 그 모듈을 import 한 쪽으로 전파되거나 전체 새로고침으로 바뀔 수 있습니다. Vite 에서는 웹소켓으로 js-update 가 오고 수락하는 모듈이 import 체인에 없으면 full-reload 로 바뀌는 것을 이 저장소에서 프레임 단위로 확인했습니다. 표의 지연 시간은 벤치 하네스 결과를 빌드 때 읽어 채우며, 부하가 높았거나 유효한 반복이 부족하면 미측정으로 표시합니다. 작은 앱 한 개의 결과이므로 일반화하면 안 되고, 300페이지 독립 벤치에서는 두 도구의 차이가 오차 범위였습니다.",
    });
    L.steps(s, [
      ["저장.", "파일 시스템 watcher 가 변경을 감지합니다."],
      ["변환·전송.", "변경된 모듈만 변환해 WebSocket 으로 보냅니다."],
      ["boundary 수락.", "import 체인에 수락 모듈이 없으면 full-reload [실측]."],
      ["갱신.", "컴포넌트 편집은 state 유지, 트리 밖 모듈은 전파·reload [문서]."],
    ], { y: 1.42, rowH: 0.36, fs: 12, tone: "vite" });
    L.table(s, [
      ["항목", "Next.js 16", "vite-spa", "vite-rr7"],
      [B("컴포넌트 편집 → 화면"), tm(BN.next, "hmrAllMs"), tm(BN.spa, "hmrAllMs"), tm(BN.rr7, "hmrAllMs")],
      [B("컴포넌트 편집 시 state"), "Fast Refresh: 파일만 갱신, 유지 [문서]", "react-refresh: 유지 [문서]", "react-refresh: 유지 [문서]"],
      [B("트리 밖 모듈 편집"), "importer 재실행, 트리 밖이면 full reload [문서]", "수락 모듈 없으면 full-reload [실측]", "Vite HMR 규칙 동일 [문서]"],
      [B("WS 프레임"), "—", "js-update · full-reload · css-update [실측]", "/@vite/client 없음 [실측]"],
      [B("Next 참고 run (load≈3.5)"), "client 39 ms [25–81] n=10 · server 187 ms n=5 [실측]", "—", "—"],
    ], { y: 2.98, colW: [1.45, 2.3, 2.0, 2.1], fs: 12, rowHs: [0.52, 0.5, 0.5, 0.5, 0.52], headH: 0.3 });
    L.callout(s, "작은 앱 1개 결과이며 환경(2 vCPU)에 따라 달라집니다. 독립 벤치(FocusReactive, 300페이지): Vite 258 ms vs Next 264 ms — 오차 범위.", { y: 5.92, h: 0.5, tone: "amber", fs: 12, label: "공정성" });
  }

  // ---------------------------------------------------------------- d20
  {
    const s = L.base(pptx, state, {
      title: "빌드 결과와 청크 분할", sub: "dynamic import 는 같고, 크기 표는 앱마다 다릅니다",
      img: "d20_build_chunking", section: SEC,
      labels: [
        on("d20", 0, "vite build\n(Rolldown)", { tone: "light", r: 0.1 }), on("d20", 1, "entry\nchunk", { tone: "dark", r: 0.2 }),
        on("d20", 2, "vendor\nchunk", { tone: "dark", r: 0.2 }), on("d20", 3, "async chunk\ndynamic import", { tone: "dark", r: 0.2 }),
      ],
      source: "출처: validation/nextjs16-app/components/RatingHistogram.tsx:8-13, vite-spa/src/router.tsx:26, checks/h-chunking.mjs:30 [실측] · results/bench-summary.json 의 size (← bench-*.json, d2/results/bench-*.json 바이트, nextjs16.md:60) [실측] · vite.dev/guide/build, config/build-options [문서] · 확인 2026-12 · 앱 기능 범위가 달라 직접 비교 금지",
      notes: "코드 분할의 출발점은 두 스택 모두 동적 import 입니다. Next.js 의 RatingHistogram 은 버튼을 눌렀을 때 import() 로 histogram 모듈을 불러오고, Vite 앱의 Admin 페이지는 라우트의 lazy 로 지연 로딩합니다. Vite 8 에서는 manualChunks 객체 형태가 에러가 되었고, rolldownOptions 의 output.codeSplitting.groups 로 vendor 청크를 만들면 modulepreload 까지 따라 붙는 것을 확인했습니다. 크기 표의 값은 모두 바이트이며 진입 HTML 이 참조하는 JS 만 더한 결정적인 수치라 부하와 무관합니다. 앱마다 기능 범위가 달라 우열을 매기는 표가 아니고, Next 의 첫 로드 JS 에는 프레임워크 런타임도 들어 있다는 점을 감안해야 합니다.",
    });
    const y = cmp(s, 1.42, "Next.js 16 · import() excerpt", [
      ["// RatingHistogram L8-13 (주석 생략)", "c"],
      "async function load() {",
      "  const { buildHistogram } =",
      "    await import('@/lib/histogram')",
      "  setBuckets(buildHistogram(ratings))",
      "}",
    ], "Vite 8 · h-chunking.mjs L30", [
      ["// rolldownOptions.output [실측]", "c"],
      "{ codeSplitting: {",
      "    groups: [{ name: 'vendor',",
      "      test: /node_modules/ }] } }",
      ["// router.tsx L26 (줄 나눔)", "c"],
      "lazy: () => import(",
      "  './pages/Admin.tsx')",
    ]);
    const rowOf = (name, b, note) => [B(name), bytes(szv(b, "jsRaw")), bytes(szv(b, "jsGzip")), szv(b, "jsFiles") == null ? note : `JS ${szv(b, "jsFiles")}개 · ${note}`];
    L.table(s, [
      ["스택 [실측]", "JS (raw)", "gzip", "범위"],
      rowOf("Next 16 (/)", BN.next, "첫 로드"),
      rowOf("vite-spa", BN.spa, "entry"),
      rowOf("vite-ssr", BN.ssr, "client entry"),
      rowOf("vite-rr7", BN.rr7, "HTML 참조"),
    ], { y: y + 0.1, colW: [1.5, 1.9, 1.6, 2.85], fs: 12, rowH: 0.4, headH: 0.32 });
    s.addText("raw/gzip = 진입 HTML 이 참조하는 JS 합계 (gzip level 9, 지연 청크 제외). 바이트는 결정적이며 앱 기능 범위가 달라 직접 비교 금지.", { x: L.LX, y: 5.72, w: L.LW, h: 0.5, fontFace: L.FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: L.LS });
  }

  // ---------------------------------------------------------------- d21
  {
    const s = L.base(pptx, state, {
      title: "배포 형태 비교", sub: "정적 · Node 서버 · 서버리스/Edge",
      img: "d21_deploy_shapes", section: SEC,
      labels: [
        on("d21", 0, "next start\nNode 서버", { tone: "dark", b: 0.3 }), on("d21", 1, "export\n정적 out/", { tone: "dark", b: 0.3 }),
        on("d21", 2, "standalone\n최소 Node 번들", { tone: "dark", b: 0.3 }), on("d21", 3, "node server.js\n직접 SSR", { tone: "light", b: 0.3 }),
        on("d21", 4, "vite build\n정적 dist/", { tone: "light", b: 0.3 }), on("d21", 5, "Nitro preset\n서버리스·Edge", { tone: "dark", b: 0.3 }),
      ],
      source: "출처: validation/results/nextjs16.md, vite-ssr/package.json, vite-rr7/package.json, vite-spa.json [실측] · Next docs 02-guides/static-exports.md, self-hosting.md, 17-deploying.md, vite.dev/guide/static-deploy [문서] · 확인 2026-12 · export·standalone·Nitro 는 실행 [미검증]",
      notes: "배포 형태는 세 가지로 나누어 보면 비교가 쉽습니다. 정적 호스팅은 Next.js 의 output export 와 Vite 의 기본 build 결과가 해당하며, 서버 기능을 쓰지 않을 때의 선택입니다. Next 의 export 는 Cache Components 와 rewrites 와 proxy 를 지원하지 않는다고 공식 문서에 적혀 있어 해당 기능을 켠 앱에는 그대로 쓸 수 없습니다. Node 서버로는 Next.js 의 next start 와 standalone 출력, Vite 앱의 express 서버나 react-router-serve 가 있습니다. 이 저장소에서는 next start, vite-ssr 의 node server.js, vite-rr7 의 react-router-serve 를 실제로 실행해 보았고 export 와 standalone 과 Nitro preset 은 문서 기준입니다. 서버리스와 Edge 는 호스팅 어댑터에 따라 달라지므로 대상 플랫폼 문서를 먼저 확인하십시오.",
    });
    L.table(s, [
      ["형태", "Next.js 16", "Vite 스택"],
      [B("정적 호스팅"), "output:'export' → out/ [문서]", "vite build → dist/ [실측]"],
      [B("정적 제약"), "Cache Components·rewrites·proxy·Server Actions 미지원 [문서]", "서버 기능이 없으면 제약 없음 · SPA fallback 은 호스트 설정 [문서]"],
      [B("Node 서버"), "next start [실측] · standalone 최소 번들 [문서]", "vite-ssr: node server.js · rr7: react-router-serve [실측]"],
      [B("배포 단위"), ".next/ + public + node_modules [실측]", "dist/ (spa) · build/ (rr7) [실측]"],
      [B("서버리스·Edge"), "플랫폼 어댑터 [문서]", "Nitro preset·플랫폼 어댑터 [미검증]"],
    ], { y: 1.42, colW: [1.35, 3.2, 3.3], fs: 12, rowH: 0.52, headH: 0.32 });
    cmp(s, 4.62, "Next.js 16 · 실행", [
      "next build && next start",
      ["# 정적: output: 'export' → out/", "c"],
      ["# 최소 서버: output: 'standalone'", "c"],
    ], "Vite 8 · 실행", [
      "vite build && vite preview",
      "NODE_ENV=production node server.js",
      "react-router-serve ./build/server/",
    ]);
    L.callout(s, "정적 export 는 Next 에서 기능 제약이 있고 Vite 는 기본 산출물이 정적입니다. 반대로 서버 기능이 필요하면 Next 가 내장 서버를 제공합니다.", { y: 5.9, h: 0.5, tone: "amber", fs: 12, label: "[작성자 평가]" });
  }

  // ---------------------------------------------------------------- d22
  {
    const s = L.base(pptx, state, {
      title: "실측 결과: 작은 앱 1개", sub: "중앙값 [min–max] · 환경 명시 · 벤더 주장은 따로",
      img: "d22_measured_results", section: SEC,
      labels: [
        on("d22", 0, "cold start", { tone: "dark", b: 0.3 }), on("d22", 1, "production\nbuild", { tone: "dark", b: 0.3 }),
        on("d22", 2, "HMR\n업데이트", { tone: "dark", b: 0.3 }), on("d22", 3, "bundle\nsize", { tone: "dark", b: 0.3 }),
        on("d22", 4, "작은 앱 1개 결과\n일반화 금지", { tone: "light", b: 0 }),
      ],
      source: "출처: validation/results/bench-summary.json (← bench-*.json, validation/bench/summarize.mjs), nextjs16.md:60 [실측] (npm 최신 Next 16.5.3 은 미측정) · 벤더: nextjs.org/blog/next-16, rolldown.rs/guide/introduction [문서] · 독립: FocusReactive (R3 S42) · 확인 2026-12",
      notes: "이 슬라이드의 시간 값은 bench.mjs 하네스가 남긴 JSON 을 summarize.mjs 가 집계한 bench-summary.json 에서 빌드 때 읽어 채웁니다. 시작 시점의 load1 이 게이트(" + GATE + ")를 넘었거나 오류가 난 반복은 제외하고, 유효한 반복이 " + MINRUNS + "번 미만인 항목은 미측정으로 표시합니다. 환경 줄에는 머신 사양과 기록된 load1 범위를 함께 적었으며, 작은 앱 한 개의 결과이므로 일반화할 수 없습니다. 바이트 수치는 결정적이고 build CPU 시간(user+sys)은 일을 한 양을 재므로 부하의 영향이 작지만, 벽시계 시간 값은 같은 머신에서도 부하에 따라 달라질 수 있습니다. 벤더가 주장하는 배율은 측정 환경과 기준이 달라 별도 줄로 분리했고 이 저장소에서 재현한 값이 아닙니다. 어느 쪽이 더 빠르다고 결론 내리지 마시고, 자신의 코드와 하드웨어로 다시 재어 보시기 바랍니다.",
    });
    const sysb = BN.next || BN.spa || BN.ssr || BN.rr7;
    const sy = sysb && sysb.system ? sysb.system : (SM && SM.machine) || {};
    const pk = sy.packages || {};
    const loads = Object.values(BN).map(loadInfo).filter(Boolean);
    const above = Object.values(BN).reduce((n, b) => n + ((b && b.load && b.load.runsAboveGate) || 0), 0);
    const total = Object.values(BN).reduce((n, b) => n + ((b && b.load && b.load.runsTotal) || 0), 0);
    const loadTxt = loads.length ? `${Math.min(...loads.map((l) => l.min)).toFixed(1)}–${Math.max(...loads.map((l) => l.max)).toFixed(1)} (초과 ${above}/${total}회 제외)` : "기록 없음";
    const cpu = sy.cpuModel ? sy.cpuModel.replace(/\(R\)|CPU /g, "").replace(/^Intel /, "").replace(/ @ .*/, "").replace(/\s+/g, " ") : "CPU 미기록";
    const chromeVer = sy.chrome ? sy.chrome.replace("Google Chrome ", "Chrome ").replace(/\.\d+\.\d+\.\d+$/, "") : "Chrome 미기록";
    s.addText(`환경 [실측]: ${cpu} · ${sy.cpuCores || "?"} vCPU · ${sy.ramGiB || "?"} GiB · Node ${(sy.node || "?").replace("v", "")} · ${chromeVer} · Next ${pk.next || "?"} · React ${pk.react || "?"} · Vite 8.4.4 · 시작 load1 ${loadTxt}`,
      { x: L.LX, y: 1.38, w: L.LW, h: 0.5, fontFace: L.FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: L.LS });
    const METRICS = ["devFirst200Ms", "hmrAllMs", "buildWallMs", "buildCpuMs"];
    const got = ["next", "spa", "ssr", "rr7"].reduce((n, k) => n + METRICS.filter((m) => BN[k] && BN[k].metrics && BN[k].metrics[m] && BN[k].metrics[m].n > 0).length, 0);
    const row = (label, key) => [B(label), tm(BN.next, key), tm(BN.spa, key), tm(BN.ssr, key), tm(BN.rr7, key)];
    L.table(s, [
      ["항목", "Next.js 16", "vite-spa", "vite-ssr", "vite-rr7"],
      row("dev 시작→첫 200", "devFirst200Ms"),
      row("HMR (컴포넌트 편집)", "hmrAllMs"),
      row("build 벽시계", "buildWallMs"),
      row("build CPU 시간", "buildCpuMs"),
      [B("JS gzip"), bytes(szv(BN.next, "jsGzip")), bytes(szv(BN.spa, "jsGzip")), bytes(szv(BN.ssr, "jsGzip")), bytes(szv(BN.rr7, "jsGzip"))],
    ], { y: 1.92, colW: [1.85, 1.5, 1.5, 1.5, 1.5], fs: 12, rowHs: [0.5, 0.5, 0.5, 0.5, 0.36], headH: 0.3 });
    s.addText(`시간 칸 ${got}/${METRICS.length * 4} 측정 · 벽시계는 load1 ≤ ${GATE}·오류 없는 반복만(유효 ${MINRUNS}회 미만은 미측정) · build CPU = user+sys, 게이트 없음 · JS gzip 결정적`,
      { x: L.LX, y: 4.62, w: L.LW, h: 0.46, fontFace: L.FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: L.LS });
    L.callout(s, "Turbopack: 빌드 2–5×, Fast Refresh 최대 5–10× (webpack 대비). Rolldown: Rollup 대비 10–30×. 기준·환경이 달라 이 저장소에서 재현하지 않았습니다.", { y: 5.14, h: 0.54, tone: "amber", fs: 12, label: "벤더 주장 [문서]" });
    L.callout(s, "작은 앱 1개 결과, 일반화 금지. 독립 벤치(FocusReactive, 300페이지, Vite 8.2.1 vs Next 16.3.1): dev 시작 2.9 s vs 4.6 s, HMR 258 vs 264 ms 는 오차 범위.", { y: 5.76, h: 0.6, tone: "clay", fs: 12, label: "주의" });
  }

  // ---------------------------------------------------------------- d23
  {
    const s = L.base(pptx, state, {
      title: "비교 요약표 (13개 항목)", sub: "작성자 평가·제안 라벨이 붙은 줄은 의견입니다",
      img: "d23_compare_summary", section: SEC,
      labels: [
        on("d23", 0, "구조·라우팅", { tone: "dark" }), on("d23", 1, "데이터·서버 기능", { tone: "dark" }),
        on("d23", 2, "dev·build 경험", { tone: "dark" }), on("d23", 3, "배포·운영", { tone: "dark" }),
        on("d23", 4, "작성자 평가·제안", { tone: "moss" }),
      ],
      source: "출처: d12–d22 의 실측·문서 근거 · validation/results/bench-summary.json 의 size (바이트만, 결정적) · 확인 2026-12 · 마지막 열의 평가는 작성자 평가·제안",
      notes: "마지막 표는 앞선 열한 장의 내용을 열세 개 항목으로 압축한 것입니다. 각 칸의 근거는 해당 슬라이드의 출처와 태그를 따르며, 마지막 열은 근거가 아니라 작성자 평가와 제안이라는 점을 구분해 읽어 주십시오. dev 경험 항목에는 시작 속도나 HMR 순위를 적지 않았고, 시간 측정값은 d22 의 표에서 환경과 함께 확인하셔야 합니다. 평가는 이 저장소의 작은 앱과 공식 문서에 근거한 것이어서 규모나 요구가 다른 프로젝트에는 그대로 적용되지 않습니다. 서버 기능과 캐시처럼 Next 가 기본 제공하는 영역은 Vite 에서 프레임워크 선택에 달려 있고, 이 부분은 직접 실행해 보지 않았습니다. 결론은 우열이 아니라, 어떤 항목을 직접 구성할 준비가 되었는가로 정하시기를 권합니다.",
    });
    const kb = (n) => (n == null ? "미측정" : `${(n / 1000).toFixed(1)} kB gz`);
    const gzs = [BN.spa, BN.ssr, BN.rr7].map((b) => szv(b, "jsGzip")).filter((n) => n != null);
    const gzRange = gzs.length ? `${(Math.min(...gzs) / 1000).toFixed(1)}–${(Math.max(...gzs) / 1000).toFixed(1)} kB gz` : "미측정";
    L.table(s, [
      ["항목", "Next.js 16", "Vite 스택", "작성자 평가·제안"],
      [B("라우팅"), "app/ 파일 규약", "react-router 등 선택", "동급 비교는 Vite+FW"],
      [B("설정"), "next.config.ts", "vite.config.ts·plugin", "비슷"],
      [B("TS·별칭"), "paths 자동, tsc 내장", "tsconfigPaths: true + tsc 추가", "Next 가 간편"],
      [B("CSS"), "Modules·postcss", "Modules·vite plugin", "비슷"],
      [B("이미지·폰트"), "next/image·font", "import + plugin", "Next 가 간편"],
      [B("메타데이터"), "metadata API", "프레임워크별 (rr7 meta)", "Next 가 간편"],
      [B("에러·streaming"), "error·loading 규약", "ErrorBoundary·Suspense", "비슷"],
      [B("인증·i18n"), "proxy.ts·[lang]", "가드·middleware·i18next", "선택 폭은 Vite"],
      [B("dev 경험"), "Fast Refresh (d19)", "HMR (d19)", "시간은 d22 참조 (일반화 금지)"],
      [B("build·청크"), "Turbopack 내장", "Rolldown·codeSplitting", "설정 자유도 Vite"],
      [B("번들 크기"), `첫 로드 ${kb(szv(BN.next, "jsGzip"))}`, gzRange, "앱 범위 달라 보류"],
      [B("배포"), "start·export·standalone", "정적 dist/·node 서버", "정적이면 Vite 단순"],
      [B("서버 기능·캐시"), "RSC·'use cache' 내장", "프레임워크 선택 [미검증]", "Next 내장"],
    ], { y: 1.4, colW: [1.35, 2.2, 2.25, 2.05], fs: 12, rowH: 0.355, headH: 0.32 });
  }
};
