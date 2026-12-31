// Builds ../상용_한자_박살내기_KO_v1.pptx (portrait 9:16, phone friendly) from ../data.
// usage: node build.js [--allow-missing] [--out file.pptx]
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const { W, H, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, tint, textH, chip, logo, footer } = require("./lib");

const ROOT = path.resolve(__dirname, "..");
const args = process.argv.slice(2);
const ALLOW_MISSING = args.includes("--allow-missing");
const OUT = args.includes("--out") ? args[args.indexOf("--out") + 1] : path.join(ROOT, "상용_한자_박살내기_KO_v1.pptx");
const read = (p) => JSON.parse(fs.readFileSync(path.join(ROOT, p), "utf8"));
const tax = read("data/taxonomy.json");
const facts = read("data/facts.json").chars;
const content = {};
for (const t of tax.themes) {
  const f = path.join(ROOT, "data/content", `${t.id}.json`);
  if (fs.existsSync(f)) for (const b of read(`data/content/${t.id}.json`)) content[b.id] = b;
  else if (!ALLOW_MISSING) throw new Error(`missing content: ${f}`);
}
const totalChars = tax.themes.reduce((a, t) => a + t.bundles.reduce((x, b) => x + b.chars.length, 0), 0);
const totalBundles = tax.themes.reduce((a, t) => a + t.bundles.length, 0);
const TITLE = "상용 한자 박살내기";
const IMG = (f) => path.join(ROOT, "images", f);

const pages = [];
const mark = { theme: {}, bundle: {}, char: {} };
const add = (draw) => pages.push(draw);

const text = (s, t, o) => s.addText(t, { fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS, ...o });
const box = (s, x, y, w, h, fill, line, r = 0.1) =>
  s.addShape("roundRect", { x, y, w, h, rectRadius: r, fill: { color: fill }, line: { color: line, width: 1 } });

function frame(s, n, title, eyebrow) {
  s.background = { color: C.paper };
  logo(s);
  text(s, eyebrow, { x: MX, y: 0.2, w: 3.4, h: 0.25, fontSize: 12, bold: true, color: C.seal });
  text(s, title, { x: MX, y: 0.55, w: CW, h: 0.55, fontSize: 26, bold: true, color: C.ink });
  footer(s, n);
}

// ---------- front matter ----------
add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: IMG("cover.jpg"), x: 0, y: 0, w: W, h: H });
  for (const [y0, y1, tr] of [[0, 4.1, 38], [0, 2.4, 40], [6.0, H, 42], [7.4, H, 35]])
    s.addShape("rect", { x: 0, y: y0, w: W, h: y1 - y0, fill: { color: "0B0A12", transparency: tr }, line: { color: "0B0A12", width: 0, transparency: 100 } });
  text(s, "常用", { x: MX, y: 0.55, w: 1.3, h: 0.75, shape: "rect", fill: { color: C.seal }, fontFace: HANJA, fontSize: 30, bold: true, color: C.white, align: "center", valign: "middle" });
  text(s, "상용 한자\n박살내기", { x: MX, y: 1.5, w: CW, h: 2.2, fontSize: 54, bold: true, color: C.white, lineSpacingMultiple: 1.05 });
  text(s, `신문에서 만나는 ${totalChars}자를\n${tax.themes.length}개 주제 · ${totalBundles}묶음으로`, { x: MX, y: 6.35, w: CW, h: 1.0, fontSize: 20, bold: true, color: "FFE9C7" });
  text(s, "음 · 뜻 · 구성 원리 · 신문 낱말 · 암기 요령", { x: MX, y: 7.5, w: CW, h: 0.4, color: C.white });
  text(s, "Microsoft Korea STU", { x: MX, y: 9.3, w: CW, h: 0.3, bold: true, color: C.white });
});

