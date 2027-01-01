// Shared tokens + helpers for the portrait (5.625 x 10 in, 9:16) "상용 한자 박살내기" deck.
// Design world: a newspaper reading room - warm newsprint paper, indigo-black ink, one vermilion seal accent,
// and one muted-but-readable colour per desk (신문 지면) so the reader always knows which desk they are in.
// Repo/user rules honoured: headline 24-32pt, title 16-18pt, body >= 12pt (never shrunk: overflow splits the page),
// line spacing 1.2 on every text box, hanging indent on bullets, author "Microsoft Korea STU",
// NO Microsoft logo in this book (explicit user exception, same as the sibling docs/hanja/deck).
const fs = require("fs");
const path = require("path");

const W = 5.625, H = 10, MX = 0.3, CW = W - 2 * MX;
const FONT = "Malgun Gothic";       // body (render preview maps it to Noto Sans CJK KR, see fonts.conf)
const HANJA = "Batang";             // hanja glyphs: Myeongjo/serif, like a printed hanja textbook (-> Noto Serif CJK KR)
const LS = 1.2;                     // line spacing multiple (repo rule)

const C = {
  paper: "F6F1E7", paper2: "ECE3CE", card: "FFFCF5", ink: "1B2340", ink2: "3A425E", mute: "5A6078", line: "D8CDB4",
  white: "FFFFFF", seal: "C8412B",   // seal = fills/blocks only (4.4:1 on paper)
  sealInk: "AE3620",                 // seal for TEXT: >= 4.5:1 on paper, card and paper2
  sealSoft: "F8E5DF", night: "0E1326",
};

// 10 desks (신문 지면). Colours are AA (>= 4.5:1) for text on paper and for white text on a solid fill.
const DESKS = [
  { id: "pol", name: "정치·행정", short: "정치", color: "283B8C" },
  { id: "eco", name: "경제·산업·금융", short: "경제", color: "566F0F" },
  { id: "soc", name: "사회·법·사건사고", short: "사회", color: "B0262C" },
  { id: "int", name: "국제·외교·안보", short: "국제", color: "0A6E73" },
  { id: "cul", name: "문화·교육·종교·예술", short: "문화", color: "7A3FB0" },
  { id: "sci", name: "과학·기술·자연·환경", short: "과학", color: "1A6BB2" },
  { id: "med", name: "건강·인체·의료", short: "건강", color: "177840" },
  { id: "liv", name: "생활·가정·인물·관계", short: "생활", color: "B04E15" },
  { id: "num", name: "수·시간·방향·위치·정도", short: "수·때", color: "87650A" },
  { id: "act", name: "행위·상태(동사·형용사·감정·성품)", short: "행위", color: "B02A72" },
];
const DESK_BY_ID = Object.fromEntries(DESKS.map((d) => [d.id, d]));
const UNKNOWN_DESK = (id) => ({ id, name: id, short: id, color: "5A6078" });

// ext = the 1,200 chars outside the Ministry of Education 1,800: vermilion seal colour (AA for white text), so the badge reads as
// the book's "stamp" on any desk colour. Its 급수 chip (한국어문회) is the outlined variant of the same colour.
const LEVEL = { mid: { label: "중학", color: "2E6B43" }, high: { label: "고교", color: "2B5C9E" }, ext: { label: "확장", color: "AE3620" } };
const ROLE = { 뜻: "B03A26", 음: "1B2340", 모양: "5A6078" };   // part-role chip colours (white text, all AA)

function tint(hex, f) {   // mix with white: f=0 -> hex, f=1 -> white
  const n = parseInt(hex, 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * f));
  return c.map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase();
}

