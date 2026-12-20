// Section a: 개요·멘탈 모델 (a01-a09). Facts re-checked 2026-12-20: npm registry (vite time/engines, downloads API),
// vite.dev blog/guide, voidzero.dev posts, nextjs.org/blog/next-16, GitHub advisory GHSA-p4f5-76q4-ffq7, validation/ results.
const L = require("../lib");
const { C, M, B } = L;
const SEC = "개요·멘탈 모델";

// Blank boxes of each generated panel as [x0, y0, x1, y1] fractions (scripts: measure_boxes.py; a02 read off the image).
const GEO = {
  a01: [[0.055, 0.039, 0.467, 0.244], [0.53, 0.038, 0.945, 0.245], [0.055, 0.308, 0.467, 0.601], [0.53, 0.307, 0.946, 0.602], [0.054, 0.665, 0.466, 0.96], [0.53, 0.665, 0.944, 0.96]],
  a02: [[0.18, 0.051, 0.92, 0.208], [0.18, 0.236, 0.92, 0.391], [0.18, 0.419, 0.92, 0.576], [0.18, 0.604, 0.92, 0.755], [0.18, 0.782, 0.92, 0.935]],
  a03: [[0.094, 0.053, 0.486, 0.259], [0.516, 0.053, 0.904, 0.256], [0.097, 0.292, 0.904, 0.491], [0.097, 0.526, 0.904, 0.724], [0.097, 0.757, 0.91, 0.954]],
  a04: [[0.092, 0.067, 0.907, 0.246], [0.092, 0.283, 0.907, 0.428], [0.092, 0.467, 0.907, 0.598], [0.092, 0.634, 0.907, 0.758], [0.092, 0.795, 0.908, 0.934]],
  a05: [[0.086, 0.078, 0.69, 0.255], [0.16, 0.299, 0.764, 0.476], [0.237, 0.52, 0.839, 0.697], [0.312, 0.741, 0.912, 0.917]],
  a06: [[0.051, 0.098, 0.483, 0.327], [0.517, 0.098, 0.946, 0.327], [0.051, 0.382, 0.483, 0.612], [0.517, 0.382, 0.946, 0.612], [0.051, 0.668, 0.483, 0.898], [0.516, 0.668, 0.946, 0.898]],
  a07: [[0.119, 0.104, 0.895, 0.271], [0.11, 0.312, 0.897, 0.482], [0.113, 0.497, 0.898, 0.688], [0.093, 0.705, 0.907, 0.909]],
  a08: [[0.062, 0.107, 0.42, 0.353], [0.579, 0.107, 0.937, 0.353], [0.062, 0.379, 0.421, 0.626], [0.579, 0.379, 0.937, 0.626], [0.062, 0.652, 0.42, 0.899], [0.579, 0.652, 0.937, 0.899]],
  a09: [[0.118, 0.069, 0.88, 0.296], [0.047, 0.346, 0.479, 0.653], [0.52, 0.346, 0.95, 0.653], [0.115, 0.702, 0.885, 0.93]],
};
// Label inside box i of panel id. r / b = share of the box width / height kept free (the icon in the corner).
const on = (id, i, t, { tone = "light", r = 0, b = 0, fs = 11 } = {}) => {
  const [x0, y0, x1, y1] = GEO[id][i], px = 0.012, py = 0.012;
  const w = x1 - x0, h = y1 - y0;
  return { x: x0 + px, y: y0 + py, w: w - 2 * px - r * w, h: h * (1 - b) - 2 * py, t, tone, fs };
};

