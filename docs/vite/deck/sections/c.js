// Section c: Next.js 16 아키텍처 (c01-c09). Reader knows Next.js 13-15, so every slide states what is NEW/CHANGED in 16 and
// contrasts it with Vite ("Vite 에서는"). Versions: validation pin next 16.4.6 [실측], npm latest 16.5.3 (2026-12-17).
// Every code block is an excerpt of validation/nextjs16-app (line numbers cited) or of its real build/probe output
// (validation/results/nextjs16-*.log, validation/c/results/*). Cross-refs (b05, d10, e08 ...) are slide ids of SLIDEMAP.md.
const fs = require("fs");
const path = require("path");
const L = require("../lib");
const { M, B } = L;
const SEC = "Next.js 16 아키텍처";
const NXDIR = path.resolve(__dirname, "../../validation/nextjs16-app");

// Excerpt of a real validation file, read at build time: ranges = [a, b] | n (1-based, inclusive); non-adjacent ranges get a
// "// …" marker. Lines are verbatim; a line over 78 chars must be given in `adapt` ({lineNo: shortened text}) and the caller
// then labels the block "(adapted)".
function ex(file, ranges, { hl = [], adapt = {} } = {}) {
  const src = fs.readFileSync(path.join(NXDIR, file), "utf8").split("\n");
  const rs = ranges.map((r) => (Array.isArray(r) ? r : [r, r]));
  const out = [];
  rs.forEach(([a, b], i) => {
    if (i > 0 && a > rs[i - 1][1] + 1) out.push(["// …", "c"]);
    for (let n = a; n <= b; n++) {
      const t = adapt[n] ?? src[n - 1].replace(/\s+$/, "");
      if (t.length > 78) throw new Error(`${file}:${n} has ${t.length} chars - pass it in adapt`);
      out.push([t, hl.includes(n) ? "h" : t.trim().startsWith("//") ? "c" : ""]);
    }
  });
  return out;
}

// Outer rectangles of the blank boxes of each MAI panel ([x0, y0, x1, y1], fractions of the 4.1 x 6.1 in panel) measured
// from deck/images/<id>.png with measure_boxes.py, in the reading order of deck/prompts/c.json `boxes`.
const GEO = {
  c01_one_line: [[0.114, 0.064, 0.886, 0.187], [0.113, 0.209, 0.887, 0.336], [0.113, 0.359, 0.886, 0.485], [0.111, 0.509, 0.886, 0.636], [0.111, 0.659, 0.885, 0.787], [0.113, 0.81, 0.885, 0.931]],
  c02_turbopack: [[0.076, 0.07, 0.459, 0.321], [0.541, 0.07, 0.924, 0.321], [0.076, 0.371, 0.459, 0.624], [0.541, 0.371, 0.924, 0.624], [0.076, 0.674, 0.459, 0.927], [0.539, 0.674, 0.924, 0.927]],
  c03_rsc_flow: [[0.089, 0.074, 0.91, 0.305], [0.089, 0.353, 0.91, 0.554], [0.089, 0.598, 0.91, 0.771], [0.089, 0.809, 0.912, 0.959]],
  c04_cache_components: [[0.102, 0.218, 0.487, 0.467], [0.513, 0.218, 0.897, 0.468], [0.102, 0.526, 0.487, 0.776], [0.513, 0.527, 0.897, 0.776]],
  c05_use_cache_api: [[0.065, 0.149, 0.483, 0.349], [0.516, 0.15, 0.932, 0.349], [0.067, 0.39, 0.933, 0.61], [0.067, 0.652, 0.483, 0.851], [0.516, 0.652, 0.933, 0.851]],
  c06_proxy_ts: [[0.17, 0.108, 0.829, 0.327], [0.054, 0.386, 0.488, 0.595], [0.509, 0.386, 0.945, 0.595], [0.17, 0.654, 0.827, 0.872]],
  c07_actions_handlers: [[0.05, 0.041, 0.949, 0.343], [0.05, 0.395, 0.483, 0.655], [0.516, 0.395, 0.949, 0.655], [0.05, 0.701, 0.483, 0.958], [0.516, 0.701, 0.949, 0.958]],
  c08_build_output_runtime: [[0.054, 0.389, 0.435, 0.581], [0.568, 0.08, 0.945, 0.273], [0.567, 0.294, 0.945, 0.488], [0.568, 0.509, 0.945, 0.701], [0.568, 0.724, 0.945, 0.915]],
  c09_config_async_apis: [[0.09, 0.207, 0.449, 0.386], [0.55, 0.208, 0.906, 0.386], [0.092, 0.412, 0.449, 0.59], [0.55, 0.413, 0.906, 0.59], [0.098, 0.621, 0.442, 0.79], [0.55, 0.617, 0.906, 0.795]],
};
// One white pill per blank box. Boxes >= 1.0 in tall: the pill hangs from the top over the full width (the pictogram sits in the
// lower-right corner, the upper half of every box is empty); shorter boxes: pill centred vertically and stopped left of the pictogram.
const on = (img, texts, o = {}) => {
  const g = GEO[img], fs = o.fs ?? 11;
  if (texts.length !== g.length) throw new Error(`${img}: ${texts.length} labels for ${g.length} boxes`);
  return g.map(([x0, y0, x1, y1], i) => {
    const bh = y1 - y0, h = (texts[i].split("\n").length * fs * 1.25 / 72 + 0.1) / 6.1, tall = bh * 6.1 >= 1.0;
    const y = tall ? y0 + 0.012 : y0 + (bh - h) / 2;
    const rx = tall ? x1 - 0.025 : x1 - 0.14;
    return { x: +(x0 + 0.025).toFixed(3), y: +y.toFixed(3), w: +(rx - x0 - 0.025).toFixed(3), h: +h.toFixed(3), t: texts[i], tone: o.tone || "light", fs };
  });
};

