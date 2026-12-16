// Radical page planner/renderer. One radical -> 1..3 portrait pages.
// Each section is {h, draw(slide, y)}; sections are packed greedily into pages, so the planner (which only needs the
// heights, estimated with lib.textH) can run before any slide exists - build.js uses that to print page numbers in the TOC/index.
const fs = require("fs");
const path = require("path");
const L = require("./lib");
const { W, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, USAGE, tint, textH, chipW, chip, secHead, IMG } = L;

const TOP1 = 0.62;         // first page content top (below the group chip + logo row)
const TOP2 = 1.32;         // continuation pages (below the title row)
const BOTTOM = 9.55;       // keep clear of the footer (page number + progress track)
const GAP = 0.16;

const strokeDir = path.join(IMG, "strokes");
let strokeIndex = null;
const pngSize = (f) => { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };

function para(text, opt = {}) {   // single run text box helper
  return { text, options: { fontFace: FONT, fontSize: 14, color: C.ink2, lineSpacingMultiple: LS, ...opt } };
}

// ---------- sections ----------
function hero(r, color, eduLevel) {
  const h = 2.15;
  return {
    h: h + GAP, draw(s, y, { base }) {
      s.addShape("roundRect", { x: MX, y, w: CW, h, rectRadius: 0.12, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.55), width: 1 } });
      s.addText(r.char, { x: MX + 0.05, y: y + 0.1, w: 2.0, h: 1.95, fontFace: HANJA, fontSize: 96, color: C.ink, align: "center", valign: "middle", margin: 0 });
      const cx = MX + 2.1, cw = CW - 2.2;
      const fsz = [...r.hun_eum].length * 0.39 > cw ? 24 : 28;
      const nl = L.nLines(r.hun_eum, fsz, cw);
      s.addText(r.hun_eum, { x: cx, y: y + 0.14, w: cw, h: nl * 0.48, fontFace: FONT, fontSize: fsz, bold: true, color: tint(color, 0.0), margin: 0, valign: "top", lineSpacingMultiple: 1.0 });
      s.addText(r.names, { x: cx, y: y + 0.14 + nl * 0.48 + 0.04, w: cw, h: 0.6, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "top", lineSpacingMultiple: LS });
      const strokes = base.strokes === base.stroke_count_drawn || !base.stroke_count_drawn ? `${base.strokes}획` : `${base.strokes}획(모양 ${base.stroke_count_drawn})`;
      const chips = [[`부수 ${r.no}/214`, "5C5047"], [strokes, "5C5047"], [LEVEL[eduLevel].label, LEVEL[eduLevel].color], [USAGE[r.usage].label, USAGE[r.usage].color]];
      let px = cx, py = y + 1.42;
      for (const [t, col] of chips) {
        const cwid = chipW(t);
        if (px + cwid > cx + cw + 0.02) { px = cx; py += 0.33; }
        chip(s, t, px, py, col); px += cwid + 0.08;
      }
    },
  };
}

function illus(r, color) {
  const f = path.join(IMG, `scene_r${String(r.no).padStart(3, "0")}.jpg`);
  if (!r.scene || !fs.existsSync(f)) return null;
  const w = 4.3, h = 2.15;
  return {
    h: h + GAP + 0.04, draw(s, y) {
      const x = MX + (CW - w) / 2;
      s.addImage({ path: f, x, y, w, h });
      s.addShape("rect", { x, y, w, h, fill: { type: "none" }, line: { color: tint(color, 0.45), width: 1 } });
    },
  };
}

function strokes(r, base, color) {
  const f = path.join(strokeDir, `U${r.char.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}.png`);
  if (!fs.existsSync(f)) return null;
  const [pw, ph] = pngSize(f), cols = pw / 200, rows = ph / 200;
  const cell = Math.min(0.9, CW / cols), w = cols * cell, h = rows * cell;
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "필순 · 한 획씩 따라 쓰기", MX, y, color, { note: base.strokes === base.stroke_count_drawn ? `${base.strokes}획` : `글자 모양 ${base.stroke_count_drawn}획` });
      s.addImage({ path: f, x: MX, y: y + 0.36, w, h });
    },
  };
}