// ---------- text-height estimator (the page planner needs heights before any slide exists) ----------
// Widths: Hangul/hanja/full-width = 1 em; Latin proportional. Line pitch = what PowerPoint draws for Malgun Gothic at
// 120 % (natural line 1.34 em * 1.2 = 1.61 em); LibreOffice with Noto CJK is ~11 % tighter, so the preview has slack.
const PITCH = 0.0225;       // inches of line pitch per pt of font size at LS 1.2
function cwidth(ch, fsz, bold) {
  const c = ch.codePointAt(0), u = fsz / 72, b = bold ? 1.05 : 1;
  if (c >= 0x2e80 || (c >= 0x1100 && c <= 0x11ff) || (c >= 0xac00 && c <= 0xd7af)) return u * b;
  if (ch === " ") return u * 0.28;
  if (c < 0x80) {
    if (/[0-9]/.test(ch)) return u * 0.58 * b;
    if (/[A-Z]/.test(ch)) return u * 0.66 * b;
    if (/[a-z]/.test(ch)) return u * 0.56 * b;
    if (/[.,:;'!|]/.test(ch)) return u * 0.32 * b;
    return u * 0.4 * b;
  }
  if (/[“”‘’]/.test(ch)) return u * 0.6 * b;
  if (c === 0xb7) return u * 0.55 * b;
  return u * b;   // arrows, ≠, ▸, —, … : assume full width (conservative)
}
const runW = (text, fsz, bold) => [...String(text)].reduce((s, ch) => s + cwidth(ch, fsz, bold), 0);

// paras: [{runs:[{t, fsz, bold, br}], after(pt), indent(pt)}]; run.br = forced line break before the run (a:br).
// Greedy word wrap on spaces; words wider than a line break per character (conservative for both PowerPoint and LO).
function layoutLines(paras, w) {
  const lines = [];                       // {fsz, para}
  paras.forEach((p, pi) => {
    const avail = w - (p.indent || 0) / 72 - 0.03;
    let cur = null;
    const newLine = () => { cur = { x: 0, fsz: 0, pi }; lines.push(cur); };
    newLine();
    const place = (word, fsz, bold, spaceBefore) => {
      const ww = runW(word, fsz, bold), sp = spaceBefore ? cwidth(" ", fsz, bold) : 0;
      if (cur.x > 0 && cur.x + sp + ww > avail) { newLine(); }
      else cur.x += sp;
      if (ww > avail) {   // very long token: break per character
        for (const ch of [...word]) {
          const cwid = cwidth(ch, fsz, bold);
          if (cur.x + cwid > avail) newLine();
          cur.x += cwid; cur.fsz = Math.max(cur.fsz, fsz);
        }
        return;
      }
      cur.x += ww; cur.fsz = Math.max(cur.fsz, fsz);
    };
    p.runs.forEach((r, ri) => {
      if (r.br && ri > 0 && cur.x > 0) newLine();
      const parts = String(r.t).split(/( +)/);
      let pendingSpace = false;
      parts.forEach((tok) => {
        if (tok === "") return;
        if (/^ +$/.test(tok)) { pendingSpace = true; return; }
        place(tok, r.fsz, r.bold, pendingSpace && cur.x > 0); pendingSpace = false;
      });
      if (pendingSpace) cur.x += cwidth(" ", r.fsz, r.bold);
      cur.fsz = Math.max(cur.fsz, r.fsz);
    });
  });
  return lines;
}
function textH(paras, w) {
  const lines = layoutLines(paras, w);
  const after = paras.reduce((s, p) => s + (p.after || 0) / 72, 0);
  return lines.reduce((s, l) => s + (l.fsz || 12) * PITCH, 0) + after;
}
const P = (t, fsz = 12, o = {}) => ({ runs: [{ t, fsz, bold: !!o.bold }], after: o.after || 0, indent: o.indent || 0 });
const simpleH = (text, fsz, w, bold) => textH([P(text, fsz, { bold })], w);

// Splits a run's text into [{t, link}] where every character the resolver accepts becomes its own run carrying `link`
// ({slide, tip}); all other text stays in plain runs. The estimator never sees the split (it measures the unsplit paras).
function splitLinks(text, linkOf) {
  const out = [];
  for (const ch of String(text)) {
    const lk = linkOf(ch);
    const prev = out[out.length - 1];
    if (!lk) { if (prev && !prev.link) prev.t += ch; else out.push({ t: ch, link: null }); }
    else out.push({ t: ch, link: lk });
  }
  return out.length ? out : [{ t: "", link: null }];
}

// paras -> pptxgenjs run array (same structure the estimator used, so layout and estimate cannot drift).
// base.linkOf(char) -> {slide, tip} | null turns single hanja into internal slide links (run-level hyperlink, colour base.linkColor).
function toRuns(paras, base = {}) {
  const out = [];
  paras.forEach((p, pi) => {
    const last = pi === paras.length - 1;
    p.runs.forEach((r, ri) => {
      const pieces = base.linkOf ? splitLinks(r.t, base.linkOf) : [{ t: String(r.t), link: null }];
      pieces.forEach((pc, k) => {
        const o = { fontFace: r.font || FONT, fontSize: r.fsz, bold: !!r.bold, color: r.color || base.color || C.ink2, lineSpacingMultiple: LS };
        if (p.after) o.paraSpaceAfter = p.after;
        if (p.bullet) o.bullet = { characterCode: p.bullet, indent: p.indent || 14 };
        if (r.br && ri > 0 && k === 0) o.softBreakBefore = true;
        if (ri === p.runs.length - 1 && !last && k === pieces.length - 1) o.breakLine = true;
        // explicit run colour + pptxgenjs' hlinkClr="tx" extension make PowerPoint 365 keep this colour (theme hlink is patched too)
        if (pc.link) { o.hyperlink = { slide: pc.link.slide, tooltip: pc.link.tip }; o.color = base.linkColor || o.color; }
        out.push({ text: pc.t, options: o });
      });
    });
  });
  return out;
}
function textBox(slide, paras, x, y, w, h, opt = {}) {   // opt: color, valign, align, wrap, fill, linkOf, linkColor
  slide.addText(toRuns(paras, opt), {
    x, y, w, h, margin: 0, valign: opt.valign || "top", align: opt.align || "left", fontFace: FONT, wrap: opt.wrap !== false,
    ...(opt.fill ? { fill: { color: opt.fill } } : {}),
  });
}

const chipW = (text, fsz = 12, bold = true, pad = 0.26) => runW(text, fsz, bold) + pad;

// ---------- elements ----------
// runs: [{text, font, fsz, ul}] - ul underlines the run (used as the "this hanja is a link" cue inside part chips)
function chip(slide, text, x, y, color, { fsz = 12, h = 0.26, solid = true, w, runs } = {}) {
  const ww = w || chipW(runs ? runs.map((r) => r.text).join("") : text, fsz);
  const col = solid ? "FFFFFF" : color;
  const content = runs ? runs.map((r) => ({ text: r.text, options: { fontFace: r.font || FONT, fontSize: r.fsz || fsz, bold: true, color: col, ...(r.ul ? { underline: { style: "sng" } } : {}) } })) : text;
  slide.addText(content, {
    x, y, w: ww, h, shape: "roundRect", rectRadius: 0.08, fontFace: FONT, fontSize: fsz, bold: true, align: "center", valign: "middle", margin: 0, wrap: false,
    color: col, fill: solid ? { color } : { color: tint(color, 0.9) }, line: { color, width: solid ? 0 : 0.75 },
  });
  return ww;
}

// footer (exempt from the size rule): small book title + desk/section name on the left, page number on the right.
function footer(slide, n, label, { dark = false } = {}) {
  const col = dark ? "E8E2D2" : C.mute;
  if (!dark) slide.addShape("line", { x: MX, y: 9.62, w: CW, h: 0, line: { color: C.line, width: 0.75 } });
  slide.addText(`상용 한자 박살내기 · ${label}`, { x: MX, y: 9.68, w: 3.8, h: 0.2, fontFace: FONT, fontSize: 10, color: col, margin: 0, valign: "middle", lineSpacingMultiple: LS });
  slide.addText(String(n), { x: W - MX - 0.8, y: 9.68, w: 0.8, h: 0.2, fontFace: FONT, fontSize: 10, color: col, align: "right", margin: 0, valign: "middle", lineSpacingMultiple: LS });
}

// Smooth vertical dark gradient. pptxgenjs has no gradient fill and stacked translucent strips show seams, so a tiny
// RGBA PNG (2 x 128, alpha ramp a0% -> a1% opacity) is encoded here and stretched over the band.
const CRC = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(buf) { let c = 0xffffffff; for (const b of buf) c = CRC[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function pngChunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, "ascii"), data]), crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}
const gradCache = {};
function gradientData(a0, a1, color) {
  const key = `${a0}/${a1}/${color}`;
  if (gradCache[key]) return gradCache[key];
  const w = 2, h = 128, rgb = [0, 2, 4].map((i) => parseInt(color.slice(i, i + 2), 16));
  const raw = Buffer.alloc(h * (1 + w * 4));
  for (let y = 0; y < h; y++) {
    const o = y * (1 + w * 4), a = Math.round(((a0 + (a1 - a0) * (y / (h - 1))) / 100) * 255);
    raw[o] = 0;
    for (let x = 0; x < w; x++) raw.set([...rgb, a], o + 1 + x * 4);
  }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr.set([8, 6, 0, 0, 0], 8);
  const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), pngChunk("IHDR", ihdr), pngChunk("IDAT", require("zlib").deflateSync(raw)), pngChunk("IEND", Buffer.alloc(0))]);
  return (gradCache[key] = "image/png;base64," + png.toString("base64"));
}
function gradient(slide, y0, y1, a0, a1, color = C.night) {   // a0/a1 = opacity % at y0 / y1
  slide.addImage({ data: gradientData(a0, a1, color), x: 0, y: y0, w: W, h: y1 - y0 });
}

