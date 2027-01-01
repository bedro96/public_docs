// Char-card, bundle header and bundle recap sections. Every section is {h, draw(slide, y, ctx)} so the planner can pack
// them into pages from heights alone (lib.textH estimates) before any slide exists. A card is never split across pages.
const L = require("./lib");
const { MX, CW, FONT, HANJA, C, LEVEL, ROLE, tint, P, runW, textH, textBox, chip, chipW } = L;

const GAP = 0.14;                   // gap between sections on a page
const PAD_L = 0.2, PAD_R = 0.15, PAD_T = 0.12, PAD_B = 0.12;
const IW = CW - PAD_L - PAD_R;      // inner card text width

const hanjaRun = (t, fsz, o = {}) => ({ t, fsz, bold: true, font: HANJA, color: o.color || C.ink });

// char -> {slide, tip} | null. build.js installs it once every page is planned (card slide numbers are known only then);
// chars without a card in this build resolve to null, so their links degrade to plain text.
let resolveChar = () => null;
const setResolver = (fn) => { resolveChar = fn; };

// ---------------------------------------------------------------- char card
function cardPlan(ch, base, color) {
  const b = base || {};
  const x0 = MX + PAD_L;
  const blocks = [];                 // {kind, y, h, ...}
  let y = PAD_T;
  const add = (kind, h, extra = {}) => { blocks.push({ kind, y, h, ...extra }); y += h; };

  // 1. header: glyph tile + 훈음 + chips
  add("head", 0.92);
  y += 0.1;

  // 2. 구성 (structure) paragraph
  const structP = [{ runs: [{ t: "구성 ", fsz: 12, bold: true, color }, { t: ch.structure, fsz: 12 }], after: 0, indent: 0 }];
  const hS = textH(structP, IW);
  add("struct", hS, { paras: structP });

  // 3. parts: [role pill + note] units flowed into rows
  const units = (ch.parts || []).map((p) => {
    const pw = runW(p.part + " ", 14, true) + runW(p.role, 12, true) + 0.24;
    const nw = runW(p.note, 12, false) + 0.06;
    return { p, pw, nw, w: pw + 0.07 + nw + 0.16 };
  });
  const rows = [[]];
  let cx = 0;
  for (const u of units) {
    if (cx > 0 && cx + u.w - 0.16 > IW) { rows.push([]); cx = 0; }
    rows[rows.length - 1].push({ ...u, x: cx });
    cx += u.w;
  }
  const rowH = 0.3;
  y += 0.04;
  add("parts", rows.length * rowH, { rows, rowH });

  // 4. origin (optional)
  if (ch.origin) {
    y += 0.05;
    const oP = [{ runs: [{ t: "유래 ", fsz: 12, bold: true, color: C.sealInk }, { t: ch.origin, fsz: 12 }], after: 0, indent: 0 }];
    add("origin", textH(oP, IW), { paras: oP });
  }

  // 5. words (bullets with hanging indent; the news line is a soft break inside the same paragraph)
  y += 0.09;
  const wP = (ch.words || []).map((w, i, a) => ({
    runs: [
      hanjaRun(w.word, 14), { t: "  " + w.reading, fsz: 12, bold: true, color },
      { t: "  " + w.meaning, fsz: 12 },
      { t: `“${w.news}”`, fsz: 12, br: true, color: C.mute },
    ], after: i < a.length - 1 ? 4 : 0, indent: 14, bullet: "25AA",
  }));
  add("words", textH(wP, IW), { paras: wP });

  // 6. tip box
  y += 0.09;
  const tipP = [{ runs: [{ t: "연상 ", fsz: 12, bold: true, color }, { t: ch.tip, fsz: 12, color: C.ink }], after: 0, indent: 0 }];
  const tipH = textH(tipP, IW - 0.2) + 0.14;
  add("tip", tipH, { paras: tipP });

  // 7. confusable box (optional)
  if (ch.confusable) {
    y += 0.07;
    const cP = [{
      runs: [{ t: "구별 ", fsz: 12, bold: true, color: C.sealInk }, hanjaRun(`${ch.char} ≠ ${ch.confusable.char}`, 14), { t: "  " + ch.confusable.diff, fsz: 12, color: C.ink }],
      after: 0, indent: 0,
    }];
    add("conf", textH(cP, IW - 0.2) + 0.14, { paras: cP });
  }
  const h = y + PAD_B;
  return { h: h + GAP, cardH: h, blocks, x0, color, ch, b };
}

