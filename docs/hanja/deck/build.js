// Builds ../한자_부수_박살내기_KO_v1.pptx - portrait 5.625x10in (9:16) so 14pt body text stays legible on a phone.
// usage: node build.js [--allow-missing] [--only-groups A,B] [--out file.pptx]
//   --allow-missing : skip radicals that have no content yet (layout tests while writers are still running)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const L = require("./lib");
const R = require("./radical");
const { W, H, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, USAGE, tint, textH, chipW, chip, secHead, IMG } = L;

const ROOT = path.resolve(__dirname, "..");
const args = process.argv.slice(2);
const ALLOW_MISSING = args.includes("--allow-missing");
const ONLY = args.includes("--only-groups") ? args[args.indexOf("--only-groups") + 1].split(",") : null;
const OUT = args.includes("--out") ? args[args.indexOf("--out") + 1] : path.join(ROOT, "한자_부수_박살내기_KO_v1.pptx");

// ---------- data ----------
const tax = JSON.parse(fs.readFileSync(path.join(ROOT, "data/taxonomy.json"), "utf8"));
const bases = JSON.parse(fs.readFileSync(path.join(ROOT, "data/radicals_base.json"), "utf8"));
const edu = JSON.parse(fs.readFileSync(path.join(ROOT, "data/edu1800.json"), "utf8"));
const baseByNo = Object.fromEntries(bases.map((b) => [b.no, b]));
const content = {};
const cdir = process.env.CONTENT_DIR || path.join(ROOT, "data/content");
if (fs.existsSync(cdir)) for (const f of fs.readdirSync(cdir).filter((x) => x.endsWith(".json")).sort())
  for (const rec of JSON.parse(fs.readFileSync(path.join(cdir, f), "utf8"))) content[rec.no] = rec;
const eduLevelOf = (ch) => edu[ch] || "none";
const totalRad = bases.length;                                   // 214
const coveredNos = new Set();
const groups = tax.groups;
const imgOr = (name, fallback) => (fs.existsSync(path.join(IMG, name)) ? path.join(IMG, name) : fallback);

// ---------- page list ----------
const pages = [];                  // {draw(s, n)}
const mark = { group: {}, sub: {}, radical: {} };   // page numbers (1-based), filled after the list is complete
const add = (draw, key) => { pages.push({ draw, key }); return pages.length; };

function bulletsBox(s, items, x, y, w, h, fsz = 14, gap = 6) {
  const runs = [];
  items.forEach((it, i) => {
    const [b, t] = Array.isArray(it) ? it : ["", it];
    const o = { bullet: { indent: 16 }, paraSpaceAfter: gap, lineSpacingMultiple: LS, breakLine: i < items.length - 1 };
    if (b) { runs.push({ text: b + " ", options: { bold: true, color: C.ink, ...o, breakLine: false } }); runs.push({ text: t, options: { color: C.ink2, breakLine: i < items.length - 1 } }); }
    else runs.push({ text: t, options: { color: C.ink2, ...o } });
  });
  s.addText(runs, { x, y, w, h, fontFace: FONT, fontSize: fsz, valign: "top", margin: 0 });
}
const bulletsH = (items, w, fsz = 14, gap = 6) => items.reduce((a, it) => a + textH(Array.isArray(it) ? it.join(" ") : it, fsz, w - 0.25) + gap / 72, 0);

function frame(s, n, title, { eyebrow = "한자 부수 박살내기", titleFs = 26 } = {}) {
  s.background = { color: C.paper };
  L.logo(s);
  s.addText(eyebrow, { x: MX, y: 0.2, w: 3.0, h: 0.25, fontFace: FONT, fontSize: 12, bold: true, color: C.seal, margin: 0 });
  s.addText(title, { x: MX, y: 0.55, w: CW, h: 0.95, fontFace: FONT, fontSize: titleFs, bold: true, color: C.ink, margin: 0, valign: "top", lineSpacingMultiple: 1.1 });
  L.footer(s, n);
}