function origin(r, color) {
  const bw = CW - 0.3, th = textH(r.origin, 14, bw);
  const h = th + 0.2;
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "왜 이런 모양일까?", MX, y, color);
      chip(s, r.formation, MX + CW - chipW(r.formation) - 0.0, y + 0.02, color, { solid: false });
      s.addShape("roundRect", { x: MX, y: y + 0.36, w: CW, h, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line, width: 0.75 } });
      s.addText(r.origin, { x: MX + 0.15, y: y + 0.36, w: bw, h, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: LS });
    },
  };
}

function usageNote(r, color) {
  if (!r.usage_note) return null;
  const bw = CW - 0.3, th = textH(r.usage_note, 14, bw);
  const col = USAGE[r.usage].color;
  return {
    h: th + 0.24 + GAP, draw(s, y) {
      s.addShape("roundRect", { x: MX, y, w: CW, h: th + 0.24, rectRadius: 0.08, fill: { color: tint(col, 0.88) }, line: { color: col, width: 0.75 } });
      s.addText([{ text: `${USAGE[r.usage].label}  `, options: { bold: true, color: col } }, { text: r.usage_note, options: { color: C.ink2 } }],
        { x: MX + 0.15, y, w: bw, h: th + 0.24, fontFace: FONT, fontSize: 14, margin: 0, valign: "middle", lineSpacingMultiple: LS });
    },
  };
}

function variants(r, color) {
  if (!r.variants || !r.variants.length) return null;
  const rows = r.variants.map((v) => {
    const t = `${v.name} · ${v.where}`;
    return { v, t, h: Math.max(0.58, textH(t, 14, CW - 2.45) + 0.1) };
  });
  const h = rows.reduce((a, x) => a + x.h, 0);
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "모양이 달라도 같은 글자", MX, y, color);
      let yy = y + 0.36;
      for (const { v, t, h: rh } of rows) {
        s.addShape("roundRect", { x: MX, y: yy, w: CW, h: rh - 0.06, rectRadius: 0.08, fill: { color: tint(color, 0.93) }, line: { color: tint(color, 0.6), width: 0.75 } });
        s.addText(v.form, { x: MX + 0.05, y: yy, w: 0.8, h: rh - 0.06, fontFace: HANJA, fontSize: 28, color: C.ink, align: "center", valign: "middle", margin: 0 });
        s.addText(t, { x: MX + 0.95, y: yy, w: CW - 2.45, h: rh - 0.06, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: LS });
        if (v.example) {
          s.addText("예", { x: MX + CW - 1.25, y: yy, w: 0.3, h: rh - 0.06, fontFace: FONT, fontSize: 14, color: C.mute, margin: 0, valign: "middle" });
          s.addText(v.example, { x: MX + CW - 0.95, y: yy, w: 0.85, h: rh - 0.06, fontFace: HANJA, fontSize: 24, color: C.ink, align: "center", valign: "middle", margin: 0 });
        }
        yy += rh;
      }
    },
  };
}

function family(r, color, eduLevelOf) {
  const tw = CW - 0.95;
  const rows = r.family.map((f) => {
    const t = `${f.hun_eum} — ${f.why}`;
    return { f, t, h: Math.max(0.8, textH(t, 14, tw) + 0.14) };
  });
  const h = rows.reduce((a, x) => a + x.h, 0);
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "이 부수로 커지는 글자", MX, y, color, { note: `${r.family.length}자` });
      let yy = y + 0.36;
      for (const { f, t, h: rh } of rows) {
        s.addShape("roundRect", { x: MX, y: yy, w: CW, h: rh - 0.06, rectRadius: 0.08, fill: { color: C.white }, line: { color: C.line, width: 0.75 } });
        s.addText(f.char, { x: MX + 0.05, y: yy + 0.04, w: 0.75, h: 0.46, fontFace: HANJA, fontSize: 28, color: C.ink, align: "center", valign: "middle", margin: 0 });
        const lv = eduLevelOf(f.char), lc = LEVEL[lv];
        chip(s, lv === "none" ? "밖" : lv === "mid" ? "중학" : "고교", MX + 0.14, yy + 0.5, lc.color, { fsz: 12, h: 0.24, w: 0.55 });
        const [hun, ...rest] = t.split(" — ");
        s.addText([{ text: hun, options: { bold: true, color } }, { text: " — " + rest.join(" — "), options: { color: C.ink2 } }],
          { x: MX + 0.9, y: yy, w: tw, h: rh - 0.06, fontFace: FONT, fontSize: 14, margin: 0, valign: "middle", lineSpacingMultiple: LS });
        yy += rh;
      }
    },
  };
}