function drawCard(s, plan, y0) {
  const { blocks, x0, color, ch, b, cardH } = plan;
  const ins = {};
  // hanja other than the card's own char that have a card elsewhere in the deck become links (desk-coloured text)
  const link = (c) => (c === ch.char ? null : resolveChar(c));
  const tb = { linkOf: link, linkColor: color };
  s.addShape("rect", { x: MX, y: y0, w: CW, h: cardH, fill: { color: C.card }, line: { color: C.line, width: 0.75 } });
  s.addShape("rect", { x: MX, y: y0, w: 0.07, h: cardH, fill: { color }, line: { color, width: 0 } });
  if (plan.cont) s.addText(`${ch.char}  ${ch.hun_eum} — 이어서`, { x: x0, y: y0 + PAD_T, w: IW, h: 0.3, fontFace: FONT, fontSize: 12, bold: true, color, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: L.LS });
  for (const bl of blocks) {
    const y = y0 + bl.y + (plan.shift || 0);
    ins[bl.kind] = y;
    if (bl.kind === "head") {
      s.addShape("rect", { x: x0, y, w: 0.92, h: 0.92, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.55), width: 0.75 } });
      s.addText(ch.char, { x: x0, y, w: 0.92, h: 0.92, fontFace: HANJA, fontSize: 44, color: C.ink, align: "center", valign: "middle", margin: 0 });
      const tx = x0 + 1.04, tw = IW - 1.04;
      const fsz = runW(ch.hun_eum, 18, true) > tw ? 16 : 18;
      s.addText(ch.hun_eum, { x: tx, y: y - 0.01, w: tw, h: 0.42, fontFace: FONT, fontSize: fsz, bold: true, color: C.ink, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: L.LS });
      let px = tx;
      const py = y + 0.55;
      const chips = [];
      if (b.level && LEVEL[b.level]) chips.push({ text: LEVEL[b.level].label, color: LEVEL[b.level].color, solid: true });
      if (b.level === "ext" && b.grade) chips.push({ text: b.grade, color: LEVEL.ext.color, solid: false });   // 한국어문회 급수
      if (b.strokes) chips.push({ text: `${b.strokes}획`, color: C.ink2, solid: false });
      if (b.radical) chips.push({ runs: [{ text: "부수 ", font: FONT }, { text: b.radical, font: HANJA }], color: C.ink2, solid: false });
      if (ch.formation) chips.push({ text: ch.formation, color: C.ink, solid: true });
      const txts = chips.map((c) => (c.runs ? c.runs.map((r) => r.text).join("") : c.text));
      // an ext card has one chip more than a core card: a few widest combinations only fit with tighter padding and gaps
      const tight = txts.reduce((a, t) => a + chipW(t), 0) + 0.07 * (chips.length - 1) > tw + 0.01;
      const pad = tight ? 0.18 : 0.26, gap = tight ? 0.05 : 0.07;
      chips.forEach((c, i) => {
        const w = chipW(txts[i], 12, true, pad);
        if (px + w > tx + tw + 0.01) return;   // header has one chip row; anything that still does not fit is dropped
        chip(s, txts[i], px, py, c.color, { solid: c.solid, h: 0.27, w, runs: c.runs });
        px += w + gap;
      });
    } else if (bl.kind === "struct" || bl.kind === "origin") {
      textBox(s, bl.paras, x0, y, IW, bl.h + 0.02, tb);
    } else if (bl.kind === "parts") {
      bl.rows.forEach((row, ri) => {
        for (const u of row) {
          const yy = y + ri * bl.rowH;
          const px0 = x0 + u.x;
          // part chars that have a card get an underline cue inside the pill plus an invisible slide link over them
          const runs = [];
          const hits = [...u.p.part].map((c) => ({ c, lk: link(c) }));
          hits.forEach(({ c, lk }) => runs.push({ text: c, font: HANJA, fsz: 14, ul: !!lk }));
          runs.push({ text: " ", font: HANJA, fsz: 14 }, { text: u.p.role, fsz: 12 });
          chip(s, "", px0, yy + 0.02, ROLE[u.p.role] || C.mute, { solid: true, h: 0.26, w: u.pw, runs });
          if (hits.length === 1 && hits[0].lk) L.link(s, px0, yy + 0.02, u.pw, 0.26, hits[0].lk.slide, hits[0].lk.tip);
          else {
            let hx = px0 + 0.12;   // pill text is centred, so it starts half the 0.24 padding in
            for (const { c, lk } of hits) {
              const cw = runW(c, 14, true);
              if (lk) L.link(s, hx, yy + 0.02, cw, 0.26, lk.slide, lk.tip);
              hx += cw;
            }
          }
          s.addText(u.p.note, { x: x0 + u.x + u.pw + 0.07, y: yy + 0.01, w: u.nw + 0.1, h: 0.28, fontFace: FONT, fontSize: 12, color: C.ink2, margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: L.LS });
        }
      });
    } else if (bl.kind === "words") {
      s.addShape("line", { x: x0, y: y - 0.05, w: IW, h: 0, line: { color: C.line, width: 0.75 } });
      textBox(s, bl.paras, x0, y, IW, bl.h + 0.02, tb);
    } else if (bl.kind === "tip") {
      s.addShape("rect", { x: x0, y, w: IW, h: bl.h, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.6), width: 0.75 } });
      textBox(s, bl.paras, x0 + 0.1, y + 0.07, IW - 0.2, bl.h - 0.12, tb);
    } else if (bl.kind === "conf") {
      s.addShape("rect", { x: x0, y, w: IW, h: bl.h, fill: { color: C.sealSoft }, line: { color: C.sealInk, width: 0.75 } });
      textBox(s, bl.paras, x0 + 0.1, y + 0.07, IW - 0.2, bl.h - 0.12, tb);
    }
  }
  return ins;   // y of each block (for the annotated sample card on the how-to page)
}