function overlay(s, y0, y1, transparency) {
  s.addShape("rect", { x: 0, y: y0, w: W, h: y1 - y0, fill: { color: "0B0A12", transparency }, line: { color: "0B0A12", width: 0, transparency: 100 } });
}

// ---------- 1. cover ----------
add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: path.join(IMG, "cover.jpg"), x: 0, y: 0, w: W, h: H });
  overlay(s, 0, 4.1, 38); overlay(s, 0, 2.4, 40);
  overlay(s, 6.0, H, 42); overlay(s, 7.4, H, 35);
  s.addText("部首", { x: MX, y: 0.55, w: 1.3, h: 0.75, shape: "rect", fill: { color: C.seal }, fontFace: HANJA, fontSize: 30, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
  s.addText("한자 부수\n박살내기", { x: MX, y: 1.5, w: CW, h: 2.2, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: 1.05 });
  s.addText("214 부수를 뜻으로 묶어\n500자에서 3,000자까지", { x: MX, y: 6.35, w: CW, h: 1.0, fontFace: FONT, fontSize: 20, bold: true, color: "FFE9C7", margin: 0, valign: "top", lineSpacingMultiple: LS });
  s.addText("중학생 이상 · 모양의 유래 · 변형 · 필순 · 낱말 · 암기 노하우", { x: MX, y: 7.5, w: CW, h: 0.6, fontFace: FONT, fontSize: 14, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- 2. why radicals ----------
add((s, n) => {
  frame(s, n, "한자는 외우는 글자가\n아니라 '읽는' 글자");
  s.addText("한자 대부분은 뜻을 알려 주는 부분(부수)과 소리를 알려 주는 부분이 합쳐진 글자(형성자)로 알려져 있다. 부수 214개를 뜻으로 이해하면, 처음 보는 글자도 \"무슨 뜻의 범위인지\"를 짐작할 수 있다.",
    { x: MX, y: 1.75, w: CW, h: 1.9, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS });
  // diagram: sound part 靑 in the centre, four meaning parts around it
  secHead(s, "예: 소리 부분 靑(청) 하나로 4글자", MX, 3.65, GROUP.azure);
  const cx = W / 2, cy = 6.05;
  s.addShape("roundRect", { x: cx - 0.7, y: cy - 0.7, w: 1.4, h: 1.4, rectRadius: 0.15, fill: { color: GROUP.azure }, line: { color: GROUP.azure, width: 0 } });
  s.addText("靑", { x: cx - 0.7, y: cy - 0.75, w: 1.4, h: 1.0, fontFace: HANJA, fontSize: 56, color: C.white, align: "center", valign: "middle", margin: 0 });
  s.addText("푸를 청", { x: cx - 0.7, y: cy + 0.22, w: 1.4, h: 0.4, fontFace: FONT, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
  const ring = [[-1.75, -1.95, "氵 물", "淸", "맑을 청"], [0.1, -1.95, "言 말", "請", "청할 청"], [-1.75, 0.85, "日 해", "晴", "갤 청"], [0.1, 0.85, "心 마음", "情", "뜻 정"]];
  for (const [dx, dy, part, ch, name] of ring) {
    const x = cx + dx, y = cy + dy;
    s.addShape("roundRect", { x, y, w: 1.65, h: 1.1, rectRadius: 0.1, fill: { color: C.white }, line: { color: C.line, width: 1 } });
    s.addText(ch, { x: x + 0.05, y: y + 0.05, w: 0.75, h: 0.75, fontFace: HANJA, fontSize: 32, color: C.ink, align: "center", valign: "middle", margin: 0 });
    s.addText(part + " +", { x: x + 0.8, y: y + 0.1, w: 0.85, h: 0.35, fontFace: FONT, fontSize: 14, bold: true, color: GROUP.rose, margin: 0, valign: "middle" });
    s.addText(name, { x: x + 0.1, y: y + 0.75, w: 1.5, h: 0.3, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle" });
  }
  s.addText("뜻(부수)이 바뀌어도 소리 '청'은 그대로. 부수를 알면 뜻이, 소리 부분을 알면 읽는 법이 따라온다.", { x: MX, y: 8.15, w: CW, h: 0.8, fontFace: FONT, fontSize: 14, bold: true, color: C.ink, margin: 0, valign: "top", lineSpacingMultiple: LS });
  s.addText("소리 부분이 같아도 읽는 법이 달라지는 예외가 있어, 이 책은 뜻 부분(부수)에 집중한다.", { x: MX, y: 8.95, w: CW, h: 0.65, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- 3. numbers ----------
add((s, n) => {
  frame(s, n, "숫자로 보는 이 책");
  const covered = coveredNos.size, subs = groups.reduce((a, g) => a + g.children.length, 0);
  const stat = (x, y, w, big, label, color) => {
    s.addShape("roundRect", { x, y, w, h: 1.45, rectRadius: 0.1, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.5), width: 1 } });
    s.addText(big, { x, y: y + 0.05, w, h: 0.7, fontFace: FONT, fontSize: 40, bold: true, color, align: "center", valign: "middle", margin: 0 });
    s.addText(label, { x: x + 0.1, y: y + 0.76, w: w - 0.2, h: 0.65, fontFace: FONT, fontSize: 14, color: C.ink2, align: "center", valign: "top", margin: 0, lineSpacingMultiple: LS });
  };
  const hw = (CW - 0.15) / 2;
  stat(MX, 1.55, hw, String(totalRad), "전체 부수\n(강희자전 기준)", C.seal);
  stat(MX + hw + 0.15, 1.55, hw, String(covered), `이 책이 다루는 부수\n(전체의 ${Math.round(covered / totalRad * 100)}%)`, GROUP.green);
  stat(MX, 3.1, hw, String(groups.length), "1차 분류 (몸·자연·동물·식물·사물·기호)", GROUP.azure);
  stat(MX + hw + 0.15, 3.1, hw, String(subs), "2차 분류\n(소분류)", GROUP.violet);
  // level distribution
  secHead(s, "부수의 난이도 (기초한자 1800자 기준)", MX, 4.75, C.ink);
  const lv = { mid: 0, high: 0, none: 0 }; bases.forEach((b) => lv[b.level]++);
  let y = 5.15;
  for (const k of ["mid", "high", "none"]) {
    const v = lv[k], wbar = (CW - 1.5) * (v / totalRad);
    s.addText(LEVEL[k].label, { x: MX, y, w: 1.3, h: 0.36, fontFace: FONT, fontSize: 14, bold: true, color: C.ink, margin: 0, valign: "middle" });
    s.addShape("rect", { x: MX + 1.3, y: y + 0.04, w: Math.max(0.05, wbar), h: 0.28, fill: { color: LEVEL[k].color }, line: { color: LEVEL[k].color, width: 0 } });
    s.addText(`${v}개`, { x: MX + 1.3 + wbar + 0.08, y, w: 0.9, h: 0.36, fontFace: FONT, fontSize: 14, bold: true, color: C.ink, margin: 0, valign: "middle" });
    y += 0.42;
  }
  // usage distribution
  secHead(s, "요즘 얼마나 쓰일까? (쓰임 배지)", MX, 6.65, C.ink);
  const us = { modern: 0, limited: 0, archaic: 0, dead: 0 }; Object.values(content).forEach((r) => us[r.usage]++);
  y = 7.05;
  for (const k of ["modern", "limited", "archaic", "dead"]) {
    const v = us[k], wbar = (CW - 1.7) * (v / Math.max(1, covered));
    s.addText(USAGE[k].label, { x: MX, y, w: 1.4, h: 0.36, fontFace: FONT, fontSize: 14, bold: true, color: C.ink, margin: 0, valign: "middle" });
    s.addShape("rect", { x: MX + 1.4, y: y + 0.04, w: Math.max(0.05, wbar), h: 0.28, fill: { color: USAGE[k].color }, line: { color: USAGE[k].color, width: 0 } });
    s.addText(`${v}개`, { x: MX + 1.4 + wbar + 0.08, y, w: 0.9, h: 0.36, fontFace: FONT, fontSize: 14, bold: true, color: C.ink, margin: 0, valign: "middle" });
    y += 0.42;
  }
  s.addText("1800자는 3,000자의 약 60%. 나머지 구간은 '1800자 밖' 글자로 이어 간다.", { x: MX, y: 8.9, w: CW, h: 0.6, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- 4. how to read a radical page ----------
add((s, n) => {
  frame(s, n, "한 부수는 이렇게 읽는다");
  // phone wireframe on the left
  const px = MX, py = 1.65, pw = 2.0, ph = 7.3;
  s.addShape("roundRect", { x: px, y: py, w: pw, h: ph, rectRadius: 0.2, fill: { color: C.white }, line: { color: C.ink, width: 1.5 } });
  const blocks = [[1, 0.9, "큰 글자·훈음·배지", GROUP.rose], [2, 0.7, "삽화", GROUP.amber], [3, 0.5, "필순", GROUP.teal], [4, 0.7, "유래", GROUP.azure], [5, 0.5, "변형", GROUP.violet],
    [6, 0.9, "가족 글자", GROUP.green], [7, 0.6, "낱말", GROUP.rose], [8, 0.6, "연상", GROUP.amber], [9, 0.45, "3,000자", C.ink]];
  let by = py + 0.25;
  for (const [no, bh, , col] of blocks) {
    s.addShape("roundRect", { x: px + 0.15, y: by, w: pw - 0.3, h: bh * 0.68, rectRadius: 0.06, fill: { color: tint(col, 0.82) }, line: { color: col, width: 1 } });
    s.addText(String(no), { x: px + 0.15, y: by, w: pw - 0.3, h: bh * 0.68, fontFace: FONT, fontSize: 14, bold: true, color: col, align: "center", valign: "middle", margin: 0 });
    by += bh * 0.68 + 0.38;
  }
  const legend = [["큰 글자와 훈음", "부수 번호·획수·수준·쓰임 배지"], ["삽화", "글자의 원래 그림을 그대로 그린 그림"], ["필순", "획이 쓰이는 순서를 칸마다"], ["유래", "왜 이런 모양이 되었나"],
    ["변형", "모양은 달라도 같은 글자"], ["가족 글자", "이 부수가 들어간 글자와 이유"], ["낱말", "일상에서 쓰는 한자어"], ["연상", "외우는 노하우와 헷갈리는 쌍"], ["3,000자로", "이 계열을 얼마나 읽게 되는가"]];
  let ly = 1.7;
  legend.forEach(([t, d], i) => {
    const col = blocks[i][3];
    s.addText(String(i + 1), { x: 2.55, y: ly, w: 0.32, h: 0.32, shape: "ellipse", fill: { color: col }, fontFace: FONT, fontSize: 12, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
    s.addText([{ text: t, options: { bold: true, color: C.ink, breakLine: true } }, { text: d, options: { color: C.ink2 } }], { x: 2.98, y: ly - 0.04, w: 2.3, h: 0.78, fontFace: FONT, fontSize: 14, margin: 0, valign: "top", lineSpacingMultiple: LS });
    ly += 0.8;
  });
  s.addText("한 부수는 보통 2~3쪽. 고어·사어처럼 거의 안 쓰는 부수는 1쪽으로 가볍게.", { x: MX, y: 9.05, w: CW, h: 0.55, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- 5. badges ----------
add((s, n) => {
  frame(s, n, "배지 읽는 법");
  let y = 1.3;
  secHead(s, "수준 배지 — 교육부 기초한자 1800자", MX, y, C.ink); y += 0.38;
  const rows1 = [["mid", "중학교에서 배우는 900자. 500자를 아는 학습자의 출발선"], ["high", "고등학교 900자. 3,000자로 가는 1차 관문"], ["none", "1800자 밖(대학·한자능력검정 상위). 3,000자 구간의 대부분"]];
  for (const [k, t] of rows1) {
    chip(s, LEVEL[k].label, MX, y + 0.06, LEVEL[k].color, { w: 1.15, h: 0.3 });
    const h = Math.max(0.55, textH(t, 14, CW - 1.3) + 0.1);
    s.addText(t, { x: MX + 1.3, y, w: CW - 1.3, h, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS }); y += h + 0.05;
  }
  s.addText("검정 급수는 기관마다 달라, 공식 목록이 있는 교육부 기초한자로 표시했다.", { x: MX, y, w: CW, h: 0.95, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "top", lineSpacingMultiple: LS }); y += 1.0;
  secHead(s, "쓰임 배지 — 요즘 글에서 얼마나 쓰이나", MX, y, C.ink); y += 0.38;
  const rows2 = [["modern", "신문·교과서·이름 등 현대 한자어에 흔히 등장"], ["limited", "특정 분야(법·의학·고전)나 일부 낱말에서만 보임"], ["archaic", "옛글(고어)에서 쓰이던 모양. 현대에선 거의 안 쓰임"], ["dead", "쓰임이 끊긴 사어. 부수 목록 완성을 위해 가볍게 확인"]];
  for (const [k, t] of rows2) {
    chip(s, USAGE[k].label, MX, y + 0.06, USAGE[k].color, { w: 1.15, h: 0.3 });
    const h = Math.max(0.55, textH(t, 14, CW - 1.3) + 0.1);
    s.addText(t, { x: MX + 1.3, y, w: CW - 1.3, h, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS }); y += h + 0.05;
  }
  secHead(s, "필순(서체의 순서)과 획수", MX, y, C.ink); y += 0.38;
  const note = "필순은 획 쓰는 순서. 지금 획은 붉게, 쓴 획은 회색. 획수가 다르면 'N획(모양 M)'으로 표시.";
  s.addText(note, { x: MX, y, w: CW, h: textH(note, 14, CW) + 0.1, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- 6. five steps ----------
add((s, n) => {
  frame(s, n, "암기 5단계");
  const steps = [
    ["그림으로 본다", "부수는 처음엔 그림이었다. 왜 이 모양인지 알면 모양이 의미 있는 그림이 된다.", GROUP.rose],
    ["변형 3종 세트", "氵·扌·忄처럼 위치마다 달라진 모양도 같은 글자. 변형은 한 덩어리로 외운다.", GROUP.amber],
    ["가족으로 묶는다", "같은 부수가 든 글자를 뜻 갈래별로 한 줄에 세운다. 낱개 암기보다 훨씬 오래 간다.", GROUP.green],
    ["낱말로 되돌린다", "休息·海洋처럼 실제 낱말에 넣어 쓴다. 쓰임이 붙으면 잊히지 않는다.", GROUP.azure],
    ["소리 부분을 찾는다", "靑→淸·請·晴·情처럼 소리 부분이 같은 글자끼리 읽는 법을 묶는다.", GROUP.violet],
  ];
  let y = 1.45;
  steps.forEach(([t, d, col], i) => {
    const h = 1.5;
    s.addShape("roundRect", { x: MX, y, w: CW, h, rectRadius: 0.1, fill: { color: tint(col, 0.92) }, line: { color: tint(col, 0.5), width: 1 } });
    s.addText(String(i + 1), { x: MX + 0.12, y: y + 0.12, w: 0.5, h: 0.5, shape: "ellipse", fill: { color: col }, fontFace: FONT, fontSize: 18, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
    s.addText(t, { x: MX + 0.78, y: y + 0.12, w: CW - 0.9, h: 0.5, fontFace: FONT, fontSize: 18, bold: true, color: col, margin: 0, valign: "middle" });
    s.addText(d, { x: MX + 0.2, y: y + 0.7, w: CW - 0.4, h: 0.75, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS });
    y += h + 0.14;
  });
});

// ---------- 7. variant table ----------
add((s, n) => {
  frame(s, n, "자주 만나는 변형\n한눈에 보기");
  const rows = [["亻", "人", "사람인변", "休"], ["氵", "水", "삼수변", "海"], ["扌", "手", "재방변", "打"], ["忄", "心", "심방변", "情"], ["灬", "火", "연화발", "熱"], ["艹", "艸", "초두머리", "花"],
    ["辶", "辵", "책받침", "道"], ["刂", "刀", "선칼도방", "利"], ["犭", "犬", "개사슴록변", "狗"], ["衤", "衣", "옷의변", "初"], ["礻", "示", "보일시변", "神"], ["阝", "阜", "좌부변(왼)", "陽"], ["阝", "邑", "우부방(오른)", "都"]];
  const cw = (CW - 0.12) / 2, rh = 0.78;
  rows.forEach(([v, o, nm, ex], i) => {
    const x = MX + (i % 2) * (cw + 0.12), y = 1.7 + Math.floor(i / 2) * (rh + 0.1);
    s.addShape("roundRect", { x, y, w: cw, h: rh, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line, width: 1 } });
    s.addText(v, { x: x + 0.04, y, w: 0.6, h: rh, fontFace: HANJA, fontSize: 28, color: C.seal, align: "center", valign: "middle", margin: 0 });
    s.addText("←", { x: x + 0.62, y, w: 0.25, h: rh, fontFace: FONT, fontSize: 14, color: C.mute, align: "center", valign: "middle", margin: 0 });
    s.addText(o, { x: x + 0.85, y: y + 0.03, w: 0.5, h: 0.36, fontFace: HANJA, fontSize: 18, bold: true, color: C.ink, margin: 0, valign: "middle" });
    s.addText(ex, { x: x + cw - 0.6, y: y + 0.03, w: 0.5, h: 0.36, fontFace: HANJA, fontSize: 18, color: C.mute, align: "right", margin: 0, valign: "middle" });
    s.addText(nm, { x: x + 0.85, y: y + 0.38, w: cw - 0.9, h: 0.36, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle" });
  });
  s.addText("왼쪽 변·위쪽 머리·아래 발처럼 자리에 따라 모양이 줄어든다. 처음 보면 낯설어도 본체 글자와 같은 글자다.", { x: MX, y: 9.0, w: CW, h: 0.65, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "top", lineSpacingMultiple: LS });
});

// ---------- map / table of contents (2 pages) ----------
const tocGroups = [groups.slice(0, 3), groups.slice(3)];
tocGroups.forEach((gs, part) => add((s, n) => {
  frame(s, n, part === 0 ? "214 부수 지도 (1)" : "214 부수 지도 (2)");
  let y = 1.5;
  for (const g of gs) {
    const color = GROUP[g.color], cnt = g.children.reduce((a, c) => a + c.nos.length, 0);
    const h = 0.86 + g.children.length * 0.36 + 0.12;
    s.addShape("roundRect", { x: MX, y, w: CW, h, rectRadius: 0.1, fill: { color: tint(color, 0.92) }, line: { color: tint(color, 0.5), width: 1 } });
    s.addText(`${g.id}  ${g.name}`, { x: MX + 0.15, y: y + 0.08, w: 2.4, h: 0.42, fontFace: FONT, fontSize: 18, bold: true, color, margin: 0, valign: "middle" });
    s.addText(g.sub, { x: MX + 0.15, y: y + 0.5, w: CW - 0.3, h: 0.3, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle" });
    chip(s, `${cnt}부수 · p.${mark.group[g.id] || "?"}`, MX + CW - 1.45, y + 0.14, color, { w: 1.3, h: 0.3 });
    let yy = y + 0.84;
    for (const c of g.children) {
      s.addText(`${c.id}  ${c.name}`, { x: MX + 0.2, y: yy, w: 2.9, h: 0.34, fontFace: FONT, fontSize: 14, color: C.ink, margin: 0, valign: "middle" });
      s.addText(`${c.nos.length}개 · p.${mark.sub[c.id] || "?"}`, { x: MX + 2.9, y: yy, w: CW - 3.1, h: 0.34, fontFace: FONT, fontSize: 14, color: C.ink2, align: "right", margin: 0, valign: "middle" });
      yy += 0.36;
    }
    y += h + 0.14;
  }
}));

// ---------- groups ----------
const GROUP_IMG = { A: "div_A.jpg", B: "div_B.jpg", C: "div_C.jpg", D: "div_D.jpg", E: "div_E.jpg", F: "div_F.jpg" };
let radicalIdx = 0;
const missing = [];
for (const g of groups) {
  if (ONLY && !ONLY.includes(g.id)) continue;
  const color = GROUP[g.color], cnt = g.children.reduce((a, c) => a + c.nos.length, 0);
  mark.group[g.id] = add((s, n) => {
    s.background = { color: "0B0A12" };
    const img = imgOr(GROUP_IMG[g.id], null);
    if (img) s.addImage({ path: img, x: 0, y: 0, w: W, h: H });
    overlay(s, 0, 3.6, 35); overlay(s, 5.3, H, 45); overlay(s, 6.4, H, 30);
    L.logo(s, true);
    s.addText(g.id, { x: MX, y: 0.7, w: 1.0, h: 1.0, shape: "rect", fill: { color }, fontFace: FONT, fontSize: 40, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
    s.addText(g.name, { x: MX, y: 1.9, w: CW, h: 1.1, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "middle" });
    s.addText(g.sub, { x: MX, y: 3.0, w: CW, h: 0.5, fontFace: FONT, fontSize: 18, bold: true, color: "FFE9C7", margin: 0, valign: "middle" });
    s.addText(`${cnt}개 부수 · ${g.children.length}개 소분류`, { x: MX, y: 5.55, w: CW, h: 0.4, fontFace: FONT, fontSize: 18, bold: true, color: C.white, margin: 0, valign: "middle" });
    let yy = 6.05;
    for (const c of g.children) {
      s.addText(`${c.id}  ${c.name}`, { x: MX, y: yy, w: 3.4, h: 0.5, fontFace: FONT, fontSize: 14, color: C.white, margin: 0, valign: "middle" });
      s.addText(`${c.nos.length}개 · p.${mark.sub[c.id] || "?"}`, { x: MX + 3.3, y: yy, w: CW - 3.3, h: 0.5, fontFace: FONT, fontSize: 14, color: "FFE9C7", align: "right", margin: 0, valign: "middle" });
      yy += 0.5;
    }
    L.footer(s, n);
  }, "div");
  for (const sub of g.children) {
    let first = true;
    for (const no of sub.nos) {
      const rec = content[no], base = baseByNo[no];
      radicalIdx++;
      if (!rec) { missing.push(no); if (!ALLOW_MISSING) continue; else continue; }
      coveredNos.add(no);
      const secPages = R.planRadical(rec, base, g, sub, eduLevelOf);
      const idx = radicalIdx;
      secPages.forEach((secs, pi) => {
        const p = add((s, n) => R.drawRadicalPage(s, n, { rec, base, group: g, sub, idx, secs, pageNo: pi + 1, pageCount: secPages.length }), "rad");
        if (pi === 0) mark.radical[no] = p;
        if (first) { mark.sub[sub.id] = p; first = false; }
      });
    }
  }
}
if (missing.length && !ALLOW_MISSING) { console.error(`ERROR: no content for radicals: ${missing.join(",")}  (use --allow-missing for a layout test)`); process.exit(2); }
if (missing.length) console.warn(`WARN: ${missing.length} radicals have no content yet and were skipped`);

// ---------- appendix: index by stroke count (3 pages) ----------
const idxItems = bases.slice().sort((a, b) => a.strokes - b.strokes || a.no - b.no).filter((b) => mark.radical[b.no]);
const perPage = 40;   // 2 columns x 20 rows: 52 (26 rows) collided with the footer
for (let p = 0; p * perPage < idxItems.length; p++) {
  const part = idxItems.slice(p * perPage, (p + 1) * perPage);
  add((s, n) => {
    frame(s, n, `획수순 찾아보기 (${p + 1}/${Math.ceil(idxItems.length / perPage)})`, { titleFs: 24 });
    const colW = CW / 2, rowH = 0.3, perCol = 20;
    part.forEach((b, i) => {
      const c = Math.floor(i / perCol), r = i % perCol;
      const rec = content[b.no];
      // three boxes per row (stroke count | hanja + hun/eum | page) so long hun/eum never wraps into the next column
      const x0 = MX + c * colW, yy = 1.55 + r * rowH * 1.28;
      const prev = (i % perCol) > 0 ? part[i - 1] : null;
      if (!prev || prev.strokes !== b.strokes) s.addText(`${b.strokes}획`, { x: x0, y: yy, w: 0.42, h: rowH, fontFace: FONT, fontSize: 12, bold: true, color: C.mute, margin: 0, valign: "middle", wrap: false });
      s.addText([{ text: b.char, options: { fontFace: HANJA, fontSize: 22, bold: true, color: C.ink } }, { text: ` ${rec.hun_eum}`, options: { color: C.ink2 } }],
        { x: x0 + 0.42, y: yy, w: colW - 0.9, h: rowH, fontFace: FONT, fontSize: 14, margin: 0, valign: "middle", wrap: false });
      s.addText(`${mark.radical[b.no]}`, { x: x0 + colW - 0.5, y: yy, w: 0.32, h: rowH, fontFace: FONT, fontSize: 12, bold: true, color: C.seal, margin: 0, valign: "middle", align: "right", wrap: false });
    });
  }, "index");
}

// ---------- sources ----------
add((s, n) => {
  frame(s, n, "자료와 읽을 때 주의");
  const items = [
    ["부수 체계", "강희자전 214부수(유니코드 강희 부수 U+2F00~)를 기준으로 했다."],
    ["수준 배지", "교육부 중·고등학교 기초한자 1800자 목록(중학 900·고교 900)에서 계산했다."],
    ["필순", "Make Me a Hanzi 프로젝트의 필순 데이터(Arphic Public License 등)를 그려 만들었다. 한국 학교 필순과 일부 다를 수 있다."],
    ["유래", "설문해자 등에 바탕한 통설. 불확실한 것은 \"~라는 설이 있다\"로 표시했다."],
    ["연상", "암기를 돕는 이야기이지 어원이 아니다. '연상' 표시를 붙였다."],
    ["삽화", "MAI-Image-2.6-Flash로 만든 글자 원뜻 그림. 학습 보조용 상상화다."],
    ["자형", "한국 상용 정자(번체) 기준. 일본 신자체·중국 간체는 쓰지 않았다."],
    ["검증", "본문은 AI가 작성하고 별도 AI 검토로 사실을 점검했다. 그래도 오류가 있을 수 있으니 중요한 곳은 옥편으로 확인하자."],
  ];
  const h = bulletsH(items, CW, 14, 8);
  bulletsBox(s, items, MX, 1.6, CW, h + 0.3, 14, 8);
});

// ---------- ending ----------
add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: path.join(IMG, "ending.jpg"), x: 0, y: 0, w: W, h: H });
  overlay(s, 0, 4.0, 40); overlay(s, 0, 2.2, 40); overlay(s, 6.2, H, 45); overlay(s, 7.6, H, 35);
  s.addText("감사합니다", { x: MX, y: 1.4, w: CW, h: 1.2, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "middle" });
  s.addText("214 부수, 끝까지 박살냈다.\n이제 3,000자가 보인다.", { x: MX, y: 2.7, w: CW, h: 1.2, fontFace: FONT, fontSize: 20, bold: true, color: "FFE9C7", margin: 0, valign: "top", lineSpacingMultiple: LS });
  s.addText("한자 부수 박살내기", { x: MX, y: 9.3, w: CW, h: 0.3, fontFace: FONT, fontSize: 14, bold: true, color: C.white, margin: 0 });
});

// ---------- write ----------
const pptx = new pptxgen();
pptx.defineLayout({ name: "PHONE", width: W, height: H });
pptx.layout = "PHONE";
pptx.author = "Microsoft Korea STU";
pptx.company = "Microsoft Korea STU";
pptx.title = "한자 부수 박살내기";
pages.forEach((p, i) => p.draw(pptx.addSlide(), i + 1));
// pptxgenjs always writes a landscape notes page; make it portrait too so the deck stays vertical in
// presentation/notes views (see fix-portrait.js).
pptx
  .writeFile({ fileName: OUT })
  .then((f) => require("./fix-portrait.js").fix(f))
  .then(() => console.log(`wrote ${OUT}: ${pages.length} pages, ${coveredNos.size}/${totalRad} radicals`));