add((s, n) => {
  frame(s, n, "신문 한자어는 조립품", "왜 한자인가");
  text(s, "'선거', '물가', '수출'처럼 신문의 핵심 낱말은 대부분 한자어다. 글자 하나의 뜻을 알면 처음 보는 낱말도 조립해서 읽을 수 있다.", { x: MX, y: 1.3, w: CW, h: 1.2 });
  const demo = [["選", "가릴 선", "擧", "들 거", "選擧 선거", "가려서(選) 들어 올려(擧) 뽑는다"],
    ["輸", "보낼 수", "出", "날 출", "輸出 수출", "실어 보내(輸) 밖으로 낸다(出)"],
    ["物", "만물 물", "價", "값 가", "物價 물가", "물건(物)의 값(價)"],
    ["溫", "따뜻할 온", "暖", "따뜻할 난", "溫暖 온난", "따뜻함(溫)에 따뜻함(暖)을 더한다"]];
  demo.forEach(([a, ah, b, bh, w, why], i) => {
    const y = 2.6 + i * 1.6, col = Object.values(GROUP)[i];
    box(s, MX, y, CW, 1.45, tint(col, 0.92), tint(col, 0.5));
    const tile = (x, c, h) => {
      box(s, x, y + 0.1, 0.85, 0.85, C.white, col);
      text(s, c, { x, y: y + 0.1, w: 0.85, h: 0.85, fontFace: HANJA, fontSize: 34, color: C.ink, align: "center", valign: "middle" });
      text(s, h, { x: x - 0.1, y: y + 1.0, w: 1.05, h: 0.3, fontSize: 12, align: "center" });
    };
    tile(MX + 0.15, a, ah); tile(MX + 1.3, b, bh);
    text(s, "+", { x: MX + 1.0, y: y + 0.3, w: 0.3, h: 0.4, fontSize: 18, bold: true, align: "center" });
    text(s, w, { x: MX + 2.35, y: y + 0.18, w: CW - 2.45, h: 0.4, fontSize: 18, bold: true, color: col });
    text(s, why, { x: MX + 2.35, y: y + 0.65, w: CW - 2.45, h: 0.7 });
  });
});

add((s, n) => {
  frame(s, n, "글자가 만들어지는 원리", "구성 원리 다섯 가지");
  const rows = [["상형", "사물의 모양을 본떠 그린 글자", "山 · 水 · 人"], ["지사", "점과 선으로 추상적인 뜻을 가리킨 글자", "上 · 下 · 本"],
    ["회의", "뜻과 뜻을 모아 새 뜻을 만든 글자", "休 = 人 + 木"], ["형성", "뜻 부분과 소리 부분을 합친 글자(가장 많다)", "淸 = 氵(뜻) + 靑(소리)"],
    ["가차", "소리가 같은 글자를 빌려 다른 뜻으로 쓴 글자", "來 (본래 보리 → 오다)"]];
  rows.forEach(([name, desc, ex], i) => {
    const y = 1.35 + i * 1.55, col = Object.values(GROUP)[i];
    box(s, MX, y, CW, 1.42, C.white, tint(col, 0.4));
    text(s, name, { x: MX + 0.15, y: y + 0.15, w: 1.0, h: 0.45, shape: "roundRect", rectRadius: 0.1, fill: { color: col }, fontSize: 18, bold: true, color: C.white, align: "center", valign: "middle" });
    text(s, desc, { x: MX + 1.3, y: y + 0.15, w: CW - 1.45, h: 0.6 });
    text(s, ex, { x: MX + 1.3, y: y + 0.82, w: CW - 1.45, h: 0.45, fontFace: HANJA, fontSize: 18, bold: true, color: col });
  });
  text(s, "이 책의 '연상'은 외우기를 돕는 이야기이지 어원이 아니다.", { x: MX, y: 9.2, w: CW, h: 0.35, fontSize: 12, color: C.mute });
});

add((s, n) => {
  frame(s, n, "묶음으로 외우는 4단계", "공부법");
  const steps = [["제목을 먼저 읽는다", "묶음 첫 쪽의 신문 제목에서 모르는 글자를 표시한다."],
    ["글자를 쪼갠다", "뜻 부분과 소리 부분을 나눠 본다. 氵가 보이면 물, 貝가 보이면 돈."],
    ["낱말로 되돌린다", "글자마다 세 낱말을 소리 내어 읽고, 뜻을 글자에서 끌어낸다."],
    ["가리고 떠올린다", "음과 뜻을 가리고 한자만 보고 말해 본다. 읽기 앱의 복습 카드를 쓰면 편하다."]];
  steps.forEach(([t, d], i) => {
    const y = 1.35 + i * 1.95, col = Object.values(GROUP)[i];
    box(s, MX, y, CW, 1.75, tint(col, 0.92), tint(col, 0.5));
    text(s, String(i + 1), { x: MX + 0.15, y: y + 0.18, w: 0.5, h: 0.5, shape: "ellipse", fill: { color: col }, fontSize: 18, bold: true, color: C.white, align: "center", valign: "middle" });
    text(s, t, { x: MX + 0.8, y: y + 0.18, w: CW - 0.95, h: 0.5, fontSize: 18, bold: true, color: col, valign: "middle" });
    text(s, d, { x: MX + 0.2, y: y + 0.85, w: CW - 0.4, h: 0.8 });
  });
});