// A card that is taller than a whole page (only possible when every field sits at its maximum length) is cut between
// blocks into frames; each continuation frame gets a one-line "이어서" label. Normal cards are a single atomic section.
const CONT_H = 0.36;
function cardSections(ch, base, color, cap) {
  const plan = cardPlan(ch, base, color);
  const one = (pl) => ({ h: pl.cardH + GAP, kind: "card", plan: pl, draw: (s, y) => drawCard(s, pl, y) });
  if (plan.cardH <= cap) return [one({ ...plan, h: plan.cardH + GAP })];
  const groups = [[]];
  for (const bl of plan.blocks) {
    const g = groups[groups.length - 1], lab = groups.length > 1 ? CONT_H : 0;
    if (g.length && PAD_T + lab + (bl.y + bl.h - g[0].y) + PAD_B > cap) groups.push([bl]); else g.push(bl);
  }
  return groups.map((g, i) => {
    const lab = i ? CONT_H : 0, last = g[g.length - 1];
    return one({ ...plan, blocks: g, shift: PAD_T + lab - g[0].y, cont: i > 0, cardH: PAD_T + lab + (last.y + last.h - g[0].y) + PAD_B });
  });
}
const cardSection = (ch, base, color, cap = 1e9) => cardSections(ch, base, color, cap)[0];

