// Builds ../상용한자_박살내기_KO_v1.pptx - portrait 5.625x10in (9:16) phone deck, Korean.
//
// usage: node build.js [--bundles PATH] [--content-dir DIR] [--base PATH] [--out FILE] [--images DIR]
//                      [--allow-missing] [--only-desks pol,eco] [--plan-only]
//   --bundles      bundles list      (default ../data/bundles.json)    array of {id, desk, name, theme, chars, tier: core|ext}
//   --content-dir  writer output     (default ../data/content)         *.json, each an array of bundle objects (CONTENT_SPEC.md)
//   --base         char facts        (default ../data/chars_base.json) {char: {eum[], level: mid|high|ext, grade (ext only), strokes, radical, ...}}
//   --out          output pptx       (default ../상용한자_박살내기_KO_v1.pptx)
//   --images       image folder      (default ../images)  cover.jpg, ending.jpg, div_<desk>.jpg; missing -> dark block + warning
//   --allow-missing  skip bundles that have no content yet (layout tests while writers are still running)
//   --only-desks   build only these desks (e.g. pol,eco)
//   --plan-only    run validation + page planning, print statistics, write nothing
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");
const L = require("./lib");
const K = require("./card");
const { W, H, MX, CW, FONT, HANJA, LS, C, DESKS, DESK_BY_ID, UNKNOWN_DESK, LEVEL, ROLE, P, runW, textH, textBox, chip, link } = L;

const ROOT = path.resolve(__dirname, "..");
const argv = process.argv.slice(2);
const opt = (k, d) => (argv.includes(k) ? argv[argv.indexOf(k) + 1] : d);
const flag = (k) => argv.includes(k);
const BUNDLES_F = path.resolve(opt("--bundles", path.join(ROOT, "data/bundles.json")));
const CONTENT_DIR = path.resolve(opt("--content-dir", path.join(ROOT, "data/content")));
const BASE_F = path.resolve(opt("--base", path.join(ROOT, "data/chars_base.json")));
const OUT = path.resolve(opt("--out", path.join(ROOT, "상용한자_박살내기_KO_v1.pptx")));
const IMG = path.resolve(opt("--images", path.join(ROOT, "images")));
const ALLOW_MISSING = flag("--allow-missing");
const ONLY = opt("--only-desks", null) ? opt("--only-desks").split(",") : null;
const PLAN_ONLY = flag("--plan-only");
const t0 = Date.now();
const warnings = [];
const warn = (m) => { warnings.push(m); if (warnings.length <= 40) console.warn("WARN: " + m); };

// ---------------------------------------------------------------- data
const readJson = (f) => JSON.parse(fs.readFileSync(f, "utf8"));
for (const [label, f] of [["bundles", BUNDLES_F], ["base", BASE_F]]) if (!fs.existsSync(f)) { console.error(`ERROR: ${label} file not found: ${f}`); process.exit(2); }
const bundlesAll = readJson(BUNDLES_F);
const base = readJson(BASE_F);
const content = {};
if (fs.existsSync(CONTENT_DIR)) {
  for (const f of fs.readdirSync(CONTENT_DIR).filter((x) => x.endsWith(".json")).sort()) {
    let arr;
    try { arr = readJson(path.join(CONTENT_DIR, f)); } catch (e) { warn(`unreadable content file ${f}: ${e.message}`); continue; }
    for (const rec of Array.isArray(arr) ? arr : []) content[rec.id] = rec;
  }
} else warn(`content dir not found: ${CONTENT_DIR}`);

