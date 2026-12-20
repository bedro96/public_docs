// Section e: Vite 위의 프레임워크 (e01-e11 + e02b). Reader knows Next.js 13-15, so every slide says what a Vite-based stack gives vs. Next.js 16.
// Code on slides = excerpts of validation/ files (line numbers cited): validation/vite-rr7 (React Router v8), validation/vite-ssr (hand-rolled SSR),
// validation/e/start (TanStack Start), validation/e/rsc (plugin-rsc) and their real build/run output (validation/e/results/*.txt,
// validation/results/vite-ssr.json, vite-rr7.json). Versions: npm 2026-12-20 (vite 8.4.4, RR 8.5.5, Start 1.170.1, plugin-rsc 0.5.41).
const L = require("../lib");
const { M, B } = L;
const SEC = "Vite 위의 프레임워크";

// Outer rectangles of the blank boxes ([x0, y0, x1, y1], fractions of the 4.1 x 6.1 in panel) measured from deck/images/<id>.png with
// measure_boxes.py, re-ordered to the reading order of deck/prompts/e.json `boxes` (prompt numbering).
const GEO = {
  e01_one_line: [[0.175, 0.104, 0.823, 0.271], [0.175, 0.306, 0.823, 0.474], [0.175, 0.511, 0.823, 0.678], [0.175, 0.714, 0.823, 0.883]],
  e02_landscape_table: [[0.047, 0.088, 0.486, 0.426], [0.514, 0.088, 0.952, 0.425], [0.047, 0.445, 0.484, 0.782], [0.516, 0.445, 0.952, 0.782], [0.048, 0.841, 0.952, 0.935]],
  e02b_landscape_infra: [[0.063, 0.122, 0.483, 0.402], [0.516, 0.122, 0.936, 0.402], [0.064, 0.423, 0.483, 0.702], [0.516, 0.423, 0.936, 0.702], [0.064, 0.764, 0.936, 0.878]],
  e03_rr7_routes_loader: [[0.154, 0.064, 0.844, 0.244], [0.154, 0.281, 0.844, 0.46], [0.154, 0.497, 0.844, 0.677], [0.154, 0.715, 0.844, 0.894]],
  e04_rr7_actions_build: [[0.215, 0.075, 0.784, 0.246], [0.215, 0.284, 0.784, 0.456], [0.042, 0.519, 0.482, 0.69], [0.517, 0.519, 0.957, 0.69], [0.215, 0.755, 0.784, 0.925]],
  e05_tanstack_start: [[0.055, 0.087, 0.435, 0.349], [0.055, 0.369, 0.435, 0.63], [0.055, 0.65, 0.435, 0.912], [0.564, 0.088, 0.944, 0.349], [0.564, 0.369, 0.944, 0.63], [0.564, 0.65, 0.944, 0.911]],
  e06_handrolled_ssr: [[0.046, 0.097, 0.431, 0.461], [0.046, 0.562, 0.431, 0.918], [0.568, 0.097, 0.954, 0.461], [0.569, 0.562, 0.953, 0.918]],
  e07_ssr_env_api: [[0.055, 0.062, 0.483, 0.322], [0.055, 0.369, 0.483, 0.629], [0.517, 0.062, 0.944, 0.323], [0.517, 0.369, 0.944, 0.629], [0.055, 0.685, 0.944, 0.937]],
  e08_rsc_plugin: [[0.092, 0.09, 0.907, 0.309], [0.092, 0.36, 0.33, 0.682], [0.381, 0.36, 0.618, 0.683], [0.669, 0.36, 0.907, 0.683], [0.092, 0.732, 0.907, 0.908]],
  e09_streaming_hydration: [[0.154, 0.08, 0.846, 0.261], [0.153, 0.303, 0.846, 0.482], [0.153, 0.526, 0.844, 0.705], [0.153, 0.748, 0.844, 0.928]],
  e10_deploy_adapters: [[0.046, 0.227, 0.448, 0.407], [0.046, 0.483, 0.452, 0.659], [0.58, 0.21, 0.954, 0.378], [0.584, 0.416, 0.954, 0.584], [0.584, 0.622, 0.954, 0.79]],
  e11_get_vs_own: [[0.077, 0.155, 0.449, 0.366], [0.076, 0.394, 0.449, 0.605], [0.077, 0.634, 0.449, 0.844], [0.543, 0.151, 0.928, 0.369], [0.543, 0.391, 0.928, 0.608], [0.543, 0.63, 0.928, 0.849]],
};
// One white pill per blank box. Boxes >= 1.0 in tall: the pill hangs from the top over the full width (the pictogram sits in the
// lower-right corner, the upper half of every box is empty); shorter boxes: pill centred vertically and stopped left of the pictogram.
const on = (img, texts, o = {}) => {
  const g = GEO[img], fs = o.fs ?? 12;
  if (texts.length !== g.length) throw new Error(`${img}: ${texts.length} labels for ${g.length} boxes`);
  return g.map(([x0, y0, x1, y1], i) => {
    const bh = y1 - y0, h = (texts[i].split("\n").length * fs * 1.25 / 72 + 0.1) / 6.1, tall = bh * 6.1 >= 1.0;
    const y = tall ? y0 + 0.012 : y0 + (bh - h) / 2;
    const rx = tall ? x1 - 0.025 : x1 - 0.14;
    return { x: +(x0 + 0.025).toFixed(3), y: +y.toFixed(3), w: +(rx - x0 - 0.025).toFixed(3), h: +h.toFixed(3), t: texts[i], tone: o.tone || "light", fs };
  });
};

