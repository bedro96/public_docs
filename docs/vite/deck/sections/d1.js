// Section d1: 코드 비교 I (d01–d11). Next.js 16.4.6 (validation/nextjs16-app) vs the Vite stacks built in validation/:
//   vite-spa = Vite 8 + React Router 8 (library/data mode) + TanStack Query + Hono API   (browser-rendered SPA)
//   vite-rr7 = Vite 8 + React Router 8 framework mode (loader/action/middleware on the server)
//   vite-ssr = Vite 8 + hand-written Express server + React Router static handler       (streaming SSR)
// Code excerpts are read from the real project files at BUILD time (part()), so slide code cannot drift from the validated
// sources; numbers in tables come from validation/results/nextjs16.json and validation/d1/results/*.json (read at build time).
const fs = require("fs");
const path = require("path");
const L = require("../lib");
const { C, M, B } = L;

const SEC = "코드 비교 I";
const V = path.resolve(__dirname, "../../validation");
const MAXC = 78; // QA limit for one Consolas line

const NX = "nextjs16-app";
const SPA = "vite-spa";
const RR = "vite-rr7";
const SSR = "vite-ssr";
const STACK = { [NX]: "Next.js 16.4.6", [SPA]: "vite-spa", [RR]: "vite-rr7 (RR v8)", [SSR]: "vite-ssr" };

// ───────────────────────── real-file excerpts
const has = (proj, rel) => fs.existsSync(path.join(V, proj, rel));
const must = (proj, rel) => { if (!has(proj, rel)) throw new Error(`${proj}/${rel} does not exist`); };
const mustNot = (proj, rel) => { if (has(proj, rel)) throw new Error(`${proj}/${rel} exists - slide text says it does not`); };
const readLines = (proj, file) => fs.readFileSync(path.join(V, proj, file), "utf8").split("\n");

function wrapLine(t) {
  if (t.length <= MAXC) return [t];
  const lead = t.match(/^ */)[0].length;
  if (t.trim().startsWith("//")) {
    const out = [];
    let cur = " ".repeat(lead) + "//";
    for (const w of t.trim().slice(2).trim().split(" ")) {
      if (cur.length + 1 + w.length > MAXC) { out.push(cur); cur = " ".repeat(lead) + "//"; }
      cur += " " + w;
    }
    out.push(cur);
    return out;
  }
  const ci = t.indexOf(" // ");
  if (ci > 0) return [...wrapLine(t.slice(0, ci)), ...wrapLine(" ".repeat(lead) + t.slice(ci + 1))];
  let cut = t.lastIndexOf(", ", MAXC - 2);
  if (cut > lead + 8) cut += 1;
  else if ((cut = t.lastIndexOf("({ ", MAXC - 2)) > lead + 8) cut += 2;
  else cut = t.lastIndexOf(" ", MAXC - 1);
  if (cut <= lead) throw new Error(`cannot wrap: ${t}`);
  return [t.slice(0, cut).replace(/\s+$/, ""), ...wrapLine(" ".repeat(lead + 4) + t.slice(cut).trim())];
}

// ranges: [[a,b], ...] (1-based, inclusive) or numbers. Non-adjacent ranges are joined by an "// …" marker line.
function part(proj, file, ranges, o = {}) {
  const src = readLines(proj, file);
  const rs = ranges.map((r) => (Array.isArray(r) ? r : [r, r]));
  rs.forEach(([, b]) => { if (b > src.length) throw new Error(`${proj}/${file}: line ${b} > ${src.length}`); });
  const hl = new Set(o.hl || []);
  const indOf = (a, b) => Math.min(...src.slice(a - 1, b).filter((l) => l.trim()).map((l) => l.match(/^ */)[0].length));
  const globalIndent = Math.min(...rs.map(([a, b]) => indOf(a, b)));
  const lines = [];
  let wrapped = false;
  rs.forEach(([a, b], i) => {
    if (i > 0 && a > rs[i - 1][1] + 1) lines.push(["// …", "c"]);
    const ind = o.dedentEach ? indOf(a, b) : globalIndent;
    for (let n = a; n <= b; n++) {
      const t = src[n - 1].slice(ind).replace(/\s+$/, "");
      const kind = hl.has(n) ? "h" : t.trim().startsWith("//") ? "c" : "";
      const w = wrapLine(t);
      if (w.length > 1) wrapped = true;
      w.forEach((x) => lines.push([x, kind]));
    }
  });
  const rng = rs.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(",");
  return { proj, file, lines, wrapped, label: `${STACK[proj]} · ${file}:${rng}`, ref: `${proj}/${file}:${rng}` };
}

// ───────────────────────── measured data (read, never typed)
const J = (rel) => JSON.parse(fs.readFileSync(path.join(V, rel), "utf8"));
const nextRes = J("results/nextjs16.json");
const envLeak = J("d1/results/env-leak.json").results;
const runtime = J("d1/results/runtime-checks.json").checks;
const rt = (prefix) => {
  const c = runtime.find((x) => x.check.startsWith(prefix));
  if (!c) throw new Error("runtime-checks.json: missing " + prefix);
  return c;
};
const nc = (prefix) => {
  const c = nextRes.checks.find((x) => x.name.startsWith(prefix));
  if (!c) throw new Error("nextjs16.json: missing " + prefix);
  return c;
};
const grab = (re, s) => { const m = re.exec(s); if (!m) throw new Error(`${re} not in ${s}`); return m[1]; };
const status307 = grab(/status=(\d+)/, nc("proxy.ts: /admin without cookie").detail);
const status405 = grab(/status=(\d+)/, nc("POST /api/books").detail);
const nxBook1Cache = grab(/cache-control="([^"]+)"/, nc("GET /books/1").detail);
const nxApiCache = grab(/cache-control="([^"]+)"/, nc("GET /api/books route handler").detail);
const nxImgCache = grab(/"cacheControl":"([^"]+)"/, nc("next/image").detail);
const rrAdmin = rt("vite-rr7 /admin without cookie").status;
const ssrAdmin = rt("vite-ssr /admin without cookie").status;
const spaAdmin = rt("vite-spa vite preview GET /admin").status;
const rrEnvPlain = rt("vite-rr7 prod react-router-serve plain").secretConfigured;
const rrEnvFile = rt("vite-rr7 prod react-router-serve WITH node --env-file").secretConfigured;
const ssrEnv = rt("vite-ssr prod node server.js").secretConfigured;
const spaEnv = rt("vite-spa API").secretConfigured;
const rrAsset = rt("vite-rr7 hashed asset")["cache-control"];
const rrApiCache = rt("vite-rr7 /api/books resource route")["cache-control"];
const rrDocCache = rt("vite-rr7 /books/1 document")["cache-control"];
const ssrAsset = rt("vite-ssr hashed asset")["cache-control"];
const leak = (app) => {
  const r = envLeak.find((x) => x.app === app);
  if (!r) throw new Error("env-leak.json: missing " + app);
  return { ...r, files: Object.values(r.dirs).reduce((a, d) => a + d.files, 0) };
};
if (rrEnvPlain !== false || rrEnvFile !== true || ssrEnv !== true || spaEnv !== true) throw new Error("env runtime result changed - re-read the slides");
if (rrAdmin !== 302 || ssrAdmin !== 302 || spaAdmin !== 200 || status307 !== "307" || status405 !== "405") throw new Error("status results changed - re-read the slides");
if (rrApiCache !== null || rrDocCache !== null) throw new Error("RR v8 /api/books or document now sends Cache-Control - re-read d10");
envLeak.forEach((r) => {
  if (r.secretValueFiles !== 0 || r.secretIdentifierInClient !== 0) throw new Error(`${r.app}: secret reached the client output`);
});

