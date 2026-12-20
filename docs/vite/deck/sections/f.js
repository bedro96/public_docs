// Section f: 마이그레이션·선택 (f01–f11). Next.js 16 -> Vite (SPA / React Router v8 framework mode / TanStack Start) 전환 지도.
// Facts: validation/f (rr-lab = Next Bookshelf 샘플을 React Router 8.5.5 + Vite 8.4.4 로 옮긴 실험, verify.mjs 37/37, pitfalls/run.mjs,
// security_check.mjs), research/R3_ecosystem.md, 공식 문서·GitHub/CISA/npm API (확인 2026-12). 판단·평가 열은 "작성자 평가·제안".
const L = require("../lib");
const { M, B } = L;
const SEC = "마이그레이션·선택";

// Boxes of each MAI panel measured with measure_boxes.py (outer outline, fractions of the panel): [x0, y0, x1, y1].
const GEO = {
  f01_one_line: [[0.067, 0.153, 0.404, 0.483], [0.594, 0.152, 0.932, 0.484], [0.065, 0.525, 0.406, 0.856], [0.593, 0.526, 0.932, 0.857]],
  f02_migration_paths: [[0.068, 0.061, 0.931, 0.249], [0.182, 0.326, 0.929, 0.514], [0.182, 0.533, 0.932, 0.723], [0.182, 0.741, 0.931, 0.928]],
  f03_playbook_spa: [[0.050, 0.035, 0.584, 0.194], [0.143, 0.224, 0.675, 0.383], [0.236, 0.415, 0.766, 0.573], [0.327, 0.604, 0.859, 0.762], [0.416, 0.792, 0.953, 0.952]],
  f04_api_mapping: [[0.175, 0.061, 0.823, 0.188], [0.175, 0.233, 0.823, 0.382], [0.175, 0.428, 0.823, 0.611], [0.175, 0.657, 0.823, 0.867]],
  f05_before_after_code: [[0.054, 0.155, 0.488, 0.375], [0.510, 0.155, 0.945, 0.375], [0.054, 0.390, 0.488, 0.610], [0.510, 0.390, 0.945, 0.610], [0.054, 0.626, 0.488, 0.845], [0.510, 0.625, 0.945, 0.848]],
  f06_pitfalls: [[0.097, 0.079, 0.902, 0.208], [0.096, 0.219, 0.902, 0.353], [0.097, 0.370, 0.902, 0.501], [0.097, 0.518, 0.902, 0.650], [0.097, 0.659, 0.903, 0.790], [0.097, 0.797, 0.903, 0.923]],
  f07_gain_lose: [[0.034, 0.239, 0.372, 0.451], [0.627, 0.239, 0.965, 0.451], [0.034, 0.469, 0.372, 0.680], [0.626, 0.468, 0.965, 0.680], [0.033, 0.699, 0.966, 0.882]],
  f08_decision_matrix: [[0.045, 0.196, 0.467, 0.513], [0.533, 0.197, 0.953, 0.512], [0.043, 0.644, 0.467, 0.963], [0.530, 0.644, 0.955, 0.963]],
  f09_team_org: [[0.063, 0.095, 0.487, 0.309], [0.510, 0.095, 0.937, 0.309], [0.285, 0.389, 0.713, 0.604], [0.063, 0.680, 0.488, 0.905], [0.510, 0.680, 0.936, 0.905]],
  f10_risks_unknowns: [[0.050, 0.095, 0.462, 0.348], [0.537, 0.095, 0.949, 0.348], [0.050, 0.371, 0.462, 0.624], [0.537, 0.371, 0.949, 0.624], [0.050, 0.647, 0.462, 0.899], [0.537, 0.647, 0.949, 0.899]],
  f11_checklist_faq: [[0.122, 0.074, 0.882, 0.215], [0.122, 0.253, 0.878, 0.393], [0.122, 0.428, 0.877, 0.575], [0.122, 0.610, 0.880, 0.754], [0.116, 0.785, 0.884, 0.933]],
};
// One white pill per box: tall boxes (>= 1.0in) hang the label from the top over the full width (pictograms sit at the bottom);
// thin boxes centre it vertically and stop left of the right-hand pictogram.
const on = (img, texts, o = {}) => {
  const g = GEO[img], fs = o.fs ?? 12;
  if (texts.length !== g.length) throw new Error(`${img}: ${texts.length} labels for ${g.length} boxes`);
  return g.map(([x0, y0, x1, y1], i) => {
    const bh = y1 - y0, h = (texts[i].split("\n").length * fs * 1.25 / 72 + 0.1) / 6.1, tall = bh * 6.1 >= 1.0;
    const y = tall ? y0 + 0.012 : y0 + (bh - h) / 2;
    const rx = tall ? x1 - 0.03 : x1 - 0.2;
    return { x: +(x0 + 0.03).toFixed(3), y: +y.toFixed(3), w: +(rx - x0 - 0.03).toFixed(3), h: +h.toFixed(3), t: texts[i], tone: o.tone || "light", fs };
  });
};