// ---------------------------------------------------------------- bundle header (first page of a bundle)
function headerSection(bundle, content, desk, { count, idxInDesk, deskTotal }) {
  const color = desk.color;
  const themeP = [P(content.theme || bundle.theme || "", 12)];
  const themeH = textH(themeP, CW - 0.2);
  const stripH = 0.98 + themeH + 0.16;
  // newspaper clipping: serif headline + gloss
  const hl = content.headline || { text: "", gloss: "" };
  const hlP = [{ runs: [{ t: hl.text, fsz: 18, bold: true, font: HANJA, color: C.ink }], after: 0, indent: 0 }];
  const glP = [{ runs: [{ t: "풀이 ", fsz: 12, bold: true, color: C.sealInk }, { t: hl.gloss, fsz: 12, color: C.ink2 }], after: 0, indent: 0 }];
  const bw = CW - 0.4;
  const hlH = textH(hlP, bw), glH = textH(glP, bw);
  const boxH = 0.14 + 0.28 + 0.04 + hlH + 0.1 + glH + 0.14;
  const total = stripH + 0.16 + boxH + GAP;
  return {
    h: total, kind: "header", stripH,
    draw(s, y) {
      s.addShape("rect", { x: 0, y: 0, w: L.W, h: stripH, fill: { color }, line: { color, width: 0 } });
      const isExt = bundle.tier === "ext", room = CW - (isExt ? 1.75 : 1.0);
      const deskLabel = runW(`${desk.name} 데스크 · ${bundle.id}`, 12, true) + 0.05 <= room ? desk.name : desk.short;   // long desk names step aside for the tag
      s.addText(`${deskLabel} 데스크 · ${bundle.id}`, { x: MX, y: 0.16, w: room, h: 0.26, fontFace: FONT, fontSize: 12, bold: true, color: "FFFFFF", margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
      s.addText(`${count}자`, { x: L.W - MX - 0.9, y: 0.16, w: 0.9, h: 0.26, fontFace: FONT, fontSize: 12, bold: true, color: "FFFFFF", margin: 0, valign: "middle", align: "right", lineSpacingMultiple: L.LS });
      if (isExt) chip(s, LEVEL.ext.label, L.W - MX - 0.9 - 0.62 - 0.08, 0.15, LEVEL.ext.color, { solid: false, h: 0.27, w: 0.62 });
      s.addText(content.name || bundle.name, { x: MX, y: 0.44, w: CW, h: 0.5, fontFace: FONT, fontSize: 24, bold: true, color: "FFFFFF", margin: 0, valign: "middle", wrap: false, lineSpacingMultiple: L.LS });
      textBox(s, themeP, MX, 0.98, CW - 0.2, themeH + 0.02, { color: "FFFFFF" });
      const by = stripH + 0.16;
      s.addShape("rect", { x: MX, y: by, w: CW, h: boxH, fill: { color: C.paper2 }, line: { color: C.ink, width: 1.5 } });
      s.addShape("rect", { x: MX + 0.06, y: by + 0.06, w: CW - 0.12, h: boxH - 0.12, fill: { type: "none" }, line: { color: C.ink, width: 0.5 } });
      s.addText("오늘의 제목", { x: MX + 0.2, y: by + 0.14, w: 2.0, h: 0.28, fontFace: FONT, fontSize: 12, bold: true, color: C.sealInk, margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
      let yy = by + 0.14 + 0.28 + 0.04;
      textBox(s, hlP, MX + 0.2, yy, bw, hlH + 0.02);
      yy += hlH + 0.1;
      textBox(s, glP, MX + 0.2, yy, bw, glH + 0.02);
    },
  };
}

// ---------------------------------------------------------------- recap tiles (also the filler when no card fits under the header)
function tilesPlan(chars, color) {
  const maxW = Math.max(...chars.map((c) => runW(c.hun_eum, 12, true)));
  const cols = maxW <= 0.86 ? 5 : maxW <= 1.1 ? 4 : 3;
  const gap = 0.08, tw = (CW - gap * (cols - 1)) / cols, th = 0.66;
  const rows = Math.ceil(chars.length / cols);
  const draw = (s, y) => {
    chars.forEach((c, i) => {
      const x = MX + (i % cols) * (tw + gap), yy = y + Math.floor(i / cols) * (th + gap);
      s.addShape("rect", { x, y: yy, w: tw, h: th, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.55), width: 0.75 } });
      s.addText(c.char, { x, y: yy + 0.02, w: tw, h: 0.38, fontFace: HANJA, fontSize: 22, bold: true, color: C.ink, align: "center", valign: "middle", margin: 0 });
      s.addText(c.hun_eum, { x, y: yy + 0.4, w: tw, h: 0.24, fontFace: FONT, fontSize: 12, color: C.ink2, align: "center", valign: "middle", margin: 0, wrap: false, lineSpacingMultiple: L.LS });
    });
  };
  return { h: rows * th + (rows - 1) * gap, draw };
}

function titleRow(s, text, y, color, note) {
  s.addText(text, { x: MX, y, w: CW, h: 0.34, fontFace: FONT, fontSize: 16, bold: true, color, margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
  if (note) s.addText(note, { x: MX, y, w: CW, h: 0.34, fontFace: FONT, fontSize: 12, color: C.mute, align: "right", margin: 0, valign: "middle", lineSpacingMultiple: L.LS });
}

function recapSection(content, color) {
  const tiles = tilesPlan(content.chars, color);
  const storyP = [{ runs: [{ t: "이어서 외우기 ", fsz: 12, bold: true, color }, { t: content.story, fsz: 12, color: C.ink }], after: 0, indent: 0 }];
  const storyH = textH(storyP, CW - 0.3) + 0.2;
  const h = 0.42 + tiles.h + 0.12 + storyH;
  return {
    h: h + GAP, kind: "recap",
    draw(s, y) {
      titleRow(s, "묶음 정리", y, color, `${content.chars.length}자`);
      tiles.draw(s, y + 0.42);
      const sy = y + 0.42 + tiles.h + 0.12;
      s.addShape("rect", { x: MX, y: sy, w: CW, h: storyH, fill: { color: tint(color, 0.92) }, line: { color, width: 1 } });
      textBox(s, storyP, MX + 0.15, sy + 0.1, CW - 0.3, storyH - 0.14);
    },
  };
}

function overviewSection(content, color) {
  const tiles = tilesPlan(content.chars, color);
  return {
    h: 0.42 + tiles.h + GAP, kind: "overview",
    draw(s, y) { titleRow(s, "이 묶음의 글자", y, color, `${content.chars.length}자`); tiles.draw(s, y + 0.42); },
  };
}

module.exports = { GAP, IW, setResolver, cardPlan, drawCard, cardSection, cardSections, headerSection, recapSection, overviewSection, titleRow };