module.exports = (pptx, state) => {
  // ---------------------------------------------------------------- a01
  {
    const s = L.base(pptx, state, {
      title: "한 줄 요약: 도구 vs 프레임워크", sub: "Vite 는 도구, Next.js 는 프레임워크 — 층위가 다릅니다",
      img: "a01_one_line", section: SEC,
      labels: [
        on("a01", 0, "Vite\n도구(tooling)", { b: 0.3 }), on("a01", 1, "Next.js 16\n프레임워크", { b: 0.3 }),
        on("a01", 2, "dev server\n+ 번들러", { b: 0.3 }), on("a01", 3, "라우터·렌더러\n·캐시", { b: 0.3 }),
        on("a01", 4, "plugin 시스템\n(Rollup 호환)", { b: 0.3 }), on("a01", 5, "서버 런타임\n·배포 연동", { b: 0.3 }),
      ],
      source: "출처: vite.dev/guide/why·philosophy, nextjs.org/blog/next-16 [문서] · validation/results/vite-ssr.json, vite-rr7.json [실측] · 확인일 2026-12 · 비유와 오해 정리는 작성자 평가",
      notes: "이 문서 전체의 출발점이 되는 한 줄입니다. Vite 는 dev server, 번들러, plugin 시스템을 묶은 도구이고, Next.js 16 은 번들러(Turbopack)에 라우터, 렌더러, 캐시, 서버 런타임까지 묶은 프레임워크입니다. 주방 설비와 레스토랑 비유는 층위 차이를 보여 주기 위한 것이지 우열을 뜻하지 않습니다. Vite 도 운영용 build 를 만들고, Next.js 는 Vite 위에 얹힌 것이 아니라 독자 번들러를 씁니다. 그래서 'Next.js 대 Vite' 가 아니라 'Next.js 대 Vite 에 프레임워크를 얹은 조합' 으로 비교해야 공정합니다.",
    });
    L.callout(s, "Vite = dev server + 번들러 + plugin 시스템(도구). Next.js 16 = 번들러(Turbopack) + 라우터 + 렌더러 + 캐시 + 서버 런타임을 묶은 프레임워크.", { y: 1.42, h: 0.85, tone: "vite", fs: 13, label: "한 줄" });
    L.head(s, "비유: 주방 설비 vs 레스토랑", { y: 2.36 });
    L.bullets(s, [
      ["Vite ≈ 주방 설비와 조리 공정.", "화구·오븐(번들러)과 레시피 규격(plugin)을 줍니다. 메뉴·홀·배달은 정하지 않습니다."],
      ["Next.js ≈ 레스토랑 전체.", "자체 주방(Turbopack)에 메뉴(routing), 서빙(렌더링), 저장고(cache), 배달(배포)까지 갖췄습니다."],
      ["비유의 한계.", "'설비 = 약하다' 가 아닙니다. Vite 도 운영 빌드를 만들고, 같은 주방(Vite) 위에 여러 레스토랑(React Router·TanStack Start)이 열립니다."],
    ], { y: 2.74, h: 1.9, fs: 13, gap: 5 });
    L.card(s, { x: 0.55, y: 4.68, w: 3.85, h: 1.8, tone: "clay", title: "오해 ① Vite = SPA 전용", marker: false,
      items: ["사실: SSR 기본 요소(middlewareMode·runner)를 주고, React Router·TanStack Start 등이 그 위에서 SSR 합니다. [실측] vite-ssr·vite-rr7"] });
    L.card(s, { x: 4.55, y: 4.68, w: 3.85, h: 1.8, tone: "clay", title: "오해 ② 같은 층위의 대안", marker: false,
      items: ["사실: Next.js 에는 번들러(Turbopack)도 들어 있습니다. 동급 비교는 Next.js ↔ Vite + 프레임워크입니다. [작성자 평가·제안]"] });
  }

  // ---------------------------------------------------------------- a02
  {
    const s = L.base(pptx, state, {
      title: "Vite 가 만들어진 이유", sub: "bundle-first dev 의 한계 → native ESM + pre-bundling",
      img: "a02_history_why", section: SEC,
      labels: [
        on("a02", 0, "bundle-first 개발 서버\n시작 전 앱 전체를 번들", { tone: "dark", r: 0.2 }),
        on("a02", 1, "브라우저 native ESM\n소스 module은 요청 시 변환", { tone: "dark", r: 0.2 }),
        on("a02", 2, "의존성 pre-bundling\nesbuild → Rolldown(8)", { tone: "dark", r: 0.2 }),
        on("a02", 3, "프로덕션은 번들 유지\nunbundled ESM 은 비효율", { tone: "dark", r: 0.2 }),
        on("a02", 4, "Vite 8: Rolldown + Oxc\n파이프라인 하나로 통합", { tone: "dark", r: 0.2 }),
      ],
      source: "출처: vite.dev/guide/why, vite.dev/blog/announcing-vite8, vite.dev/blog/announcing-vite6 [문서] · npm registry `vite` time 필드 [실측] · 확인일 2026-12",
      notes: "Vite 가 풀려는 문제는 번들러 기반 dev server 의 시작 시간과 HMR 지연입니다. 앱 전체를 먼저 번들하는 방식은 앱이 커질수록 느려집니다. Vite 는 의존성만 한 번 pre-bundle 합니다. 소스 module은 요청 시 변환하고, 브라우저가 import 한 파일만 native ESM 으로 받습니다. 운영 환경에서는 unbundled ESM 이 중첩 import 왕복 때문에 비효율적이라 여전히 번들합니다. 발행일은 npm registry 의 time 필드를 직접 조회한 값이며, 8.0 에서 dev 의 esbuild 와 build 의 Rollup 이 Rolldown 하나로 통합되었습니다.",
    });
    L.head(s, "문제 → 해법 [문서]", { y: 1.42 });
    L.bullets(s, [
      ["문제.", "번들러 기반 dev server 는 서버를 띄우기 전에 앱 전체를 번들해야 하고, 앱이 커질수록 시작과 HMR 이 느려집니다."],
      ["해법 ①", "의존성은 pre-bundle 해 한 번만 변환합니다. 소스 module은 요청 시 변환하고, 브라우저가 native ESM 으로 import 합니다."],
      ["해법 ②", "운영은 여전히 번들합니다. unbundled ESM 은 중첩 import 의 왕복 때문에 운영에는 비효율입니다."],
      ["8.0 의 변화", "dev(esbuild)와 build(Rollup)로 나뉘던 이중 파이프라인을 Rolldown 하나로 통합했습니다."],
    ], { y: 1.82, h: 2.45, fs: 13, gap: 6 });
    L.head(s, "major 발행일 [실측 npm view vite time]", { y: 4.2 });
    L.table(s, [
      ["버전", "발행일", "버전", "발행일"],
      [M("1.0.0-beta.1"), M("2020-06-19"), M("5.0.0"), M("2023-11-16")],
      [M("2.0.0"), M("2021-02-16"), M("6.0.0"), M("2024-11-26")],
      [M("3.0.0"), M("2022-07-13"), M("7.0.0"), M("2025-06-24")],
      [M("4.0.0"), M("2022-12-09"), M("8.0.0"), M("2026-03-12")],
    ], { y: 4.56, colW: [1.7, 2.225, 1.7, 2.225], fs: 12, rowH: 0.3, headH: 0.32 });
    s.addText("6.0 에서 Environment API 첫 공개(현재 RC), 8.0 에서 Rolldown 도입 [문서]", { x: L.LX, y: 6.16, w: L.LW, h: 0.3, fontFace: L.FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
  }

  // ---------------------------------------------------------------- a03
  {
    const s = L.base(pptx, state, {
      title: "Vite 8: Rolldown + Oxc", sub: "번들러 두 개 → 하나: 이름·기본값이 바뀐 곳",
      img: "a03_vite8_rolldown_oxc", section: SEC,
      labels: [
        on("a03", 0, "esbuild\ndev pre-bundle", { tone: "dark", b: 0.3 }), on("a03", 1, "Rollup\nproduction\nbuild", { tone: "dark", b: 0.3 }),
        on("a03", 2, "Rolldown 통합 번들러\ndev + build 공용(Rust)", { tone: "light", r: 0.15 }),
        on("a03", 3, "Oxc\nparser·transform·minify", { tone: "light", r: 0.15 }),
        on("a03", 4, "벤더 주장 vs 실측\n수치는 출처·환경 분리", { tone: "dark", r: 0.15 }),
      ],
      source: "출처: vite.dev/blog/announcing-vite8 [문서] · validation/checks/h-chunking.mjs, k-target-minify.mjs, results/checks.md [실측] · 확인일 2026-12 · vite 8.4.4 / rolldown 1.5.1",
      notes: "Vite 8 의 핵심은 dev 의 esbuild 와 production 의 Rollup 을 Rust 로 쓴 Rolldown 하나로 합친 것입니다. 변환과 minify 는 Oxc 가 맡고, plugin-react 6 은 Babel 없이 Oxc 를 씁니다. 설정 이름도 바뀌었습니다. rollupOptions 는 rolldownOptions 의 deprecated 별칭으로 남아 있고, manualChunks 객체 형태는 에러이므로 codeSplitting 으로 옮겨야 합니다. 10배에서 30배 빠르다는 수치와 Linear 의 빌드 시간 사례는 벤더 블로그 주장이며 이 저장소에서 재현한 값이 아닙니다. 이 저장소에서는 기본 minifier 와 변환 결과 같은 동작만 실측했고, 속도 수치는 환경과 함께 d22 에서 따로 다룹니다.",
    });
    L.table(s, [
      ["영역", "Vite 7 까지 [문서]", "Vite 8 (8.4.4)"],
      [B("번들러"), "dev: esbuild · build: Rollup", "Rolldown 하나 (Rust, Rollup 호환 plugin API)"],
      [B("TS·JSX 변환"), "esbuild", "Oxc (plugin-react 6 은 Babel 없이 Oxc)"],
      [B("설정 이름"), M("rollupOptions · esbuild"), { t: "rolldownOptions · oxc (옛 이름은 deprecated 별칭 [실측])", mono: false }],
      [B("minify 기본"), "esbuild", { t: "'oxc' [실측] · CSS 는 lightningcss [문서]", mono: false }],
      [B("청크 분할"), M("manualChunks"), { t: "output.codeSplitting · 객체형 manualChunks 는 에러 [실측]", mono: false }],
    ], { y: 1.42, colW: [1.4, 2.55, 3.9], fs: 12, rowH: 0.56, headH: 0.34 });
    L.callout(s, "Rolldown 은 Rollup 보다 10–30× 빠르고 esbuild 와 대등(Vite 8 블로그), Linear 빌드 46s → 6s 등 사례 보고. 보고자마다 환경이 다르고 이 저장소에서 재현한 값이 아닙니다.", { y: 4.72, h: 0.88, tone: "amber", fs: 12, label: "벤더 주장 [문서]" });
    L.callout(s, "vite 8.4.4 → rolldown 1.5.1 의존을 확인했고, Oxc 가 TS 제거·JSX 변환·minify 를 수행합니다. 속도 수치는 환경을 밝혀 d22 에서 따로 다룹니다.", { y: 5.66, h: 0.8, tone: "moss", fs: 12, label: "이 저장소 [실측]" });
  }

  // ---------------------------------------------------------------- a04
  {
    const s = L.base(pptx, state, {
      title: "VoidZero 도구 체인", sub: "Oxc → Rolldown → Vite → Vitest → Vite+ 로 쌓입니다",
      img: "a04_voidzero_toolchain", section: SEC,
      labels: [
        on("a04", 0, "Vite+ (vp CLI)\ndev·check·test·build", { tone: "dark", r: 0.2 }),
        on("a04", 1, "Vitest\n테스트 러너(Vite 위)", { tone: "dark", r: 0.2 }),
        on("a04", 2, "Vite\ndev server·build·plugin", { tone: "light", r: 0.15 }),
        on("a04", 3, "Rolldown\nRust 번들러", { tone: "dark", r: 0.2 }),
        on("a04", 4, "Oxc\nparser·transform·lint", { tone: "dark", r: 0.2 }),
      ],
      source: "출처: voidzero.dev/posts/voidzero-cloudflare, announcing-vite-plus-1-0 [문서] · npm registry 버전·package.json 의존 [실측] · validation/checks/node_modules/vite/package.json · 확인일 2026-12",
      notes: "VoidZero 의 도구는 아래에서 위로 쌓입니다. Oxc 가 parser, transformer, minifier 를 제공하고, Rolldown 이 그 위의 Rust 번들러이며, Vite 8 이 Rolldown 에 의존합니다. Vitest 는 Vite 를 peer 로 쓰고, Vite+ 는 이 도구들을 vp 라는 CLI 와 하나의 vite.config.ts 로 묶습니다. 버전은 2026년 12월 20일에 npm 에서 조회한 값입니다. VoidZero 는 2026년 6월 4일 Cloudflare 에 합류했지만 Vite, Vitest, Rolldown, Oxc, Vite+ 는 MIT 오픈소스로 유지된다고 밝혔습니다. 관계도는 작성자 평가이고 의존 관계는 package.json 으로 확인했습니다.",
    });
    L.table(s, [
      ["도구", "역할", "관계", "버전"],
      [B("Oxc"), "parser·transformer·minifier, Oxlint·Oxfmt", "Rolldown 의 하부 구성", M("0.163.0")],
      [B("Rolldown"), "Rust 번들러, Rollup 호환 plugin API", "Vite 8 의 dev·build 번들러", M("1.5.1")],
      [B("Vite"), "dev server·build 조율·plugin", { t: "rolldown ~1.5.0 에 의존", mono: false }, M("8.4.4")],
      [B("Vitest"), "테스트 러너", "Vite 를 peer 로 사용 (^6.4 ‖ ^7 ‖ ^8)", M("5.1.2")],
      [B("tsdown"), "라이브러리 번들러", "Rolldown 기반", M("0.23.11")],
      [B("Vite+"), "vp 통합 CLI (dev·check·test·build·pack)", "위 도구 + 한 vite.config.ts", M("1.11.1")],
    ], { y: 1.42, colW: [1.15, 2.75, 2.85, 1.1], fs: 12, rowH: 0.5, headH: 0.34 });
    L.callout(s, "VoidZero 는 2026-06-04 Cloudflare 에 합류했고, Vite·Vitest·Rolldown·Oxc·Vite+ 는 계속 오픈소스(MIT)이며 같은 팀이 이끕니다. Vite+ 1.0(2026-09-28)은 프레임워크도 패키지 매니저도 아니고 Vite 의 대체도 아닙니다.", { y: 5.1, h: 1.1, tone: "vite", fs: 12, label: "소유·범위 [문서]" });
    s.addText("버전: npm 조회 [실측] · 관계도: 작성자 평가·제안 (Oxc 버전은 oxc-parser)", { x: L.LX, y: 6.24, w: L.LW, h: 0.26, fontFace: L.FONT, fontSize: 12, color: C.mute, margin: 0, valign: "middle" });
  }

  // ---------------------------------------------------------------- a05
  {
    const s = L.base(pptx, state, {
      title: "버전·릴리스 현황 (2026-12)", sub: "8.x 타임라인과 다운로드 65M vs 322M 해석",
      img: "a05_versions_state", section: SEC,
      labels: [
        on("a05", 0, "Vite 8.0 · 03-12\nRolldown 통합", { tone: "light", r: 0.08, b: 0.25 }),
        on("a05", 1, "8.1 · 06-23\nbundled dev(실험)", { tone: "dark", r: 0.08, b: 0.25 }),
        on("a05", 2, "8.4 · 11-26\nfs.strict 'extended'", { tone: "dark", r: 0.06, b: 0.25 }),
        on("a05", 3, "Node 20.19+ / 22.12+\n다운로드: 아래 표", { tone: "dark", r: 0.04, b: 0.25 }),
      ],
      source: "출처: vite.dev/releases·blog, GHSA-p4f5-76q4-ffq7, cisa.gov KEV json, nextjs.org/blog/december-2026-security-release [문서] · npm registry·downloads API [실측] · 확인일 2026-12-20",
      notes: "릴리스 날짜는 npm registry 의 time 필드이고 최신은 8.4.4 이며, 다운로드 수치는 겉보기에 충돌합니다. Vite 8.0 블로그는 주간 6천5백만 회라고 했고, 제가 2026년 12월 12일부터 18일까지 npm API 로 조회한 값은 3억 2천2백만 회입니다. 같은 npm 지표를 날짜별로 조회하면 3월 둘째 주 7천5백만, 6월 1억 4천만, 12월 3억 2천만으로 달라집니다. 블로그의 6천5백만이 어떤 지표인지는 적혀 있지 않아서, 시점과 집계 범위가 다를 수 있다고만 말할 수 있습니다. 이 수치는 CI, mirror, 전이 의존 설치를 포함하므로 사용자 수로 읽으면 안 됩니다. 보안 권고 CVE-2026-140097 은 --host 로 노출한 dev server 에만 해당하고 CISA KEV 에 2026년 12월 11일 올랐으며, Next.js 도 12월에 16.5.2 보안 릴리스가 있었습니다.",
    });
    L.bullets(s, [
      ["릴리스 [실측].", "8.0 03-12 → 8.1 06-23 → 8.2 07-30 → 8.3 09-10 → 8.4 11-26 → 8.4.4 12-15(latest). Node 는 ^20.19.0 || >=22.12.0."],
      ["보안 [문서].", "GHSA-p4f5-76q4-ffq7(CVE-2026-140097, critical)는 --host 로 네트워크에 노출한 dev server 에만 해당합니다. 8.1.7·8.2.5·8.3.7·7.3.8·6.4.6 에서 수정했고 8.4.4 는 영향 범위 밖이며, CISA KEV 에 2026-12-11 등재됐습니다(제3자 Beazley 보고는 추가 정보). Next.js 도 12월에 자체 보안 릴리스(16.5.2)가 있어 어느 쪽도 무위험은 아닙니다."],
    ], { y: 1.42, h: 1.68, fs: 12, gap: 5 });
    L.head(s, "주간 다운로드 65M 대 322M: 시점·집계 범위 차이", { y: 3.14 });
    L.table(s, [
      ["출처·시점", "주간", "성격"],
      ["Vite 8.0 블로그 (03-12)", M("65M"), "블로그 문구, 지표 정의 미명시 [문서]"],
      ["npm API 03-06~03-12", M("75.3M"), "같은 주를 같은 지표로 조회 [실측]"],
      ["VoidZero 글 (06-04)", M(">100M"), "'Vite 단독' 문구 [문서]"],
      ["npm API 06-17~06-23", M("141.1M"), "[실측]"],
      ["Vite 8.1 블로그 (06-23)", M("41.6M"), "Vite 8 버전만 — 범위가 다름 [문서]"],
      ["npm API 12-12~12-18", M("322.8M"), "최신 주 [실측]"],
    ], { y: 3.5, colW: [2.55, 1.0, 4.3], fs: 12, rowH: 0.28, headH: 0.3 });
    L.callout(s, "65M 은 지표 정의가 없어 시점·집계 범위가 다를 수 있고, 증가 원인은 [추정]입니다. npm 수치는 CI·mirror·전이 의존을 포함해 사용자 수가 아니며, next 96.2M(같은 주)과 순위로 비교하지 않습니다.", { y: 5.6, h: 0.88, tone: "amber", fs: 12, label: "해석 주의" });
  }

  // ---------------------------------------------------------------- a06
  {
    const s = L.base(pptx, state, {
      title: "Next.js 16 이 번들로 주는 것", sub: "16.4.6 [실측] · 최신 16.5.3 · 6가지 묶음",
      img: "a06_next16_bundle", section: SEC,
      labels: [
        on("a06", 0, "Turbopack\ndev·build 기본", { tone: "dark", b: 0.35 }), on("a06", 1, "App Router\n+ RSC", { tone: "light", b: 0.35 }),
        on("a06", 2, "Cache\nComponents\n'use cache'", { tone: "light", b: 0.35 }), on("a06", 3, "proxy.ts\n(구 middleware)", { tone: "light", b: 0.35 }),
        on("a06", 4, "서버 런타임\nnext start\n·adapters", { tone: "light", b: 0.35 }), on("a06", 5, "image·font\n·metadata", { tone: "light", b: 0.35 }),
      ],
      source: "출처: nextjs.org/blog/next-16 [문서] · validation/results/nextjs16-build.log, validation/nextjs16-app/next.config.ts:5, proxy.ts:4 [실측] · npm registry next [실측] · 확인일 2026-12",
      notes: "Next.js 16 은 여섯 가지를 한 묶음으로 줍니다. Turbopack 이 dev 와 build 의 기본 번들러이고, App Router 는 Server Components 와 Server Actions 를 포함합니다. Cache Components 는 use cache 지시어로 캐시를 명시적으로 켜는 모델이고, proxy.ts 는 middleware.ts 를 대체하며 Node 런타임에서만 돕니다. 서버 런타임은 next start 이고 Adapters API 는 16.2 부터 안정입니다. 이미지, 폰트, metadata 도 프레임워크가 제공합니다. 이 저장소의 validation 은 16.4.6 에 고정했고 npm latest 는 16.5.3 이므로 '16.4' 로 뭉뚱그리지 않았습니다.",
    });
    L.table(s, [
      ["묶음", "무엇을 주나", "상태·주의"],
      [B("Turbopack"), "dev·build 기본 번들러, 파일시스템 캐시(dev 16.1·build 16.3)", "webpack 은 --webpack 으로 opt-out, 커스텀 webpack 설정이 있으면 플래그 없이 build 실패 [문서]"],
      [B("App Router + RSC"), "Server Components·Server Actions·layout·streaming", { t: "'use client' 경계, params·cookies() 동기 접근 제거(await) [문서]", mono: false }],
      [B("Cache Components"), { t: "cacheComponents: true, 'use cache', cacheLife·cacheTag·updateTag", mono: false }, "16.4 권장, Next 17 에서 기본 예정 [문서]"],
      [B("proxy.ts"), "middleware.ts 대체, 네트워크 경계를 명시", "Node 런타임만 [실측 .next/server/middleware.js]"],
      [B("서버 런타임·배포"), "next start(Node), standalone·export, Adapters API", "adapters 안정 16.2 [문서], output: export 는 이 앱의 route handler 에서 build 실패 [실측]"],
      [B("이미지·폰트·메타"), "next/image(/_next/image)·next/font·Metadata API", "서버 쪽 이미지 최적화 포함 [실측 webp] → a08"],
    ], { y: 1.42, colW: [1.5, 3.1, 3.25], fs: 12, rowH: 0.56, headH: 0.34 });
    L.callout(s, "validation 은 next 16.4.6(build 로그 '▲ Next.js 16.4.6 (Turbopack)', Cache Components enabled)에 고정했고 npm latest 는 16.5.3(2026-12-17)입니다. App Router 는 vendored React 19.3 canary 를 써서 설치된 react 19.2.9 와 다릅니다.", { y: 5.38, h: 1.08, tone: "moss", fs: 12, label: "버전 [실측]" });
  }

  // ---------------------------------------------------------------- a07
  {
    const s = L.base(pptx, state, {
      title: "층위 매트릭스: 누가 무엇을 주나", sub: "Vite 단독 · Vite+RR · Vite+Start · Next.js 16",
      img: "a07_layer_matrix", section: SEC,
      labels: [
        on("a07", 0, "배포 host · adapter\n정적 / Node / serverless", { tone: "dark", r: 0.2 }),
        on("a07", 1, "서버 런타임 · 캐시\nHTTP 서버, 데이터 캐시", { tone: "dark", r: 0.2 }),
        on("a07", 2, "라우팅 · 렌더링 · 데이터\nloader · RSC · actions", { tone: "dark", r: 0.2 }),
        on("a07", 3, "번들러 · dev server\nVite(Rolldown) / Turbopack", { tone: "light", r: 0.2 }),
      ],
      source: "'없음' = 직접 고르는 층(작성자 평가·제안) · 근거: vite.dev/guide/philosophy [문서], validation/vite-rr7·vite-ssr·nextjs16-app [실측], research/R3 · 캐시 행 RR·Start 칸 [추정] · 확인일 2026-12",
      notes: "이 표가 섹션 a 의 중심입니다. 왼쪽 열은 층위이고 그 아래 줄의 슬라이드 번호는 그 층위를 자세히 설명하는 곳입니다. Vite 단독은 번들러, dev server, plugin 까지만 주고 라우팅, 데이터, 캐시, 서버 런타임은 비어 있습니다. 비어 있다는 말은 단점이 아니라 직접 고르는 층이라는 뜻입니다. React Router 8 framework mode 와 TanStack Start 는 그 빈 칸을 채우는 프레임워크이고, Next.js 16 은 전부를 한 묶음으로 줍니다. validation 에서 실제로 돌려 본 칸은 loader, action, middleware, resource route 이며, 캐시 행의 RR 과 Start 칸은 추정입니다.",
    });
    L.table(s, [
      ["층위 · 상세 슬라이드", "Vite 단독", "Vite + RR v8", "Vite + Start 1.x", "Next.js 16"],
      [B("번들러·dev server\nb10·c02"), "Vite (Rolldown)", "Vite 그대로", "Vite 그대로", "Turbopack"],
      [B("라우팅\nd04·e03·e05"), "없음", M("routes.ts"), "파일 route", "app/ 파일 기반"],
      [B("SSR·렌더링\nb15·e06·e09"), "기본 요소만", "내장", "내장", "내장 (RSC)"],
      [B("데이터·변경\nd06·d07"), "없음", "loader · action", "loader · createServerFn", "async RSC · Server Action"],
      [B("캐시\nd10"), "없음", "직접 [추정]", "직접 [추정]", M("'use cache'")],
      [B("요청 가로채기\nd09"), "dev 미들웨어", "middleware", "middleware", M("proxy.ts")],
      [B("이미지·폰트·메타\nd15·d16"), "asset 해시만", "meta() (이미지 없음)", "head() · Unpic", "next/image·font\nMetadata API"],
      [B("서버 런타임·배포\nc08·d21·e10"), "없음 (dist/ 정적)", "react-router-serve", "Nitro preset", "next start · Adapters"],
      [B("RSC\ne08·c03"), "plugin-rsc (0.x)", "unstable", "experimental", "stable"],
    ], { y: 1.42, colW: [1.85, 1.3, 1.5, 1.5, 1.7], fs: 12, rowH: 0.48, headH: 0.34 });
  }

  // ---------------------------------------------------------------- a08
  {
    const s = L.base(pptx, state, {
      title: "Next.js 개념 → Vite 세계 대응표", sub: "16행 · 상세 슬라이드 id · 근거 태그",
      img: "a08_concept_map", section: SEC,
      labels: [
        on("a08", 0, "파일 기반\nrouting", { tone: "light", b: 0.3 }), on("a08", 1, "React Router\nTanStack Router", { tone: "light", b: 0.3 }),
        on("a08", 2, "Server\nActions", { tone: "light", b: 0.3 }), on("a08", 3, "loader·action\n+ API 서버", { tone: "light", b: 0.3 }),
        on("a08", 4, "next/image\nnext/font", { tone: "light", b: 0.3 }), on("a08", 5, "asset import\n+ plugin·CDN", { tone: "light", b: 0.3 }),
      ],
      source: "출처: research/R3 §4.3, validation/vite-spa·vite-ssr·vite-rr7·nextjs16-app·d2/results/alias.json, vite.dev/guide/cli(preview 는 운영 서버 아님) [문서] · 1:1 대응이 아닌 행이 있으며 대응 자체는 작성자 평가·제안 · 확인일 2026-12",
      notes: "이 표는 Next.js 개발자가 가장 자주 찾을 개념을 Vite 세계의 대응으로 옮긴 것입니다. 오른쪽 두 열은 상세 슬라이드와 근거 태그이며, 실측은 validation 에서 돌려 본 것, 문서는 공식 문서만 읽은 것, 추정은 일반 지식입니다. 대응이 1대1이 아닌 곳이 많아서, 예를 들어 ISR 에 해당하는 기능은 없습니다. vite preview 는 로컬 확인용이라 next start 의 대응이 아니며, 운영 host 는 정적 host 나 직접 만든 서버입니다. tsconfig paths 는 Vite 8.4.4 기본값에서 build 는 해석하지만 dev 는 실패해서 resolve.tsconfigPaths 를 켜야 합니다. 오른쪽 그림은 routing, Server Actions, image 와 font 세 쌍을 시각화한 것입니다.",
    });
    const rows = [
      ["파일 기반 routing (app/)", "routes.ts · 파일 route · 직접 선언", "d04·e03·e05", "[실측]"],
      ["layout · [id] params", "layout route + Outlet · :id", "d05", "[실측]"],
      ["async Server Component", "loader (+ TanStack Query)", "d06", "[실측]"],
      ["Server Actions", "route action · createServerFn", "d07·e04·e05", "[실측]"],
      ["Route Handler (route.ts)", "resource route · 별도 API 서버", "d08·e03", "[실측]"],
      ["proxy.ts (middleware)", "middleware · loader/beforeLoad", "d09·e05", "[실측]"],
      ["'use cache' · ISR", "HTTP·Query 캐시 · CDN (ISR 없음)", "d10", "[추정]"],
      ["NEXT_PUBLIC_*", "VITE_* (import.meta.env)", "d11·b12", "[실측]"],
      ["next.config.ts", "vite.config.ts", "d12·g02", "[실측]"],
      ["tsconfig paths", "tsconfigPaths: true (dev 필수)", "d13", "[실측]"],
      ["next/image · next/font", "asset import(해시) · 최적화 별도", "d15", "[실측·추정]"],
      ["generateMetadata", "meta() · head()", "d16", "[문서]"],
      ["loading·error·streaming", "Suspense · ErrorBoundary · stream", "d17·e09", "[실측]"],
      ["next dev · build · start", "vite dev · build(dist/) · 자체 host", "d19·d20·d21", "[실측]"],
      ["Turbopack", "Rolldown + Oxc (Vite 8)", "b10·c02", "[실측]"],
      ["RSC (서버 컴포넌트)", "plugin-rsc · Waku · RR(unstable)", "e08·c03", "[문서]"],
    ];
    L.table(s, [["Next.js 16", "Vite 세계 (RR v8 / TanStack Start)", "상세", "근거"], ...rows.map(([a, b, c, d]) => [a, b, M(c), d])],
      { y: 1.4, colW: [2.25, 2.95, 1.4, 1.25], fs: 12, rowH: 0.28, headH: 0.3 });
  }

  // ---------------------------------------------------------------- a09
  {
    const s = L.base(pptx, state, {
      title: "언제 무엇을 고르나 · 읽는 법", sub: "한눈에 보는 선택 + validation/ 으로 직접 재현",
      img: "a09_when_how_to_read", section: SEC,
      labels: [
        on("a09", 0, "앱 요구사항 한눈에\nSEO·RSC·캐시·팀 역량", { tone: "dark", r: 0.15, b: 0.25 }),
        on("a09", 1, "Vite 계열\nSPA · 직접 SSR\nRR · Start", { tone: "light", b: 0.3 }),
        on("a09", 2, "Next.js 16\n풀스택 · RSC\n캐시 일체형", { tone: "light", b: 0.3 }),
        on("a09", 3, "validation/ 으로\n직접 재현\nnpm run verify", { tone: "dark", r: 0.15, b: 0.25 }),
      ],
      source: "출처: validation/checks/package.json:9, vite-spa/package.json:12, nextjs16-app/package.json:11 [실측] · 재현 순서: validation/README.md · 선택 기준은 작성자 평가·제안(상세 f08) · 확인일 2026-12",
      notes: "마지막으로 선택 기준을 한눈에 정리하고, 이 문서를 읽는 법과 검증 재현 방법을 안내합니다. 왼쪽 두 카드는 어느 쪽이 더 낫다는 결론이 아니라 무엇을 얻고 무엇을 직접 책임지는지를 나란히 놓은 작성자 평가입니다. 문서는 a 개요, b Vite, c Next.js, d 같은 앱의 코드 비교, e Vite 위의 프레임워크, f 마이그레이션과 결정, g 치트시트 순서로 읽으면 됩니다. 모든 주장에는 문서, 실측, 추정, 미검증 태그를 붙였습니다. 실측은 validation 폴더에서 npm ci 와 npm run verify 로 다시 돌릴 수 있고, 자세한 환경은 validation/README.md 를 보시면 됩니다.",
    });
    L.card(s, { x: 0.55, y: 1.42, w: 3.85, h: 2.25, tone: "vite", title: "Vite 계열이 맞을 때",
      items: ["백엔드가 따로 있는 SPA·대시보드", "번들·서버 구성을 직접 통제", "정적 dist/ 또는 Node 로 중립 배포", "값: 라우팅·SSR·캐시·배포를 직접 선택·책임"] });
    L.card(s, { x: 4.55, y: 1.42, w: 3.85, h: 2.25, tone: "nxt", title: "Next.js 16 이 맞을 때",
      items: ["SSR·RSC·캐시·이미지를 한 규약으로", "한 팀 한 스택으로 빠르게 시작", "배포 연동(Adapters API 16.2 안정)", "값: Cache Components·proxy.ts 규칙을 따라야 함(번들러는 Turbopack 기본)"] });
    L.head(s, "이 문서 읽는 법", { y: 3.78 });
    L.bullets(s, [
      ["순서.", "a 개요 → b Vite → c Next.js → d 같은 앱 코드 비교 → e Vite 위 프레임워크 → f 마이그레이션·결정 → g 치트시트"],
      ["태그.", "[문서] 공식 문서 · [실측] 이 저장소에서 실행 · [추정] 해석 · [미검증] 확인 못 함"],
    ], { y: 4.14, h: 0.98, fs: 12, gap: 4 });
    L.head(s, "validation/ 다시 돌리기 (Node ≥ 22.22, Next 앱은 ≥ 20.9)", { y: 5.12 });
    L.code(s, [
      "( cd validation/vite-spa && npm ci && npm run verify )",
      "( cd validation/nextjs16-app && npm ci && npm run verify )",
      "( cd validation/checks && npm ci && npm run check )",
      ["# 결과: validation/results/*.json · 상세: validation/README.md", "c"],
    ], { y: 5.48, h: 1.0, fs: 12 });
  }
};
