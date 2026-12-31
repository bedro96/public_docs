// Builds ../상용_한자_박살내기_KO_v1.pptx - portrait 5.625x10in (9:16) so 14pt body text stays legible on a phone.
// usage: node build.js [--allow-missing] [--out file.pptx]
//   --allow-missing : skip bundles that have no content yet (layout tests only)
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const L = require("./lib");
const { W, H, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, tint, nLines, textH, chipW, chip, secHead, IMG, PITCH } = L;

const ROOT = path.resolve(__dirname, "..");
const args = process.argv.slice(2);
const ALLOW_MISSING = args.includes("--allow-missing");
const OUT = args.includes("--out") ? args[args.indexOf("--out") + 1] : path.join(ROOT, "상용_한자_박살내기_KO_v1.pptx");

// ---------- data ----------
const readJson = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const tax = readJson("data/taxonomy.json");
const facts = readJson("data/facts.json");
const groups = tax.groups;
const bundles = {};
for (const g of groups) {
  const p = `data/content/${g.id}.json`;
  if (!fs.existsSync(path.join(ROOT, p))) {
    if (!ALLOW_MISSING) { console.error(`ERROR: missing ${p}`); process.exit(2); }
    continue;
  }
  for (const b of readJson(p)) bundles[b.id] = b;
}
const allChars = Object.values(bundles).flatMap((b) => b.chars);
const TOTAL = groups.reduce((a, g) => a + g.children.reduce((n, c) => n + [...c.chars].length, 0), 0);
const NSUBS = groups.reduce((a, g) => a + g.children.length, 0);
const GLYPH = { A: "政", B: "經", C: "社", D: "國", E: "科", F: "文" };
const strokeFile = (ch) => path.join(IMG, "strokes", `U${ch.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}.png`);
const pngSize = (f) => { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };

// ---------- page list ----------
const pages = [];
const mark = { group: {}, sub: {}, char: {} };      // 1-based page numbers, filled while the list is built
const add = (draw) => pages.push(draw);
const lineH = (fsz) => fsz * PITCH;

function text(s, t, x, y, w, h, opt = {}) {
  s.addText(t, { x, y, w, h, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS, ...opt });
}
function box(s, x, y, w, h, fill, line, rectRadius = 0.09) {
  s.addShape("roundRect", { x, y, w, h, rectRadius, fill: { color: fill }, line: { color: line, width: 0.75 } });
}
function frame(s, n, title, { eyebrow = "상용 한자 박살내기", eyebrowColor = C.seal } = {}) {
  s.background = { color: C.paper };
  L.logo(s);
  text(s, eyebrow, MX, 0.2, 3.6, 0.25, { fontSize: 12, bold: true, color: eyebrowColor });
  text(s, title, MX, 0.55, CW, 0.95, { fontSize: 26, bold: true, color: C.ink, lineSpacingMultiple: 1.1 });
  L.footer(s, n);
}
function overlay(s, y0, y1, transparency) {
  s.addShape("rect", { x: 0, y: y0, w: W, h: y1 - y0, fill: { color: "0B0A12", transparency }, line: { color: "0B0A12", width: 0, transparency: 100 } });
}
function bullets(s, items, y, h) {
  const runs = [];
  items.forEach(([b, t], i) => {
    const o = { bullet: { indent: 16 }, paraSpaceAfter: 8, lineSpacingMultiple: LS };
    runs.push({ text: b + " ", options: { bold: true, color: C.ink, ...o } });
    runs.push({ text: t, options: { color: C.ink2, breakLine: i < items.length - 1 } });
  });
  s.addText(runs, { x: MX, y, w: CW, h, fontFace: FONT, fontSize: 14, valign: "top", margin: 0 });
}