// ---------- map (2 pages) ----------
[tax.themes.slice(0, 4), tax.themes.slice(4)].forEach((themes, part) => add((s, n) => {
  frame(s, n, `${totalChars}자 지도 (${part + 1}/2)`, "차례");
  themes.forEach((t, i) => {
    const y = 1.25 + i * 2.1, col = GROUP[t.color];
    box(s, MX, y, CW, 2.0, tint(col, 0.92), tint(col, 0.5));
    text(s, `${t.id}  ${t.name}`, { x: MX + 0.15, y: y + 0.07, w: 2.4, h: 0.35, fontSize: 18, bold: true, color: col });
    text(s, `p.${mark.theme[t.id] || "?"}`, { x: MX + CW - 1.0, y: y + 0.1, w: 0.85, h: 0.3, fontSize: 12, bold: true, color: col, align: "right" });
    t.bundles.forEach((b, k) => {
      const x = MX + 0.15 + (k % 2) * 2.4, yy = y + 0.5 + Math.floor(k / 2) * 0.36;
      text(s, `${b.name} · p.${mark.bundle[b.id] || "?"}`, { x, y: yy, w: 2.35, h: 0.33, fontSize: 12, color: C.ink });
    });
  });
}));

// ---------- one character block ----------
// One character per page: composition diagram, principle, three newspaper words, memory tip.
function charBlock(s, r, y, col) {
  const f = facts[r.char];
  box(s, MX, y, 1.5, 1.5, tint(col, 0.9), tint(col, 0.4));
  text(s, r.char, { x: MX, y, w: 1.5, h: 1.5, fontFace: HANJA, fontSize: 76, color: C.ink, align: "center", valign: "middle" });
  text(s, r.hun_eum, { x: MX - 0.05, y: y + 1.55, w: 1.6, h: 0.4, fontSize: 18, bold: true, color: col, align: "center", wrap: false });
  const x0 = MX + 1.65, w0 = CW - 1.65;
  let cx = x0;
  cx += chip(s, r.formation, cx, y, col) + 0.06;
  cx += chip(s, `${f.radical.char}부 ${f.strokes}획`, cx, y, "5C5047") + 0.06;
  chip(s, LEVEL[f.level][0], cx, y, LEVEL[f.level][1]);
  // composition diagram: part + part = character
  const py = y + 0.4, ph = 1.55;
  if (!r.parts.length) {
    box(s, x0, py, w0, ph, C.white, C.line);
    text(s, "더 나누지 않고\n한 덩어리의 그림으로 익힌다", { x: x0 + 0.1, y: py, w: w0 - 0.2, h: ph, fontSize: 14, align: "center", valign: "middle" });
  } else {
    const gap = 0.2, bw = (w0 - gap * (r.parts.length - 1)) / r.parts.length;
    r.parts.forEach((p, i) => {
      const x = x0 + i * (bw + gap), pc = p.role === "소리" ? "2D6CB5" : p.role === "뜻" ? "C8372D" : "6E645B";
      box(s, x, py, bw, ph, C.white, pc);
      text(s, p.form, { x, y: py + 0.05, w: bw, h: 0.65, fontFace: HANJA, fontSize: 32, color: C.ink, align: "center", valign: "middle" });
      text(s, [{ text: `[${p.role}]`, options: { bold: true, color: pc, breakLine: true } }, { text: p.gloss, options: {} }],
        { x: x + 0.03, y: py + 0.72, w: bw - 0.06, h: 0.8, fontSize: 12, align: "center", lineSpacingMultiple: 1.0 });
      if (i) text(s, "+", { x: x - gap, y: py, w: gap, h: ph, fontSize: 18, bold: true, align: "center", valign: "middle" });
    });
  }
  const label = (t, yy) => text(s, t, { x: MX, y: yy, w: CW, h: 0.36, fontSize: 16, bold: true, color: col });
  let yy = y + 2.3;
  label("구성 원리", yy); yy += 0.42;
  const ph1 = Math.max(1.0, textH(r.principle, 14, CW));
  text(s, r.principle, { x: MX, y: yy, w: CW, h: ph1 }); yy += ph1 + 0.15;
  label("신문에 나오는 낱말", yy); yy += 0.45;
  r.words.forEach((w) => {
    box(s, MX, yy, CW, 0.78, C.white, C.line, 0.08);
    text(s, [{ text: w.word, options: { fontFace: HANJA, fontSize: 18, bold: true, color: C.ink } }, { text: `  ${w.reading}`, options: { bold: true, color: col } }],
      { x: MX + 0.14, y: yy + 0.04, w: CW - 0.28, h: 0.38, fontSize: 14, valign: "middle" });
    text(s, w.meaning, { x: MX + 0.14, y: yy + 0.43, w: CW - 0.28, h: 0.31, fontSize: 14, valign: "middle" });
    yy += 0.88;
  });
  yy += 0.1;
  const th = textH(r.tip, 14, CW - 0.3) + 0.18;
  box(s, MX, yy, CW, th, tint("B8780F", 0.88), tint("B8780F", 0.6), 0.06);
  text(s, r.tip, { x: MX + 0.14, y: yy + 0.08, w: CW - 0.28, h: th - 0.14, fontSize: 14 });
}