const deskOf = (id) => DESK_BY_ID[id] || UNKNOWN_DESK(id);
const FOOT = { act: "행위·상태", num: "수·시간·방향" };   // footer labels for the two very long desk names
const footLabel = (d) => FOOT[d.id] || d.name;
const deskIds = [...DESKS.map((d) => d.id), ...new Set(bundlesAll.map((b) => b.desk).filter((d) => !DESK_BY_ID[d]))];
const missing = [];
const books = [];        // {desk, bundles:[{b, c}]}
for (const id of deskIds) {
  if (ONLY && !ONLY.includes(id)) continue;
  const list = [];
  const inDesk = bundlesAll.filter((x) => x.desk === id);
  for (const b of [...inDesk.filter((x) => x.tier !== "ext"), ...inDesk.filter((x) => x.tier === "ext")]) {   // ext bundles follow the core ones of their desk
    const c = content[b.id];
    if (!c || !Array.isArray(c.chars) || !c.chars.length) { missing.push(b.id); continue; }
    const want = [...b.chars].join(""), have = c.chars.map((x) => x.char).join("");
    if (want !== have) warn(`${b.id}: content chars "${have}" differ from bundles.json "${want}"`);
    c.chars.forEach((ch) => {
      const bs = base[ch.char];
      if (!bs) warn(`${b.id}: ${ch.char} missing from chars_base.json (level/strokes/radical chips omitted)`);
      else if (bs.eum && ch.hun_eum && !bs.eum.includes([...ch.hun_eum].pop())) warn(`${b.id}: ${ch.char} 훈음 "${ch.hun_eum}" does not end with base 음 ${bs.eum.join("/")}`);
      for (const k of ["hun_eum", "structure", "tip"]) if (!ch[k]) warn(`${b.id}: ${ch.char} has no ${k}`);
      if (!Array.isArray(ch.parts) || !ch.parts.length) warn(`${b.id}: ${ch.char} has no parts`);
      if (!Array.isArray(ch.words) || ch.words.length < 1) warn(`${b.id}: ${ch.char} has no words`);
      ch.hun_eum = ch.hun_eum || ""; ch.structure = ch.structure || ""; ch.tip = ch.tip || "";
      ch.parts = ch.parts || []; ch.words = ch.words || [];
    });
    c.story = c.story || ""; c.theme = c.theme || b.theme || ""; c.name = c.name || b.name || b.id;
    list.push({ b, c });
  }
  if (list.length) books.push({ desk: deskOf(id), bundles: list });
}
if (missing.length && !ALLOW_MISSING) { console.error(`ERROR: no content for ${missing.length} bundle(s): ${missing.slice(0, 20).join(",")}${missing.length > 20 ? "..." : ""}  (use --allow-missing for a layout test)`); process.exit(2); }
if (missing.length) console.warn(`WARN: ${missing.length} bundles have no content yet and were skipped`);
if (!books.length) { console.error("ERROR: nothing to build"); process.exit(2); }

const totalBundles = books.reduce((a, d) => a + d.bundles.length, 0);
const allChars = books.flatMap((d) => d.bundles.flatMap(({ b, c }) => c.chars.map((ch) => ({ ch, bundle: b, desk: d.desk }))));
const nf = (n) => n.toLocaleString("en-US");
// nominal size of the book, from the char facts (not from what this particular build contains): core = 교육부 1,800, ext = the added chars
const BOOK = (() => {
  const ext = Object.values(base).filter((v) => v.level === "ext").length;
  return { total: Object.keys(base).length, ext, core: Object.keys(base).length - ext };
})();
const isExtCh = (ch) => (base[ch] || {}).level === "ext";
if (!ONLY && allChars.length !== BOOK.total) warn(`deck has ${nf(allChars.length)} of ${nf(BOOK.total)} chars (ext bundles not yet in data/bundles.json, or bundles without content were skipped)`);
{
  const seen = new Set();
  for (const x of allChars) { if (seen.has(x.ch.char)) warn(`${x.bundle.id}: ${x.ch.char} appears in more than one bundle (links and the index use the first card)`); seen.add(x.ch.char); }
}

// ---------------------------------------------------------------- page list (draw closures run after all pages are planned)
const pages = [];
const mark = { desk: {}, bundle: {}, char: {} };   // 1-based slide numbers (char: slide of that char's card), filled while planning
const add = (draw) => { pages.push({ draw }); return pages.length; };
const imgWarned = new Set();
const imgPath = (name) => {
  const p = path.join(IMG, name);
  if (L.imgExists(p)) return p;
  if (!imgWarned.has(name)) { imgWarned.add(name); warn(`image missing, using a solid dark block: ${name}`); }
  return null;
};
function backdrop(s, name) {
  s.background = { color: C.night };
  const p = imgPath(name);
  if (p) s.addImage({ path: p, x: 0, y: 0, w: W, h: H });
  else s.addShape("rect", { x: 0, y: 0, w: W, h: H, fill: { color: "151B38" }, line: { color: "151B38", width: 0 } });
}
const LIGHT = "FFE9C7";
const kicker = (s, text) => s.addText(text, { x: MX, y: 0.2, w: 3.0, h: 0.26, fontFace: FONT, fontSize: 12, bold: true, color: C.sealInk, margin: 0, valign: "middle", lineSpacingMultiple: LS });
const headline = (s, text) => s.addText(text, { x: MX, y: 0.5, w: CW, h: 0.95, fontFace: FONT, fontSize: 28, bold: true, color: C.ink, margin: 0, valign: "top", lineSpacingMultiple: 1.1 });
const numDot = (s, num, x, y) => s.addText(String(num), { x, y, w: 0.26, h: 0.26, shape: "ellipse", fill: { color: C.seal }, fontFace: FONT, fontSize: 12, bold: true, color: C.white, align: "center", valign: "middle", margin: 0, wrap: false });