// ---------- cover ----------
add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: path.join(IMG, "cover.jpg"), x: 0, y: 0, w: W, h: H });
  overlay(s, 0, 4.1, 38); overlay(s, 0, 2.4, 40);
  overlay(s, 6.0, H, 42); overlay(s, 7.4, H, 35);
  text(s, "常用", MX, 0.55, 1.3, 0.75, { shape: "rect", fill: { color: C.seal }, fontFace: HANJA, fontSize: 30, bold: true, color: C.white, align: "center", valign: "middle", lineSpacingMultiple: 1 });
  text(s, "상용 한자\n박살내기", MX, 1.5, CW, 2.2, { fontSize: 54, bold: true, color: C.white, lineSpacingMultiple: 1.05 });
  text(s, `신문이 읽히는 ${TOTAL}자\n${NSUBS}묶음으로 뜻까지 이해하기`, MX, 6.35, CW, 1.0, { fontSize: 20, bold: true, color: "FFE9C7" });
  text(s, "음과 뜻 · 구성의 원리 · 필순 · 신문 낱말 · 암기 고리", MX, 7.5, CW, 0.6, { color: C.white });
  text(s, "Microsoft Korea STU", MX, 9.3, CW, 0.3, { bold: true, color: C.white });
});

// ---------- why ----------
add((s, n) => {
  frame(s, n, "신문 낱말은\n한자를 알면 풀린다");
  text(s, "신문의 중요한 낱말은 대부분 한자어다. 소리(한글)만 알면 뜻을 외워야 하지만, 글자 하나하나의 뜻을 알면 낱말이 문장처럼 풀린다.", MX, 1.75, CW, 1.3);
  const ex = [
    ["輸出", "수출", ["輸", "실어 나를 수"], ["出", "날 출"], "실어서 밖으로 내보냄"],
    ["與黨", "여당", ["與", "더불 여"], ["黨", "무리 당"], "정부와 함께하는 정당"],
    ["災害", "재해", ["災", "재앙 재"], ["害", "해할 해"], "재앙으로 입는 피해"],
    ["兒童", "아동", ["兒", "아이 아"], ["童", "아이 동"], "어린아이를 아울러 이르는 말"],
  ];
  let y = 3.25;
  ex.forEach(([word, rd, a, b, mean], i) => {
    const col = GROUP[groups[i].color];
    box(s, MX, y, CW, 1.35, tint(col, 0.9), tint(col, 0.55));
    text(s, word, MX + 0.05, y + 0.12, 1.25, 0.6, { fontFace: HANJA, fontSize: 32, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, rd, MX + 0.05, y + 0.78, 1.25, 0.35, { bold: true, color: col, align: "center" });
    [a, b].forEach(([c, hun], k) => {
      const x = MX + 1.4 + k * 1.75;
      box(s, x, y + 0.12, 1.55, 0.62, C.white, C.line);
      text(s, [{ text: c + " ", options: { fontFace: HANJA, fontSize: 22, color: C.ink } }, { text: hun, options: {} }], x, y + 0.12, 1.55, 0.62, { align: "center", valign: "middle", fontSize: 12 });
    });
    text(s, "+", MX + 2.95, y + 0.12, 0.2, 0.62, { bold: true, align: "center", valign: "middle" });
    text(s, "→ " + mean, MX + 1.4, y + 0.88, CW - 1.5, 0.35, { bold: true, color: C.ink });
    y += 1.48;
  });
  text(s, "이 책은 글자를 낱개로 외우지 않고, 신문 지면처럼 주제별 묶음으로 익힌다.", MX, 9.15, CW, 0.45, { color: C.mute, fontSize: 14 });
});

// ---------- numbers ----------
add((s, n) => {
  frame(s, n, "숫자로 보는 이 책");
  const stat = (x, y, w, big, label, color) => {
    box(s, x, y, w, 1.45, tint(color, 0.9), tint(color, 0.5));
    text(s, big, x, y + 0.05, w, 0.7, { fontSize: 40, bold: true, color, align: "center", valign: "middle" });
    text(s, label, x + 0.1, y + 0.82, w - 0.2, 0.55, { align: "center" });
  };
  const hw = (CW - 0.15) / 2;
  stat(MX, 1.55, hw, String(TOTAL), "다루는 한자", C.seal);
  stat(MX + hw + 0.15, 1.55, hw, String(TOTAL * 3), "신문·일상 낱말", GROUP.green);
  stat(MX, 3.1, hw, String(groups.length), "지면별 갈래", GROUP.azure);
  stat(MX + hw + 0.15, 3.1, hw, String(NSUBS), "8자 암기 묶음", GROUP.violet);
  const bars = (title, y, rows) => {
    secHead(s, title, MX, y, C.ink);
    const max = Math.max(...rows.map((r) => r[1]), 1);
    rows.forEach(([label, v, color], i) => {
      const yy = y + 0.42 + i * 0.42, w = (CW - 1.95) * (v / max);
      text(s, label, MX, yy, 1.3, 0.36, { bold: true, color: C.ink, valign: "middle" });
      s.addShape("rect", { x: MX + 1.35, y: yy + 0.04, w: Math.max(0.05, w), h: 0.28, fill: { color }, line: { color, width: 0 } });
      text(s, `${v}자`, MX + 1.43 + w, yy, 0.65, 0.36, { bold: true, color: C.ink, valign: "middle" });
    });
  };
  const lv = { mid: 0, high: 0, none: 0 };
  Object.values(facts).forEach((f) => lv[f.level]++);
  bars("수준 (교육부 기초한자 1800자 기준)", 4.75, Object.keys(lv).map((k) => [LEVEL[k].label, lv[k], LEVEL[k].color]));
  const fm = {};
  allChars.forEach((r) => { fm[r.formation] = (fm[r.formation] || 0) + 1; });
  bars("만들어진 방식", 6.55, Object.entries(fm).sort((a, b) => b[1] - a[1]).map(([k, v], i) => [k, v, GROUP[["azure", "green", "amber", "rose", "violet"][i]]]));
});

// ---------- formation principles ----------
add((s, n) => {
  frame(s, n, "한자를 만드는\n네 가지 원리");
  const rows = [
    ["상형 象形", "사물의 모양을 본뜬다.", "日", "해의 모양", GROUP.rose],
    ["지사 指事", "모양이 없는 뜻을 점·선으로 가리킨다.", "上", "기준선 위를 표시", GROUP.amber],
    ["회의 會意", "뜻과 뜻을 합쳐 새 뜻을 만든다.", "明", "日(해) + 月(달) → 밝다", GROUP.green],
    ["형성 形聲", "뜻 부분과 소리 부분을 합친다. 한자의 대부분이 이 방식이다.", "淸", "氵(물: 뜻) + 靑(청: 소리) → 맑다", GROUP.azure],
  ];
  let y = 1.75;
  for (const [name, desc, ch, ex, col] of rows) {
    box(s, MX, y, CW, 1.6, tint(col, 0.91), tint(col, 0.5));
    text(s, ch, MX + 0.1, y + 0.2, 1.1, 1.2, { fontFace: HANJA, fontSize: 60, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, name, MX + 1.35, y + 0.12, CW - 1.45, 0.35, { fontSize: 18, bold: true, color: col });
    text(s, desc, MX + 1.35, y + 0.52, CW - 1.45, 0.65);
    text(s, ex, MX + 1.35, y + 1.18, CW - 1.45, 0.32, { bold: true, color: C.ink });
    y += 1.72;
  }
  text(s, "형성자는 '뜻 부분이 갈래를, 소리 부분이 읽는 법을' 알려 준다. 이 책의 '구성 원리'에서 매 글자마다 이 둘을 나눠 보여 준다.", MX, 8.75, CW, 0.85, { color: C.mute });
});

// ---------- how to read a page ----------
add((s, n) => {
  frame(s, n, "이 책 읽는 법");
  const steps = [
    ["묶음 첫 쪽", "8글자 한눈에 보기 + 암기 고리 이야기 + 신문 예문. 먼저 예문을 읽고 모르는 글자를 확인한다.", GROUP.rose],
    ["글자 쪽 · 훈음", "큰 글자 옆의 뜻(훈)과 소리(음), 만든 방식·부수·획수·수준 배지.", GROUP.amber],
    ["글자 쪽 · 구성", "부분 상자 → 글자 순서의 그림과 '구성 원리' 설명. 왜 이 뜻인지 이해한다.", GROUP.green],
    ["글자 쪽 · 필순", "지금 긋는 획은 붉게, 이미 쓴 획은 회색.", GROUP.teal],
    ["글자 쪽 · 낱말", "신문 낱말 3개를 글자 뜻으로 풀어 읽는다.", GROUP.azure],
    ["글자 쪽 · 연상", "외우기 위한 이야기. 어원이 아니다.", GROUP.violet],
  ];
  let y = 1.45;
  steps.forEach(([t, d, col], i) => {
    box(s, MX, y, CW, 1.2, tint(col, 0.92), tint(col, 0.5));
    text(s, String(i + 1), MX + 0.12, y + 0.12, 0.4, 0.4, { shape: "ellipse", fill: { color: col }, fontSize: 16, bold: true, color: C.white, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, t, MX + 0.65, y + 0.14, CW - 0.8, 0.36, { fontSize: 16, bold: true, color: col, valign: "middle" });
    text(s, d, MX + 0.2, y + 0.58, CW - 0.35, 0.58);
    y += 1.33;
  });
});

// ---------- five steps ----------
add((s, n) => {
  frame(s, n, "암기 5단계");
  const steps = [
    ["예문 먼저", "신문 예문을 읽으며 아는 낱말부터 잡는다. 아는 소리에 모양을 붙이면 빠르다.", GROUP.rose],
    ["쪼개서 본다", "글자를 뜻 부분과 소리 부분으로 나눈다. 획을 통째로 외우지 않는다.", GROUP.amber],
    ["8자를 한 이야기로", "묶음의 암기 고리를 소리 내어 읽고, 글자를 차례로 떠올린다.", GROUP.green],
    ["낱말로 되돌린다", "글자를 가리고 낱말의 속뜻을 말해 본다. 그다음 신문에서 직접 찾는다.", GROUP.azure],
    ["간격 두고 복습", "그날, 다음 날, 일주일 뒤에 묶음 첫 쪽만 다시 본다. 막힌 글자만 펼친다.", GROUP.violet],
  ];
  let y = 1.45;
  steps.forEach(([t, d, col], i) => {
    box(s, MX, y, CW, 1.5, tint(col, 0.92), tint(col, 0.5));
    text(s, String(i + 1), MX + 0.12, y + 0.12, 0.5, 0.5, { shape: "ellipse", fill: { color: col }, fontSize: 18, bold: true, color: C.white, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, t, MX + 0.78, y + 0.12, CW - 0.9, 0.5, { fontSize: 18, bold: true, color: col, valign: "middle" });
    text(s, d, MX + 0.2, y + 0.72, CW - 0.4, 0.7);
    y += 1.62;
  });
});

// ---------- map / table of contents (3 pages, two groups each) ----------
for (let part = 0; part * 2 < groups.length; part++) add((s, n) => {
  frame(s, n, `${TOTAL}자 지도 (${part + 1}/${Math.ceil(groups.length / 2)})`);
  let y = 1.3;
  for (const g of groups.slice(part * 2, part * 2 + 2)) {
    const col = GROUP[g.color];
    box(s, MX, y, CW, 4.0, tint(col, 0.92), tint(col, 0.5));
    text(s, `${g.id}  ${g.name}`, MX + 0.15, y + 0.1, 3.0, 0.4, { fontSize: 18, bold: true, color: col, valign: "middle" });
    chip(s, `p.${mark.group[g.id] || "?"}`, MX + CW - 0.95, y + 0.15, col, { w: 0.8, h: 0.3 });
    g.children.forEach((c, i) => {
      const yy = y + 0.6 + i * 0.56;
      text(s, `${c.id} ${c.name}`, MX + 0.15, yy, 2.05, 0.5, { color: C.ink, valign: "middle" });
      text(s, c.chars, MX + 2.2, yy, 2.05, 0.5, { fontFace: HANJA, fontSize: 16, color: C.ink, valign: "middle" });
      text(s, String(mark.sub[c.id] || "?"), MX + CW - 0.6, yy, 0.45, 0.5, { fontSize: 12, bold: true, color: col, align: "right", valign: "middle" });
    });
    y += 4.12;
  }
});

// ---------- per-character page ----------
const TOP = 0.55, BOTTOM = 9.57, GAP = 0.1;

function heroSection(r, color) {
  const f = facts[r.char];
  return { h: 1.4, draw(s, y) {
    box(s, MX, y, CW, 1.4, tint(color, 0.9), tint(color, 0.55));
    text(s, r.char, MX + 0.05, y + 0.05, 1.5, 1.3, { fontFace: HANJA, fontSize: 72, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, [{ text: r.hun + " ", options: { color } }, { text: r.eum, options: { color: C.ink } }], MX + 1.65, y + 0.14, CW - 1.75, 0.55, { fontSize: 28, bold: true, lineSpacingMultiple: 1, valign: "middle" });
    let px = MX + 1.65, py = y + 0.76;
    for (const [t, col] of [[r.formation, color], [`부수 ${f.radical}`, "5C5047"], [`${f.strokes}획`, "5C5047"], [LEVEL[f.level].label, LEVEL[f.level].color]]) {
      const w = chipW(t);
      if (px + w > MX + CW - 0.08) { px = MX + 1.65; py += 0.31; }
      chip(s, t, px, py, col); px += w + 0.07;
    }
  } };
}

// the diagram: part boxes, then "=" (compound) or "→" (picture characters) and the finished character
function partsSection(r, color) {
  const h = 1.2;
  return { h, draw(s, y) {
    const n = r.parts.length, op = 0.24, rw = 0.85, bw = (CW - rw - op * n) / n;
    let x = MX;
    r.parts.forEach((p, i) => {
      box(s, x, y, bw, h, C.white, C.line);
      text(s, p.c, x, y + 0.02, bw, 0.46, { fontFace: HANJA, fontSize: 24, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
      text(s, p.role, x, y + 0.47, bw, 0.22, { fontSize: 12, bold: true, color, align: "center", lineSpacingMultiple: 1 });
      text(s, p.m, x + 0.04, y + 0.71, bw - 0.08, 0.46, { fontSize: 12, align: "center", lineSpacingMultiple: 1 });
      const last = i === n - 1;
      const sign = !last ? "+" : r.parts.every((q) => q.role === "모양") ? "→" : "=";
      text(s, sign, x + bw, y, op, h, { fontSize: 18, bold: true, color: C.mute, align: "center", valign: "middle" });
      x += bw + op;
    });
    box(s, x, y, rw, h, tint(color, 0.85), color);
    text(s, r.char, x, y, rw, h, { fontFace: HANJA, fontSize: 36, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
  } };
}

function originSection(r, color) {
  const bw = CW - 0.3, th = textH(r.origin, 14, bw) + 0.14;
  return { h: 0.34 + th, draw(s, y) {
    secHead(s, "구성의 원리", MX, y, color);
    box(s, MX, y + 0.34, CW, th, C.white, C.line);
    text(s, r.origin, MX + 0.15, y + 0.34, bw, th, { valign: "middle" });
  } };
}

// the strip takes whatever height is left (between a readable minimum and its natural size)
function strokeSection(r, color) {
  const f = strokeFile(r.char);
  if (!fs.existsSync(f)) return null;
  const [pw, ph] = pngSize(f), cols = pw / 200, rows = ph / 200;
  const cellMax = Math.min(0.55, CW / cols), cellMin = Math.min(0.36, cellMax);
  return { h: 0.34 + rows * cellMin, max: 0.34 + rows * cellMax, draw(s, y, h) {
    const cell = (h - 0.34) / rows;
    secHead(s, "필순", MX, y, color, { note: `${facts[r.char].strokes}획` });
    s.addImage({ path: f, x: MX, y: y + 0.34, w: cols * cell, h: rows * cell });
  } };
}

function wordsSection(r, color) {
  const tw = CW - 0.3;
  const rows = r.words.map((w) => {
    const head = `${w.word} ${w.reading} · ${w.literal}`;
    return { w, h: (nLines(head, 14.6, tw) + nLines(w.meaning, 14, tw)) * lineH(14) + 0.13 };
  });
  return { h: 0.34 + rows.reduce((a, x) => a + x.h + 0.05, -0.05), draw(s, y) {
    secHead(s, "신문에서 만나는 낱말", MX, y, color);
    let yy = y + 0.34;
    for (const { w, h } of rows) {
      box(s, MX, yy, CW, h, tint(color, 0.93), tint(color, 0.6));
      text(s, [
        { text: w.word, options: { fontFace: HANJA, fontSize: 18, bold: true, color: C.ink } },
        { text: ` ${w.reading}`, options: { bold: true, color } },
        { text: ` · ${w.literal}`, options: { color: C.mute, breakLine: true } },
        { text: w.meaning, options: { color: C.ink2 } },
      ], MX + 0.15, yy, tw, h, { valign: "middle", lineSpacingMultiple: 1.1 });
      yy += h + 0.05;
    }
  } };
}

function tipSection(r, color) {
  const t = r.tip.replace(/^연상\s*[:：]\s*/, ""), extra = r.confusable ? `헷갈림 ${r.confusable.char}: ${r.confusable.diff}` : "";
  const tw = CW - 0.3, h = (nLines("연상  " + t, 14, tw) + (extra ? nLines(extra, 14, tw) : 0)) * lineH(14) + 0.14;
  return { h, draw(s, y) {
    box(s, MX, y, CW, h, tint(color, 0.85), color);
    const runs = [{ text: "연상  ", options: { bold: true, color } }, { text: t, options: { color: C.ink, breakLine: !!extra } }];
    if (extra) runs.push({ text: extra, options: { color: C.seal } });
    text(s, runs, MX + 0.15, y, tw, h, { valign: "middle" });
  } };
}

function addCharPages(r, sub, group, idx, k) {
  const color = GROUP[group.color];
  const secs = [heroSection(r, color), partsSection(r, color), originSection(r, color), strokeSection(r, color), wordsSection(r, color), tipSection(r, color)].filter(Boolean);
  // one page when everything fits with the smallest strip; otherwise words and tip move to a second page
  const need = secs.reduce((a, x) => a + x.h + GAP, -GAP);
  const cut = secs.findIndex((x, i) => i && secs[i - 1].max);
  const chunks = need <= BOTTOM - TOP ? [secs] : [secs.slice(0, cut), secs.slice(cut)];
  chunks.forEach((chunk, pi) => {
    add((s, n) => {
      s.background = { color: C.paper };
      L.logo(s);
      text(s, `${sub.id} ${sub.name} · ${k + 1}/8${chunks.length > 1 ? ` (${pi + 1}/${chunks.length})` : ""}`, MX, 0.2, 3.6, 0.25, { fontSize: 12, bold: true, color });
      L.footer(s, n, { prog: idx / TOTAL });
      let spare = BOTTOM - TOP - chunk.reduce((a, x) => a + x.h + GAP, -GAP);
      let y = TOP;
      if (pi > 0) {
        text(s, [{ text: r.char + " ", options: { fontFace: HANJA } }, { text: `${r.hun} ${r.eum}` }], MX, y, CW, 0.55, { fontSize: 28, bold: true, color: C.ink, lineSpacingMultiple: 1 });
        y += 0.7; spare -= 0.7;
      }
      for (const sec of chunk) {
        let h = sec.h;
        if (sec.max) { const extra = Math.min(sec.max - sec.h, Math.max(0, spare)); h += extra; spare -= extra; }
        sec.draw(s, y, h);
        y += h + GAP;
      }
    });
    if (pi === 0) mark.char[r.char] = pages.length;
  });
}

// ---------- bundle overview ----------
function addBundle(b, sub, group) {
  const color = GROUP[group.color];
  add((s, n) => {
    frame(s, n, sub.name, { eyebrow: `${sub.id} · ${group.name} 묶음`, eyebrowColor: color });
    const cw = (CW - 0.3) / 4;
    b.chars.forEach((r, i) => {
      const x = MX + (i % 4) * (cw + 0.1), y = 1.2 + Math.floor(i / 4) * 1.45;
      box(s, x, y, cw, 1.35, C.white, tint(color, 0.4));
      text(s, r.char, x, y + 0.04, cw, 0.66, { fontFace: HANJA, fontSize: 36, color: C.ink, align: "center", valign: "middle", lineSpacingMultiple: 1 });
      text(s, `${r.hun} ${r.eum}`, x + 0.03, y + 0.72, cw - 0.06, 0.6, { align: "center", lineSpacingMultiple: 1 });
    });
    const bw = CW - 0.3;
    let y = 4.22;
    const card = (title, body, fill, line) => {
      const h = textH(body, 14, bw) + 0.16;
      secHead(s, title, MX, y, color);
      box(s, MX, y + 0.36, CW, h, fill, line);
      text(s, body, MX + 0.15, y + 0.36, bw, h, { valign: "middle", color: C.ink });
      y += 0.36 + h + 0.2;
    };
    card("암기 고리", b.hook, tint(color, 0.9), tint(color, 0.5));
    card("신문 읽기 (가상 예문)", b.news, C.white, C.line);
  });
  mark.sub[sub.id] = pages.length;
}

// ---------- groups ----------
let idx = 0;
for (const g of groups) {
  const color = GROUP[g.color];
  add((s, n) => {
    s.background = { color: C.paper };
    s.addShape("rect", { x: 0, y: 0, w: W, h: 4.6, fill: { color }, line: { color, width: 0 } });
    L.logo(s, true);
    text(s, GLYPH[g.id], MX, 0.55, CW, 2.6, { fontFace: HANJA, fontSize: 150, color: tint(color, 0.75), align: "right", valign: "middle", lineSpacingMultiple: 1 });
    text(s, g.id, MX, 0.7, 0.9, 0.9, { shape: "rect", fill: { color: C.paper }, fontSize: 40, bold: true, color, align: "center", valign: "middle", lineSpacingMultiple: 1 });
    text(s, g.name, MX, 3.05, CW, 0.9, { fontSize: 40, bold: true, color: C.white, valign: "middle", lineSpacingMultiple: 1 });
    text(s, g.sub || "", MX, 3.95, CW, 0.4, { bold: true, color: C.white });
    g.children.forEach((c, i) => {
      const y = 4.85 + i * 0.77;
      box(s, MX, y, CW, 0.68, C.white, tint(color, 0.5));
      text(s, `${c.id} ${c.name}`, MX + 0.15, y, 2.1, 0.68, { bold: true, color: C.ink, valign: "middle" });
      text(s, c.chars, MX + 2.2, y, 2.05, 0.68, { fontFace: HANJA, fontSize: 16, color: C.ink, valign: "middle" });
      text(s, String(mark.sub[c.id] || "?"), MX + CW - 0.6, y, 0.45, 0.68, { fontSize: 12, bold: true, color, align: "right", valign: "middle" });
    });
    L.footer(s, n);
  });
  mark.group[g.id] = pages.length;
  for (const sub of g.children) {
    const b = bundles[sub.id];
    if (!b) continue;
    addBundle(b, sub, g);
    b.chars.forEach((r, k) => addCharPages(r, sub, g, ++idx, k));
  }
}

// ---------- appendix: 가나다 index ----------
const items = allChars.slice().sort((a, b) => a.eum.localeCompare(b.eum, "ko") || facts[a.char].strokes - facts[b.char].strokes);
const PER_COL = 22, perPage = PER_COL * 2;
for (let p = 0; p * perPage < items.length; p++) {
  const part = items.slice(p * perPage, (p + 1) * perPage);
  add((s, n) => {
    frame(s, n, `가나다 찾아보기 (${p + 1}/${Math.ceil(items.length / perPage)})`);
    part.forEach((r, i) => {
      const x = MX + Math.floor(i / PER_COL) * (CW / 2), y = 1.2 + (i % PER_COL) * 0.38;
      text(s, [{ text: r.char, options: { fontFace: HANJA, fontSize: 22, bold: true, color: C.ink } }, { text: ` ${r.hun} ${r.eum}` }], x, y, CW / 2 - 0.45, 0.36, { valign: "middle", wrap: false, lineSpacingMultiple: 1 });
      text(s, String(mark.char[r.char]), x + CW / 2 - 0.48, y, 0.34, 0.36, { fontSize: 12, bold: true, color: C.seal, align: "right", valign: "middle", wrap: false });
    });
  });
}

// ---------- sources ----------
add((s, n) => {
  frame(s, n, "자료와 읽을 때 주의");
  bullets(s, [
    ["글자 선정", `신문 지면(정치·경제·사회·국제·과학·생활)에 자주 보이는 글자를 골랐다. 빈도 통계로 뽑은 순위는 아니다.`],
    ["음·부수·획수", "Unicode Unihan 데이터베이스를 기준으로 했다."],
    ["수준 배지", "교육부 중·고등학교 기초한자 1800자 목록에서 계산했다."],
    ["필순", "Make Me a Hanzi 필순 데이터(Arphic Public License 등)로 그렸다. 한국 학교 필순·자형과 일부 다를 수 있다."],
    ["구성 원리", "설문해자 등에 바탕한 통설이다. 불확실한 것은 \"~라는 설\"로 표시했다."],
    ["연상·예문", "연상은 암기용 이야기이지 어원이 아니다. 신문 예문은 지어낸 가상 문장이다."],
    ["표지 그림", "『한자 부수 박살내기』의 표지·마침 그림을 함께 썼다."],
    ["검증", "본문은 AI가 작성하고 별도 AI 검토를 거쳤다. 중요한 곳은 옥편으로 확인하자."],
  ], 1.45, 7.9);
});

// ---------- ending ----------
add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: path.join(IMG, "ending.jpg"), x: 0, y: 0, w: W, h: H });
  overlay(s, 0, 4.0, 40); overlay(s, 0, 2.2, 40); overlay(s, 6.2, H, 45); overlay(s, 7.6, H, 35);
  text(s, "감사합니다", MX, 1.4, CW, 1.2, { fontSize: 54, bold: true, color: C.white, valign: "middle", lineSpacingMultiple: 1 });
  text(s, `${TOTAL}자, 끝까지 박살냈다.\n이제 신문이 한자로 읽힌다.`, MX, 2.7, CW, 1.2, { fontSize: 20, bold: true, color: "FFE9C7" });
  text(s, "Microsoft Korea STU", MX, 9.3, CW, 0.3, { bold: true, color: C.white });
});

// ---------- write ----------
const pptx = new pptxgen();
pptx.defineLayout({ name: "PHONE", width: W, height: H });
pptx.layout = "PHONE";
pptx.author = "Microsoft Korea STU";
pptx.company = "Microsoft Korea STU";
pptx.title = "상용 한자 박살내기";
// the map and divider pages print page numbers of later pages: all marks are known once the list above is built
pages.forEach((draw, i) => draw(pptx.addSlide(), i + 1));
pptx
  .writeFile({ fileName: OUT, compression: true })
  .then((f) => require("./fix-portrait.js").fix(f))
  .then(() => console.log(`wrote ${OUT}: ${pages.length} pages, ${allChars.length}/${TOTAL} characters`));