// ---------- themes and bundles ----------
let done = 0;
for (const t of tax.themes) {
  const col = GROUP[t.color];
  mark.theme[t.id] = pages.length + 1;
  add((s, n) => {
    frame(s, n, `${t.id}. ${t.name}`, t.sub);
    t.bundles.forEach((b, i) => {
      const x = MX + (i % 2) * 2.5, y = 1.35 + Math.floor(i / 2) * 2.05;
      box(s, x, y, 2.42, 1.9, tint(col, 0.92), tint(col, 0.5));
      text(s, `${b.id} ${b.name}`, { x: x + 0.1, y: y + 0.1, w: 2.22, h: 0.35, fontSize: 16, bold: true, color: col });
      text(s, b.chars.slice(0, 3).join(" ") + "\n" + b.chars.slice(3).join(" "), { x: x + 0.1, y: y + 0.55, w: 2.22, h: 0.9, fontFace: HANJA, fontSize: 24, color: C.ink, align: "center" });
      text(s, `p.${mark.bundle[b.id] || "?"}`, { x: x + 0.1, y: y + 1.55, w: 2.22, h: 0.25, fontSize: 12, color: C.mute, align: "right" });
    });
  });
  for (const b of t.bundles) {
    const c = content[b.id];
    if (!c) continue;
    mark.bundle[b.id] = pages.length + 1;
    done += 1;
    const prog = done / totalBundles;
    add((s, n) => {
      frame(s, n, b.name, `${t.id} ${t.name} · ${b.id}`);
      c.chars.forEach((r, i) => {
        const x = MX + (i % 3) * 1.66, y = 1.3 + Math.floor(i / 3) * 1.55;
        box(s, x, y, 1.56, 1.45, C.white, tint(col, 0.4));
        text(s, r.char, { x, y: y + 0.05, w: 1.56, h: 0.9, fontFace: HANJA, fontSize: 40, color: C.ink, align: "center", valign: "middle" });
        text(s, r.hun_eum, { x, y: y + 1.02, w: 1.56, h: 0.35, bold: true, color: col, align: "center" });
      });
      text(s, c.intro, { x: MX, y: 4.55, w: CW, h: 2.2 });
      const h = c.headline;
      box(s, MX, 6.85, CW, 2.7, C.white, C.ink, 0.04);
      text(s, "오늘의 신문 제목 (예시)", { x: MX + 0.15, y: 6.92, w: CW - 0.3, h: 0.28, fontSize: 12, bold: true, color: C.seal });
      text(s, h.hanja, { x: MX + 0.15, y: 7.24, w: CW - 0.3, h: 0.85, fontFace: HANJA, fontSize: 18, bold: true, color: C.ink });
      text(s, h.reading, { x: MX + 0.15, y: 8.12, w: CW - 0.3, h: 0.6, color: col, bold: true });
      text(s, h.meaning, { x: MX + 0.15, y: 8.76, w: CW - 0.3, h: 0.75 });
      footer(s, n, prog);
    });
    c.chars.forEach((r, i) => {
      mark.char[r.char] = pages.length + 1;
      add((s, n) => {
        frame(s, n, `${b.name} (${i + 1}/${c.chars.length})`, `${t.id} ${t.name} · ${b.id}`);
        charBlock(s, r, 1.25, col);
        footer(s, n, prog);
      });
    });
  }
}