// ───────────────────────── image label geometry (fractions of the 4.1 x 6.1 in panel; measured with measure_boxes.py on the
// generated PNGs and listed in LABEL order; the two light grey-blue boxes the detector misses (d01 #1, d09 #1) were read off the PNG)
const GEO = {
  d01_one_line_same_app: [[0.147, 0.069, 0.853, 0.217], [0.055, 0.269, 0.440, 0.468], [0.055, 0.517, 0.438, 0.718], [0.560, 0.269, 0.942, 0.468], [0.560, 0.517, 0.941, 0.717], [0.144, 0.767, 0.853, 0.928]],
  d02_project_structure: [[0.067, 0.114, 0.454, 0.288], [0.067, 0.312, 0.453, 0.486], [0.067, 0.508, 0.453, 0.682], [0.068, 0.705, 0.452, 0.879], [0.546, 0.115, 0.931, 0.288], [0.547, 0.312, 0.931, 0.485], [0.547, 0.508, 0.931, 0.681], [0.547, 0.705, 0.931, 0.879]],
  d03_entry_html: [[0.038, 0.116, 0.483, 0.342], [0.038, 0.390, 0.484, 0.616], [0.038, 0.665, 0.484, 0.892], [0.516, 0.117, 0.959, 0.342], [0.516, 0.391, 0.959, 0.616], [0.514, 0.665, 0.962, 0.893]],
  d04_routing: [[0.056, 0.061, 0.479, 0.320], [0.521, 0.061, 0.942, 0.319], [0.089, 0.378, 0.910, 0.634], [0.086, 0.688, 0.910, 0.944]],
  d05_layouts_params: [[0.073, 0.056, 0.923, 0.251], [0.130, 0.286, 0.869, 0.480], [0.196, 0.516, 0.802, 0.710], [0.243, 0.746, 0.755, 0.941]],
  d06_data_fetching: [[0.082, 0.112, 0.462, 0.284], [0.543, 0.111, 0.918, 0.284], [0.082, 0.325, 0.462, 0.498], [0.543, 0.325, 0.918, 0.498], [0.082, 0.538, 0.462, 0.711], [0.543, 0.538, 0.918, 0.711], [0.134, 0.752, 0.868, 0.896]],
  d07_mutations: [[0.034, 0.137, 0.436, 0.455], [0.034, 0.569, 0.436, 0.866], [0.563, 0.137, 0.965, 0.455], [0.564, 0.569, 0.965, 0.866]],
  d08_route_handlers_api: [[0.181, 0.067, 0.819, 0.326], [0.058, 0.384, 0.482, 0.641], [0.517, 0.384, 0.942, 0.641], [0.179, 0.699, 0.818, 0.932]],
  d09_proxy_vs_guard: [[0.166, 0.058, 0.834, 0.238], [0.13, 0.288, 0.493, 0.467], [0.558, 0.287, 0.931, 0.467], [0.13, 0.519, 0.493, 0.7], [0.559, 0.519, 0.931, 0.7], [0.13, 0.753, 0.493, 0.933], [0.559, 0.753, 0.931, 0.933]],
  d10_caching: [[0.050, 0.066, 0.436, 0.340], [0.050, 0.363, 0.435, 0.636], [0.050, 0.659, 0.435, 0.934], [0.564, 0.066, 0.949, 0.340], [0.563, 0.363, 0.949, 0.637], [0.563, 0.659, 0.949, 0.934]],
  d11_env_vars: [[0.055, 0.108, 0.486, 0.461], [0.054, 0.538, 0.486, 0.892], [0.514, 0.108, 0.944, 0.460], [0.514, 0.539, 0.944, 0.891]],
};
// One pill per drawn box. Boxes >= 1.0 in tall: the label hangs from the top over the full width (the pictogram sits in the
// lower right); thinner boxes: label centred and stopped left of the pictogram. o.tones[i] = "dark" for light boxes.
const on = (img, texts, o = {}) => {
  const g = GEO[img], fs = o.fs ?? 11;
  if (texts.length !== g.length) throw new Error(`${img}: ${texts.length} labels for ${g.length} boxes`);
  return g.map(([x0, y0, x1, y1], i) => {
    const px = x1 - 0.095, py = y1 - 0.068;
    const bh = y1 - y0, h = (texts[i].split("\n").length * fs * 1.25 / 72 + 0.1) / 6.1, tall = bh * 6.1 >= 1.0;
    let rx = x1 - 0.03;
    const y = tall ? y0 + 0.008 : y0 + (bh - h) / 2;
    if (!tall || y + h > py - 0.004) rx = px - 0.018;
    return { x: +(x0 + 0.03).toFixed(3), y: +y.toFixed(3), w: +(rx - x0 - 0.03).toFixed(3), h: +h.toFixed(3), t: texts[i], tone: (o.tones && o.tones[i]) || "light", fs };
  });
};

// ───────────────────────── layout helpers
const LH = 0.2; // one 12pt Consolas line
const CH = 0.27; // chip height
const Y0 = 1.38;
const END_MAX = 5.9; // callout starts at 5.93

function chip(s, y, tone, text, { x = L.LX, w = L.LW } = {}) {
  const fill = tone === "nxt" ? C.nxtFill : C.viteFill;
  s.addText(text, { x, y, w, h: CH, shape: "roundRect", rectRadius: 0.05, fill: { color: fill }, line: { color: fill, width: 0 }, fontFace: L.FONT, fontSize: 12, bold: true, color: C.white, align: "left", valign: "middle", margin: [0, 0.12, 0, 0.12], lineSpacingMultiple: 1.0 });
}