module.exports = (pptx, state) => {
  // ───────────────────────── f01 한 줄로 이해하기
  {
    const s = L.base(pptx, state, {
      title: "옮기는 것은 서버 경계입니다",
      sub: "번들러 교체가 아니라 책임의 재배치",
      img: "f01_one_line",
      labels: on("f01_one_line", ["Next.js\n서버 경계", "Next.js\nTurbopack", "Vite\n직접 설계", "Vite 8\nRolldown"]),
      section: SEC,
      source: "출처: validation/f/results/verify.json·codemod.json [실측] · FocusReactive 벤치마크 2026-08 [문서·독립] · react.dev/learn/creating-a-react-app · 확인 2026-12",
      notes:
        "이 섹션은 Next.js 16 앱을 Vite 계열로 옮길 때 무엇을 옮기고 무엇을 다시 설계해야 하는지 다룹니다. 한 줄로 요약하면 번들러를 바꾸는 일이 아니라 서버 경계를 다시 배치하는 일입니다. 컴포넌트와 CSS는 거의 그대로 옮겨지지만, 데이터 읽기와 변경, 인증, 캐시, 배포 방식은 Next.js가 규칙으로 맡아 주던 부분이라 직접 정해야 합니다. 이 판단의 근거는 Next.js Bookshelf 샘플을 React Router v8과 Vite 8로 실제 이전한 실험입니다. 속도만으로 옮겨야 하는지, 옮기면 React 권장 경로에서 벗어나는지 두 가지 오해를 아래에서 확인합니다.",
    });
    L.callout(s, "이사와 같습니다. 가구(컴포넌트·CSS)는 그대로 옮기지만, 수도·전기(데이터·인증·캐시·배포) 연결 방식은 집마다 다릅니다.", { x: L.LX, y: 1.45, w: L.LW, h: 0.72, tone: "vite", fs: 13, label: "비유" });
    L.table(
      s,
      [
        ["Next.js 가 맡던 일", "Vite 쪽에서는", "샘플에서 확인"],
        [B("라우팅"), "routes.ts·Router 로 명시", "[실측]"],
        [B("데이터 읽기"), "Server Component → loader", "[실측]"],
        [B("데이터 변경"), "Server Action → action·API", "[실측]"],
        [B("캐시"), "use cache → Cache-Control·CDN", "[헤더만 확인]"],
        [B("빌드·서버"), "Rolldown + Node 서버", "[실측]"],
      ],
      { x: L.LX, y: 2.32, w: L.LW, colW: [1.9, 4.15, 1.8], fs: 12, rowH: 0.4, headH: 0.36 }
    );
    L.callout(s, "빠르니까 옮긴다? 소형 앱 dev 첫 페이지 3.5초 vs 5.8초, 그러나 콘텐츠 페이지 LCP 는 Next.js 가 2.3–2.4배 빨랐습니다 [문서·독립]", { x: L.LX, y: 4.95, w: 3.85, h: 1.5, tone: "amber", fs: 12, label: "오해 1" });
    L.callout(s, "Next.js 를 떠나면 React 권장 경로를 벗어난다? react.dev 는 프레임워크로 React Router 도 함께 안내합니다 [문서]", { x: L.LX + 4.0, y: 4.95, w: 3.85, h: 1.5, tone: "clay", fs: 12, label: "오해 2" });
  }

  // ───────────────────────── f02 이전 경로
  {
    const s = L.base(pptx, state, {
      title: "마이그레이션 경로 3가지",
      sub: "SPA · 프레임워크 · 점진 (+ 호환 계층 참고)",
      img: "f02_migration_paths",
      labels: on("f02_migration_paths", ["Next.js 앱", "SPA 전환\nVite + Router", "framework 전환\nRR v8·Start", "점진 전환\nstrangler"], { fs: 12 }),
      section: SEC,
      source: "출처: reactrouter.com/start/modes · tanstack.com/start (Migrate from Next.js) · Cloudflare vinext 1.0 블로그 · npm 레지스트리 (확인 2026-12) [문서] · 난이도 열은 작성자 평가·제안",
      notes:
        "전환 경로는 크게 네 가지로 나눕니다. 서버 렌더링이 필요 없으면 Vite와 React 라우터를 쓰는 SPA 전환이 가장 단순합니다. 서버 렌더링과 loader, action이 필요하면 React Router v8 프레임워크 모드나 TanStack Start 같은 프레임워크 전환을 택합니다. 앱이 크면 두 앱을 공존시키는 점진 전환을 쓰고, Cloudflare의 vinext는 Next.js API를 그대로 재구현한다고 주장하지만 벤더 주장이라 파일럿으로만 평가해야 합니다. React Router 문서는 Next.js에서 옮긴다면 프레임워크 모드를 쓰라고 안내하고, TanStack Start 문서는 Next.js의 라우트 규칙을 해석하지 않는다고 명시합니다. 난이도 표는 제 평가이며 샘플 앱 한 개의 경험에 근거합니다.",
    });
    L.table(
      s,
      [
        ["경로", "서버 렌더링", "서버 코드", "난이도*", "어울리는 경우"],
        [B("SPA 전환"), "없음 (CSR)", "별도 API 로 분리", "낮음", "로그인 뒤 내부 도구"],
        [B("프레임워크: RR v8"), "있음 (loader·action)", "route 파일로 이동", "중간", "SSR 필요, 구조가 Next 와 유사"],
        [B("프레임워크: Start"), "있음 (server fn)", "createServerFn 으로 재작성", "중간", "타입 안전 라우팅 선호"],
        [B("점진 (strangler)"), "기존 앱 유지", "화면 단위로 이전", "중간~높음", "대형 앱, 위험 분산"],
        [B("참고: vinext"), "Next 코드 유지", "그대로 (벤더 주장)", "경로 아님 [미검증]", "Cloudflare 배포 파일럿"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, colW: [1.7, 1.55, 1.95, 1.05, 1.6], fs: 12, rowH: 0.52, headH: 0.38 }
    );
    L.bullets(
      s,
      [
        ["공식 안내 [문서]", "RR: \"Next.js 에서 옮기면 Framework Mode\" · Start: \"Next.js 라우트 규칙을 해석하지 않음\"."],
        ["vinext 1.4.9 [문서]", ">99% 테스트 호환은 벤더 주장이며 cache components 는 제외입니다. 실제 앱으로는 검증하지 않았습니다 [미검증]."],
        ["*난이도", "작성자 평가·제안 (샘플 앱 1개 경험 기준)."],
      ],
      { x: L.LX, y: 4.82, w: L.LW, h: 1.65, fs: 12, gap: 6 }
    );
  }

  // ───────────────────────── f03 SPA 플레이북
  {
    const s = L.base(pptx, state, {
      title: "전환 플레이북 5단계",
      sub: "샘플 앱을 실제로 옮긴 순서",
      img: "f03_playbook_spa",
      labels: on("f03_playbook_spa", ["서버 경계\n파악", "Vite+React\n프로젝트", "route·data\n교체", "env·alias\n치환", "build·배포\n검증"]),
      section: SEC,
      source: "출처: validation/f/{inventory.mjs,codemod.mjs,verify.mjs} → results/*.json [실측] · TanStack Start Migrate 가이드 (확인 2026-12) [문서] · 샘플 앱 1개 기준, 일반화 금지",
      notes:
        "전환은 다섯 단계로 진행했습니다. 먼저 inventory 스크립트로 next 패키지 import 17곳, use client 3개, use server 1개, use cache 2개, 환경 변수 3개를 목록화했습니다. 서버 경계를 알면 어디가 기계적 치환이고 어디가 재설계인지 구분됩니다. 다음으로 Vite 8과 React Router 8 프로젝트를 만들고, codemod 스크립트가 9개 파일을 자동 치환했으며 나머지 12개는 layout, loader, action, middleware처럼 수작업으로 다시 썼습니다. 마지막에 build와 타입 검사, 브라우저 점검 37개를 통과시켰습니다. 이 수치는 샘플 앱 하나의 결과이므로 일반화하면 안 됩니다.",
    });
    L.steps(
      s,
      [
        ["서버 경계 목록화.", "next/* import 17곳, 지시어 3종, env 3개"],
        ["새 프로젝트.", "Vite 8 + React Router 8 (framework mode)"],
        ["codemod 로 기계 치환.", "자동 9 · 수동 12 파일"],
        ["수동 재작성.", "layout·loader·action·middleware"],
        ["검증.", "build·tsc·브라우저 37/37 통과"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, rowH: 0.5, fs: 13 }
    );
    L.code(
      s,
      [
        ["$ node inventory.mjs     # next/* import 17 · use client 3 · use cache 2", "c"],
        ["$ node codemod.mjs       # AUTO 9 files / MANUAL 12 files", "c"],
        ["  R1 'use client' 삭제 · R2 NEXT_PUBLIC_ → import.meta.env.VITE_", ""],
        ["  R3 next/link → react-router · R4 server-only → *.server.ts", ""],
        ["$ react-router build && tsc --noEmit", "c"],
        ["$ node verify.mjs        # rr-lab: 37/37 checks passed", ["ok"]],
      ].map((l) => (Array.isArray(l[1]) ? [l[0], "ok"] : l)),
      { x: L.LX, y: 4.1, w: L.LW, h: 1.75, fs: 12 }
    );
    L.callout(s, "수치는 샘플 앱 1개 결과입니다. 공유 2코어 VM 의 단일 실행이라 시간은 일반화하지 않았습니다.", { x: L.LX, y: 5.95, w: L.LW, h: 0.55, tone: "amber", fs: 12, label: "주의" });
  }

  // ───────────────────────── f04 API 매핑
  {
    const s = L.base(pptx, state, {
      title: "Next.js ↔ Vite API 매핑",
      sub: "22개 대응 관계 · 검증 태그 포함",
      img: "f04_api_mapping",
      labels: on("f04_api_mapping", ["1:1 대응\nLink·navigate", "라이브러리\nimage·font", "직접 구현\nheaders·cache", "재설계\nServer Actions"]),
      section: SEC,
      source: "출처: validation/f/rr-lab/app/** (build·verify.mjs 37/37) [실측] · R3 §4 · TanStack Start Migrate 가이드 [문서] (확인 2026-12) · next/font·generateStaticParams 는 실행하지 않음",
      notes:
        "이 표는 Next.js 기능을 React Router v8과 Vite로 옮길 때의 대응 관계 22개입니다. 이동, 훅, loader, action, 리소스 라우트, middleware, 환경 변수, 동적 import, 메타데이터는 rr-lab에서 직접 구현하고 build와 브라우저 점검으로 확인해 실측 태그를 달았습니다. notFound()는 throw data('Not found', { status: 404 })로 옮겼고 verify에서 HTTP 404를 확인했습니다. revalidatePath와 revalidateTag는 loader 재검증과 같지 않아서, 공유 캐시가 남는 문제까지 다시 설계해야 하는 항목입니다. next/font와 generateStaticParams는 문서 근거만 있고, ISR은 Cache-Control 헤더가 나가는 것까지만 확인했으며 실제 재생성과 CDN 동작은 검증하지 않았습니다.",
    });
    const left = [
      ["Next.js 16", "RR v8 + Vite"],
      ["next/link href", "<Link to>"],
      ["useRouter().push", "useNavigate()"],
      ["usePathname", "useLocation()"],
      ["useSearchParams", "useSearchParams()"],
      ["params (Promise)", "loader params"],
      ["async Server Comp.", "route loader"],
      ["notFound()", "throw data → 404"],
      ["Server Action", "route action"],
      ["revalidatePath/Tag", "재설계 (1:1 아님)"],
      ["redirect()", "redirect() → 302"],
      ["route.ts", "resource route"],
    ];
    const right = [
      ["Next.js 16", "RR v8 + Vite"],
      ["proxy.ts", "route middleware"],
      ["cookies()/headers()", "request.headers"],
      ["NEXT_PUBLIC_X", "VITE_X"],
      ["server-only", "*.server.ts"],
      ["next/image", "<img> + CDN"],
      ["next/dynamic", "React.lazy"],
      ["generateMetadata", "meta()"],
      ["'use client'", "삭제 (불필요)"],
      ["next/font", "@fontsource [문서]"],
      ["generateStaticParams", "prerender() [문서]"],
      ["ISR", "s-maxage [헤더 확인]"],
    ];
    L.table(s, left, { x: L.LX, y: 1.45, w: 3.75, colW: [1.85, 1.9], fs: 12, rowH: 0.37, headH: 0.34 });
    L.table(s, right, { x: L.LX + 3.85, y: 1.45, w: 4.0, colW: [1.97, 2.03], fs: 12, rowH: 0.37, headH: 0.34 });
    L.callout(s, "표시 없는 행은 [실측] (rr-lab verify 37/37). 404 는 data('Not found', {status: 404}) · 재검증은 캐시 무효화가 아니라 재설계 · [헤더만 확인] = Cache-Control 까지.", { x: L.LX, y: 5.95, w: L.LW, h: 0.6, tone: "vite", fs: 12 });
  }

  // ───────────────────────── f05 before / after 코드
  {
    const s = L.base(pptx, state, {
      title: "Before / After 코드 6패턴",
      sub: "Link·데이터·변이·env·metadata·이미지",
      img: "f05_before_after_code",
      labels: on("f05_before_after_code", ["Link\n이동", "데이터\nfetch + 404", "mutation\nAction→action", "env\n변수", "metadata\nSEO", "이미지\nnext/image"]),
      section: SEC,
      source: "출처: validation/nextjs16-app/app/{layout.tsx:15,17 · books/[id]/page.tsx:18,32-34 · actions.ts:12 · about/page.tsx:13} ↔ f/rr-lab/app/routes/{shell.tsx:8,10 · book.tsx:9-10,15,20-21 · about.tsx:17} · 생략은 주석 표기 · [실측] 확인 2026-12",
      notes:
        "Next.js 샘플의 코드와 이를 옮긴 rr-lab 코드를 여섯 쌍으로 비교합니다. 각 줄은 파일과 줄 번호를 밝힌 발췌이고, 좁은 칸에 맞춰 줄바꿈하거나 일부를 생략한 곳은 주석에 적었습니다. 링크는 href가 to로, 데이터는 async Server Component가 route loader로 바뀌며 params가 Promise가 아니라 동기 객체라는 점이 다릅니다. Server Action은 route action과 request.formData로, NEXT_PUBLIC_ 접두사는 VITE_ 접두사로 바뀌고 metadata는 meta 함수가 loaderData를 받습니다. 이미지는 정적 import가 URL 문자열이라 크기 조정이 없습니다. 동작 차이는 두 군데로, 없는 책은 Next 샘플이 200 스트리밍, React Router가 404였고 보호 경로는 Next proxy가 307, React Router가 302였습니다.",
    });
    L.head(s, "Next.js 16", { x: L.LX, y: 1.4, w: 3.6, tone: "nxt" });
    L.head(s, "Vite + React Router v8", { x: L.LX + 3.7, y: 1.4, w: 4.15, tone: "vite" });
    L.code(
      s,
      [
        ["// layout.tsx:17", "c"],
        '<Link href="/about">About</Link>',
        ["// page.tsx:32-34", "c"],
        "const { id } = await params",
        "const book = await getBook(id)",
        "if (!book) notFound()",
        ["// actions.ts:12 (앞부분)", "c"],
        "export async function addReview(",
        "  _prev: ReviewState,",
        ["// layout.tsx:15 (식만)", "c"],
        "{process.env.NEXT_PUBLIC_APP_NAME}",
        ["// page.tsx:18 (줄바꿈)", "c"],
        "return { title: book?.title",
        "  ?? 'Not found' }",
        ["// about/page.tsx:13 (앞부분)", "c"],
        "<Image src={shelf}",
        '  alt="Colorful books on a shelf"',
      ],
      { x: L.LX, y: 1.75, w: 3.6, h: 4.15, fs: 12 }
    );
    L.code(
      s,
      [
        ["// shell.tsx:10", "c"],
        '<Link to="/about">About</Link>',
        ["// book.tsx:9-10 (줄바꿈)", "c"],
        "const book = await getBook(params.id)",
        "if (!book) throw data(",
        "  'Not found', { status: 404 })",
        ["// book.tsx:20-21 (일부 생략)", "c"],
        "export async function action({",
        "  request }: Route.ActionArgs) {",
        "  const form = await request.formData()",
        ["// shell.tsx:8 (식만)", "c"],
        "{import.meta.env.VITE_APP_NAME}",
        ["// book.tsx:15 (줄바꿈)", "c"],
        "export const meta: Route.MetaFunction",
        "  = ({ loaderData }) => [",
        ["// about.tsx:17 (앞부분)", "c"],
        "<img src={shelf}",
        '  alt="Colorful books on a shelf"',
      ],
      { x: L.LX + 3.7, y: 1.75, w: 4.15, h: 4.15, fs: 12 }
    );
    L.callout(s, "동작 차이 [실측]: 없는 책 Next 200 vs RR 404 · 보호 경로 Next 307 vs RR 302", { x: L.LX, y: 5.98, w: L.LW, h: 0.55, tone: "amber", fs: 12, label: "주의" });
  }

  // ───────────────────────── f06 함정 6가지
  {
    const s = L.base(pptx, state, {
      title: "함정 6가지 — 직접 재현",
      sub: "각 함정마다 재현 방법을 남겼습니다",
      img: "f06_pitfalls",
      labels: on("f06_pitfalls", ["SSR 환경 차이", "env 경계", "CSS 순서", "alias·paths", "process.env", "ESM / CJS"]),
      section: SEC,
      source: "출처: validation/f/pitfalls/{run,p4b}.mjs → results/pitfalls{,-p4b}.json · validation/d2/results/alias.json (plain Vite 8.4.4, dev) [실측] · 복사본에 변경 1개씩 적용 · 확인 2026-12",
      notes:
        "함정 여섯 가지는 모두 rr-lab을 복사해 한 가지씩 바꾸고 빌드하고 실행해 재현했습니다. 첫째, 컴포넌트 최상위에서 window를 읽으면 빌드는 통과하지만 서버가 시작하는 순간 ReferenceError로 죽습니다. 둘째, 클라이언트 코드의 process.env나 접두사 없는 import.meta.env는 undefined이고, 셋째 같은 선택자의 CSS는 import 순서가 승자를 정합니다. 넷째, 이 React Router 샘플에서는 tsconfig가 빌드에 필요했습니다. tsconfig.json을 지우면 Rolldown이 @/components 경로를 해석하지 못해 빌드가 실패했고, resolve.tsconfigPaths는 기본값이 false여서 옵션 없이도 빌드는 되지만 일반 Vite 프로젝트에서 dev 서버는 해석하지 못했습니다. 다섯째 개발 서버만 .env를 서버 process.env에 올리고, 여섯째 ESM 서버에는 __dirname이 없습니다.",
    });
    L.table(
      s,
      [
        ["함정", "증상", "재현 [실측]"],
        [B("① SSR 환경"), "최상위 window → 서버 기동 실패", "P1: build 0, 서버 ReferenceError"],
        [B("② env 경계"), "process.env·APP_SECRET → undefined", "P2: HTML 에 undefined · P2b: 빌드 1"],
        [B("③ CSS 순서"), "import 순서가 색을 바꿈", "P3: Chrome 계산값 비교"],
        [B("④ alias"), "이 RR 샘플: tsconfig 없으면 빌드 실패", "P4b: tsconfig 삭제 → 해석 실패 · dev 는 아래"],
        [B("⑤ dev≠prod"), "dev 만 .env 를 서버에 로드", "P5: dev true · prod false"],
        [B("⑥ ESM/CJS"), "__dirname 정의 안 됨", "P6: 서버 요청 시 오류"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, colW: [1.5, 3.1, 3.25], fs: 12, rowH: 0.6, headH: 0.36 }
    );
    L.callout(s, "해결: typeof window 가드 또는 useEffect · VITE_ 접두사만 클라이언트 · CSS 는 한 곳에서 import · 이 React Router 샘플에서는 tsconfig가 빌드에 필요했습니다. dev 서버는 resolve.tsconfigPaths: true 또는 resolve.alias 가 필요합니다 · 서버 env 는 --env-file 또는 플랫폼 설정", { x: L.LX, y: 5.5, w: L.LW, h: 1.0, tone: "moss", fs: 12, label: "대응" });
  }

  // ───────────────────────── f07 얻는 것 / 잃는 것
  {
    const s = L.base(pptx, state, {
      title: "얻는 것과 잃는 것",
      sub: "독립 측정과 벤더 주장을 구분합니다",
      img: "f07_gain_lose",
      labels: on("f07_gain_lose", ["조건부\ndev·HMR", "서버 선택\n자유·정적", "RSC·Cache\n컴포넌트", "이미지\n최적화", "작성자 평가·제안\n(공정 비교)"]),
      section: SEC,
      source: "출처: FocusReactive 벤치마크 2026-08 (독립, 중앙값 5회) · Cloudflare vinext 1.0 (벤더) · react.dev · validation/f/results/security.json [문서] 확인 2026-12 · 평가는 작성자 평가·제안",
      notes:
        "얻는 것과 잃는 것을 공정하게 나눠 봅니다. 독립 측정인 FocusReactive 결과는 소형 앱 1건에서 중앙값 5회로 잰 값이며, dev 첫 페이지가 Vite 3.5초 대 Next 5.8초, HMR이 60밀리초 대 111에서 157밀리초, 콜드 빌드가 3.5초 대 8.3초였습니다. 콘텐츠 페이지는 네트워크 제한 조건에서 Next.js의 LCP가 2.3에서 2.4배 빨랐고 300페이지 빌드는 비슷했으므로 속도 이점을 일반화하면 안 됩니다. 잃는 것은 안정화된 RSC와 Cache Components, 이미지 최적화 내장 기능입니다. 보안은 어느 한쪽이 더 안전하다고 말할 수 없고, Vite도 Next.js도 올해 중대한 권고가 있었다는 사실만 f10에서 정리합니다. 이 슬라이드의 결론은 작성자 평가이고 벤더 수치는 인용하지 않았습니다.",
    });
    L.card(s, { x: L.LX, y: 1.45, w: 3.85, h: 2.85, tone: "vite", title: "얻는 것", items: [["dev·빌드 [독립]", "소형 앱 1건: 첫 페이지 3.5 vs 5.8초, 콜드 빌드 3.5 vs 8.3초"], ["HMR [독립]", "소형 앱 60 vs 111–157 ms, 300페이지 빌드는 비슷"], ["선택의 자유", "정적·Node·Edge 어디든 배포"], ["코드 단순화", "규칙 대신 명시적 route 표"]], fs: 12 });
    L.card(s, { x: L.LX + 4.0, y: 1.45, w: 3.85, h: 2.85, tone: "clay", title: "잃는 것", items: [["RSC [문서]", "Vite 쪽은 pre-stable (f10)"], ["이미지 최적화", "next/image 변환 → 직접 구성"], ["LCP [독립]", "콘텐츠 페이지 Next 가 2.3–2.4배 빠름"], ["운영 책임", "SSR 서버·캐시를 직접 운영"]], fs: 12 });
    L.callout(s, "수치 구분: 독립 FocusReactive(2026-08, 소형 앱 1건, 중앙값 5회)만 인용하고 벤더(Cloudflare) 수치는 인용하지 않았습니다. 속도 단독은 약한 이유입니다.", { x: L.LX, y: 4.45, w: L.LW, h: 0.85, tone: "amber", fs: 12, label: "출처 구분" });
    L.callout(s, "보안은 우열이 아닙니다. Vite 는 dev 서버 노출 RCE 권고(8.4.4 는 영향 범위 밖), Next.js 도 12월 보안 릴리스(16.5.2)가 있었습니다 (f10).", { x: L.LX, y: 5.45, w: L.LW, h: 0.95, tone: "moss", fs: 12, label: "보안" });
  }

  // ───────────────────────── f08 의사결정 매트릭스
  {
    const s = L.base(pptx, state, {
      title: "의사결정 매트릭스",
      sub: "작성자 평가·제안: 11개 시나리오",
      img: "f08_decision_matrix",
      labels: on("f08_decision_matrix", ["SEO·SSR 필요\n→ Next.js", "내부 도구·SPA\n→ Vite SPA", "SSR·구성 자유\n→ RR·Start", "기존 앱 점진\n→ strangler"]),
      section: SEC,
      source: "출처: 작성자 평가·제안 (근거: validation/f 실험, R3 §10, 독립 벤치마크 [문서]) · 확인 2026-12 · [추정] = 추론, 검증 안 함",
      notes:
        "이 표는 작성자 평가이고 제안입니다. 객관적 정답이 아니라 이 보고서의 실험과 조사에 근거한 판단입니다. 핵심은 옮기는 것이 항상 이득은 아니라는 점입니다. 안정된 RSC와 Cache Components를 이미 쓰고 있거나, Vercel 플랫폼 기능, 이미지 최적화, ISR에 크게 의존한다면 Next.js에 남는 편이 맞습니다. 로그인 뒤의 내부 도구나 대시보드, 서버 선택의 자유가 필요한 SSR 앱, 대형 앱의 점진 이전은 Vite 계열이 어울립니다. 정적 문서 사이트와 vinext는 이번에 검증하지 못해 추정 또는 미검증으로 표시했습니다.",
    });
    L.table(
      s,
      [
        ["시나리오", "제안", "이유 (작성자 평가)"],
        [B("SEO 중요, Next 운영 중"), "Next.js 유지", "SSR·ISR·image 내장"],
        [B("RSC·Cache Components 사용"), "Next.js 유지", "Vite 쪽 RSC pre-stable"],
        [B("Vercel 기능·ISR 의존"), "Next.js 유지", "플랫폼 결합이 이점"],
        [B("next/image 변환에 의존"), "Next.js 유지", "대체는 직접 구성"],
        [B("빌드 속도만 불만"), "Next.js 유지", "독립 측정상 약한 이유"],
        [B("서버 지식 적은 소규모 팀"), "Next.js 유지", "서버 경계를 프레임워크가"],
        [B("로그인 뒤 내부 도구"), "Vite SPA", "SSR 불필요, 단순"],
        [B("SSR + 서버 선택 자유"), "RR v8 · Start", "배포 대상 자유"],
        [B("대형 앱 단계 이전"), "strangler", "위험 분산, 운영 복잡"],
        [B("정적 문서·마케팅 사이트"), "Astro 등 [추정]", "검증하지 않음"],
        [B("Cloudflare + Next API"), "vinext 파일럿", "벤더 주장 [미검증]"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, colW: [3.1, 1.75, 3.0], fs: 12, rowH: 0.4, headH: 0.36 }
    );
  }

  // ───────────────────────── f09 팀·조직
  {
    const s = L.base(pptx, state, {
      title: "팀·조직 관점",
      sub: "기술 선택은 역량·채용·운영의 문제입니다",
      img: "f09_team_org",
      labels: on("f09_team_org", ["역량\nVite 숙련", "채용\n인력 풀", "팀·조직\n의사결정", "운영\nSSR 서버 책임", "벤더\n종속·선택권"]),
      section: SEC,
      source: "출처: npm 다운로드 API 2026-12-12~18 · VoidZero–Cloudflare 발표 · vike.dev/pricing (확인 2026-12-20) [문서] · validation/f/results/codemod.json [실측] · 판단은 작성자 평가·제안 · 확인 2026-12",
      notes:
        "기술 선택은 코드만의 문제가 아니라 팀의 문제입니다. 역량 면에서 Vite 자체는 학습 비용이 낮지만 서버 경계를 직접 설계하는 능력이 새로 필요하고, 운영 면에서는 SSR 서버를 직접 운영하는 책임이 팀으로 옵니다. 채용 면에서는 npm 주간 다운로드로 next 약 9,620만, react-router 약 8,580만, TanStack Router 약 3,500만이며 vite는 전이 설치가 많아 단순 비교하면 안 됩니다. 벤더 측면에서 VoidZero가 Cloudflare에 합류했지만 Vite와 관련 도구는 MIT 라이선스를 유지한다고 발표했고, Vike의 대규모 팀 키 정책은 pricing 페이지에 아직 구현되지 않아 현재는 모두 무료입니다. 이번 샘플 앱은 21개 파일 중 12개를 수동으로 고쳤는데 한 앱의 경험이라 일반화하지 않습니다.",
    });
    L.table(
      s,
      [
        ["관점", "Next.js 유지", "Vite 계열 전환"],
        [B("역량"), "규칙·컨벤션 학습", "서버 경계 직접 설계"],
        [B("채용 풀"), "next 96.2M/주", "react-router 85.8M · TanStack Router 35.0M"],
        [B("운영"), "Vercel·어댑터 선택", "SSR 서버·캐시 직접 책임"],
        [B("벤더"), "Vercel 중심, 어댑터 API 안정화", "MIT, VoidZero→Cloudflare 합류"],
        [B("전환 비용"), "없음", "샘플 21파일 중 수동 12 [실측]"],
        [B("라이선스"), "MIT", "Vike 대규모 팀 키 정책 예정 (미구현, 현재 모두 무료) [문서]"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, colW: [1.35, 2.65, 3.85], fs: 12, rowH: 0.52, headH: 0.36 }
    );
    L.callout(s, "다운로드 수는 채용 풀의 대리 지표일 뿐입니다. vite 322.8M/주는 다른 도구의 전이 설치가 많아 직접 비교하지 않습니다 [문서].", { x: L.LX, y: 5.55, w: L.LW, h: 0.95, tone: "amber", fs: 12, label: "해석 주의" });
  }

  // ───────────────────────── f10 위험·미지수
  {
    const s = L.base(pptx, state, {
      title: "위험과 확인하지 못한 것",
      sub: "확인한 사실과 [미검증] 항목을 나눴습니다",
      img: "f10_risks_unknowns",
      labels: on("f10_risks_unknowns", ["RSC 성숙도\n(plugin-rsc)", "SSR 환경 차이", "운영·보안 사실", "[미검증]\n대규모 실측", "[미검증]\n캐시 대응", "[미검증]\n배포 범위"]),
      section: SEC,
      source: "출처: GHSA-p4f5-76q4-ffq7 · CISA KEV · nextjs.org/blog/december-2026-security-release · GitHub advisories API (validation/f/results/security.json) · npm [문서] 확인 2026-12 · pitfalls.json [실측]",
      notes:
        "확인한 위험부터 말씀드립니다. Vite 쪽 RSC는 plugin-rsc 0.5.41, React Router v8의 unstable 기능, TanStack Start의 실험적 옵션, Waku 릴리스 후보 수준이라 RSC가 필요하면 Vite 쪽은 정식 이전 단계입니다. 보안은 GitHub 권고와 CISA 목록으로 직접 확인했습니다. Vite의 GHSA-p4f5-76q4-ffq7(CVE-2026-140097, critical)은 --host로 개발 서버를 노출한 경우에만 영향이 있고, 8.3.7과 8.2.5 등에서 고쳐졌으며 8.4.4는 영향 범위 밖입니다. 이 취약점은 CISA 악용 목록에 2026년 12월 11일 올랐고, Next.js도 2026년 권고가 51건이며 12월 보안 릴리스(16.5.2)가 나왔으므로 한쪽이 더 안전하다는 결론은 내지 않습니다. 대규모 앱 실측, 캐시 대응, 배포 범위는 확인하지 못했습니다.",
    });
    L.table(
      s,
      [
        ["항목", "현재 판단", "태그"],
        [B("RSC 성숙도"), "plugin-rsc 0.5.41 · RR v8 unstable_ · Start 실험 · Waku RC", "[문서]"],
        [B("SSR 환경"), "최상위 window → 서버 기동 실패, dev≠prod env", "[실측]"],
        [B("Vite CVE"), "GHSA-p4f5-76q4-ffq7 (critical): --host 로 dev 서버를 노출할 때만 영향. 8.1.7·8.2.5·8.3.7·7.3.8·6.4.6 에서 수정, 8.4.4 는 범위 밖. CISA KEV 2026-12-11", "[문서]"],
        [B("Next.js 권고"), "2026년 51건 (critical 5), 12월 보안 릴리스 16.5.2·15.5.31 · 양쪽 모두 위험 없음이 아님", "[문서]"],
        [B("대규모 앱"), "수백 route 전환 시간·성능 미측정", "[미검증]"],
        [B("캐시 대응"), "헤더만 확인: 재생성·무효화 설계와 CDN 동작은 비교 안 함", "[미검증]"],
        [B("배포 범위"), "Vercel·Netlify·Cloudflare 별 RR/Start 배포 안 함", "[미검증]"],
        [B("vinext"), ">99% 호환(벤더) 실제 앱 미검증", "[미검증]"],
      ],
      { x: L.LX, y: 1.45, w: L.LW, colW: [1.45, 5.45, 0.95], fs: 12, rowHs: [0.42, 0.42, 0.85, 0.65, 0.4, 0.42, 0.4, 0.4], headH: 0.34 }
    );
    L.callout(s, "어느 쪽도 위험이 없지는 않습니다. vite 8.4.4 는 영향 범위 밖입니다 [문서]. npm audit 로 확인.", { x: L.LX, y: 6.02, w: L.LW, h: 0.45, tone: "amber", fs: 12 });
  }

  // ───────────────────────── f11 체크리스트 + FAQ
  {
    const s = L.base(pptx, state, {
      title: "체크리스트와 FAQ 10",
      sub: "전환 전·중·후에 확인할 것",
      img: "f11_checklist_faq",
      labels: on("f11_checklist_faq", ["사전\n서버 경계 목록화", "전환\nrouter·data 교체", "검증\ntest·build·성능", "배포\nrollback 준비", "FAQ 10\n개발자 Q&A"]),
      section: SEC,
      source: "출처: validation/f (inventory·codemod·verify·pitfalls·security) [실측] · TanStack Start Migrate 가이드 [문서] · 답변은 작성자 평가·제안 (확인 2026-12)",
      notes:
        "마지막으로 전환 체크리스트와 Next.js 개발자가 자주 묻는 열 가지 질문입니다. 체크리스트는 서버 경계 목록화, router와 data 교체, 테스트와 빌드와 성능 확인, 배포와 롤백 준비의 네 단계입니다. 앱이 크면 TanStack Start 가이드가 권하듯 기존 Next 앱을 계속 실행 가능하게 두고 route 단위로 점진 전환하며, 문제가 생기면 이전 앱으로 되돌릴 경로를 남겨 두십시오. 두 앱이 공존하는 동안의 인증과 쿠키 공유, 운영 로그와 헬스체크는 이번에 시험하지 않았으므로 추정이거나 미검증입니다. ISR 대안은 캐시뿐 아니라 재생성·무효화 설계가 필요하며 헤더까지만 확인했습니다. 답은 샘플 앱 실험과 공개 자료에 근거한 짧은 답이고, 자세한 근거는 앞 슬라이드와 validation 폴더에 있습니다.",
    });
    L.steps(
      s,
      [
        ["사전.", "inventory 로 서버 경계 목록화 · Next 앱 병렬 유지"],
        ["전환.", "router·loader·action·env 교체 · 인증·쿠키 공유 설계 [추정]"],
        ["검증.", "typecheck·build·브라우저 점검·성능 비교"],
        ["배포.", "route 단위 점진 전환 · 롤백 경로 · 로그·헬스체크 [미검증]"],
      ],
      { x: L.LX, y: 1.4, w: L.LW, rowH: 0.38, fs: 12 }
    );
    L.table(
      s,
      [
        ["질문", "짧은 답"],
        ["Next.js 를 꼭 떠나야 하나요?", "아니요, 필요할 때만 (f08)"],
        ["빌드가 얼마나 빨라지나요?", "소형 3.5 vs 8.3초 [독립], 대형 [미검증]"],
        ["RSC 를 쓸 수 있나요?", "Vite 쪽은 pre-stable (f10)"],
        ["Server Actions 는요?", "route action 또는 API 로 재설계"],
        ["SEO 는 어떻게 하나요?", "SSR 이 되는 RR v8·Start 사용"],
        ["next/image 대체는요?", "<img> + CDN 변환 직접 구성"],
        ["ISR 대체는요?", "ISR 대안은 캐시뿐 아니라 재생성·무효화 설계가 필요합니다."],
        ["env 변수는요?", "VITE_ 만 클라이언트 노출"],
        ["라우터는 무엇을?", "RR v8 또는 TanStack Router"],
        ["코드가 얼마나 바뀌나요?", "샘플 21파일 중 수동 12 [실측]"],
      ],
      { x: L.LX, y: 3.0, w: L.LW, colW: [3.1, 4.75], fs: 12, rowH: 0.3, headH: 0.3 }
    );
  }
};