// ---------- 1. cover ----------
add((s, n) => {
  backdrop(s, "cover.jpg");
  L.gradient(s, 0, 5.2, 90, 70);
  L.gradient(s, 5.2, 6.8, 70, 0);
  L.gradient(s, 7.6, H, 0, 88);
  s.addText("漢字", { x: MX, y: 0.62, w: 1.3, h: 0.78, shape: "rect", fill: { color: C.seal }, fontFace: HANJA, fontSize: 32, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
  s.addText("상용 한자\n박살내기", { x: MX, y: 1.6, w: CW, h: 2.3, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: 1.1 });
  s.addText(`신문 한자어, 한자로 읽는다 —\n상용 한자 ${nf(BOOK.total)}자`, { x: MX, y: 4.15, w: CW, h: 1.0, fontFace: FONT, fontSize: 18, bold: true, color: LIGHT, margin: 0, valign: "top", lineSpacingMultiple: LS });
  if (BOOK.ext) {
    chip(s, LEVEL.ext.label, MX, 5.22, LEVEL.ext.color, { h: 0.3, w: 0.66 });
    s.addText(`= 교육부 ${nf(BOOK.core)}자 밖에서 고른\n상용 한자 ${nf(BOOK.ext)}자`, { x: MX + 0.78, y: 5.16, w: CW - 0.78, h: 0.62, fontFace: FONT, fontSize: 14, bold: true, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: LS });
  }
  s.addText("Microsoft Korea STU", { x: MX, y: 9.05, w: CW, h: 0.3, fontFace: FONT, fontSize: 14, bold: true, color: C.white, margin: 0, valign: "middle", lineSpacingMultiple: LS });
  L.footer(s, n, "표지", { dark: true });
});

// ---------- 2. how a char card reads ----------
const SAMPLE_Y = 1.6;
const LEGEND = [
  ["한자·훈음", "큰 글자와 뜻(훈)·소리(음)"], ["배지", BOOK.ext ? "중학·고교·확장, 급수·획수·부수·유형" : "급·획수·부수·글자 만들기 유형"], ["구성", "글자가 만들어진 원리"],
  ["뜻·음·모양", "부분의 역할 — 색 칩으로 구분"], ["유래", "모양의 유래 (있는 글자만)"], ["낱말", "신문에 나오는 한자어와 쓰임"],
  ["연상", "외우기용 이야기 (어원 아님)"], ["구별", "헷갈리는 글자와 차이 (있는 글자만)"],
];
const LEG_ROW = 0.3, LEG_H = LEGEND.length * LEG_ROW + 0.4 + (BOOK.ext ? 0.34 : 0);   // + the link line under the role chips
const sample = (() => {
  const score = (x) => (x.ch.origin ? 1 : 0) + (x.ch.confusable ? 1 : 0) + (x.ch.parts.length > 1 ? 1 : 0);
  const cand = allChars.filter((x) => !isExtCh(x.ch.char)).slice(0, 400).map((x) => ({ ...x, plan: K.cardPlan(x.ch, base[x.ch.char], x.desk.color) }));
  const roomWithLegend = cand.filter((x) => SAMPLE_Y + x.plan.cardH + 0.2 + LEG_H <= 9.5);
  const roomAlone = cand.filter((x) => SAMPLE_Y + x.plan.cardH <= 9.5);
  const pool = roomWithLegend.length ? roomWithLegend : roomAlone.length ? roomAlone : cand;
  return pool.sort((a, b) => score(b) - score(a) || a.plan.cardH - b.plan.cardH)[0];
})();
const legendFits = SAMPLE_Y + sample.plan.cardH + 0.2 + LEG_H <= 9.5;

function drawLegend(s, y) {
  LEGEND.forEach(([t, d], i) => {
    numDot(s, i + 1, MX, y + 0.02);
    s.addText([{ text: t + "  ", options: { bold: true, color: C.ink } }, { text: d, options: { color: C.ink2 } }], { x: MX + 0.38, y, w: CW - 0.4, h: LEG_ROW, fontFace: FONT, fontSize: 12, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
    y += LEG_ROW;
  });
  let cx = MX + 0.38;
  y += 0.06;
  for (const r of ["뜻", "음", "모양"]) { chip(s, r, cx, y, ROLE[r], { w: 0.62 }); cx += 0.7; }
  s.addText("= 의미 부분 · 소리 부분 · 그림 모양", { x: cx + 0.04, y: y - 0.02, w: CW - (cx - MX) - 0.04, h: 0.3, fontFace: FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: LS });
  if (BOOK.ext) {   // how links look: the underlined part chip / underlined hanja in the text
    y += 0.34;
    s.addText([{ text: "링크  ", options: { bold: true, color: C.ink } }, { text: "밑줄 친 한자를 누르면 그 글자 카드로 이동", options: { color: C.ink2 } }], { x: MX + 0.38, y: y - 0.02, w: CW - 0.4, h: LEG_ROW, fontFace: FONT, fontSize: 12, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
  }
}
add((s, n) => {
  s.background = { color: C.paper };
  kicker(s, "이 책의 사용법");
  headline(s, "글자 카드는\n이렇게 읽는다");
  const ins = K.drawCard(s, sample.plan, SAMPLE_Y);
  const kinds = Object.fromEntries(sample.plan.blocks.map((b) => [b.kind, b]));
  const mk = (num, y) => numDot(s, num, 0.03, y - 0.13);
  mk(1, ins.head + 0.2); mk(2, ins.head + 0.68); mk(3, ins.struct + 0.13); mk(4, ins.parts + 0.14);
  if (kinds.origin) mk(5, ins.origin + 0.13);
  mk(6, ins.words + 0.2); mk(7, ins.tip + 0.2);
  if (kinds.conf) mk(8, ins.conf + 0.2);
  if (legendFits) drawLegend(s, SAMPLE_Y + sample.plan.cardH + 0.22);
  L.footer(s, n, "사용법");
});
if (!legendFits) {
  add((s, n) => {
    s.background = { color: C.paper };
    kicker(s, "이 책의 사용법");
    headline(s, "카드의 번호,\n무슨 뜻일까");
    drawLegend(s, 1.7);
    L.footer(s, n, "사용법");
  });
}

// ---------- 2b. core + ext, grades, links (only when the char set has ext chars) ----------
if (BOOK.ext) {
  add((s, n) => {
    s.background = { color: C.paper };
    kicker(s, "이 책의 사용법");
    headline(s, `핵심 ${nf(BOOK.core)}자 +\n확장 ${nf(BOOK.ext)}자`);
    // proportion bar
    const bw = CW, cw = bw * (BOOK.core / BOOK.total), by = 1.72;
    s.addText(`핵심 ${nf(BOOK.core)}자`, { x: MX, y: by, w: cw, h: 0.46, shape: "rect", fill: { color: C.ink }, fontFace: FONT, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle", margin: 0, wrap: false, lineSpacingMultiple: LS });
    s.addText(`확장 ${nf(BOOK.ext)}자`, { x: MX + cw, y: by, w: bw - cw, h: 0.46, shape: "rect", fill: { color: LEVEL.ext.color }, fontFace: FONT, fontSize: 14, bold: true, color: C.white, align: "center", valign: "middle", margin: 0, wrap: false, lineSpacingMultiple: LS });
    const panels = [
      { title: `핵심 한자 ${nf(BOOK.core)}자`, color: C.ink, chips: [["중학", LEVEL.mid.color, true], ["고교", LEVEL.high.color, true]],
        text: "교육부 한문교육용 기초한자. 중학교용 900자와 고등학교용 900자로, 카드의 첫 배지가 중학 또는 고교다." },
      { title: `확장 한자 ${nf(BOOK.ext)}자`, color: LEVEL.ext.color, chips: [["확장", LEVEL.ext.color, true], ["1급", LEVEL.ext.color, false]],
        text: `교육부 ${nf(BOOK.core)}자 밖에서 고른 상용 한자. 카드에 '확장' 배지와 한국어문회 급수(1급·2급·3급Ⅱ 등)가 붙는다. 숫자가 작을수록 높은 급수다.` },
      { title: "누르면 이동", color: C.seal, chips: [["巽", C.mute, true]],
        text: "카드 속 한자 중 밑줄이 있는 글자와 색 칩(뜻·음·모양) 안의 한자는 그 글자의 카드로 바로 이동한다. 가나다 찾아보기에서 글자를 눌러도 카드로 간다. 이 책에 없는 글자는 링크가 없다." },
    ];
    let y = by + 0.46 + 0.3;
    for (const p of panels) {
      const tp = [P(p.text, 12)], th = textH(tp, CW - 0.4), h = 0.5 + th + 0.16;
      s.addShape("rect", { x: MX, y, w: CW, h, fill: { color: C.card }, line: { color: C.line, width: 0.75 } });
      s.addShape("rect", { x: MX, y, w: 0.07, h, fill: { color: p.color }, line: { color: p.color, width: 0 } });
      s.addText(p.title, { x: MX + 0.2, y: y + 0.08, w: 2.6, h: 0.34, fontFace: FONT, fontSize: 16, bold: true, color: p.color === C.seal ? C.sealInk : p.color, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: LS });
      let cx = MX + CW - 0.12;
      for (const [t, col, solid] of [...p.chips].reverse()) {
        const isH = /[\u3400-\u9fff]/.test(t), w = 0.62;
        cx -= w;
        chip(s, t, cx, y + 0.12, col, { solid, h: 0.27, w, runs: isH ? [{ text: t, font: HANJA, fsz: 14, ul: true }] : null });
        cx -= 0.07;
      }
      textBox(s, tp, MX + 0.2, y + 0.46, CW - 0.4, th + 0.02, { color: C.ink2 });
      y += h + 0.16;
    }
    L.footer(s, n, "사용법");
  });
}

// ---------- 3. ten desks ----------
add((s, n) => {
  s.background = { color: C.paper };
  kicker(s, "이 책의 사용법");
  headline(s, "신문 지면 10개 데스크,\n묶음으로 외운다");
  const intro = [P(`${BOOK.ext ? `핵심 ${nf(BOOK.core)}자와 확장 ${nf(BOOK.ext)}자, 모두 ${nf(BOOK.total)}자를` : `교육부 기초한자 ${nf(allChars.length)}자를`} 신문 지면의 데스크로 나누고, 한 묶음(6~10자)씩 같은 기사 맥락으로 엮었다. 색깔로 지금 어느 데스크인지 알 수 있다.`, 12)];
  const ih = textH(intro, CW);
  textBox(s, intro, MX, 1.58, CW, ih + 0.02, { color: C.ink2 });
  let y = 1.58 + ih + 0.16;
  const rowH = Math.min(0.72, (9.45 - y) / books.length);
  for (const d of books) {
    const nch = d.bundles.reduce((a, x) => a + x.c.chars.length, 0), h = rowH - 0.07;
    const next = d.bundles.reduce((a, x) => a + x.c.chars.filter((c) => isExtCh(c.char)).length, 0);
    s.addShape("rect", { x: MX, y, w: CW, h, fill: { color: C.card }, line: { color: C.line, width: 0.75 } });
    s.addShape("rect", { x: MX, y, w: 0.1, h, fill: { color: d.desk.color }, line: { color: d.desk.color, width: 0 } });
    s.addText(d.desk.short, { x: MX + 0.2, y: y + 0.03, w: 1.4, h: 0.3, fontFace: FONT, fontSize: 16, bold: true, color: d.desk.color, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
    s.addText(d.desk.name, { x: MX + 0.2, y: y + 0.33, w: 3.3, h: 0.28, fontFace: FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
    s.addText([{ text: `${d.bundles.length}묶음 · ${nch}자`, options: { bold: true, color: C.ink, breakLine: true } },
      ...(next ? [{ text: `확장 ${next}자`, options: { color: C.sealInk, bold: true } }, { text: " · ", options: { color: C.mute } }] : []),
      { text: `p.${mark.desk[d.desk.id]}`, options: { color: d.desk.color, bold: true } }],
      { x: MX + CW - 2.1, y: y + 0.03, w: 2.0, h: h - 0.06, fontFace: FONT, fontSize: 12, align: "right", margin: 0, valign: "middle", lineSpacingMultiple: LS });
    link(s, MX, y, CW, h, mark.desk[d.desk.id], `${d.desk.name} 데스크로 이동`);
    y += rowH;
  }
  L.footer(s, n, "사용법");
});

// ---------- 4. per desk: divider + bundles ----------
const TOP2 = 0.62, BOTTOM = 9.5;

function planBundle(b, c, desk) {
  const color = desk.color;
  const header = K.headerSection(b, c, desk, { count: c.chars.length });
  const cap = BOTTOM - TOP2;
  const cards = c.chars.flatMap((ch) => K.cardSections(ch, base[ch.char], color, cap));
  const recap = K.recapSection(c, color);
  const split = cards.filter((x) => x.plan.cont).length;
  if (split) warn(`${b.id}: ${split} card(s) are taller than a page at 12pt and continue on the next page (every field near its maximum length)`);
  if (recap.h - K.GAP > cap) warn(`${b.id}: recap is ${(recap.h - K.GAP).toFixed(2)}in tall, a page holds ${cap.toFixed(2)}in`);
  if (header.h - K.GAP > BOTTOM) warn(`${b.id}: header is ${(header.h - K.GAP).toFixed(2)}in tall`);
  const out = [];
  let cur = { items: [header], y: header.h, first: true };
  if (cards[0].h - K.GAP > BOTTOM - header.h) {            // header would be orphaned: page 1 also shows the char overview
    const ov = K.overviewSection(c, color);
    cur.items.push(ov); cur.y += ov.h;
    out.push(cur); cur = { items: [], y: TOP2, first: false };
  }
  for (const it of [...cards, recap]) {
    if (cur.items.length && cur.y + it.h - K.GAP > BOTTOM) { out.push(cur); cur = { items: [], y: TOP2, first: false }; }
    cur.items.push(it); cur.y += it.h;
  }
  out.push(cur);
  return out;
}

function drawBundlePage(s, n, { b, c, desk, pg, pageNo, pageCount }) {
  s.background = { color: C.paper };
  let y = TOP2;
  if (pg.first) y = 0;
  else {
    s.addShape("rect", { x: 0, y: 0, w: W, h: 0.09, fill: { color: desk.color }, line: { color: desk.color, width: 0 } });
    const title = `${b.id} · ${c.name}`;
    s.addText(title, { x: MX, y: 0.16, w: CW - 0.9, h: 0.28, fontFace: FONT, fontSize: 12, bold: true, color: desk.color, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: LS });
    if (b.tier === "ext") chip(s, LEVEL.ext.label, MX + runW(title, 12, true) + 0.12, 0.17, LEVEL.ext.color, { solid: false, h: 0.26, w: 0.58 });
    s.addText(`${pageNo}/${pageCount}쪽`, { x: W - MX - 0.9, y: 0.16, w: 0.9, h: 0.28, fontFace: FONT, fontSize: 12, color: C.mute, margin: 0, valign: "middle", align: "right", lineSpacingMultiple: LS });
  }
  for (const it of pg.items) { it.draw(s, y); y += it.h; }
  L.footer(s, n, footLabel(desk));
}

const DIV_ROWS = 14;
books.forEach((d, di) => {
  const desk = d.desk, color = desk.color;
  const nch = d.bundles.reduce((a, x) => a + x.c.chars.length, 0);
  const nExt = d.bundles.reduce((a, x) => a + x.c.chars.filter((c) => isExtCh(c.char)).length, 0);
  // "확장" tag right after the name; a long name gets a one-syllable tag pinned to the column edge and is clipped before it
  const clipTo = (t, maxW) => { let o = t; while (o.length > 1 && runW(o, 12, false) > maxW) o = o.slice(0, -1); return o === t ? t : o.slice(0, -1) + "…"; };
  const divName = (s, x, y, w, name, ext) => {
    const full = ext && runW(name, 12, false) + 0.1 + 0.52 <= w;
    const shown = ext && !full ? clipTo(name, w - 0.4) : name;
    s.addText(shown, { x, y, w: full || !ext ? w : w - 0.36, h: 0.29, fontFace: FONT, fontSize: 12, color: C.white, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: LS });
    if (ext) chip(s, full ? LEVEL.ext.label : "확", full ? x + runW(name, 12, false) + 0.1 : x + w - 0.3, y + 0.04, C.seal, { h: 0.22, w: full ? 0.52 : 0.3 });
  };
  const onDivider = d.bundles.slice(0, DIV_ROWS * 2), rest = d.bundles.slice(DIV_ROWS * 2);
  mark.desk[desk.id] = add((s, n) => {
    backdrop(s, `div_${desk.id}.jpg`);
    const rows = Math.ceil(onDivider.length / 2), panelH = 0.62 + rows * 0.29 + 0.18, py = 9.44 - panelH;
    L.gradient(s, 0, Math.max(4.6, py - 0.4), 85, 0);
    s.addShape("rect", { x: 0, y: py, w: W, h: panelH + 0.06, fill: { color: C.night, transparency: 22 }, line: { color: C.night, width: 0, transparency: 100 } });
    s.addText(String(di + 1).padStart(2, "0"), { x: MX, y: 0.62, w: 0.95, h: 0.78, shape: "rect", fill: { color }, fontFace: FONT, fontSize: 32, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
    s.addText("DESK", { x: MX + 1.1, y: 0.62, w: 2.0, h: 0.78, fontFace: FONT, fontSize: 14, bold: true, color: LIGHT, margin: 0, valign: "middle", charSpacing: 4, lineSpacingMultiple: LS });
    s.addText(desk.short, { x: MX, y: 1.55, w: CW, h: 1.3, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "middle", lineSpacingMultiple: 1.0 });
    s.addText(desk.name, { x: MX, y: 2.95, w: CW, h: 0.85, fontFace: FONT, fontSize: 18, bold: true, color: LIGHT, margin: 0, valign: "top", lineSpacingMultiple: LS });
    s.addText(`${d.bundles.length}개 묶음 · ${nch}자`, { x: MX, y: py + 0.12, w: CW, h: 0.4, fontFace: FONT, fontSize: 18, bold: true, color: C.white, margin: 0, valign: "middle", lineSpacingMultiple: LS });
    if (nExt) s.addText(`핵심 ${nch - nExt} + 확장 ${nExt}`, { x: W - MX - 1.9, y: py + 0.12, w: 1.9, h: 0.4, fontFace: FONT, fontSize: 12, bold: true, color: LIGHT, margin: 0, valign: "middle", align: "right", lineSpacingMultiple: LS });
    const colW = (CW - 0.15) / 2;
    onDivider.forEach(({ b, c }, i) => {
      const col = Math.floor(i / rows), r = i % rows, yy = py + 0.62 + r * 0.29, x = MX + col * (colW + 0.15);
      divName(s, x, yy, colW, c.name, b.tier === "ext");
      link(s, x, yy, colW, 0.29, mark.bundle[b.id], `${c.name}로 이동`);
    });
    L.footer(s, n, footLabel(desk), { dark: true });
  });
  for (let k = 0; k < rest.length; k += 20) {    // desks with > 28 bundles continue on plain list pages
    const chunk = rest.slice(k, k + 20);
    add((s, n) => {
      s.background = { color: C.paper };
      s.addShape("rect", { x: 0, y: 0, w: W, h: 0.09, fill: { color }, line: { color, width: 0 } });
      s.addText(`${desk.short} 데스크 묶음 (계속)`, { x: MX, y: 0.5, w: CW, h: 0.6, fontFace: FONT, fontSize: 24, bold: true, color: C.ink, margin: 0, valign: "middle", lineSpacingMultiple: LS });
      chunk.forEach(({ b, c }, i) => {
        const yy = 1.4 + i * 0.34;
        s.addText(`${b.id}  ${c.name}`, { x: MX, y: yy, w: CW, h: 0.32, fontFace: FONT, fontSize: 14, color: C.ink, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
        if (b.tier === "ext") chip(s, LEVEL.ext.label, MX + runW(`${b.id}  ${c.name}`, 14, false) + 0.1, yy + 0.03, LEVEL.ext.color, { solid: false, h: 0.26, w: 0.58 });
        link(s, MX, yy, CW, 0.32, mark.bundle[b.id], `${c.name}로 이동`);
      });
      L.footer(s, n, footLabel(desk));
    });
  }
  for (const { b, c } of d.bundles) {
    const planned = planBundle(b, c, desk);
    planned.forEach((pg, pi) => {
      const p = add((s, n) => drawBundlePage(s, n, { b, c, desk, pg, pageNo: pi + 1, pageCount: planned.length }));
      if (pi === 0) mark.bundle[b.id] = p;
      for (const it of pg.items) if (it.kind === "card" && !it.plan.cont && mark.char[it.plan.ch.char] == null) mark.char[it.plan.ch.char] = p;
    });
  }
});

// ---------- 5. 가나다 찾아보기 ----------
const collator = new Intl.Collator("ko");
const byEum = new Map();
for (const x of allChars) {
  const bs = base[x.ch.char];
  const eum = (bs && bs.eum && bs.eum[0]) || [...(x.ch.hun_eum || "?")].pop();
  if (!byEum.has(eum)) byEum.set(eum, []);
  byEum.get(eum).push(x);
}
const eumList = [...byEum.keys()].sort(collator.compare);
const COLS = 4, LABEL_W = 0.62, CELL_W = (CW - LABEL_W) / COLS, ROW_H = 0.3, GROUP_GAP = 0.12, IDX_TOP = 1.62, IDX_BOTTOM = 9.42;
// groups flow onto pages by height; a group taller than an empty page (e.g. one eum with 100+ chars) continues on the next page
const idxPages = L.paginateGroups(eumList.map((e) => ({ key: e, items: byEum.get(e) })), { cols: COLS, rowH: ROW_H, gap: GROUP_GAP, top: IDX_TOP, bottom: IDX_BOTTOM })
  .map((pg) => ({ groups: pg.map((g) => ({ e: g.key, items: g.items, y: g.y, cont: g.cont })) }));
idxPages.forEach((pg, pi) => add((s, n) => {
  s.background = { color: C.paper };
  kicker(s, "가나다 찾아보기");
  s.addText(`${pg.groups[0].e} – ${pg.groups[pg.groups.length - 1].e}`, { x: MX, y: 0.5, w: CW - 1.0, h: 0.6, fontFace: FONT, fontSize: 28, bold: true, color: C.ink, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
  s.addText(`${pi + 1}/${idxPages.length}`, { x: W - MX - 1.0, y: 0.5, w: 1.0, h: 0.6, fontFace: FONT, fontSize: 16, bold: true, color: C.mute, align: "right", margin: 0, valign: "middle", lineSpacingMultiple: LS });
  s.addText([{ text: "한자(묶음 번호) — 누르면 그 글자 카드로 이동", options: { color: C.ink2 } }, ...(BOOK.ext ? [{ text: "   붉은 글자 = 확장", options: { color: C.sealInk, bold: true } }] : [])],
    { x: MX, y: 1.16, w: CW, h: 0.3, fontFace: FONT, fontSize: 12, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
  for (const g of pg.groups) {
    s.addShape("line", { x: MX, y: g.y - 0.03, w: CW, h: 0, line: { color: C.line, width: 0.75 } });
    s.addText(g.cont ? `${g.e}…` : g.e, { x: MX, y: g.y, w: LABEL_W, h: ROW_H, fontFace: FONT, fontSize: 16, bold: true, color: C.ink, margin: 0, valign: "middle", lineSpacingMultiple: LS, wrap: false });
    g.items.forEach((x, i) => {
      const cx = MX + LABEL_W + (i % COLS) * CELL_W, cy = g.y + Math.floor(i / COLS) * ROW_H;
      s.addText([{ text: x.ch.char, options: { fontFace: HANJA, fontSize: 14, bold: true, color: isExtCh(x.ch.char) ? C.sealInk : C.ink } }, { text: `(${x.bundle.id})`, options: { fontFace: FONT, fontSize: 12, color: x.desk.color } }],
        { x: cx, y: cy, w: CELL_W, h: ROW_H, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: LS });
      link(s, cx, cy, CELL_W - 0.04, ROW_H, mark.char[x.ch.char] || mark.bundle[x.bundle.id], `${x.ch.char} ${x.ch.hun_eum}`);
    });
  }
  L.footer(s, n, "찾아보기");
}));

// ---------- 6. ending ----------
add((s, n) => {
  backdrop(s, "ending.jpg");
  L.gradient(s, 0, 4.2, 88, 66);
  L.gradient(s, 4.2, 5.8, 66, 0);
  L.gradient(s, 6.0, H, 0, 90);
  s.addText("감사합니다", { x: MX, y: 1.3, w: CW, h: 1.3, fontFace: FONT, fontSize: 54, bold: true, color: C.white, margin: 0, valign: "middle", lineSpacingMultiple: 1.0 });
  s.addText("신문 한자어,\n이제 한자로 읽는다.", { x: MX, y: 2.75, w: CW, h: 1.0, fontFace: FONT, fontSize: 18, bold: true, color: LIGHT, margin: 0, valign: "top", lineSpacingMultiple: LS });
  const note = [
    P(BOOK.ext ? `상용 한자 ${nf(BOOK.total)}자 = 교육부 한문교육용 기초한자 ${nf(BOOK.core)}자 + 확장 ${nf(BOOK.ext)}자 · 신문 빈도 코퍼스는 측정하지 않음` : `교육부 한문교육용 기초한자 ${nf(BOOK.core)}자 기준 · 신문 빈도 코퍼스는 측정하지 않음`, 12, { after: 6 }),
    P("낱말의 신문 사용 예와 연상은 학습 보조용 작성자의 판단이다.", 12, { after: 6 }),
    P("Microsoft Korea STU", 12, { bold: true }),
  ];
  const nh = textH(note, CW);
  textBox(s, note, MX, 9.5 - nh - 0.05, CW, nh + 0.05, { color: C.white, valign: "bottom" });
  L.footer(s, n, "끝", { dark: true });
});

// ---------------------------------------------------------------- stats / write
const stats = `${pages.length} pages, ${books.length} desks, ${totalBundles} bundles, ${nf(allChars.length)} chars (index ${idxPages.length} pages)`;
if (PLAN_ONLY) { console.log(`plan: ${stats}, ${((Date.now() - t0) / 1000).toFixed(1)}s${warnings.length ? `, ${warnings.length} warnings` : ""}`); process.exit(0); }

// card slide numbers are known now: char links in the cards resolve through mark.char (chars without a card stay plain text)
const hunOf = {};
for (const x of allChars) if (hunOf[x.ch.char] == null) hunOf[x.ch.char] = x.ch.hun_eum;
K.setResolver((c) => (mark.char[c] ? { slide: mark.char[c], tip: `${c} ${hunOf[c]}` } : null));

const pptx = new pptxgen();
pptx.defineLayout({ name: "PHONE", width: W, height: H });
pptx.layout = "PHONE";
pptx.author = "Microsoft Korea STU";
pptx.company = "Microsoft Korea STU";
pptx.title = "상용 한자 박살내기";
pptx.subject = `신문 한자어, 한자로 읽는다 — 상용 한자 ${nf(BOOK.total)}자`;
pages.forEach((p, i) => p.draw(pptx.addSlide(), i + 1));
fs.mkdirSync(path.dirname(OUT), { recursive: true });
// pptxgenjs always writes a landscape notes page; make it portrait too (see fix-portrait.js).
pptx
  .writeFile({ fileName: OUT })
  .then((f) => require("./fix-portrait.js").fix(f))
  .then(() => console.log(`wrote ${OUT}\n${stats}, ${((Date.now() - t0) / 1000).toFixed(1)}s${warnings.length ? `, ${warnings.length} warnings` : ""}`));
