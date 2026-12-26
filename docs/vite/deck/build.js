// Build: node build.js [--only <section id>] [--exclude <id[,id]>] [--only-refs] [--out <file.pptx>]
//   (no option)    v1: cover + sections a..z + ending -> ../Vite_Guide_for_Nextjs_Developers_KO_v1.pptx (rebuilds the original; pass --out to keep it untouched)
//   --only <id>    one section, no cover/ending -> out/<id>.pptx
//   --exclude z    v2: cover + sections a..g + ending (the references are a separate deck); page numbers stay continuous
//   --only-refs    standalone references deck: short title slide + section z (own numbering 02..) -> ../Vite_Guide_References_KO.pptx
//   --out <file>   write somewhere else (relative paths resolve against the current directory)
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");
const L = require("./lib");
const { C, FONT, SW, SH } = L;

// a 개요·멘탈 모델 / b Vite 아키텍처 / c Next.js 16 아키텍처 / d1,d2 코드 수준 비교 / e Vite 위의 프레임워크·SSR·RSC / f 마이그레이션·선택 / g 치트시트·부록 / z 참고문헌(refs/*.json 자동)
const ORDER = ["a", "b", "c", "d1", "d2", "e", "f", "g", "z"];
const argv = process.argv.slice(2);
const opt = (name) => (argv.includes(name) ? argv[argv.indexOf(name) + 1] : null);
const only = opt("--only");
const onlyRefs = argv.includes("--only-refs");
const exclude = new Set((opt("--exclude") || "").split(",").filter(Boolean));
if (onlyRefs && (only || exclude.size)) throw new Error("--only-refs cannot be combined with --only/--exclude");
const outArg = opt("--out");
const DOC_DIR = path.join(__dirname, "..");
const OUT = outArg ? path.resolve(outArg)
  : onlyRefs ? path.join(DOC_DIR, "Vite_Guide_References_KO.pptx")
  : only ? path.join(__dirname, "out", `${only}.pptx`)
  : path.join(DOC_DIR, "Vite_Guide_for_Nextjs_Developers_KO_v1.pptx");
fs.mkdirSync(path.dirname(OUT), { recursive: true });
const wholeDeck = !only && !onlyRefs; // cover + ending

const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE";
pptx.author = "Microsoft Korea STU";
pptx.company = "Microsoft Korea STU";
pptx.title = onlyRefs ? "Vite 완전 가이드 — 참고문헌" : "Vite 완전 가이드 - Next.js 16 개발자를 위한 기술 문서";
pptx.lang = "ko-KR";
const state = { n: 1 }; // cover is slide 1

function fullBleed(file, build) {
  const s = pptx.addSlide();
  s.background = { color: "15132B" };
  s.addImage({ path: path.join(L.IMG, file), x: 0, y: 0, w: SW, h: SH, altText: "배경 이미지" });
  s.addShape("rect", { x: 0, y: 0, w: SW, h: SH, fill: { color: "15132B", transparency: 55 }, line: { color: "15132B", width: 0 } });
  build(s);
  return s;
}

if (onlyRefs) {
  fullBleed("cover.jpg", (s) => {
    s.addText("Vite  ·  Rolldown  ·  Oxc  ·  Next.js 16", { x: 0.8, y: 0.9, w: 11, h: 0.4, fontFace: FONT, fontSize: 16, bold: true, color: "FFC933", margin: 0 });
    s.addText("Vite 완전 가이드 — 참고문헌", { x: 0.8, y: 1.4, w: 10.5, h: 1.2, fontFace: FONT, fontSize: 40, bold: true, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: 1.1 });
    s.addText("Next.js 개발자를 위한 기술 문서(Vite 완전 가이드)에서 인용한 공식 문서·릴리스 노트·실측 근거 목록입니다. 웹 주소는 클릭하면 열리고, 실측 항목은 이 저장소의 경로를 가리킵니다.", { x: 0.8, y: 2.75, w: 8.4, h: 1.2, fontFace: FONT, fontSize: 18, color: "DCDDF5", margin: 0, valign: "top" });
    s.addText("Microsoft Korea STU   |   2026-12", { x: 0.8, y: 4.8, w: 8, h: 0.35, fontFace: FONT, fontSize: 14, color: C.white, margin: 0 });
    s.addNotes(require("./cover_notes").refsTitle);
  });
}