function words(r, color) {
  const tw = CW - 0.3;
  const rows = r.words.map((w) => {
    const t = `${w.word} (${w.reading}) ${w.meaning}`;
    return { w, h: Math.max(0.5, textH(t, 14, tw) + 0.16) };
  });
  const h = rows.reduce((a, x) => a + x.h, 0);
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "일상에서 만나는 낱말", MX, y, color);
      let yy = y + 0.36;
      for (const { w, h: rh } of rows) {
        s.addShape("roundRect", { x: MX, y: yy, w: CW, h: rh - 0.06, rectRadius: 0.08, fill: { color: tint(color, 0.93) }, line: { color: tint(color, 0.6), width: 0.75 } });
        s.addText([
          { text: w.word, options: { fontFace: HANJA, fontSize: 18, bold: true, color: C.ink } },
          { text: ` ${w.reading}  `, options: { bold: true, color } },
          { text: w.meaning, options: { color: C.ink2 } },
        ], { x: MX + 0.15, y: yy, w: tw, h: rh - 0.06, fontFace: FONT, fontSize: 14, margin: 0, valign: "middle", lineSpacingMultiple: LS });
        yy += rh;
      }
    },
  };
}

function tips(r, color) {
  const tw = CW - 0.3;
  const rows = r.tips.map((t) => ({ t, h: textH(t, 14, tw) + 0.62 }));
  const h = rows.reduce((a, x) => a + x.h, 0);
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "이렇게 외우자 · 연상 노하우", MX, y, color);
      let yy = y + 0.36;
      rows.forEach(({ t, h: rh }, i) => {
        s.addShape("roundRect", { x: MX, y: yy, w: CW, h: rh - 0.08, rectRadius: 0.08, fill: { color: tint(color, 0.9) }, line: { color: tint(color, 0.5), width: 0.75 } });
        chip(s, `연상 ${i + 1}`, MX + 0.15, yy + 0.12, color, { fsz: 12, h: 0.26 });
        s.addText(t, { x: MX + 0.15, y: yy + 0.44, w: tw, h: rh - 0.58, fontFace: FONT, fontSize: 14, color: C.ink, margin: 0, valign: "top", lineSpacingMultiple: LS });
        yy += rh;
      });
    },
  };
}

function confusable(r, color) {
  if (!r.confusable || !r.confusable.length) return null;
  const tw = CW - 1.0;
  const rows = r.confusable.map((c) => ({ c, h: Math.max(0.8, textH(c.diff, 14, tw) + 0.18) }));
  const h = rows.reduce((a, x) => a + x.h, 0);
  const warn = C.seal;
  return {
    h: 0.36 + h + GAP, draw(s, y) {
      secHead(s, "헷갈리는 글자", MX, y, warn);
      let yy = y + 0.36;
      for (const { c, h: rh } of rows) {
        s.addShape("roundRect", { x: MX, y: yy, w: CW, h: rh - 0.06, rectRadius: 0.08, fill: { color: C.sealSoft }, line: { color: warn, width: 0.75 } });
        s.addText(`${r.char} ≠ ${c.char}`, { x: MX + 0.05, y: yy, w: 0.9, h: rh - 0.06, fontFace: HANJA, fontSize: 22, color: C.ink, align: "center", valign: "middle", margin: 0 });
        s.addText(c.diff, { x: MX + 1.0, y: yy, w: tw - 0.05, h: rh - 0.06, fontFace: FONT, fontSize: 14, color: C.ink2, margin: 0, valign: "middle", lineSpacingMultiple: LS });
        yy += rh;
      }
    },
  };
}