// ---------- index by reading ----------
const index = Object.values(content).flatMap((b) => b.chars).map((r) => ({ r, eum: r.hun_eum.split(" ").pop() }))
  .sort((a, b) => a.eum.localeCompare(b.eum, "ko") || a.r.char.localeCompare(b.r.char));
const PER = 44;
for (let p = 0; p * PER < index.length; p++) {
  const part = index.slice(p * PER, (p + 1) * PER);
  add((s, n) => {
    frame(s, n, `음으로 찾기 (${p + 1}/${Math.ceil(index.length / PER)})`, "찾아보기");
    part.forEach(({ r }, i) => {
      const x = MX + Math.floor(i / 22) * (CW / 2), y = 1.3 + (i % 22) * 0.37;
      text(s, [{ text: r.char, options: { fontFace: HANJA, fontSize: 18, bold: true, color: C.ink } }, { text: `  ${r.hun_eum}`, options: {} }],
        { x, y, w: CW / 2 - 0.5, h: 0.34, fontSize: 12, valign: "middle", wrap: false });
      text(s, String(mark.char[r.char]), { x: x + CW / 2 - 0.52, y, w: 0.34, h: 0.34, fontSize: 12, bold: true, color: C.seal, align: "right", valign: "middle" });
    });
  });
}

add((s, n) => {
  frame(s, n, "자료와 읽을 때 주의", "일러두기");
  const items = [["선정", "신문의 정치·경제·사회·국제·과학·생활 기사에 자주 나오는 한자를 편집자가 골랐다. 공식 빈도 통계는 아니다."],
    ["음·획수·부수", "유니코드 Unihan 데이터에서 계산했다. 음은 낱말마다 자동으로 대조했다."],
    ["수준", "교육부 중·고등학교 기초한자 1800자 목록 기준이다."],
    ["구성 원리", "설문해자 등에 바탕한 통설이다. 학설이 갈리는 곳은 '~라는 설'로 표시했다."],
    ["제목 예시", "모든 신문 제목은 학습용으로 지어낸 것이다."],
    ["검증", "본문은 AI가 작성하고 AI 검토를 거쳤다. 중요한 곳은 옥편으로 확인하자."]];
  text(s, items.flatMap(([a, b], i) => [
    { text: `${a}  `, options: { bold: true, color: C.ink, bullet: { indent: 16 }, paraSpaceAfter: 8 } },
    { text: b, options: { breakLine: i < items.length - 1 } },
  ]), { x: MX, y: 1.4, w: CW, h: 7.5 });
});

add((s) => {
  s.background = { color: "0B0A12" };
  s.addImage({ path: IMG("ending.jpg"), x: 0, y: 0, w: W, h: H });
  for (const [y0, y1, tr] of [[0, 4.0, 40], [0, 2.2, 40], [6.2, H, 45], [7.6, H, 35]])
    s.addShape("rect", { x: 0, y: y0, w: W, h: y1 - y0, fill: { color: "0B0A12", transparency: tr }, line: { color: "0B0A12", width: 0, transparency: 100 } });
  text(s, "감사합니다", { x: MX, y: 1.4, w: CW, h: 1.2, fontSize: 54, bold: true, color: C.white, valign: "middle" });
  text(s, `${totalChars}자, 끝까지 박살냈다.\n이제 신문이 읽힌다.`, { x: MX, y: 2.7, w: CW, h: 1.2, fontSize: 20, bold: true, color: "FFE9C7" });
  text(s, `${TITLE} · Microsoft Korea STU`, { x: MX, y: 9.3, w: CW, h: 0.3, bold: true, color: C.white });
});

// ---------- write ----------
const pptx = new pptxgen();
pptx.defineLayout({ name: "PHONE", width: W, height: H });
pptx.layout = "PHONE";
pptx.author = "Microsoft Korea STU";
pptx.company = "Microsoft Korea STU";
pptx.title = TITLE;
pages.forEach((draw, i) => draw(pptx.addSlide(), i + 1));
pptx.writeFile({ fileName: OUT })
  .then((f) => require("./fix-portrait.js").fix(f))
  .then(() => console.log(`wrote ${OUT}: ${pages.length} pages, ${done}/${totalBundles} bundles`));