module.exports = (pptx, state) => {
  // ───────────────────────── c01 한 줄로 이해하기
  {
    const s = L.base(pptx, state, {
      title: "한 줄로 이해하기",
      sub: "컴파일러·라우터·렌더러·캐시·서버를 한 번들로",
      img: "c01_one_line",
      labels: on("c01_one_line", ["Next.js 16\n올인원 번들", "서버 런타임\n+ 배포", "cache\n('use cache')", "renderer\nRSC·streaming", "router\nApp Router", "compiler\nTurbopack"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/nextjs16-app (next 16.4.6 [실측], npm latest 16.5.3) · validation/c/results/c-probe.json · research/R2_next16.md §3.6 · nextjs.org/blog/next-16 · 확인 2026-12 · [실측][문서]",
      notes:
        "이 섹션은 Next.js 13에서 15까지 써 본 분을 대상으로 하므로 App Router 기초는 다시 설명하지 않고, 16에서 달라진 점과 Vite와 대비되는 지점만 짚습니다. Next.js는 컴파일러, 라우터, 렌더러, 캐시, 요청 경계, 서버 런타임을 한 번들로 제공하는 프레임워크이고, Vite는 그중 컴파일러와 dev 서버에 해당하는 층입니다. 이 문서의 실측 기준은 validation 폴더에 고정한 next 16.4.6이고 npm latest는 이미 16.5.3인데, 같은 앱을 두 버전으로 빌드했을 때 route 표는 동일했습니다. 흔한 오해가 두 가지 있습니다. 첫째, 설치된 react는 19.2.9지만 App Router는 next 안에 들어 있는 19.3.0-canary를 사용합니다. 둘째, next build --help에는 --turbopack 플래그가 여전히 남아 있고, Turbopack을 끄는 옵션은 --webpack입니다.",
    });
    L.table(
      s,
      [
        ["계층", "Next.js 16 에서 달라진 점", "Vite 에서는"],
        [B("컴파일러"), "Turbopack 이 dev·build 기본 (opt-out: --webpack)", "Rolldown 하나로 build, dev 는 요청 시 변환"],
        [B("라우터"), "App Router: layout dedup·incremental prefetch", "내장 없음 → React Router 등 (e03)"],
        [B("렌더러"), "RSC·streaming, 번들된 React 19.3 canary", "내장 없음 → plugin-rsc (e08)"],
        [B("캐시"), "Cache Components + 'use cache'", "내장 없음 → HTTP·Query 캐시 (d10)"],
        [B("요청 경계"), "proxy.ts (Node runtime 고정)", "서버 미들웨어를 직접 구성 (d09)"],
        [B("서버·배포"), "next start · standalone · adapters", "프레임워크·Nitro 가 담당 (e10)"],
      ],
      { y: 1.45, colW: [1.25, 3.7, 2.9], fs: 12, rowH: 0.5, headH: 0.38 }
    );
    L.callout(s, "'Next.js 16.4 는 React 19.2 를 씁니다' 는 반쪽짜리 설명입니다. 설치된 react 패키지는 19.2.9 이고, App Router 는 next 에 번들된 19.3.0-canary 를 씁니다 [실측]", { x: L.LX, y: 5.1, w: 3.85, h: 1.35, tone: "clay", fs: 12, label: "오해 1" });
    L.callout(s, "'--turbopack 플래그는 제거됐다' 는 틀린 설명입니다. 플래그는 남아 있고(next build --help), Turbopack 을 끄는 옵션은 --webpack 입니다 [실측]", { x: L.LX + 4.0, y: 5.1, w: 3.85, h: 1.35, tone: "amber", fs: 12, label: "오해 2" });
  }

  // ───────────────────────── c02 Turbopack
  {
    const s = L.base(pptx, state, {
      title: "Turbopack: dev·build 기본",
      sub: "16 에서 기본이 된 Rust 번들러, Vite 8 과의 구조 차이",
      img: "c02_turbopack",
      labels: on("c02_turbopack", ["entry 에서\n모듈 그래프", "dev: 요청 시\nESM 변환", "함수 단위\n증분 계산", "pre-bundle\n캐시", "filesystem\n캐시 저장", "build:\nRolldown"]),
      section: SEC,
      source: "출처: validation/results/nextjs16-build.log · nextjs16.json · c/results/c-next-build-help.txt · research/R2_next16.md §2.1 · nextjs.org/docs/app/api-reference/config/next-config-js/turbopackFileSystemCache · 확인 2026-12 · [실측][문서]",
      notes:
        "Next.js 16부터 Turbopack이 next dev와 next build의 기본 번들러입니다. 실측한 빌드 로그 첫 줄이 Next.js 16.4.6 (Turbopack)이고, 같은 앱을 --webpack으로 빌드하면 헤더가 (webpack)으로 바뀝니다. 구조상 가장 큰 차이는 dev와 production이 같은 엔진이라는 점이고, 반면 Vite 8의 dev는 번들 없이 요청 시 변환하고 build만 Rolldown이 맡습니다. Turbopack은 함수 단위로 증분 계산한 결과를 .next/cache/turbopack에 남기며, 이 앱에서 콜드 44초가 웜 2.9초가 되었지만 부하가 큰 머신에서는 87초가 나오므로 절대 성능이 아니라 캐시의 효과로만 보셔야 합니다. Fast Refresh는 부하 3.5에서 중앙값 39.1ms, 부하 25에서 314ms로 측정되어 환경에 따라 크게 달라지며 Vite와의 같은 조건 비교는 d19와 d22에서 다룹니다. 16.5가 말하는 4.2배 빠른 컴파일은 벤더 주장이라 검증하지 못했고 [미검증]으로 둡니다.",
    });
    L.table(
      s,
      [
        ["관점", "Turbopack (16.4.6)", "Vite 8.4.4"],
        [B("dev 방식"), "route 를 요청하면 그 route 를 컴파일 [실측]", "요청한 모듈만 ESM 으로 변환 (b02)"],
        [B("증분 단위"), "함수 단위 재계산·캐시 [문서]", "모듈 단위 invalidate·HMR (b06)"],
        [B("디스크 캐시"), ".next/cache/turbopack, dev·build 기본 on", "node_modules/.vite/deps 사전 번들 (b05)"],
        [B("dev ↔ prod"), "같은 엔진 (next build 도 Turbopack)", "dev 는 변환, build 는 Rolldown (b10)"],
        [B("끄기"), "--webpack · webpack 설정 있으면 build 실패", "해당 없음 (8 에서 Rollup 교체)"],
        [B("설정 위치"), "최상위 turbopack (16 에서 이동)", "build.rolldownOptions (b10)"],
      ],
      { y: 1.45, colW: [1.25, 3.5, 3.1], fs: 12, rowH: 0.43, headH: 0.36 }
    );
    L.code(
      s,
      [
        ["▲ Next.js 16.4.6 (Turbopack)", "h"],
        "✓ Compiled successfully in 14.6s",
        "  Finished TypeScript in 4.9s",
        "✓ Generating static pages using 1 worker (21/21) in 846ms",
        ["# cold 44s → warm 2.9s (.next/cache 유지, 2 vCPU, 작은 앱 [실측])", "c"],
      ],
      { y: 4.7, h: 1.2 }
    );
    L.callout(s, "Next.js dev Fast Refresh 는 중앙값 39.1 ms (10회, full reload 0, 부하 3.5), 부하 25 에서는 314 ms 였습니다. Vite 와의 비교는 d19.", { y: 5.9, h: 0.6, tone: "moss", fs: 12, label: "Next.js 실측" });
  }

  // ───────────────────────── c03 RSC 렌더 흐름
  {
    const s = L.base(pptx, state, {
      title: "App Router 렌더 흐름",
      sub: "Server Components → Flight → HTML → hydration",
      img: "c03_rsc_flow",
      labels: on("c03_rsc_flow", ["Server\nComponents", "RSC payload\n(Flight)", "HTML stream\n(SSR)", "hydration\n'use client'"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/c/results/c-probe.json · validation/c/probe.mjs (next start :3181) · nextjs.org/blog/next-16 · 확인 2026-12 · [실측][문서]",
      notes:
        "렌더 흐름 자체는 13부터 같습니다. 서버에서 Server Component를 실행하고, 그 결과를 Flight라는 payload로 직렬화하고, 같은 payload로 HTML을 만들어 스트리밍한 뒤, use client 경계만 하이드레이션합니다. RSC: 1 헤더로 요청하면 content-type이 text/x-component이고 6105바이트의 Flight 줄이 오며, 클라이언트 컴포넌트는 I[...] 모듈 참조로만 전달됩니다. HTML에는 같은 payload가 self.__next_f.push 호출 9개로 인라인됩니다. 16에서 달라진 부분은 prefetch로, 빌드 때 세그먼트 단위로 쪼갠 .segments 파일을 만들어 두고 layout을 중복 없이 한 번만 받습니다. Vite는 RSC를 모르는 번들러이므로 이 포맷과 스트리밍은 프레임워크가 소유하고, plugin-rsc가 이를 environment로 분리해 구현하는 방법은 e08에서 봅니다.",
    });
    L.steps(
      s,
      [
        ["Server Component 실행", "— async 함수가 서버에서만 돌고 번들에 없음"],
        ["Flight payload", "— RSC: 1 요청 → text/x-component, 6105 B, x-nextjs-cache: HIT"],
        ["HTML stream", "— 같은 payload 가 self.__next_f.push ×9 로 HTML 에 인라인"],
        ["hydration", "— 'use client' 는 I[22016,[\"$2\"],\"\"] 처럼 모듈 참조만 전달"],
      ],
      { y: 1.45, rowH: 0.5, fs: 12, tone: "nxt" }
    );
    L.code(
      s,
      [
        ["$ curl -H 'RSC: 1' :3181/books/1      # content-type: text/x-component", "c"],
        '1:"$Sreact.fragment"',
        '2:"/_next/static/chunks/3l5l8-x2c57rc.js"',
        '3:I[22016,["$2"],""]',
        'c:I[97367,["$2"],"OutletBoundary"]',
        'd:"$Sreact.suspense"',
      ],
      { y: 3.55, h: 1.4 }
    );
    L.callout(s, "16 에서 달라진 점: layout 을 한 번만 받는 dedup + 세그먼트 단위 incremental prefetch. 빌드 산출물 books/1.segments/ 에 _tree·_full 이 실제로 생깁니다 [실측].", { y: 5.05, h: 0.7, tone: "moss", fs: 12, label: "NEW" });
    L.callout(s, "Flight 포맷·streaming 은 프레임워크 몫입니다. Vite 자체는 RSC 를 모릅니다 (e08, e09).", { y: 5.85, h: 0.6, tone: "vite", fs: 12, label: "Vite 에서는" });
  }

  // ───────────────────────── c04 Cache Components
  {
    const s = L.base(pptx, state, {
      title: "Cache Components: 셸과 구멍",
      sub: "PPR 을 흡수한 모델, route 기호 ○ ◐ ƒ",
      img: "c04_cache_components",
      labels: on("c04_cache_components", ["정적 셸\n(미리 렌더)", "'use cache'\n캐시된 조각", "동적 구멍\n(Suspense)", "요청 시\nstream 채움"], { fs: 11 }),
      section: SEC,
      source: "출처: validation/nextjs16-app/app/page.tsx:10-23 · validation/results/nextjs16-build.log · nextjs16.md §1.3 · nextjs.org/docs/app/api-reference/config/next-config-js/cacheComponents · 확인 2026-12 · [실측][문서]",
      notes:
        "cacheComponents를 켜면 route는 정적 셸과 동적 구멍으로 나뉩니다. 그래서 15 시절의 동그라미, 검은 점, 람다 세 가지 분류 설명은 이 설정에서 맞지 않습니다. 실제 빌드 표에는 정적을 뜻하는 ○와 셸에 동적 구멍이 있는 ◐만 나타나고, ●는 나오지 않으며 ƒ는 route가 아니라 Proxy 줄에만 붙었습니다. 규칙은 cookies, connection, params 같은 요청 시점 데이터를 Suspense 안에서만 읽는 것이며, 이 앱의 RequestClock이 그 예입니다. 이 앱의 books/[id] 페이지는 처음에 await params를 Suspense 밖에 두어서 dev에서 instant-shell-url-data 에러가 로그에 찍혔지만 빌드는 통과했고, 본문을 Suspense로 감싸 고쳤습니다. 문서에는 cacheComponents와 partialPrefetching이 다음 major 릴리스에서 모든 곳에 켜지고 옵션이 제거된다고 나와 있어, 지금 켜 두는 쪽이 이후 이행이 쉽습니다.",
    });
    L.table(
      s,
      [
        ["기호", "빌드 범례 (원문)", "이 앱에서 실제로"],
        [B("○"), "prerendered as static content", "/about · /login · /api/books · /books/1"],
        [B("◐"), "static HTML + dynamic server-streamed", "/ · /admin · /books/[id] (미생성 id)"],
        [B("ƒ"), "빈 셸 = 사실상 동적 [문서]", "route 에는 없음, Proxy 줄에만 [실측]"],
        [B("●"), "범례에 없음 (cacheComponents on)", "이 앱 build 표에 나타나지 않음 [실측]"],
      ],
      { y: 1.45, colW: [0.7, 3.45, 3.7], fs: 12, rowH: 0.36, headH: 0.34 }
    );
    L.code(
      s,
      [
        ["// app/page.tsx:10-13, 21-23 (excerpt, adapted: 긴 JSX 속성은 … 로 줄임)", "c"],
        ...ex("app/page.tsx", [[10, 13], [21, 23]], {
          hl: [11],
          adapt: {
            12: '  return <p className="muted" …>Rendered … {new Date().toISOString()}</p>',
            21: "<Suspense fallback={<p className=\"muted\" …>Loading request clock...</p>}>",
          },
        }),
      ],
      { y: 3.35, h: 1.95 }
    );
    L.callout(s, "await params 를 Suspense 밖에 두면 dev 에서 instant-shell-url-data 에러. build 는 통과 [실측]", { x: L.LX, y: 5.45, w: 3.85, h: 1.0, tone: "clay", fs: 12, label: "함정" });
    L.callout(s, "Vite 의 build 출력은 route 별 렌더 전략 표가 아니라 chunk 표입니다 (b11). 정적/동적 여부는 배포 형태가 정합니다.", { x: L.LX + 4.0, y: 5.45, w: 3.85, h: 1.0, tone: "vite", fs: 12, label: "Vite 에서는" });
  }

  // ───────────────────────── c05 'use cache' API
  {
    const s = L.base(pptx, state, {
      title: "'use cache' 와 무효화 API",
      sub: "cacheLife · cacheTag · updateTag · revalidateTag",
      img: "c05_use_cache_api",
      labels: on("c05_use_cache_api", ["cacheLife\n(수명)", "cacheTag\n(태그 부착)", "'use cache'\n지시어", "updateTag\n(즉시 갱신)", "revalidateTag\n(재검증)"]),
      section: SEC,
      source: "출처: validation/nextjs16-app/components/Reviews.tsx:6-9 · app/actions.ts:27-29 · results/nextjs16.json · nextjs.org/docs/app/api-reference/functions/updateTag · 확인 2026-12 · [실측][문서]",
      notes:
        "캐시 지시어와 무효화 API가 16에서 정리된 형태로 나왔습니다. use cache를 붙인 컴포넌트는 정적 셸에 포함되고, cacheLife의 minutes 프로필은 stale 5분, revalidate 1분, expire 1시간이며 빌드 표의 Revalidate 1m, Expire 1h와 일치합니다. 무효화는 두 가지입니다. updateTag는 Server Action 안에서만 쓰며 내 쓰기를 바로 읽을 수 있게 하고, revalidateTag는 두 번째 인자가 필수가 되어 max 프로필이면 stale-while-revalidate로 동작합니다. 실측에서 books/1 응답 헤더는 s-maxage=60, stale-while-revalidate=3540이고 x-nextjs-cache는 HIT였으며, 리뷰를 제출한 뒤 updateTag 왕복은 370밀리초, revalidateTag는 polling이 false에서 true로 바뀌었습니다. 오른쪽 열의 Vite 쪽 대응은 같은 기능이 아니라 작성자 평가에 따른 가장 가까운 비교입니다.",
    });
    L.code(
      s,
      [
        ["// components/Reviews.tsx:6-9", "c"],
        ...ex("components/Reviews.tsx", [[6, 9]], { hl: [7] }),
        ["// app/actions.ts:27-29", "c"],
        ...ex("app/actions.ts", [[27, 29]], { hl: [27, 29] }),
      ],
      { y: 1.45, h: 2.1 }
    );
    L.table(
      s,
      [
        ["API", "역할", "Vite 근사 (작성자 평가)"],
        [M("updateTag"), "Action 전용, 즉시 만료 [실측]", "invalidateQueries (d10)"],
        [M("revalidateTag"), "max=SWR, 재렌더 없음 [문서]", "stale-while-revalidate"],
        [M("refresh"), "캐시 안 된 데이터만 [문서]", "loader·fetch 재실행"],
        [M("cacheLife"), "minutes 프로필 5m/1m/1h [문서]", "staleTime·Cache-Control"],
        [M("use cache: private"), "cookies 허용, 셸 제외 [문서]", "없음 → 직접 구현"],
      ],
      { y: 3.68, colW: [2.25, 2.9, 2.7], fs: 12, rowH: 0.34, headH: 0.32 }
    );
    L.callout(s, "/books/1 → s-maxage=60, stale-while-revalidate=3540, x-nextjs-cache: HIT. updateTag 왕복 370 ms [실측]", { y: 5.95, h: 0.52, tone: "moss", fs: 12, label: "실측" });
  }

  // ───────────────────────── c06 proxy.ts
  {
    const s = L.base(pptx, state, {
      title: "proxy.ts: middleware 의 후속",
      sub: "네트워크 경계 · Node runtime 고정",
      img: "c06_proxy_ts",
      labels: on("c06_proxy_ts", ["proxy.ts\n(Node runtime)", "redirect\n/ rewrite", "next()\n그대로 통과", "page·route\nhandler"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/nextjs16-app/proxy.ts:4-13 · validation/results/nextjs16.json · nextjs.org/docs/app/api-reference/file-conventions/proxy (lastUpdated 2026-12-01) · 확인 2026-12 · [실측][문서]",
      notes:
        "16에서 middleware.ts는 deprecated되고 proxy.ts가 그 자리를 이어받았습니다. 파일과 함수 이름만 바뀐 것이 아니라 기본 런타임이 Node.js가 되었고, proxy 파일에서 runtime 옵션을 지정하면 에러가 나므로 Edge가 꼭 필요하면 deprecated 상태의 middleware.ts를 유지해야 합니다. 실측에서 manifest의 runtime은 nodejs였고 빌드 표에는 ƒ Proxy (Middleware)로 표시되며 산출 파일은 여전히 middleware.js입니다. 쿠키 없이 /admin을 요청하면 307로 /login에 가고 쿠키가 있으면 200이 옵니다. 주의할 점은 Server Function이 현재 route로 보내는 POST라서 matcher가 제외한 경로에서는 proxy를 건너뛴다는 점이고, 공식 문서도 인증은 각 Server Function 안에서 다시 확인하라고 안내합니다. Vite에는 운영용 미들웨어 층이 없으므로 가드는 서버 쪽에서 직접 두어야 하며 d09에서 비교합니다.",
    });
    L.code(
      s,
      [
        ["// proxy.ts:4-13 (쿠키 존재만 확인하는 낙관적 redirect 예시)", "c"],
        "export function proxy(request: NextRequest) {",
        "  if (!request.cookies.has('session')) {",
        "    return NextResponse.redirect(new URL('/login', request.url))",
        "  }",
        "  return NextResponse.next()",
        "}",
        "",
        "export const config = {",
        "  matcher: ['/admin/:path*'],",
        "}",
      ],
      { y: 1.45, h: 2.3 }
    );
    L.table(
      s,
      [
        ["관점", "middleware.ts (≤15)", "proxy.ts (16)"],
        [B("함수·런타임"), "middleware(), 15.5 전까지 Edge", "proxy(), Node.js 고정 [문서]"],
        [B("실행 순서"), "변경 없음 [추정]", "headers → redirects → proxy → … [문서]"],
        [B("산출물"), ".next/server/middleware.js", "같음 · runtime \"nodejs\" [실측]"],
        [B("실측"), "—", "쿠키 없음 307 → /login, 있음 200 [실측]"],
        [B("Server Function"), "—", "matcher 밖 경로는 POST 도 건너뜀 [문서]"],
      ],
      { y: 3.82, colW: [1.5, 2.85, 3.5], fs: 12, rowH: 0.34, headH: 0.32 }
    );
    L.callout(s, "Vite 자체에는 서버 미들웨어 층이 없어 가드를 서버(Hono·framework)에 직접 둡니다 (d09).", { y: 5.95, h: 0.55, tone: "vite", fs: 12, label: "Vite 에서는" });
  }

  // ───────────────────────── c07 Server Actions · route handlers
  {
    const s = L.base(pptx, state, {
      title: "Server Actions · route handlers",
      sub: "서버로 가는 두 길과 보안 모델",
      img: "c07_actions_handlers",
      labels: on("c07_actions_handlers", ["client\nform·fetch", "Server Action\nPOST 호출", "route.ts\nHTTP 메서드", "암호화 closure\n+ 서버 함수", "Response\n(JSON·stream)"], { fs: 11 }),
      section: SEC,
      source: "출처: validation/nextjs16-app/components/ReviewForm.tsx:9 · app/api/books/route.ts:4-10 · validation/c/results/c-probe.json · next/dist/server/app-render/action-handler.js · 확인 2026-12 · [실측]",
      notes:
        "Server Action은 현재 route URL로 POST를 보내고 next-action 헤더에 함수 id를 담는 방식이며, JavaScript 없이도 form이 동작하는 것을 실측했습니다. 클로저가 캡처한 변수는 AES-GCM으로 암호화되어 클라이언트로 나가고, 서버가 여러 대이면 NEXT_SERVER_ACTIONS_ENCRYPTION_KEY를 맞춰야 합니다. 설치된 소스에서 Origin과 Host를 비교하는 검사와 본문 1MB 제한이 413으로 이어지는 것을 확인했지만, 줄 번호는 16.4.6 기준입니다. route handler는 메서드별로 함수를 export하며, 이 앱의 GET은 런타임 데이터를 쓰지 않아 빌드 때 prerender되어 s-maxage=31536000과 HIT가 나왔고 POST는 405였습니다. 이 앱의 form은 useActionState를 쓰기 때문에 숨은 필드가 ACTION_REF와 ACTION_KEY 형태로 나오며 ACTION_ID_ 입력은 없었습니다. Vite에는 Server Action에 해당하는 기능이 없고, fetch와 별도 API 또는 프레임워크의 server function으로 구성합니다.",
    });
    L.code(
      s,
      [
        ["// components/ReviewForm.tsx:9", "c"],
        ...ex("components/ReviewForm.tsx", [9], { hl: [9] }),
        ["// app/api/books/route.ts:4-10", "c"],
        ...ex("app/api/books/route.ts", [[4, 10]], { hl: [4] }),
      ],
      { y: 1.45, h: 2.2 }
    );
    L.table(
      s,
      [
        ["", "Server Action", "route handler"],
        [B("호출"), "<form action>·함수 호출", "fetch·외부 클라이언트"],
        [B("전송"), "현재 route 로 POST + next-action 헤더", "메서드별 export, POST → 405 [실측]"],
        [B("캐시"), "없음 (mutation)", "GET 은 build 때 prerender [실측]"],
        [B("보안"), "closure AES-GCM · Origin 검사 · 1 MB", "인증·CORS 를 직접 구현"],
        [B("no-JS"), "JS 없이 form 동작 [실측]", "해당 없음"],
        [B("Vite 에서는"), { t: "대응 기능 없음", c: L.C.vite, b: true }, "fetch + 별도 API (d07·d08·e05)"],
      ],
      { y: 3.8, colW: [1.25, 3.3, 3.3], fs: 12, rowH: 0.36, headH: 0.32 }
    );
  }

  // ───────────────────────── c08 build 산출물과 실행 형태
  {
    const s = L.base(pptx, state, {
      title: "build 산출물과 실행 형태",
      sub: "next start · standalone · export · adapters",
      img: "c08_build_output_runtime",
      labels: on("c08_build_output_runtime", ["next build\n→ .next/", "next start\nNode 서버", "standalone\nserver.js", "export\n정적 파일", "adapter\n(플랫폼별)"]),
      section: SEC,
      source: "출처: validation/results/nextjs16-next-tree.txt · validation/c/results/c-trap-*.log · c-traps.json · nextjs.org/docs/app/guides/static-exports · config/next-config-js/output · 확인 2026-12 · [실측][문서][미검증]",
      notes:
        "next build의 산출물은 .next 폴더이고, 이 앱에서는 Turbopack 캐시가 약 33MB, server가 약 10MB, 브라우저로 나가는 static이 606KB였습니다. 실행 형태는 next start, standalone, export, adapter 네 가지이며 standalone은 public과 .next/static을 복사하지 않고 export는 문서상 Cache Components와 proxy를 지원하지 않습니다. 함정 네 가지는 복사본 앱에서 재현했고 로그는 validation/c/results에 있습니다. 첫째 남은 .next/dev/types로 build 타입 검사가 실패하고, 둘째 standalone은 .next/static이 없어 청크가 404이며 복사 후 재시작해야 200이 됩니다. 셋째 export에 cacheComponents를 켠 채 빌드하면 /api/books에서 실패했고 문서는 끄라고 안내하지만 force-static만으로 통과하는지는 [미검증]이며, 넷째 접두사 없는 환경 변수도 SSR되는 Client Component가 읽으면 프리렌더 HTML에 값이 들어가므로 비밀은 server-only 모듈에 두어야 합니다. 같은 일을 하는 Vite는 dist 폴더와 vite preview이며 b10, e10에서 비교합니다.",
    });
    L.code(
      s,
      [
        [".next/cache/turbopack/    33357 KiB, 20 files   # 영속 캐시", "c"],
        "  .next/server/middleware.js  233 B      # proxy.ts 의 산출물",
        ".next/static/               606 KiB, 20 files   # 브라우저로 가는 것",
      ],
      { y: 1.45, h: 0.8 }
    );
    L.table(
      s,
      [
        ["실행 형태", "명령·산출", "주의"],
        [B("next start"), ".next/ + node_modules", "Node ≥20.9"],
        [B("standalone"), "output:'standalone' → server.js", "static·public 직접 복사"],
        [B("export"), "output:'export' → 정적 파일", "cacheComponents·proxy 불가 [문서]"],
        [B("adapter"), "adapterPath (16.2 안정화)", "플랫폼별 [문서]"],
        [B("Vite 에서는"), { t: "build → dist/ 정적 파일", c: L.C.vite, b: true }, "서버 런타임 없음, vite preview 는 운영용 아님"],
      ],
      { y: 2.33, colW: [1.35, 2.85, 3.65], fs: 12, rowH: 0.3, headH: 0.3 }
    );
    L.card(s, {
      x: L.LX, y: 4.3, w: 7.85, h: 2.2, tone: "clay", title: "함정 4가지 (복사본 앱에서 재현)", fs: 12,
      items: [
        ".next/dev/types 잔재 → build 타입 검사 실패 (exit 1) [실측]",
        "standalone: .next/static 없음 → 청크 404, 복사·재시작 후 200 [실측]",
        "export + cacheComponents: true → /api/books build 실패 [실측]. 문서: export 에서는 끄기. force-static 만으로 해결? [미검증]",
        "NEXT_PUBLIC_ 없는 env 도 SSR 되는 Client Component 가 읽으면 HTML 에 노출 [실측]. 비밀은 server-only 모듈에",
      ],
    });
  }

  // ───────────────────────── c09 config · async API · 제거된 것
  {
    const s = L.base(pptx, state, {
      title: "config·async API·제거된 것",
      sub: "15 에서 올라올 때 걸리는 부분",
      img: "c09_config_async_apis",
      labels: on("c09_config_async_apis", ["params.id\n(동기 접근)", "await\nparams", "cookies()\n동기 호출", "await\ncookies()", "ppr 옵션\n(15)", "cache\nComponents"]),
      section: SEC,
      source: "출처: validation/nextjs16-app/next.config.ts:3-8 · app/books/[id]/page.tsx:9,32 · app/actions.ts:37 · nextjs.org/docs/app/guides/upgrading/version-16 · 확인 2026-12 · [실측][문서]",
      notes:
        "15에서 올라오는 코드에서 실제로 걸리는 곳만 정리했습니다. 비동기 request API는 15의 임시 동기 호환이 16에서 완전히 제거되어 params와 cookies는 반드시 await해야 하고, 이 앱의 page.tsx 32번째 줄과 actions.ts 37번째 줄이 그 예입니다. 설정은 experimental.ppr와 dynamicIO가 최상위 cacheComponents로 합쳐졌고, 16.4에서는 partialPrefetching을 함께 켜지 않으면 경고가 나옵니다. 제거되거나 옮겨진 것은 next lint, serverRuntimeConfig, AMP 지원이며 최소 요구 버전은 Node 20.9입니다. React Compiler는 최상위 reactCompiler 옵션으로 올라왔지만 기본값은 꺼져 있고 babel 플러그인이 필요하다는 점을 문서로만 확인했으므로 [미검증]입니다. Vite에서는 vite.config.ts 하나와 .env 파일이 전부이고 async request API라는 개념 자체가 없어 d11, d12에서 설정 대응을 봅니다.",
    });
    L.table(
      s,
      [
        ["15 까지", "16.4.6", "근거"],
        [M("params.id"), M("await params")  , "page.tsx:32 [실측]"],
        [M("cookies()"), M("await cookies()"), "actions.ts:37 [실측]"],
        [M("experimental.ppr"), M("cacheComponents: true"), "next.config.ts:5 [실측]"],
        [M("middleware.ts"), M("proxy.ts"), "codemod [문서]"],
        [M("next lint · serverRuntimeConfig"), "ESLint CLI · 환경 변수", "제거 [문서]"],
      ],
      { y: 1.45, colW: [3.35, 2.4, 2.1], fs: 12, rowH: 0.3, headH: 0.3 }
    );
    L.code(
      s,
      [
        ["// next.config.ts:3-8", "c"],
        ...ex("next.config.ts", [[3, 8]], { hl: [5, 7] }),
        ["// app/books/[id]/page.tsx:9,32", "c"],
        ...ex("app/books/[id]/page.tsx", [9, 32], { hl: [32] }),
      ],
      { y: 3.4, h: 2.5 }
    );
    L.callout(s, "설정은 vite.config.ts 하나와 .env* 가 중심이고, async request API 라는 개념은 없습니다 (d11, d12).", { y: 5.98, h: 0.55, tone: "vite", fs: 12, label: "Vite 에서는" });
  }
};