// chip + code block; parts = part() results. A block with several parts gets a "// ▸ stack · file:lines" separator per part.
function block(s, y, tone, title, parts, geo) {
  const lines = [];
  parts.forEach((p) => {
    if (parts.length > 1) lines.push([`// ▸ ${p.label}`, "ok"]);
    lines.push(...p.lines);
  });
  const h = lines.length * LH + 0.2;
  chip(s, y, tone, title, geo);
  L.code(s, lines, { ...geo, y: y + CH, h });
  return { end: y + CH + h, n: lines.length };
}

// Next block on top, Vite block below. Returns the y where free space starts.
function pair(s, aTitle, aParts, bTitle, bParts, { y = Y0, gap = 0.07 } = {}) {
  const A = block(s, y, "nxt", aTitle, aParts);
  const Bk = block(s, A.end + gap, "vite", bTitle, bParts);
  if (A.n + Bk.n > 18 || Bk.end > END_MAX) throw new Error(`code block too tall: ${A.n}+${Bk.n} lines, ends at ${Bk.end.toFixed(2)}in`);
  return Bk.end;
}

const fair = (s, text, o = {}) => L.callout(s, text, { y: 5.95, h: 0.6, tone: "amber", fs: 12, label: "공정 비교", ...o });
const FAIR3 = { y: 5.86, h: 0.76 };
const note = (s, y, label, text, tone = "vite") => L.callout(s, text, { y, h: 0.5, tone, fs: 12, label });
const src = (...parts) => {
  const t = "출처: " + parts.join(" · ");
  const w = [...t].reduce((a, ch) => a + (ch.charCodeAt(0) > 0x2e7f ? 2 : 1), 0);
  if (w > 196) throw new Error(`source line too long (${w}): ${t}`);
  return t;
};
// short source tags: next = nextjs16-app, spa = vite-spa, vite-rr7 = React Router v8 framework app (leading app/ src/ routes/ folders dropped)
const rf = (...ps) => ps.map((p) => p.ref
  .replace(/^vite-spa\/(src\/(pages\/|lib\/)?)?/, "spa/")
  .replace(/^vite-rr7\/app\/(routes\/)?/, "vite-rr7/")
  .replace(/^nextjs16-app\/(app\/)?/, "next/")).join(" · ");
const TAIL = "확인 2026-12";