// Flows [{key, items}] groups (each drawn as rows of `cols` cells) onto pages of height top..bottom. Returns pages as arrays of
// {key, items (the slice on this page), y, cont (continuation of a group split across pages)}.
function paginateGroups(groups, { cols, rowH, gap, top, bottom }) {
  const fit = (from) => Math.floor((bottom - from) / rowH + 1e-9), rowsOnEmptyPage = fit(top);
  const pages = [];
  let cur = [], y = top;
  const next = () => { pages.push(cur); cur = []; y = top; };
  for (const g of groups) {
    let items = g.items, cont = false;
    while (items.length) {
      const need = Math.ceil(items.length / cols), free = cur.length ? fit(y) : rowsOnEmptyPage;
      if (need > free && cur.length && (need <= rowsOnEmptyPage || free < 2)) { next(); continue; }
      const take = Math.min(need, cur.length ? free : rowsOnEmptyPage), part = items.slice(0, take * cols);
      cur.push({ key: g.key, items: part, y, cont });
      y += take * rowH + gap;
      items = items.slice(part.length); cont = true;
      if (items.length) next();
    }
  }
  if (cur.length) pages.push(cur);
  return pages;
}

const imgExists = (p) => fs.existsSync(p);

// invisible click target that jumps to another slide (a shape-level hyperlink: no underline, no theme-colour change)
const PIXEL = "image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4//8/IwAI/QL/1vP/NwAAAABJRU5ErkJggg==";
function link(slide, x, y, w, h, targetSlide, tooltip) {
  if (!targetSlide) return;
  slide.addImage({ data: PIXEL, x, y, w, h, hyperlink: { slide: targetSlide, tooltip: tooltip || "" } });
}

module.exports = {
  W, H, MX, CW, FONT, HANJA, LS, C, DESKS, DESK_BY_ID, UNKNOWN_DESK, LEVEL, ROLE, tint, cwidth, runW, layoutLines, textH, simpleH, P, toRuns, textBox,
  chipW, PITCH, chip, footer, gradient, imgExists, link, paginateGroups,
};
