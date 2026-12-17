// Shared tokens + helpers for the portrait (5.625 x 10 in, 9:16) "한자 부수 박살내기" deck.
// Design world: a calligrapher's study - warm rice-paper cream, sumi (ink) black, one vermilion seal accent.
// Each of the 6 big groups gets its own muted colour so a reader always knows where they are in the 214.
// Repo rules honoured: headline 24-32pt, title 16-18pt, body >= 14pt (user: "본문도 14pt 이상"), hanja >= 22pt,
// line spacing 1.2, hanging indent on bullets, no Microsoft logo in this book (explicit user exception).
const fs = require("fs");
const path = require("path");

const W = 5.625, H = 10, MX = 0.35, CW = W - 2 * MX;
const FONT = "Malgun Gothic";       // body
const HANJA = "Batang";             // hanja glyphs (serif looks like a printed hanja textbook)
const LS = 1.2;                     // line spacing multiple (repo rule)

const C = {
  paper: "FBF6EA", paper2: "F3EAD5", ink: "1F1A17", ink2: "3A322C", mute: "6E645B", line: "DCCFB4", white: "FFFFFF",
  seal: "C8372D", sealSoft: "F7DEDA",
};
// 1차 group colours (taxonomy.json `color`)
const GROUP = {
  rose: "B03A5B", teal: "1F7A78", amber: "B8780F", green: "468239", azure: "2D6CB5", violet: "7550B8",
};
const LEVEL = {   // 교육부 기초한자 1800 (중학 900 + 고교 900)
  mid: { label: "중학 한자", color: "3C8D5A" },
  high: { label: "고교 한자", color: "2D6CB5" },
  none: { label: "1800자 밖", color: "7A6F66" },
};
const USAGE = {
  modern: { label: "현대 상용", color: "5C5047" },
  limited: { label: "제한 사용", color: "B8780F" },
  archaic: { label: "고어", color: "8A4B2A" },
  dead: { label: "사어", color: "7A1F1F" },
};

function tint(hex, f) {   // mix with white: f=0 -> hex, f=1 -> white
  const n = parseInt(hex, 16), c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * f));
  return c.map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase();
}

// ---- text-height estimator (used by the page planner; calibrated against soffice renders) ----
const cwidth = (ch, fsz) => {
  const c = ch.codePointAt(0), u = fsz / 72;
  if (c >= 0x2e80) return u * 1.0;
  if (ch === " ") return u * 0.3;
  if (/[0-9]/.test(ch)) return u * 0.56;
  if (/[A-Z]/.test(ch)) return u * 0.64;
  if (/[.,·:;()\[\]\-]/.test(ch)) return u * 0.38;
  return u * 0.54;
};
const PITCH = 0.0225;                                   // inches of line pitch per pt at LS 1.2 (Korean fonts)
function nLines(text, fsz, w) {
  return String(text).split("\n").reduce((a, p) => {
    const tw = [...p].reduce((s, ch) => s + cwidth(ch, fsz), 0);
    return a + Math.max(1, Math.ceil((tw * 1.1) / w));   // word-wrap (eojeol) wastes ~10 %
  }, 0);
}
const textH = (text, fsz, w) => nLines(text, fsz, w) * fsz * PITCH;
const chipW = (text, fsz = 12) => [...text].reduce((s, ch) => s + cwidth(ch, fsz), 0) * 1.08 + 0.36;   // bold glyphs render wider than the estimate; avoid wrapping

// ---- elements ----
// The Microsoft logo was removed from this book at the user's request (the global deck rule is overridden for hanja/).
function logo() {}

function chip(slide, text, x, y, color, { fsz = 12, h = 0.27, solid = true, w } = {}) {
  const ww = w || chipW(text, fsz);
  slide.addText(text, {
    x, y, w: ww, h, shape: "roundRect", rectRadius: 0.1, fontFace: FONT, fontSize: fsz, bold: true, align: "center", valign: "middle", margin: 0, wrap: false,
    color: solid ? "FFFFFF" : color, fill: solid ? { color } : { color: tint(color, 0.88) }, line: { color, width: solid ? 0 : 0.75 },
  });
  return ww;
}

// footer: book title + page number + a thin progress track (radical n of 214)
function footer(slide, n, { prog } = {}) {
  slide.addText("한자 부수 박살내기", { x: MX, y: 9.68, w: 2.6, h: 0.2, fontFace: FONT, fontSize: 10, color: C.mute, margin: 0 });
  slide.addText(String(n), { x: W - MX - 0.8, y: 9.68, w: 0.8, h: 0.2, fontFace: FONT, fontSize: 10, color: C.mute, align: "right", margin: 0 });
  if (prog != null) {
    slide.addShape("rect", { x: MX, y: 9.92, w: CW, h: 0.035, fill: { color: C.line }, line: { color: C.line, width: 0 } });
    slide.addShape("rect", { x: MX, y: 9.92, w: Math.max(0.03, CW * prog), h: 0.035, fill: { color: C.seal }, line: { color: C.seal, width: 0 } });
  }
}

// section header: small colour dot + 16pt bold title (+ optional right-aligned note)
function secHead(slide, text, x, y, color, { w = CW, note } = {}) {
  slide.addShape("ellipse", { x, y: y + 0.07, w: 0.14, h: 0.14, fill: { color }, line: { color, width: 0 } });
  slide.addText(text, { x: x + 0.24, y, w: w - 0.24, h: 0.3, fontFace: FONT, fontSize: 16, bold: true, color: C.ink, margin: 0, valign: "middle" });
  if (note) slide.addText(note, { x, y, w, h: 0.3, fontFace: FONT, fontSize: 12, color: C.mute, align: "right", margin: 0, valign: "middle" });
}

const imgExists = (p) => fs.existsSync(p);
const IMG = path.resolve(__dirname, "..", "images");

module.exports = { W, H, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, USAGE, tint, cwidth, nLines, textH, chipW, PITCH, logo, chip, footer, secHead, imgExists, IMG };
