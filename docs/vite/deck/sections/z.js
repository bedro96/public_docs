// Section z: 참고문헌 (refs/*.json 에서 자동 생성). 작성자는 refs/<section>.json 만 만든다.
// 두 가지 형식을 받는다: {n: 이름, t: 구분, u, d} 또는 {n: 번호, t: 제목, u, d}. u 가 http(s) 가 아니면 이 저장소의 로컬 근거 파일이다.
const fs = require("fs");
const path = require("path");
const L = require("../lib");
const { C, FONT } = L;

// five blank boxes of z01_refs (measured with measure_boxes.py): [x0,y0,x1,y1] as fractions of the panel
const BOXES = [[0.173, 0.107, 0.826, 0.256], [0.174, 0.275, 0.825, 0.415], [0.173, 0.435, 0.825, 0.575], [0.174, 0.596, 0.825, 0.734], [0.174, 0.755, 0.826, 0.893]];
const TEXTS = ["공식 문서", "릴리스 노트", "소스 코드", "실측 로그", "비교·벤치마크"];
const REF_LABELS = BOXES.map(([x0, y0, x1, y1], i) => ({ x: +(x0 + 0.2 * (x1 - x0)).toFixed(3), y: +(y0 + (y1 - y0) / 2 - 0.02).toFixed(3), w: +(0.7 * (x1 - x0)).toFixed(3), h: 0.045, t: TEXTS[i], tone: "light", fs: 12 }));

module.exports = (pptx, state) => {
  const dir = path.join(__dirname, "..", "refs");
  const ORDER = ["a", "b", "c", "d1", "d2", "e", "f", "g"]; // R1-R3 are research indexes; the deck cites what its sections cite
  const files = ORDER.map((x) => `${x}.json`).filter((f) => fs.existsSync(path.join(dir, f)));
  const seen = new Set();
  const refs = [];
  for (const f of files) {
    for (const r0 of JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"))) {
      const named = typeof r0.n === "string";
      const web = /^https?:\/\//.test(r0.u);
      const key = (r0.u.match(/GHSA-[\w-]+/i) || [r0.u])[0].toLowerCase(); // the same advisory can have several URLs
      if (seen.has(key)) continue;
      seen.add(key);
      refs.push({ name: named ? r0.n : r0.t, u: r0.u, web, tag: web ? "문서" : "실측" }); // local files are our own measurements
    }
  }
  const PER = 8;
  const pages = Math.max(1, Math.ceil(refs.length / PER));
  const clip = (t, n) => (t.length > n ? t.slice(0, n - 1) + "…" : t);
  for (let p = 0; p < pages; p++) {
    const chunk = refs.slice(p * PER, (p + 1) * PER);
    const s = L.base(pptx, state, {
      title: `참고문헌 (${p + 1}/${pages})`, sub: "공식 문서·릴리스 노트·실측 근거", img: "z01_refs", section: "부록", labels: REF_LABELS,
      source: "링크는 2026-12 에 확인했습니다. 구분: 문서 = 공식 웹 문서, 실측 = 이 저장소 vite/ 아래 파일(validation 등)에서 실행·기록한 근거.",
      notes: "참고문헌 목록입니다. 웹 주소는 클릭하면 열리고, 실측 항목은 이 저장소의 경로를 가리킵니다. 공식 문서와 릴리스 노트를 우선했고 실측 항목은 vite/validation 폴더의 스크립트로 다시 재현할 수 있습니다. 같은 자료는 한 번만 실었습니다.",
    });
    const cell = (o) => ({ options: { fontFace: FONT, fontSize: 12, valign: "middle", margin: [0.03, 0.08, 0.03, 0.08], border: [{ type: "none" }, { type: "none" }, { type: "solid", pt: 0.75, color: C.line }, { type: "none" }], ...o } });
    const head = (t) => ({ text: t, ...cell({ bold: true, color: C.white, fill: { color: C.ink } }) });
    const rows = [[head("#"), head("자료"), head("구분")]];
    chunk.forEach((r, i) => {
      const fill = { color: i % 2 === 0 ? C.zebra : C.white };
      const link = r.web ? { hyperlink: { url: r.u, tooltip: r.u } } : {};
      rows.push([
        { text: String(p * PER + i + 1), ...cell({ fill, color: C.ink2, align: "right" }) },
        { text: [
          { text: clip(r.name, 62), options: { bold: true, breakLine: true, color: r.web ? C.vite : C.ink, ...link } },
          { text: r.u, options: { fontSize: 12, color: C.mute, ...link } },
        ], ...cell({ fill }) },
        { text: r.tag, ...cell({ fill, color: r.web ? C.ink2 : C.moss, bold: true }) },
      ]);
    });
    s.addTable(rows, { x: L.LX, y: 1.45, w: L.LW, colW: [0.5, 6.55, 0.8], rowH: [0.36, ...chunk.map(() => 0.5)] });
  }
};