function expand(r, color) {
  const tw = CW - 0.4, th = textH(r.expand, 14, tw);
  const h = th + 0.62;
  return {
    h: h + GAP, draw(s, y) {
      s.addShape("roundRect", { x: MX, y, w: CW, h, rectRadius: 0.1, fill: { color: tint(color, 0.0) }, line: { color, width: 0 } });
      s.addText("3,000자로 가는 길", { x: MX + 0.2, y: y + 0.1, w: tw, h: 0.32, fontFace: FONT, fontSize: 16, bold: true, color: C.white, margin: 0 });
      s.addText(r.expand, { x: MX + 0.2, y: y + 0.46, w: tw, h: h - 0.56, fontFace: FONT, fontSize: 14, color: C.white, margin: 0, valign: "top", lineSpacingMultiple: LS });
    },
  };
}

// Continuation pages repeat the compact identity block (badges + stroke order) so every page
// of a radical shows the writing order; its height shifts the content start (TOP2).
function stripFile(r) {
  return path.join(strokeDir, `U${r.char.codePointAt(0).toString(16).toUpperCase().padStart(4, "0")}.png`);
}
function contLayout(r) {
  const f = stripFile(r);
  if (!fs.existsSync(f)) return { top: 1.65, f: null };
  const [pw, ph] = pngSize(f), cols = pw / 200, rows = ph / 200;
  const cell = Math.min(0.5, CW / cols), w = cols * cell, h = rows * cell;
  return { top: 1.65 + h + 0.12, f, w, h };
}

// ---------- planner ----------
// returns [{sections, first}] pages for one radical
function planRadical(rec, base, group, sub, eduLevelOf) {
  const color = GROUP[group.color];
  const eduLevel = base.level || "none";
  const secs = [hero(rec, color, eduLevel), usageNote(rec, color), illus(rec, color), strokes(rec, base, color), origin(rec, color),
    variants(rec, color), family(rec, color, eduLevelOf), words(rec, color), expand(rec, color), tips(rec, color), confusable(rec, color)].filter(Boolean);
  const pages = [[]];
  let y = TOP1;
  for (const sc of secs) {
    const cur = pages[pages.length - 1];
    if (cur.length && y + sc.h - GAP > BOTTOM) { pages.push([]); y = contLayout(rec).top; }
    pages[pages.length - 1].push(sc);
    y += sc.h;
  }
  return pages;
}

function eduLevelOfBase(b) { return b.level || "none"; }

function drawRadicalPage(s, n, { rec, base, group, sub, idx, secs, pageNo, pageCount }) {
  const color = GROUP[group.color];
  s.background = { color: C.paper };
  const label = `${group.id} ${group.name} › ${sub.name}`;
  chip(s, label, MX, 0.2, color, { solid: true, h: 0.27 });
  L.logo(s);
  let y = TOP1;
  if (pageNo > 1) {
    s.addText([{ text: rec.char + " ", options: { fontFace: HANJA, fontSize: 26, color: C.ink } }, { text: `${rec.hun_eum}  ·  ${pageNo}/${pageCount}쪽`, options: { fontFace: FONT, fontSize: 16, bold: true, color } }],
      { x: MX, y: 0.6, w: CW, h: 0.55, margin: 0, valign: "middle" });
    const cl = contLayout(rec);
    const lv = LEVEL[eduLevelOfBase(base)], us = USAGE[rec.usage];
    let px = MX;
    for (const [t, col] of [[lv.label, lv.color], [us.label, us.color], [`${base.strokes}획`, "5C5047"]]) { const cw = chipW(t); chip(s, t, px, 1.2, col); px += cw + 0.08; }
    if (cl.f) s.addImage({ path: cl.f, x: MX, y: 1.65, w: cl.w, h: cl.h });
    y = cl.top;
  }
  for (const sc of secs) { sc.draw(s, y, { base }); y += sc.h; }
  L.footer(s, n, { prog: idx / 214 });
}

module.exports = { planRadical, drawRadicalPage };