// real directory scan -> URL, so the d04 route list cannot drift from the app
function nextRouteLines() {
  const out = [];
  const walk = (dir) => {
    for (const e of fs.readdirSync(path.join(V, NX, dir), { withFileTypes: true })) {
      const rel = path.posix.join(dir, e.name);
      if (e.isDirectory()) walk(rel);
      else if (/^(page|route)\.tsx?$/.test(e.name)) {
        const url = "/" + dir.replace(/^app\/?/, "").replace(/\[(\w+)\]/g, ":$1");
        out.push([rel.replace(/^app\//, ""), url]);
      }
    }
  };
  walk("app");
  out.sort((a, b) => a[1].localeCompare(b[1]));
  return out.map(([f, u]) => [f.padEnd(24) + "→ " + u, f.startsWith("api/") ? "h" : ""]);
}

// directory tree; entries are [text, projectRelativePath|null, kind]
const tree = (proj, entries) => entries.map(([text, p, kind]) => { if (p) must(proj, p); return [text, kind || ""]; });

module.exports = (pptx, state) => {
  // ───────────────────────── d01 한 줄로 이해하기
  {
    const s = L.base(pptx, state, {
      title: "한 줄로 이해하기",
      sub: "같은 Bookshelf 앱을 Next.js 와 Vite 로 비교",
      img: "d01_one_line_same_app",
      labels: on("d01_one_line_same_app", ["Bookshelf 앱\n(같은 기능)", "Next.js\napp/ 라우팅", "Next.js\nAction", "Vite\nRouter", "Vite\nAPI + fetch", "같은 화면\n같은 동작"], { tones: ["dark"] }),
      section: SEC,
      source: src("validation/nextjs16-app (16.4.6, npm latest 16.5.3) · vite-spa · vite-rr7 · vite-ssr (같은 Bookshelf 앱 4종)", TAIL, "[실측] 코드 발췌", "[작성자 평가·제안] 비교 문장"),
      notes:
        "이 섹션은 같은 Bookshelf 앱을 Next.js 16 과 Vite 로 각각 만든 검증 프로젝트에서 실제 코드를 발췌해 나란히 비교합니다. 비유하면 Next.js 는 재료와 레시피가 들어 있는 밀키트이고, Vite 는 좋은 프라이팬이라 재료는 직접 고르는 방식입니다. 가장 흔한 오해는 Vite 가 라우터나 서버를 포함한다고 생각하는 것인데, Vite 자체에는 라우터도 데이터 계층도 서버 렌더링 규칙도 없습니다. 그래서 모든 슬라이드는 오른쪽 코드가 어느 스택인지 이름으로 밝히며, vite-spa 는 React Router v8 library 모드와 TanStack Query 와 Hono API 를 조합한 브라우저 렌더링 앱이고 vite-rr7 은 React Router v8 framework 모드로 서버 loader 와 action 을 쓰는 앱입니다. 각 슬라이드 아래의 공정 비교 문장은 한쪽이 기본으로 주는 것과 다른 쪽이 직접 만들어야 하는 것을 함께 적은 작성자 평가입니다.",
    });
    L.callout(s, "Vite 자체는 빌드 도구 + 개발 서버이며 라우터·데이터·운영 서버 계층이 없습니다. 오른쪽 코드는 vite-spa (Vite + React Router v8 library + TanStack Query + Hono) 또는 RR v8 = vite-rr7 (React Router v8 framework 모드) 입니다.", { y: 1.38, h: 0.8, tone: "vite", fs: 12, label: "어느 Vite?" });
    L.table(
      s,
      [
        ["기능", "Next.js 16.4.6", "Vite 쪽 (어느 스택)", "슬라이드"],
        ["라우팅·레이아웃", "app/ 폴더", "spa: createBrowserRouter · RR v8: routes.ts", "d03–d05"],
        ["데이터 읽기", "async 컴포넌트", "spa: useQuery · RR v8: loader", "d06"],
        ["변경", "Server Action", "spa: useMutation + API · RR v8: action", "d07"],
        ["API", "route.ts", "spa: Hono (별도) · RR v8: 리소스 라우트", "d08"],
        ["접근 제어", "proxy.ts", "spa: 클라이언트 가드 · RR v8: middleware", "d09"],
        ["캐시", "'use cache'", "Query staleTime · 서버 캐시는 직접", "d10"],
        ["환경 변수", "NEXT_PUBLIC_", "VITE_ (import.meta.env)", "d11"],
      ],
      { y: 2.3, colW: [1.45, 1.6, 3.8, 1.0], fs: 12, rowH: 0.4, headH: 0.34 },
    );
    fair(s, "Next.js 는 라우팅·서버·캐시를 한 묶음으로 주고, Vite 는 필요한 조각을 고르는 자유를 주는 대신 직접 조립해야 합니다.");
  }

  // ───────────────────────── d02 프로젝트 구조
  {
    mustNot(NX, "public");
    mustNot(SPA, "public");
    const nextTree = tree(NX, [
      ["├─ app/", "app"],
      ["│  ├─ layout.tsx", "app/layout.tsx"],
      ["│  ├─ page.tsx", "app/page.tsx"],
      ["│  ├─ books/[id]/page.tsx", "app/books/[id]/page.tsx"],
      ["│  ├─ api/books/route.ts", "app/api/books/route.ts", "h"],
      ["│  └─ actions.ts", "app/actions.ts"],
      ["├─ components/  lib/", "components"],
      ["├─ proxy.ts", "proxy.ts", "h"],
      ["├─ next.config.ts", "next.config.ts"],
      ["└─ assets/", "assets"],
    ]);
    const viteTree = tree(SPA, [
      ["├─ index.html", "index.html", "h"],
      ["├─ vite.config.ts", "vite.config.ts"],
      ["├─ src/", "src"],
      ["│  ├─ main.tsx", "src/main.tsx"],
      ["│  ├─ router.tsx", "src/router.tsx", "h"],
      ["│  ├─ pages/*.tsx", "src/pages/Home.tsx"],
      ["│  ├─ lib/api.ts", "src/lib/api.ts"],
      ["│  └─ assets/", "src/assets"],
      ["└─ server/app.ts  (Hono API)", "server/app.ts", "h"],
    ]);
    must(RR, "app/root.tsx");
    must(RR, "app/routes.ts");
    must(RR, "react-router.config.ts");
    must(NX, "next.config.ts");
    const s = L.base(pptx, state, {
      title: "프로젝트 구조",
      sub: "폴더 이름이 규칙인가, 설정 파일이 규칙인가",
      img: "d02_project_structure",
      labels: on("d02_project_structure", ["app/\n(라우트)", "public/\n(정적 파일)", "next.config.ts", "proxy.ts\n(루트)", "src/\n라우트·\n컴포넌트", "public/\n(정적 파일)", "vite.config.ts", "server/\n(직접 구성)"]),
      section: SEC,
      source: src("validation/nextjs16-app, vite-spa, vite-rr7 의 실제 파일 목록 (node_modules·빌드 산출물 제외)", TAIL, "[실측]", "public/ 는 규약이며 이 검증 앱은 사용하지 않음"),
      notes:
        "왼쪽은 Next.js 16 검증 앱의 실제 폴더이고 오른쪽은 vite-spa 의 실제 폴더입니다. Next.js 에서는 app 폴더 안의 파일 이름이 곧 규칙이라서 layout.tsx 와 page.tsx 와 route.ts 는 이름만으로 역할이 정해지고, 루트의 proxy.ts 도 자동으로 인식됩니다. Vite 에는 이런 이름 규칙이 없어서 진입점인 루트의 index.html 부터 라우트 정의와 서버 코드의 위치까지 팀이 정합니다. vite-spa 에서는 router.tsx 가 라우트 표이고 server 폴더의 Hono 앱이 API 입니다. React Router v8 framework 모드인 vite-rr7 은 app/routes.ts 와 root.tsx 와 react-router.config.ts 로 구조를 다시 얻습니다. 참고로 이 검증 앱들은 public 폴더 대신 assets 폴더에서 import 하는 방식을 썼습니다.",
    });
    const half = { w: 3.85 };
    chip(s, Y0, "nxt", "Next.js 16.4.6 · nextjs16-app", { x: L.LX, w: half.w });
    L.code(s, nextTree, { x: L.LX, w: half.w, y: Y0 + CH, h: nextTree.length * LH + 0.2 });
    chip(s, Y0, "vite", "Vite 쪽 · vite-spa (SPA)", { x: L.LX + 4.0, w: half.w });
    L.code(s, viteTree, { x: L.LX + 4.0, w: half.w, y: Y0 + CH, h: nextTree.length * LH + 0.2 });
    L.table(
      s,
      [
        ["항목", "Next.js 16.4.6", "Vite 쪽 (어느 스택)"],
        ["HTML 진입", "app/layout.tsx 의 <html>", "spa: index.html · RR v8: app/root.tsx"],
        ["라우트 정의", "app/ 폴더·파일 이름", "spa: router.tsx · RR v8: routes.ts"],
        ["서버 코드", "app/api · actions.ts · proxy.ts", "spa: server/app.ts (Hono) · RR v8: loader"],
        ["정적 파일", "public/ 규약 (이 앱은 assets/)", "public/ + src 에서 import (해시 파일명)"],
        ["설정", "next.config.ts · proxy.ts", "vite.config.ts · RR v8: react-router.config.ts"],
      ],
      { y: 3.92, colW: [1.2, 2.85, 3.8], fs: 12, rowH: 0.3, headH: 0.3 },
    );
    fair(s, "Next.js 는 폴더 이름이 규칙이라 구조가 자동으로 통일되고, Vite 는 구조가 자유로운 대신 폴더·라우트 위치를 팀 규약으로 정해야 합니다.");
  }

  // ───────────────────────── d03 진입 HTML
  {
    const a = part(NX, "app/layout.tsx", [[12, 13], [20, 22]], { hl: [12] });
    const b1 = part(SPA, "index.html", [[9, 10]]);
    const b2 = part(SPA, "src/main.tsx", [10], { hl: [10] });
    const b3 = part(RR, "app/root.tsx", [8, [12, 14]], { hl: [8] });
    const s = L.base(pptx, state, {
      title: "진입 HTML 은 누가 만드나",
      sub: "Next.js layout.tsx 와 Vite index.html·root.tsx",
      img: "d03_entry_html",
      labels: on("d03_entry_html", ["layout.tsx\n<html> 소유", "page.tsx\n(Server Comp.)", "서버가\nHTML 생성", "index.html\n<html> 정적", "main.tsx\ncreateRoot", "브라우저가\nmount"]),
      section: SEC,
      source: src(rf(a, b1, b2, b3), TAIL, "[실측] 코드 발췌" + (a.wrapped ? "" : ""), "[작성자 평가·제안] 공정 비교"),
      notes:
        "Next.js 의 루트 layout.tsx 는 html 과 body 를 직접 소유하고, 서버가 완성된 HTML 을 만들어 보냅니다. vite-spa 의 index.html 은 빈 div 하나와 script 태그뿐이며, main.tsx 의 createRoot 가 브라우저에서 화면을 그립니다. 같은 Vite 라도 React Router v8 framework 모드(vite-rr7)는 root.tsx 의 Layout 이 html 을 렌더링하고 서버가 그 문서를 만들어 줍니다. 즉 Vite 라서 빈 HTML 이 되는 것이 아니라 어떤 스택을 고르느냐가 결정합니다. 환경 변수 접두사도 달라서 Next.js 는 NEXT_PUBLIC_APP_NAME, Vite 는 VITE_APP_NAME 을 씁니다. 빈 HTML 은 정적 호스팅이 쉬운 장점이 있지만 첫 화면이 자바스크립트 실행에 의존한다는 점은 작성자 평가입니다.",
    });
    pair(s, "Next.js 16.4.6 · app/layout.tsx:12-13,20-22 · 서버가 <html> 을 소유", [a], "Vite 쪽 · spa: 정적 HTML + 브라우저 mount · RR v8: Layout 이 <html> 렌더", [b1, b2, b3]);
    fair(s, "Next.js 는 서버가 완성된 HTML 을 보내고, vite-spa 는 빈 div 를 JS 가 채우는 대신 정적 호스팅이 쉽습니다. RR v8·vite-ssr 은 서버 렌더링을 직접 구성합니다.");
  }

  // ───────────────────────── d04 라우팅
  {
    const a = { lines: nextRouteLines() };
    const b1 = part(SPA, "src/router.tsx", [[18, 22]], { hl: [22] });
    const b2 = part(RR, "app/routes.ts", [[5, 7]], { hl: [7] });
    if (a.lines.length !== 6) throw new Error("d04: app/ now has " + a.lines.length + " routes - re-read slide");
    const s = L.base(pptx, state, {
      title: "라우팅: 폴더 vs 라우트 표",
      sub: "파일 기반 규약과 설정 기반 라우트 정의",
      img: "d04_routing",
      labels: on("d04_routing", ["Next.js\n파일 기반", "Vite\n설정 기반", "URL 매칭\n/books/42", "화면 렌더"], { tones: ["light", "light", "dark", "light"] }),
      section: SEC,
      source: src("validation/nextjs16-app/app/ 폴더 스캔 · " + rf(b1, b2), TAIL, "[실측] 파일 목록·코드 발췌", "[작성자 평가·제안]"),
      notes:
        "Next.js 는 app 폴더를 스캔해서 page.tsx 와 route.ts 가 있는 위치를 URL 로 만듭니다. 왼쪽 목록은 검증 앱의 실제 파일을 읽어 만든 것이고 6개의 URL 이 나옵니다. 빌드 결과에는 generateStaticParams 덕분에 books/1 같은 경로가 추가로 생성됩니다. vite-spa 는 createBrowserRouter 에 라우트 객체를 직접 적고, React Router v8 framework 모드(vite-rr7)는 routes.ts 에 layout, index, route 함수로 표를 적습니다. React Router framework 모드도 fs-routes 패키지를 쓰면 파일 규약을 쓸 수 있습니다. 동적 구간 표기가 Next.js 는 [id], React Router 는 :id 로 달라서 이식할 때 바꿔야 합니다.",
    });
    pair(s, "Next.js 16.4.6 · app/ 폴더의 page.tsx·route.ts → URL (실제 파일 스캔)", [a], "Vite 쪽 · spa: createBrowserRouter · RR v8: routes.ts (framework 모드)", [b1, b2]);
    fair(s, "Next.js 는 폴더 구조가 곧 URL 이라 별도 설정이 필요 없습니다. Vite 쪽은 라우트 표를 직접 써야 하지만 한눈에 읽히고 폴더 구조와 무관하게 구성할 수 있습니다.");
  }

  // ───────────────────────── d05 레이아웃과 params
  {
    const a1 = part(NX, "app/layout.tsx", [20], { hl: [20] });
    const a2 = part(NX, "app/books/[id]/page.tsx", [9, [31, 33]], { hl: [32] });
    const b1 = part(SPA, "src/pages/Layout.tsx", [[16, 18]], { hl: [17] });
    const b2 = part(SPA, "src/pages/BookDetail.tsx", [16], { hl: [16] });
    const b3 = part(RR, "app/routes/book.tsx", [[6, 7]], { hl: [6] });
    const s = L.base(pptx, state, {
      title: "레이아웃과 params",
      sub: "{children} 와 <Outlet />, Promise 와 동기 값",
      img: "d05_layouts_params",
      labels: on("d05_layouts_params", ["Root layout", "Nested layout\n/books", "page\n/books/[id]", "params\nid = 42"], { tones: ["light"] }),
      section: SEC,
      source: src(rf(a1, a2, b1, b2, b3), TAIL, "[실측] 코드 발췌", "[작성자 평가·제안]"),
      notes:
        "Next.js 는 layout.tsx 가 children 을 받아 아래 페이지를 끼워 넣고, React Router 는 레이아웃 라우트가 Outlet 자리에 자식 라우트를 그립니다. 개념은 같지만 중첩 구조를 폴더로 표현하느냐 라우트 표의 children 으로 표현하느냐가 다릅니다. 가장 조심할 함정은 params 이며, Next.js 16 에서는 params 가 Promise 이므로 await params 로 풀어야 하고 예전 습관대로 동기 객체로 접근하면 오류가 납니다. 반대로 React Router 의 useParams 와 loader 의 params 는 동기 값이라 await 를 붙일 필요가 없습니다. 이식할 때는 한 방향으로 코드를 옮기더라도 이 차이를 체크리스트에 넣는 것이 좋습니다. 숫자 id 는 둘 다 문자열로 들어오므로 Number 변환이 필요합니다.",
    });
    pair(s, "Next.js 16.4.6 · 레이아웃의 {children} · params 는 Promise", [a1, a2], "Vite 쪽 · spa: <Outlet /> · useParams · RR v8: loader({ params }) 는 동기", [b1, b2, b3]);
    fair(s, "Next.js 16 의 params 는 Promise 라서 await 가 필요하고, React Router 의 params 는 동기 값입니다. 옮길 때 양방향으로 실수하기 쉽습니다.");
  }

  // ───────────────────────── d06 데이터 읽기
  {
    const a = part(NX, "app/page.tsx", [[15, 16], 20], { hl: [16] });
    const b1 = part(SPA, "src/pages/Home.tsx", [6], { hl: [6] });
    const b2 = part(SPA, "src/lib/api.ts", [10]);
    const b3 = part(RR, "app/routes/home.tsx", [[7, 9]], { hl: [8] });
    const s = L.base(pptx, state, {
      title: "데이터 읽기: await vs loader",
      sub: "서버 컴포넌트, 서버 loader, 브라우저 fetch",
      img: "d06_data_fetching",
      labels: on("d06_data_fetching", ["Next.js\nasync 서버", "서버에서\nawait 읽기", "RR v8\nloader", "서버에서\nloaderData", "vite-spa\nuseQuery", "브라우저\nfetch → API", "같은 목록 화면"], { tones: ["light"] }),
      section: SEC,
      source: src(rf(a, b1, b2, b3), TAIL, "[실측] 코드 발췌", "[작성자 평가·제안]"),
      notes:
        "Next.js 에서는 서버 컴포넌트가 async 함수라서 컴포넌트 안에서 바로 await getBooks 로 데이터를 읽습니다. 이 코드는 서버에서만 실행되므로 DB 나 내부 모듈을 직접 호출해도 브라우저로 나가지 않습니다. vite-spa 는 브라우저에서 useQuery 가 fetch 로 별도의 Hono API 를 호출하므로 로딩과 오류 상태를 컴포넌트에서 직접 처리합니다. React Router v8 framework 모드(vite-rr7)는 서버에서 실행되는 loader 가 데이터를 돌려주고 컴포넌트는 loaderData 를 받기만 하므로 Next.js 와 흐름이 가깝습니다. 같은 Vite 라도 SPA 와 framework 모드의 데이터 위치가 다르다는 점이 핵심입니다. TanStack Query 는 캐시와 재시도를 주지만 기본 staleTime 이 0 이라는 점은 d10 에서 다시 봅니다.",
    });
    const end = pair(s, "Next.js 16.4.6 · app/page.tsx (서버 컴포넌트가 await)", [a], "Vite 쪽 · spa: useQuery → fetch (브라우저) · RR v8: loader (서버)", [b1, b2, b3]);
    note(s, end + 0.08, "실행 위치", "Next.js 와 RR v8 은 서버에서 데이터를 읽고, vite-spa 는 브라우저에서 별도 API (Hono) 를 호출합니다.");
    fair(s, "Next.js 는 서버 컴포넌트가 DB 를 바로 읽지만, vite-spa 는 API 와 fetch 와 로딩 상태를 직접 만들어야 합니다 (대신 Query 캐시를 얻습니다).");
  }

  // ───────────────────────── d07 변경: Server Action vs POST
  {
    const a = part(NX, "app/actions.ts", [12, 23, 27], { hl: [27] });
    const b1 = part(RR, "app/routes/book.tsx", [[13, 14], 20], { hl: [20] });
    const b2 = part(SPA, "src/pages/BookDetail.tsx", [21], { hl: [21] });
    const s = L.base(pptx, state, {
      title: "변경: Server Action vs POST",
      sub: "쓰기 뒤에 화면을 새로 고치는 방법",
      img: "d07_mutations",
      labels: on("d07_mutations", ["Form 제출\n(브라우저)", "UI 갱신", "Action 또는\nPOST API", "revalidate\ninvalidate"]),
      section: SEC,
      source: src(rf(a, b1, b2), TAIL, "[실측] 코드 발췌", "[문서] Next.js mutating-data", "[작성자 평가·제안]"),
      notes:
        "Next.js 에서는 use server 파일의 addReview 같은 Server Action 이 폼의 action 으로 연결되고, 검증 앱의 ReviewForm 은 useActionState 로 이 액션을 호출합니다. 액션 안에서 DB 에 쓰고 updateTag 로 해당 캐시를 무효화하면 같은 응답에서 새 리뷰가 보입니다. React Router v8 framework 모드(vite-rr7)는 route 의 action 이 같은 역할을 하고, 액션이 끝나면 활성 loader 가 자동으로 다시 실행됩니다. vite-spa 는 useMutation 으로 POST API 를 호출하고 성공 콜백에서 invalidateQueries 로 목록을 다시 가져옵니다. Server Action 은 POST 로 직접 호출될 수 있는 공개 엔드포인트이므로 액션마다 인증과 입력 검증을 다시 해야 합니다. 이 점은 Next.js 문서의 보안 안내와 같은 방향의 작성자 평가입니다.",
    });
    const end = pair(s, "Next.js 16.4.6 · app/actions.ts ('use server' 파일의 Server Action)", [a], "Vite 쪽 · RR v8: action 후 loader 자동 재검증 · spa: useMutation + invalidate", [b1, b2]);
    note(s, end + 0.08, "주의", "Server Action 도 POST 로 직접 호출됩니다. 액션 안에서 인증·검증을 다시 확인합니다.", "clay");
    fair(s, "Server Action 은 API 와 재검증을 한 곳에 묶어 주고, vite-spa 는 POST API 와 invalidate 를 직접 연결해야 합니다 (RR v8 action 은 비슷합니다).");
  }

  // ───────────────────────── d08 라우트 핸들러와 API
  {
    const a = part(NX, "app/api/books/route.ts", [[4, 10]], { hl: [4] });
    const b1 = part(SPA, "server/app.ts", [7, 9], { hl: [9] });
    const b2 = part(RR, "app/routes/api.books.ts", [[4, 6]], { hl: [4] });
    const s = L.base(pptx, state, {
      title: "API 엔드포인트",
      sub: "route.ts, Hono API, 리소스 라우트",
      img: "d08_route_handlers_api",
      labels: on("d08_route_handlers_api", ["브라우저\n(Client)", "Next.js\nroute.ts", "별도 API 서버\n(Hono 등)", "DB / 외부 API"], { tones: ["light", "light", "dark", "dark"] }),
      section: SEC,
      source: src(rf(a, b1, b2), `nextjs16.json: GET s-maxage 정적, POST ${status405}`, TAIL, "[실측]", "[작성자 평가·제안]"),
      notes:
        `Next.js 의 route.ts 는 GET 같은 HTTP 메서드 이름의 함수를 내보내면 API 가 되고 앱과 함께 빌드되어 배포됩니다. 실측 결과 검증 앱의 GET 핸들러는 빌드 때 정적으로 처리되어 cache-control 이 ${nxApiCache} 로 나왔고, 내보내지 않은 POST 는 ${status405} 로 거절되었습니다. vite-spa 의 API 는 Vite 가 아니라 Hono 라이브러리이며, vite.config.ts 의 플러그인이 개발 서버와 preview 서버에서만 띄웁니다. vite build 는 이 훅을 호출하지 않아서 dist 에는 서버 코드가 한 줄도 들어가지 않으므로 운영에서는 API 를 따로 배포해야 합니다. React Router v8 framework 모드(vite-rr7)는 default export 가 없는 리소스 라우트로 Request 를 받아 Response 를 돌려주며 앱 빌드에 포함됩니다.`,
    });
    const end = pair(s, "Next.js 16.4.6 · app/api/books/route.ts (앱과 함께 빌드)", [a], "Vite 쪽 · spa: Hono API (dist 에 미포함) · RR v8: 리소스 라우트 loader", [b1, b2]);
    L.callout(s, `Next.js GET 은 빌드 때 정적 처리 (s-maxage=${grab(/s-maxage=(\d+)/, nxApiCache)}), POST 는 ${status405}.`, { y: end + 0.08, h: 0.4, tone: "vite", fs: 12, label: "실측" });
    L.callout(s, "Next.js route.ts 는 앱과 함께 배포됩니다. vite-spa 의 Hono API 는 dist 에 없어 따로 배포하지만 프런트(CDN)와 독립 확장이 가능하고, RR v8 리소스 라우트는 앱에 포함됩니다.", { y: 5.9, h: 0.72, tone: "amber", fs: 12, label: "공정 비교" });
  }

  // ───────────────────────── d09 proxy 와 접근 제어
  {
    const a = part(NX, "proxy.ts", [[5, 7]], { hl: [5, 6] });
    const b1 = part(RR, "app/routes/admin.tsx", [8], { hl: [8] });
    const b2 = part(SPA, "src/router.tsx", [[11, 12]], { hl: [12] });
    const s = L.base(pptx, state, {
      title: "접근 제어: proxy vs 가드",
      sub: "서버에서 막는가, 화면에서만 막는가",
      img: "d09_proxy_vs_guard",
      labels: on("d09_proxy_vs_guard", ["요청 (Request)", "Next.js\nproxy.ts", "307 /login\n또는 통과", "Vite 서버\nmiddleware", "302 /login\n또는 통과", "SPA 가드\n(브라우저)", "화면만 차단\nAPI 는 별도"], { tones: ["dark"] }),
      section: SEC,
      source: src(rf(a, b1, b2), "validation/d1/results/runtime-checks.json · nextjs16.json", TAIL, "[실측] 상태 코드", "[작성자 평가·제안] 인가 위치"),
      notes:
        `쿠키 없이 /admin 을 요청한 실측 결과는 스택마다 다릅니다. Next.js proxy.ts 는 ${status307} 으로 /login 에 보내고, React Router v8 의 route middleware(vite-rr7)와 vite-ssr 의 loader 는 ${rrAdmin} 으로 보내며, vite-spa 는 vite preview 에서 /admin 이 ${spaAdmin} 으로 index.html 을 돌려주므로 서버 차원의 차단이 없습니다. 이 세 가지는 대안이지 순서대로 거치는 단계가 아니고, 307 과 302 의 차이는 테스트 기대값이나 SEO 설정을 옮길 때 점검해야 합니다. 이 예제들은 쿠키 존재나 고정 값만 확인하는 낙관적 redirect 시연이므로 실제 인가는 데이터와 Action 경계에서 다시 확인해야 하고, vite-spa 의 가드는 화면용이라 실제 경계가 API 에 있어야 합니다. TanStack Start 는 이전 조사에서 307 이었지만 이번 검증 프로젝트로는 확정하지 못해 [미검증]입니다.`,
    });
    const end = pair(s, "Next.js 16.4.6 · proxy.ts (서버, 낙관적 redirect 시연)", [a], "Vite 쪽 (대안) · RR v8: route middleware (서버) · spa: 라우터 가드 (브라우저)", [b1, b2]);
    L.table(
      s,
      [
        ["대안 3가지", "Next proxy", "RR v8 middleware", "vite-spa 가드"],
        [B("실행 위치"), "서버, 요청 전", "서버, route 단위", "브라우저"],
        [B("쿠키 없는 /admin [실측]"), M(`${status307} → /login`), M(`${rrAdmin} → /login`), M(`${spaAdmin} index.html`)],
        [B("검사 내용 (예제)"), "쿠키 존재", "쿠키 값 == demo", "document.cookie"],
        [B("범위 지정"), "matcher 패턴", "route 의 middleware", "route 의 loader"],
        [B("실제 인가 (제안)"), "데이터·Action 안", "loader·action 안", "API 서버가 검증"],
      ],
      { y: end + 0.07, colW: [2.4, 1.75, 1.9, 1.8], fs: 12, rowH: 0.3, headH: 0.3 },
    );
    fair(s, "Next.js proxy 는 matcher 하나로 서버 경계에서 막고, RR v8 middleware 는 route 단위로 같은 효과를 줍니다. vite-spa 가드는 화면 전용이므로 API 가 실제 경계입니다.", FAIR3);
  }

  // ───────────────────────── d10 캐시
  {
    const a = part(NX, "components/Reviews.tsx", [[6, 9]], { hl: [7, 8, 9] });
    const b = part(SPA, "src/main.tsx", [8], { hl: [8] });
    const s = L.base(pptx, state, {
      title: "캐시: use cache 와 Query",
      sub: "서버 공유 캐시, HTTP 캐시, 브라우저 캐시",
      img: "d10_caching",
      labels: on("d10_caching", ["서버 측 캐시", "'use cache'\ncacheLife", "cacheTag\nupdateTag", "브라우저·CDN\nHTTP cache", "max-age\nstaleTime", "invalidate\nQueries"]),
      section: SEC,
      source: src(rf(a, b), "validation/results/nextjs16.json · validation/d1/results/runtime-checks.json", TAIL, "[실측] 헤더", "[작성자 평가·제안]"),
      notes:
        `Next.js 16 의 use cache 는 cacheComponents 를 켠 앱에서 컴포넌트나 함수의 결과를 서버에서 캐시하고, cacheLife 로 수명을, cacheTag 로 무효화 대상을 정하며 요청 사이에 공유됩니다. 반면 vite-spa 의 TanStack Query 캐시는 브라우저 탭마다 따로 있고 기본 staleTime 이 0 이라서, 검증 앱은 main.tsx 에서 30초로 직접 지정했습니다. HTTP 헤더는 실측으로 비교했습니다. Next.js 는 /books/1 이 ${nxBook1Cache}, /api/books 가 ${nxApiCache} 이고, React Router v8 framework 모드(vite-rr7)는 해시 자산에 ${rrAsset} 를 주지만 /books/1 문서와 /api/books 에는 Cache-Control 이 없습니다. vite-ssr 의 express.static 기본값은 ${ssrAsset} 라서 해시 자산에는 직접 immutable 을 지정해야 하고, 서버 공유 캐시가 필요하면 CDN 이나 Redis 를 직접 구성해야 합니다. Next.js 의 _next/static 청크 헤더는 이번에 측정하지 않아 [미검증]이며, Query 의 세밀한 staleTime·invalidate 제어는 Vite 쪽의 강점입니다.`,
    });
    const end = pair(s, "Next.js 16.4.6 · components/Reviews.tsx ('use cache' = 서버 공유 캐시)", [a], "Vite 쪽 · spa: TanStack Query 의 브라우저 캐시 (탭마다)", [b]);
    L.table(
      s,
      [
        ["관점 [실측]", "Next.js 16.4.6", "Vite 쪽 (어느 스택)"],
        ["문서 /books/1", nxBook1Cache.split(",")[0], rrDocCache === null ? "RR v8: Cache-Control 없음" : rrDocCache],
        ["API /api/books", nxApiCache.split(",")[0], rrApiCache === null ? "RR v8: Cache-Control 없음" : rrApiCache],
        ["이미지 최적화", nxImgCache.replace("public, ", "").replace(", immutable", " immutable"), "내장 이미지 서버 없음"],
        ["해시 JS (RR v8)", "_next/static: 미측정 [미검증]", rrAsset.replace("public, ", "").replace(", immutable", " immutable")],
        ["해시 JS (vite-ssr)", "-", `${ssrAsset.replace("public, ", "")} (직접 지정)`],
        ["캐시 범위", "서버 공유 ('use cache')", "spa: 브라우저 탭마다 (Query)"],
      ],
      { y: end + 0.08, colW: [1.75, 3.1, 3.0], fs: 12, rowH: 0.3, headH: 0.3 },
    );
    fair(s, "'use cache' 는 요청 간 공유 서버 캐시를 줍니다. Vite 쪽은 공유 캐시를 CDN·Redis 로 직접 구성하지만, Query 의 staleTime·invalidate 와 HTTP 캐시로 세밀하게 제어할 수 있습니다.", FAIR3);
  }

  // ───────────────────────── d11 환경 변수와 비밀 값
  {
    const a = part(NX, "lib/secret.ts", [1, 7], { hl: [7] });
    const b1 = part(SPA, "src/pages/Layout.tsx", [9], { hl: [9] });
    const b2 = part(RR, "app/routes/api.config.ts", [3], { hl: [3] });
    const nx = leak(NX), sp = leak(SPA), ss = leak(SSR), rr = leak(RR);
    const s = L.base(pptx, state, {
      title: "환경 변수와 비밀 값",
      sub: "공개 접두사와 서버 전용, 빌드 결과 검사",
      img: "d11_env_vars",
      labels: on("d11_env_vars", ["NEXT_PUBLIC_*\n브라우저 노출", "접두사 없음\n번들 미포함", "VITE_*\n브라우저 노출", "VITE_ 없음\n번들 미포함"], { tones: ["light"] }),
      section: SEC,
      source: src(rf(a, b1, b2), "validation/d1/results/env-leak.json · runtime-checks.json", TAIL, "[실측] 빌드 산출물 grep", "[작성자 평가·제안]"),
      notes:
        `서버 비밀 값을 .env 에 두고 네 가지 빌드 결과물을 직접 검색했습니다. Next.js ${nx.files}개, vite-spa ${sp.files}개, vite-ssr ${ss.files}개, React Router v8 framework 모드(vite-rr7) ${rr.files}개 파일에서 비밀 값은 0건이었고 공개 이름인 NEXT_PUBLIC_APP_NAME 과 VITE_APP_NAME 만 번들에 값으로 들어 있었습니다. 접두사는 번들에 넣을지만 정하므로, 앞의 c08 실험처럼 접두사 없는 변수도 서버 렌더링된 Client Component 가 읽으면 HTML 에 값이 나올 수 있습니다. 비밀은 Next.js 의 server-only 나 React Router v8 의 .server.ts 같은 서버 전용 모듈에만 두세요. 또 vite-rr7 을 react-router-serve 로 운영 실행하면 .env 가 올라오지 않아 secretConfigured 가 ${rrEnvPlain} 였고 node --env-file=.env 로 실행해야 ${rrEnvFile} 가 되므로, Next.js 에서 옮길 때는 운영 환경 변수 주입 절차를 확인해야 합니다.`,
    });
    const end = pair(s, "Next.js 16.4.6 · lib/secret.ts (server-only 로 서버 전용 보장)", [a], "Vite 쪽 · spa: VITE_ = 공개 · RR v8: process.env (서버 loader)", [b1, b2]);
    L.table(
      s,
      [
        ["빌드 검사 [실측]", "비밀 값 검출", "공개 이름", "서버가 비밀을 읽는 방법"],
        [B("Next.js 16.4.6"), `${nx.secretValueFiles}건 / ${nx.files}개`, `${nx.publicValueInClient}개 청크`, "process.env (.env 자동 로드)"],
        [B("vite-spa"), `${sp.secretValueFiles}건 / ${sp.files}개`, `${sp.publicValueInClient}개 파일`, "loadEnv(mode, cwd, '') → Hono"],
        [B("vite-ssr"), `${ss.secretValueFiles}건 / ${ss.files}개`, `${ss.publicValueInClient}개 파일`, "server.js 가 process.env 로 복사"],
        [B("vite-rr7 (RR v8)"), `${rr.secretValueFiles}건 / ${rr.files}개`, `${rr.publicValueInClient}개 파일`, { t: "prod: .env 미로드 → 직접 주입", c: C.clay, b: true }],
      ],
      { y: end + 0.08, colW: [1.6, 1.5, 1.2, 3.55], fs: 12, rowH: 0.3, headH: 0.32 },
    );
    fair(s, "Next.js 는 .env 를 자동으로 올리지만 Vite 서버는 직접 로드·주입해야 합니다 (RR v8 실측). VITE_ 접두사는 공개 값이 코드에서 바로 눈에 띄는 장점이 있고, 비밀은 server-only 모듈에 둡니다.", FAIR3);
  }
};