if (wholeDeck) {
  fullBleed("cover.jpg", (s) => {
    s.addText("Vite  ·  Rolldown  ·  Oxc  ·  Next.js 16", { x: 0.8, y: 0.9, w: 11, h: 0.4, fontFace: FONT, fontSize: 16, bold: true, color: "FFC933", margin: 0 });
    s.addText("Vite 완전 가이드\nNext.js 개발자를 위한 기술 문서", { x: 0.8, y: 1.4, w: 10.5, h: 1.9, fontFace: FONT, fontSize: 40, bold: true, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: 1.1 });
    s.addText("Vite 8 의 동작 원리부터 Next.js 16 과의 코드 수준 비교, Vite 위의 풀스택 프레임워크, 마이그레이션과 선택 기준까지", { x: 0.8, y: 3.45, w: 8.4, h: 1.15, fontFace: FONT, fontSize: 18, color: "DCDDF5", margin: 0, valign: "top" });
    s.addText("Microsoft Korea STU   |   2026-12", { x: 0.8, y: 4.8, w: 8, h: 0.35, fontFace: FONT, fontSize: 14, color: C.white, margin: 0 });
    s.addNotes(require("./cover_notes").cover);
  });
}

for (const id of ORDER) {
  if (only && only !== id) continue;
  if (onlyRefs && id !== "z") continue;
  if (exclude.has(id)) continue;
  try { require(`./sections/${id}`)(pptx, state); }
  catch (e) { if (e.code === "MODULE_NOT_FOUND" && String(e.message).includes(`sections/${id}`)) console.log(`(skip ${id}: not written yet)`); else throw e; }
}

if (wholeDeck) {
  fullBleed("ending.jpg", (s) => {
    s.addText("감사합니다", { x: 0.8, y: 1.3, w: 8, h: 1.1, fontFace: FONT, fontSize: 48, bold: true, color: C.white, margin: 0 });
    s.addText(require("./cover_notes").tagline, { x: 0.8, y: 2.5, w: 9.5, h: 0.9, fontFace: FONT, fontSize: 20, color: "FFC933", margin: 0 });
    s.addText("Microsoft Korea STU", { x: 0.8, y: 3.6, w: 6, h: 0.35, fontFace: FONT, fontSize: 14, color: C.white, margin: 0 });
    s.addNotes(require("./cover_notes").ending);
  });
}

pptx.writeFile({ fileName: OUT }).then(async (f) => {
  // pptxgenjs writes one <a:pPr> per text run; only the first per <a:p> is schema-valid.
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(fs.readFileSync(f));
  const PPR = /<a:pPr\b[^>]*?(?:\/>|>[\s\S]*?<\/a:pPr>)/g;
  let fixed = 0;
  for (const name of Object.keys(zip.files).filter((n) => /^ppt\/slides\/slide\d+\.xml$/.test(n))) {
    const xml = await zip.file(name).async("string");
    zip.file(name, xml.replace(/<a:p>[\s\S]*?<\/a:p>/g, (para) => { let seen = 0; return para.replace(PPR, (m) => (seen++ === 0 ? m : (fixed++, ""))); }));
  }
  let pres = await zip.file("ppt/presentation.xml").async("string");
  const notes = pres.match(/<p:notesMasterIdLst>[\s\S]*?<\/p:notesMasterIdLst>/);
  if (notes) { pres = pres.replace(notes[0], "").replace("</p:sldMasterIdLst>", "</p:sldMasterIdLst>" + notes[0]); zip.file("ppt/presentation.xml", pres); }
  fs.writeFileSync(f, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  require("child_process").execFileSync("python3", [path.join(__dirname, "tools", "pptx_sanitize.py"), f], { stdio: "inherit" });
  console.log("wrote", f, "slides:", pptx.slides.length, "| extra pPr removed:", fixed);
});