module.exports = (pptx, state) => {
  // ───────────────────────── e01 한 줄로 이해하기
  {
    const s = L.base(pptx, state, {
      title: "한 줄로 이해하기",
      sub: "Vite 는 맨 아래 층, 프레임워크는 그 위",
      img: "e01_one_line",
      labels: on("e01_one_line", ["배포 대상\nNode·Edge·정적", "서버 런타임\nNitro 등", "프레임워크\nRR v8·Start 등", "Vite\ndev·bundler"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/vite-rr7/vite.config.ts:7 · validation/e/start/vite.config.ts:8 · validation/vite-ssr/vite.config.ts:5 · validation/e/rsc/vite.config.ts:6 · vite.dev/guide/ssr · 확인 2026-12 · [실측][문서]",
      notes:
        "Next.js는 컴파일러, 라우터, 렌더러, 캐시, 서버를 한 패키지로 묶어 주는 올인원입니다. Vite는 그중 맨 아래 층인 dev 서버와 번들러, 그리고 Environment API만 맡습니다. 라우팅과 데이터 로딩은 React Router나 TanStack Start 같은 프레임워크가 얹고, 서버 런타임과 배포는 Nitro 같은 층이 맡습니다. 아래 vite.config의 plugins 줄이 실제 검증 프로젝트 네 개(React Router, TanStack Start, 직접 SSR, plugin-rsc)에서 가져온 것인데, 줄 수는 짧아도 그 한 줄이 위 층 전체를 끌어옵니다. 따라서 Vite로 간다는 말은 하나의 제품을 고른다는 뜻이 아니라 층마다 선택지를 고른다는 뜻입니다. 이 선택권이 장점이자 부담이라는 점은 e11에서 정리합니다.",
    });
    L.table(
      s,
      [
        ["층", "Next.js 16", "Vite 위에서의 선택지"],
        [B("빌드·dev"), "Turbopack (dev·build 기본)", "Vite 8.4 + Rolldown, Environment API"],
        [B("라우팅"), "App Router (파일 규약)", "routes.ts · 파일 라우트 · plus 파일"],
        [B("데이터·변이"), "Server Component · Actions", "loader·action · createServerFn"],
        [B("렌더링·캐시"), "RSC · Cache Components", "SSR 기본, RSC 는 실험 (e08)"],
        [B("서버·배포"), "next start · adapters", "Nitro preset · Node 서버 (e10)"],
      ],
      { y: 1.45, colW: [1.3, 2.9, 3.65], fs: 12, rowH: 0.4, headH: 0.36 }
    );
    L.code(
      s,
      [
        ["// 같은 Vite, 위 층만 다름 — 각 프로젝트 vite.config 의 plugins 줄", "c"],
        "plugins: [reactRouter()]                          // React Router v8",
        "plugins: [nitro(), tanstackStart(), viteReact()]  // TanStack Start",
        "plugins: [react()]  // + server.js 로 직접 SSR",
        "plugins: [rsc(), react()]                         // plugin-rsc (RSC)",
      ],
      { y: 4.0, h: 1.3, fs: 12 }
    );
    L.callout(s, "'Vite = SSR 프레임워크' 는 오해입니다. Next.js 는 라우팅·렌더링·캐시를 한 버전으로 검증해 주고, Vite 는 층마다 갈아 끼울 선택권을 줍니다. 그 대가로 통합 검증은 직접 맡습니다 [작성자 평가].", { y: 5.42, h: 1.05, tone: "vite", fs: 12, label: "오해" });
  }

  // ───────────────────────── e02 프레임워크 지형도
  {
    const s = L.base(pptx, state, {
      title: "프레임워크 지형도 (1/2)",
      sub: "SSR 풀스택 · 콘텐츠 중심, 아홉 관점",
      img: "e02_landscape_table",
      labels: on("e02_landscape_table", ["SSR 풀스택\nRR·Start·Vike", "RSC 계열\n→ 다음 장", "콘텐츠 중심\nAstro", "서버 엔진\n→ 다음 장", "Vite\n(공통 기반)"], { fs: 12 }),
      section: SEC,
      source: "출처: npm registry·downloads API (2026-12-12~18) · research/R3_ecosystem.md §2 · reactrouter.com/start/modes · tanstack.com/blog/tanstack-start-1-0 · vike.dev/pricing · 확인 2026-12 · * react-router 전체(프레임워크 미사용 포함) · [실측][문서][추정]",
      notes:
        "Vite 위에 올라가는 프레임워크는 철학이 서로 다릅니다. React Router v8 framework mode는 loader와 action을 중심에 둔 SSR 프레임워크이고, TanStack Start는 타입 안전한 파일 라우팅과 서버 함수를 내세워 2026년 10월 13일 1.0 안정판이 됐습니다. Vike는 코어만 안정적으로 두고 나머지를 확장으로 조립하는 방식이며, Astro는 정적 HTML과 아일랜드를 기본으로 합니다. 표의 다운로드 수는 패키지 설치 횟수일 뿐 실제 운영 사용자 수가 아니라는 점에 주의해야 합니다. Vike의 라이선스 키 정책은 pricing 페이지에 아직 구현되지 않았다고 적혀 있어 예정 사항으로만 표시했습니다. 마지막 줄 Next.js와의 거리는 작성자 평가이고 나머지 칸은 문서나 실측으로 확인한 값이며, Waku와 plugin-rsc, Nitro는 다음 장에서 이어서 비교합니다.",
    });
    L.table(
      s,
      [
        ["관점", "React Router v8\n8.5.5", "TanStack Start\n1.170.1", "Vike\n0.5.1", "Astro\n7.5.2"],
        [B("렌더링"), "SSR 기본\nssr:false = SPA", "SSR · prerender", "SSR (서버는\n직접 선택)", "정적 기본\n+ SSR 어댑터"],
        [B("라우팅"), "routes.ts\n코드 선언", "파일 라우트", "+Page 등\nplus 파일", "src/pages\n파일 라우트"],
        [B("데이터·변이"), "loader · action\n+ Form", "loader +\ncreateServerFn", "+data 훅\n(Telefunc 등)", "Actions"],
        [B("RSC"), "실험\n(unstable_)", "실험 · 옵션\n(기본 off)", "미지원으로\n보임 [추정]", "개념 없음"],
        [B("서버·배포"), "react-router-\nserve · Docker", "Nitro preset\n(e10)", "Hono·Express\n등 직접 선택", "어댑터\n(Node·Vercel…)"],
        [B("안정성 신호"), "v8 안정\n(2026-06-17)", "1.0 안정\n2026-10-13", "0.x", "Cloudflare 합류\n2026-01-16"],
        [B("라이선스"), "MIT", "MIT", "MIT\n(키 정책 예정)", "MIT"],
        [B("주간 다운로드"), "85.8M *", "18.1M", "158k", "14.3M"],
        [B("Next 와의 거리"), "가까움 (Next\n이주 안내 있음)", "가까움 (공식\n이주 문서)", "조립형,\n거리 큼", "콘텐츠\n사이트용"],
      ],
      { y: 1.45, colW: [1.25, 1.65, 1.65, 1.6, 1.7], fs: 12, rowH: 0.5, headH: 0.52 }
    );
  }

  // ───────────────────────── e02b 프레임워크 지형도 (2/2)
  {
    const s = L.base(pptx, state, {
      title: "프레임워크 지형도 (2/2)",
      sub: "RSC 계열과 서버 엔진, Next.js 기준점",
      img: "e02b_landscape_infra",
      labels: on("e02b_landscape_infra", ["Waku\nRSC 프레임워크", "Next.js 16\n(기준점)", "plugin-rsc\nRSC 빌드 기반", "Nitro\n서버·배포 엔진", "Vite\n(공통 기반)"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/e/results/rsc-*.txt · validation/e/results/start-presets.txt · research/R3_ecosystem.md §2.5–2.7 · nitro.build/deploy · npm registry · 확인 2026-12 · [실측][문서] (CVE 건수로 안전성을 비교하지 않음)",
      notes:
        "이 장의 네 열은 성격이 다릅니다. Waku는 RSC를 기본으로 하는 최소 프레임워크이고 1.0.0-rc.7로 아직 릴리스 후보입니다. plugin-rsc는 프레임워크가 아니라 Vite 공식 RSC 빌드 기반이며 버전이 0.5.41, 즉 0.x입니다. Nitro는 서버와 배포 엔진으로, 이번 검증에서 같은 소스를 preset만 바꿔 Node, Vercel, Cloudflare 출력으로 빌드해 봤습니다. Next.js 16은 같은 일을 하나의 안정 프레임워크로 제공하는 기준점입니다. 위험 신호 줄은 서로 다른 종류의 사실이라 건수를 비교하면 안 되고, React2Shell 영향 목록에는 next도 포함돼 있습니다.",
    });
    L.table(
      s,
      [
        ["관점", "Waku\nrc.7", "plugin-rsc\n0.5.41", "Nitro 3\nRC", "Next.js 16\n16.5.3"],
        [B("정체"), "RSC 퍼스트\n최소 프레임워크", "프레임워크 아님\nVite 공식 RSC 기반", "서버·배포 엔진\n(Vite 플러그인)", "올인원\n프레임워크"],
        [B("상태"), "1.0 RC\n(2026-08-25)", "0.x", "3.0.261211-rc\n(v2 는 안정)", "안정"],
        [B("라우팅"), "src/pages\n파일 라우트", "없음, entry 를\n직접 작성", "해당 없음\n(위 층의 몫)", "App Router"],
        [B("RSC"), "기본", "rsc·ssr·client\n3 환경 [실측]", "해당 없음", "안정"],
        [B("서버 함수"), "'use server'\n인라인 [실측]", "'use server'\nform [실측]", "해당 없음", "Server Actions"],
        [B("API 라우트"), "_api 폴더\n(/api 자동 아님)", "직접 구현", "해당 없음", "route handlers"],
        [B("배포"), "Node 기본,\n호스트 자동 감지", "직접 (dist 3 개)", "preset 으로\n출력 전환 [실측]", "next start ·\nadapters"],
        [B("위험 신호"), "404 JSX 도 200\n[실측] · CVE 2건", "React2Shell\n영향 목록 [문서]", "v3 는 RC", "React2Shell\n영향 목록 [문서]"],
        [B("주간 다운로드"), "104k", "3.4M", "9.9M (v2 4.2M)", "96.2M"],
      ],
      { y: 1.45, colW: [1.2, 1.6, 1.75, 1.65, 1.65], fs: 12, rowH: 0.5, headH: 0.52 }
    );
  }

  // ───────────────────────── e03 React Router v8: routes·loader
  {
    const s = L.base(pptx, state, {
      title: "React Router v8: routes·loader",
      sub: "framework mode = Vite 플러그인 하나",
      img: "e03_rr7_routes_loader",
      labels: on("e03_rr7_routes_loader", ["routes.ts\n(route 설정)", "route module\nloader·default", "SSR 렌더\n(서버)", "hydration\n(브라우저)"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/vite-rr7/app/routes.ts:4-16 · app/routes/book.tsx:6-11 · vite.config.ts:4-8 · validation/results/vite-rr7.json (53/53) · reactrouter.com/start/modes · 확인 2026-12 · [실측][문서]",
      notes:
        "React Router v8의 framework mode는 vite.config에 reactRouter() 플러그인 하나를 넣는 것으로 시작합니다. 이 플러그인이 client와 ssr 환경을 만들고 route manifest와 가상 모듈을 생성하며, 서버 빌드를 build/server/index.js로 연결합니다. 라우트는 routes.ts에 코드로 선언하는데, 파일 시스템 규약은 @react-router/fs-routes로 선택할 수 있습니다. loader는 서버에서만 실행되고, 검증에서 client route chunk에는 loader 코드가 들어 있지 않음을 확인했습니다. Next.js의 page.tsx와 달리 데이터 로딩이 컴포넌트 밖의 명시적 함수라는 점이 가장 큰 차이입니다.",
    });
    L.head(s, "routes.ts 와 book.tsx — 코드로 선언, loader 는 서버 전용", { y: 1.4 });
    L.code(
      s,
      [
        ["// routes.ts:4-16 (about·login·api 일부 생략)", "c"],
        "export default [",
        "  layout('routes/shell.tsx', [",
        "    index('routes/home.tsx'),",
        "    route('books/:id', 'routes/book.tsx'),",
        ["    // …", "c"],
        "    route('admin', 'routes/admin.tsx'),",
        "  ]),",
        "  // resource routes: no default export -> no UI, just Request -> Response",
        "  route('api/books', 'routes/api.books.ts'),",
        ["  // …", "c"],
        "] satisfies RouteConfig",
      ],
      { y: 1.78, h: 2.5, fs: 12 }
    );
    L.code(
      s,
      [
        ["// book.tsx:6-11 (9행 주석 생략, 8행은 줄바꿈)", "c"],
        "export function loader({ params }: Route.LoaderArgs) {",
        "  const book = getBook(Number(params.id))",
        "  if (!book)",
        "    throw new Response('Not found', { status: 404, statusText: 'Not Found' })",
        "  return { book, reviews: getReviews(book.id), related: getRelated(book.id) }",
        "}",
      ],
      { y: 4.36, h: 1.5, fs: 12 }
    );
    L.callout(s, "실측(53/53 통과): 서버 데이터·secret 이 client 번들에 없음, route chunk 에 loader 없음, /books/3 이 3 chunk 로 스트리밍 [실측].", { y: 5.95, h: 0.55, tone: "vite", fs: 12, label: "검증" });
  }

  // ───────────────────────── e04 React Router v8: action·middleware·build
  {
    const s = L.base(pptx, state, {
      title: "React Router v8: action·build",
      sub: "action·middleware 에서 build·serve 까지",
      img: "e04_rr7_actions_build",
      labels: on("e04_rr7_actions_build", ["route module\naction·loader", "react-router\nbuild", "build/client\n정적 asset", "build/server\nSSR 번들", "react-router\nserve"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/vite-rr7/app/routes/book.tsx:13-21 · app/routes/admin.tsx:7-11 · package.json · validation/results/vite-rr7.json (53/53) · reactrouter.com/how-to/middleware · 2 vCPU 단일 실행 · 확인 2026-12 · [실측][문서]",
      notes:
        "action은 폼 제출을 처리하는 서버 함수이고, 실행이 끝나면 활성 loader가 자동으로 다시 검증됩니다. middleware는 v8에서 안정화됐고, admin 라우트의 requireSession처럼 loader보다 먼저 실행되어 redirect를 던질 수 있습니다. 검증에서 같은 middleware가 문서 요청과 클라이언트 내비게이션 모두를 막는 것을 확인했습니다. 빌드는 react-router build 한 번으로 build/client와 build/server를 만들고, react-router-serve가 이를 띄웁니다. 검증 프로젝트의 53개 점검은 모두 통과했지만, 빌드 시간은 공유 VM의 단일 실행이라 성능 수치로 쓰면 안 됩니다.",
    });
    L.code(
      s,
      [
        ["// book.tsx:13-21 (16-18행 필드 대입 생략, 20행 주석은 번역)", "c"],
        "export async function action({ request, params }: Route.ActionArgs) {",
        "  const form = await request.formData()",
        "  addReview(Number(params.id), {",
        ["    // … author · rating · text", "c"],
        "  })",
        "  return { ok: true } // 이후 활성 loader 자동 재검증",
        "}",
      ],
      { y: 1.4, h: 1.68, fs: 12 }
    );
    L.code(
      s,
      [
        ["// admin.tsx:7-11 (7행 줄바꿈·들여쓰기만 조정)", "c"],
        "const requireSession: Route.MiddlewareFunction =",
        "  async ({ request }, next) => {",
        "    if (!hasSession(request)) throw redirect('/login')",
        "    return next()",
        "  }",
        "export const middleware: Route.MiddlewareFunction[] = [requireSession]",
      ],
      { y: 3.14, h: 1.5, fs: 12 }
    );
    L.table(
      s,
      [
        ["단계", "명령 / 요청", "실측 결과 (단일 실행)"],
        [B("build"), "react-router build", "client 117 modules · entry.client 193.41 kB (gzip 60.87) · 4.62 s / server 19 modules · index.js 23.99 kB · 2.10 s"],
        [B("serve"), "react-router-serve ./build/server/index.js", "/admin 쿠키 없음 → 302 /login · 없는 책 → 404 + ErrorBoundary · JS 없이 <form> action 동작"],
        [B("검증"), "node verify.mjs", "53/53 통과 (validation/results/vite-rr7.json)"],
      ],
      { y: 4.74, colW: [0.75, 2.3, 4.8], fs: 12, rowHs: [0.5, 0.5, 0.3], headH: 0.34 }
    );
  }

  // ───────────────────────── e05 TanStack Start
  {
    const s = L.base(pptx, state, {
      title: "TanStack Start: 1.0 안정판",
      sub: "파일 라우트 + createServerFn + Nitro",
      img: "e05_tanstack_start",
      labels: on("e05_tanstack_start", ["file route\n파일 라우트", "route loader", "컴포넌트\nhydration", "SSR 렌더\n(서버)", "server fn\n서버 전용", "DB · 외부 API"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/e/start/src/routes/books.$id.tsx:4-9 · routes/admin.tsx:4-9 · vite.config.ts:8 · validation/e/results/start-{build,prod}.txt · tanstack.com/blog/tanstack-start-1-0 (2026-10-13) · 확인 2026-12 · [실측][문서]",
      notes:
        "TanStack Start는 2026년 10월 13일 1.0 안정판이 나왔고, 블로그가 공개 API를 지키겠다고 공식 약속했습니다. 파일 라우트가 loader와 beforeLoad를 가지고, 서버에서만 도는 코드는 createServerFn으로 감쌉니다. 이 프로젝트는 R3 연구의 랩을 줄여 직접 만들어 돌린 것이고, 빌드는 client, ssr, nitro 세 단계로 이어졌습니다. 보안 경계도 확인했는데, 서버 비밀값과 책 데이터가 client 번들 파일에 0개이고, Origin 없는 POST는 403으로 막혔습니다. 다만 이 빌드 시간은 바쁜 공유 VM에서의 단일 실행이라 성능 수치로 쓰면 안 됩니다.",
    });
    L.code(
      s,
      [
        ["// books.$id.tsx:4-9 (loader, createServerFn 호출)", "c"],
        "export const Route = createFileRoute('/books/$id')({",
        "  loader: async ({ params }) => {",
        "    const book = await fetchBook({ data: params.id })",
        "    if (!book) throw notFound()",
        "    return book",
        "  },",
      ],
      { y: 1.45, h: 1.5, fs: 12 }
    );
    L.code(
      s,
      [
        ["// admin.tsx:4-9 (beforeLoad, 서버 함수가 쿠키를 읽음)", "c"],
        "export const Route = createFileRoute('/admin')({",
        "  beforeLoad: async () => {",
        "    const s = await readSession()",
        "    if (!s.session) throw redirect({ to: '/login' })",
        "    return s",
        "  },",
      ],
      { y: 3.0, h: 1.5, fs: 12 }
    );
    L.table(
      s,
      [
        ["단계", "실측 결과 (바쁜 2 vCPU, 단일 실행)"],
        [B("build"), "client 165 modules · 352.25 kB (gzip 113.89) / ssr 69 modules / Nitro 211 modules → .output/server/index.mjs"],
        [B("실행"), "/books/99 → 404 · /admin 쿠키 없음 → 307 /login · session=u1 → 200 · /api/books → JSON"],
        [B("경계"), "secret·책 데이터가 client bundle 파일 0 개 · Origin 없는 POST /_serverFn → 403"],
      ],
      { y: 4.6, colW: [0.75, 7.1], fs: 12, rowHs: [0.34, 0.5, 0.5, 0.5] }
    );
  }

  // ───────────────────────── e06 직접 만드는 SSR (1/2): middlewareMode
  {
    const s = L.base(pptx, state, {
      title: "직접 SSR (1/2): middlewareMode",
      sub: "Express 안에 Vite 를 미들웨어로",
      img: "e06_handrolled_ssr",
      labels: on("e06_handrolled_ssr", ["server.js\n(Express)", "HTML 응답\n+ client JS", "Vite\nmiddlewares", "SSR entry\nrender()"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/vite-ssr/server.js:22-27, 83-94 · src/entry-server.tsx:9-35 · index.html:9 · vite.config.ts:4-8 · validation/results/vite-ssr.json (45 checks) · vite.dev/guide/ssr · 확인 2026-12 · [실측][문서]",
      notes:
        "프레임워크 없이 SSR을 직접 만들면 Vite가 정확히 무엇을 해 주는지 보입니다. server.js는 Express 서버이고, 개발 모드에서만 createServer에 middlewareMode를 켜서 Vite를 미들웨어로 끼웁니다. 이때 Vite는 모듈 변환과 HMR만 맡고, HTML 응답과 라우팅은 우리 코드의 몫이어서 appType을 custom으로 둡니다. index.html의 ssr-outlet 주석을 기준으로 템플릿을 앞뒤로 나눠, 앞부분을 먼저 보내고 renderToPipeableStream의 출력을 이어 붙인 뒤 끝부분을 닫습니다. 이 구조는 Vite 공식 SSR 가이드와 같고, 검증 프로젝트의 45개 점검이 모두 통과했습니다.",
    });
    L.table(
      s,
      [
        ["파일", "하는 일"],
        [B("server.js"), "Express + Vite middlewareMode (dev) / express.static('dist/client') (prod)"],
        [B("entry-server.tsx"), "handler.query → renderToPipeableStream, onShellReady 에서 resolve (9-35)"],
        [B("index.html"), "<!--ssr-outlet--> 주석이 head·tail 을 나누는 지점 (:9)"],
        [B("vite.config.ts"), "plugins: [react()] 와 future.removeSsrLoadModule: 'warn' (:4-8)"],
      ],
      { y: 1.45, colW: [1.7, 6.15], fs: 12, rowH: 0.5, headH: 0.38 }
    );
    L.code(
      s,
      [
        ["// server.js:22-27", "c"],
        "vite = await createViteServer({",
        "  server: { middlewareMode: true, hmr: { server: httpServer } },",
        "  appType: 'custom', // HTML 은 우리가 직접 응답",
        "})",
        "app.use(vite.middlewares) // 모듈 변환·HMR 만, 라우팅은 우리 몫",
        ["// server.js:83-94 (Transform 본문 생략)", "c"],
        "const [head, tail] = template.split('<!--ssr-outlet-->')",
        "res.write(head)",
        "body.on('finish', () => res.end(tail))",
        "result.pipe(body) // renderToPipeableStream",
      ],
      { y: 3.95, h: 2.5, fs: 12 }
    );
  }

  // ───────────────────────── e07 직접 만드는 SSR (2/2): Environment API runner + 프로덕션
  {
    const s = L.base(pptx, state, {
      title: "직접 SSR (2/2): runner·프로덕션",
      sub: "ssrLoadModule 대신 runner.import",
      img: "e07_ssr_env_api",
      labels: on("e07_ssr_env_api", ["dev 서버\ncreateServer", "ssr runner\n.import()", "Prod:\nvite build ×2", "server.js\n(dist 사용)", "streaming\nHTML 응답"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/vite-ssr/server.js:32-38 · package.json scripts · validation/e/results/ssr-{build,env-probe,prod}.txt · vite.dev/guide/api-environment-runtimes · vite 8.4.4 소스 future.removeSsrLoadModule · 2 vCPU 단일 실행 · 확인 2026-12 · [실측][문서]",
      notes:
        "개발 모드의 핵심은 Environment API입니다. Vite 8의 dev 서버에는 client와 ssr 두 환경이 있고, ssr 환경이 RunnableDevEnvironment일 때만 runner.import로 서버 엔트리를 실행할 수 있어 isRunnableDevEnvironment로 먼저 확인합니다. runner.import는 예전 server.ssrLoadModule을 대체하는 방식이고, future.removeSsrLoadModule 플래그를 warn으로 두면 옛 호출이 경고로 드러납니다. 솔직한 부기로, 이 프로젝트의 server.js도 오류 경로에서 ssrFixStacktrace를 호출하고 있어 그 줄은 같은 경고 대상입니다. 프로덕션은 vite build를 클라이언트와 서버로 두 번 돌리고 node server.js가 dist를 씁니다. 빌드 때 만든 ssr-manifest는 현재 server.js가 preload에 쓰지 않으며, Environment API 자체도 Vite 문서상 아직 RC 단계입니다.",
    });
    L.code(
      s,
      [
        ["// server.js:32-38", "c"],
        "async function loadEntry() {",
        "  if (isProd) return import('./dist/server/entry-server.js')",
        "  const ssr = vite.environments.ssr",
        "  if (!isRunnableDevEnvironment(ssr)) throw new Error('not runnable')",
        "  return ssr.runner.import('/src/entry-server.tsx') // ← ssrLoadModule 대체",
        "}",
        ["# package.json: vite build --outDir dist/client --ssrManifest", "c"],
        ["#               vite build --outDir dist/server --ssr src/entry-server.tsx", "c"],
      ],
      { y: 1.45, h: 2.0, fs: 12 }
    );
    L.code(
      s,
      [
        ["# 실측 (Vite 8.4.4, 2 vCPU, 단일 실행)", "c"],
        ["environments: client (runnable=false) · ssr (runnable=true, consumer=server)", "ok"],
        "ssr.runner.import -> handleApi, render   render(/about) -> status 200",
        "client 109 modules · assets/index-CZbbH8_Z.js 290.03 kB (gzip 91.95)",
        "server  15 modules · dist/server/entry-server.js 13.09 kB (gzip 4.43)",
        "GET /books/3: chunked · 134 ms · 275 ms · 276 ms · end 289 ms",
        ["⚠ [INEFFECTIVE_DYNAMIC_IMPORT] ×2 — 앱 코드의 동적 import 가 효과 없음", "h"],
      ],
      { y: 3.58, h: 1.65, fs: 12 }
    );
    L.callout(s, "첫 import 6184 ms 는 변환 포함 콜드 스타트 1회 값이라 성능 수치로 인용하지 않습니다. 또 server.js:65,97 의 ssrFixStacktrace 는 'warn' 플래그의 경고 대상입니다 [실측].", { y: 5.38, h: 1.1, tone: "amber", fs: 12, label: "주의" });
  }

  // ───────────────────────── e08 RSC on Vite
  {
    const s = L.base(pptx, state, {
      title: "Vite 위의 RSC: 아직 pre-stable",
      sub: "plugin-rsc 로 환경 3개 직접 구성",
      img: "e08_rsc_plugin",
      labels: on("e08_rsc_plugin", ["plugin-rsc\n(Vite plugin)", "rsc\nRSC", "ssr\nHTML", "client\n웹", "Environment\nAPI"], { fs: 12 }).map((l, i) => (i >= 1 && i <= 3 ? { ...l, x: +(l.x - 0.016).toFixed(3), w: +(l.w + 0.032).toFixed(3) } : l)),
      section: SEC,
      source: "출처: validation/e/rsc/{vite.config.ts:6, src/root.tsx:20-33} · validation/e/results/rsc-*.txt · vite.dev/guide/api-environment-frameworks · reactrouter.com 과 tanstack.com 의 RSC 문서 · npm · 확인 2026-12 · [실측][문서]",
      notes:
        "Vite에서 RSC를 쓰려면 @vitejs/plugin-rsc를 씁니다. 이 플러그인은 프레임워크가 아니라 rsc, ssr, client 세 환경을 만들어 주는 기반이고, 실측에서 빌드가 5단계로 돌아 dist에 client, rsc, ssr 폴더가 생겼습니다. async Server Component와 form action의 use server 함수가 JS 없이도 동작했고, 책 데이터는 dist/client에 한 파일도 없었습니다. 그러나 성숙도는 솔직히 pre-stable입니다. 플러그인은 0.x이고, Environment API는 Vite 문서상 RC이며, React Router와 TanStack Start의 RSC는 각 문서가 experimental이라고 적습니다. 안정 RSC가 필요하면 지금은 Next.js 16이 유일하게 안정으로 제공하는 선택지입니다.",
    });
    L.code(
      s,
      [
        ["// vite.config.ts:6 (환경 rsc·ssr·client 의 entry 는 :7-11)", "c"],
        "plugins: [rsc(), react()],",
        ["// src/root.tsx:19-21, 33 — rsc 환경에서만 실행, client 번들에 안 실림", "c"],
        "async function Bookshelf() {",
        "  const books = await listBooks()",
        ["  // …", "c"],
        "  <form action={submitReview}>   // actions.ts:1 'use server'",
        ["// src/LikeButton.tsx:1 — 'use client' → client 환경에서 hydration", "c"],
        "'use client'",
      ],
      { y: 1.4, h: 1.95, fs: 12 }
    );
    L.table(
      s,
      [
        ["대상", "상태 (2026-12)", "근거"],
        [B("plugin-rsc"), "0.5.41 — 0.x", "npm [실측]"],
        [B("Environment API"), "RC, 일부 API 실험적", "vite.dev [문서]"],
        [B("RR v8 RSC"), "experimental, 마이너에서도 breaking 가능", "reactrouter.com [문서]"],
        [B("Start RSC"), "experimental, 기본 off (rsc.enabled)", "tanstack.com [문서]"],
        [B("Waku"), "1.0.0-rc.7", "npm [실측]"],
        [B("Next.js 16 RSC"), "안정 (c03)", "nextjs.org [문서]"],
      ],
      { y: 3.45, colW: [1.7, 3.75, 2.4], fs: 12, rowH: 0.34, headH: 0.32 }
    );
    L.callout(s, "빌드 5단계 · 폼 POST 200 · dist/client 에 책 데이터 0 파일 [실측]", { y: 6.0, h: 0.46, tone: "moss", fs: 12, label: "검증" });
  }

  // ───────────────────────── e09 스트리밍과 hydration
  {
    const s = L.base(pptx, state, {
      title: "스트리밍과 hydration",
      sub: "shell 먼저, 늦은 데이터는 청크로",
      img: "e09_streaming_hydration",
      labels: on("e09_streaming_hydration", ["HTML shell\n즉시 전송", "Suspense\nfallback 표시", "streamed chunk\n도착", "hydration\n(브라우저)"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/e/results/ssr-prod.txt (/books/3) · validation/results/vite-rr7.json · validation/results/nextjs16.json · validation/vite-ssr/src/entry-server.tsx:22-28 · 2 vCPU 단일 실행 · 확인 2026-12 · [실측][문서]",
      notes:
        "세 방식 모두 React의 Suspense 스트리밍이 바탕이고, 먼저 shell을 보내고 늦은 데이터를 뒤따라 보낸다는 흐름은 같습니다. 직접 SSR에서는 onShellReady 시점에 head를 쓰고 renderToPipeableStream 출력을 이어 붙이며, 늦은 조각은 숨겨진 div로 도착합니다. React Router는 loader가 await하지 않은 promise를 single fetch로 직렬화해 같은 효과를 냅니다. Next.js는 정적 shell과 요청별 스트림으로 나누고, 데이터는 Flight payload로 HTML에 인라인합니다. 청크 도착 시각은 앱과 지연값이 달라 비교하면 안 되고, 어느 쪽이 빠르다는 결론도 내지 않습니다.",
    });
    L.table(
      s,
      [
        ["관점", "직접 SSR", "React Router v8", "Next.js 16"],
        [B("shell 전송"), "onShellReady 에서\nres.write(head)", "프레임워크 내장\n(서버 엔트리)", "정적 shell + 요청별\n스트림 (postponed)"],
        [B("늦은 데이터"), "<div hidden\nid=\"S:0\"> 로 삽입", "loader 의 promise\n→ .data 스트림", "Flight 를 HTML 에\n인라인 (__next_f)"],
        [B("/books/3\nchunk 시각"), "3개\n134/275/276 ms", "3개\n241/298/298 ms", "측정 앱이 달라\n비교 안 함"],
        [B("hydration\n데이터"), "window.__static\nRouterHydrationData", "single fetch\n(turbo-stream)", "Flight payload\n(text/x-component)"],
        [B("직접 챙길 것"), "abort 타이머·에러·\n상태코드·템플릿", "프레임워크의 몫", "프레임워크의 몫"],
      ],
      { y: 1.45, colW: [1.25, 2.2, 2.2, 2.2], fs: 12, rowHs: [0.38, 0.62, 0.62, 0.62, 0.62, 0.62], headH: 0.38 }
    );
    L.callout(s, "청크 도착 시각은 앱·지연값·실행 횟수에 따라 달라지는 단일 실행 값입니다. 속도 비교가 아니라 '3 청크로 나뉜다' 는 구조의 증거입니다.", { y: 5.15, h: 0.95, tone: "amber", fs: 12, label: "주의" });
  }

  // ───────────────────────── e10 배포 어댑터
  {
    const s = L.base(pptx, state, {
      title: "배포: Nitro preset 과 어댑터",
      sub: "같은 소스, 환경변수 하나로 출력 전환",
      img: "e10_deploy_adapters",
      labels: on("e10_deploy_adapters", ["Vite build\n산출물", "Nitro preset\nadapter", "Node 서버", "서버리스\nEdge", "정적 호스팅"], { fs: 12 }),
      section: SEC,
      source: "출처: validation/e/results/start-presets.txt · validation/e/run_start.sh:45-52 · nitro.build/deploy · tanstack.com/start/latest/docs/framework/react/guide/hosting · @cloudflare/vite-plugin 2.2.0 (npm) · 확인 2026-12 · [실측][문서]",
      notes:
        "Next.js는 Vercel에서 가장 매끈하게 배포되고, 다른 곳은 adapter나 OpenNext를 씁니다. Vite 쪽은 프레임워크마다 길이 다릅니다. 이번 실측은 TanStack Start 프로젝트의 소스를 바꾸지 않고 NITRO_PRESET 환경변수만 node-server, vercel, cloudflare_module로 바꿔 빌드한 것이고, 출력 구조가 각 호스트 형식으로 달라졌습니다. Nitro는 CI에서 Vercel, Netlify, Cloudflare 등을 자동 감지하며 dev는 항상 nitro-dev preset을 씁니다. Cloudflare는 Nitro 외에 @cloudflare/vite-plugin을 쓰는 길도 TanStack 문서에 있습니다. 다만 실제 배포까지 해 본 것은 아니고, 빌드 출력 구조까지만 확인했다는 점은 [미검증]으로 남깁니다.",
    });
    L.code(
      s,
      [
        ["# 같은 소스 · npx vite build · Nitro 3.0.260610-beta", "c"],
        "NITRO_PRESET=node-server",
        ["  .output/{nitro.json, public, server/index.mjs}", "ok"],
        "NITRO_PRESET=vercel",
        ["  .vercel/output/{config.json, static, functions/__server.func}", "ok"],
        "NITRO_PRESET=cloudflare_module",
        ["  .output/server/wrangler.json · .wrangler/deploy/config.json", "ok"],
        ["  .output/public/_headers", "ok"],
      ],
      { y: 1.45, h: 1.95, fs: 12 }
    );
    L.table(
      s,
      [
        ["프레임워크", "배포 경로", "근거"],
        [B("TanStack Start"), "Nitro preset · @cloudflare/vite-plugin · Netlify·Railway 파트너", "[문서]"],
        [B("React Router v8"), "Node+Docker 공식 템플릿, 나머지는 벤더 템플릿", "[문서]"],
        [B("Astro"), "어댑터 (Node·Vercel·Netlify·Cloudflare)", "[문서]"],
        [B("Waku"), "Node 기본, Vercel·Netlify·Cloudflare 자동 감지", "[문서]"],
      ],
      { y: 3.52, colW: [1.7, 5.25, 0.9], fs: 12, rowH: 0.5, headH: 0.38 }
    );
    L.callout(s, "실제 Vercel·Cloudflare 배포는 하지 않았고 빌드 출력까지만 확인 [미검증]", { y: 6.0, h: 0.42, tone: "amber", fs: 12 });
  }

  // ───────────────────────── e11 무엇을 얻고 무엇을 소유하나
  {
    const s = L.base(pptx, state, {
      title: "무엇을 얻고, 무엇을 소유하나",
      sub: "선택지마다 다른 대가, Next.js 와 공정하게",
      img: "e11_get_vs_own",
      labels: on("e11_get_vs_own", ["routing·SSR\n(제공)", "data 로딩\n(제공)", "배포 preset\n(제공)", "서버 경계\n직접 설계", "caching·보안\n직접 구현", "업그레이드\n호환 관리"], { fs: 12 }),
      section: SEC,
      source: "출처: e02·e02b 표와 같은 근거 · validation/e/results/{ssr,start,rsc}-*.txt · vike.dev/pricing · research/R3_ecosystem.md §2 · 항목 평가는 작성자 평가·제안 · 확인 2026-12 · [실측][문서][추정]",
      notes:
        "선택지마다 얻는 것과 그 대가로 소유하는 것이 다릅니다. Next.js 16은 RSC, 캐시, 이미지, 폰트, ISR이 한 버전으로 맞물려 검증된다는 점이 가장 큰 이점이고, 대가는 Vercel 밖에서 adapter나 OpenNext를 고르는 부담입니다. Vite 쪽 선택지는 번들러와 배포처 선택권을 얻는 대신, 서버 경계와 캐싱, 보안, 업그레이드 호환을 내가 관리합니다. 직접 SSR은 구조가 모두 보여 배우기 좋지만 server.js 104줄이 그대로 내 코드가 됩니다. Vike의 대규모 팀 라이선스 키 정책은 pricing 페이지에 아직 구현되지 않았다고 적혀 있어 현재는 모두 무료입니다. 표의 소유 항목 평가는 작성자 제안이므로 팀 사정에 맞춰 조정하세요.",
    });
    L.table(
      s,
      [
        ["선택", "얻는 것", "이제 내 몫"],
        [B("Next.js 16"), "RSC·캐시·이미지·폰트·ISR 이 한 버전으로 검증됨", "Vercel 밖 배포는 adapter·OpenNext 선택 [문서]"],
        [B("React Router v8"), "loader·action·middleware 안정, Next 이주 안내", "RSC 는 실험, 이미지·폰트 대응은 별도 선택 [추정]"],
        [B("TanStack Start"), "타입 안전 라우터, 서버 함수, 1.0 안정", "배포 preset 선택, RSC 는 옵션·실험 [실측]"],
        [B("Vike"), "열린 코어, plus 파일 훅, 서버 자유 선택", "서버 선택, 0.x, 키 정책 예정(미구현) [문서]"],
        [B("Astro"), "정적 우선, island 로 JS 최소", "앱 상태·라우팅 공유 직접, 서버 컴포넌트 없음"],
        [B("Waku"), "RSC 퍼스트 최소 프레임워크", "rc 단계, 404 상태코드 별도 처리 [실측]"],
        [B("직접 SSR"), "구조가 전부 보임, Environment API 로 완전 제어", "라우팅·preload·에러·abort 전부 (server.js 104줄) [실측]"],
      ],
      { y: 1.45, colW: [1.45, 3.3, 3.1], fs: 12, rowHs: [0.55, 0.55, 0.55, 0.55, 0.5, 0.5, 0.55], headH: 0.38 }
    );
    L.callout(s, "Next.js 는 통합 검증으로 '얻는 것' 이 가장 많고, Vite 쪽은 그 검증을 내가 맡는 대신 번들러·호스팅 선택권을 얻습니다. 우열이 아니라 팀 사정의 문제입니다 [작성자 평가·제안].", { y: 5.78, h: 0.72, tone: "vite", fs: 12 });
  }
};
