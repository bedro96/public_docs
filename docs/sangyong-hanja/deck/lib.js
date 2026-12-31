// Tokens and helpers for the portrait (5.625 x 10 in) "상용 한자 박살내기" deck.
// Same design world as ../../hanja/deck: rice-paper cream, sumi black, one vermilion seal accent.
const W = 5.625, H = 10, MX = 0.35, CW = W - 2 * MX;
const FONT = "Malgun Gothic";
const HANJA = "Batang";
const LS = 1.2;                     // line spacing multiple (repo rule)

const C = {
  paper: "FBF6EA", ink: "1F1A17", ink2: "3A322C", mute: "6E645B", line: "DCCFB4", white: "FFFFFF", seal: "C8372D",
};
const GROUP = { rose: "B03A5B", teal: "1F7A78", amber: "B8780F", green: "468239", azure: "2D6CB5", violet: "7550B8" };
const LEVEL = { mid: ["중학", "3C8D5A"], high: ["고교", "2D6CB5"], none: ["1800자 밖", "7A6F66"] };

function tint(hex, f) {   // mix with white: f=0 -> hex, f=1 -> white
  const n = parseInt(hex, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => Math.round(v + (255 - v) * f).toString(16).padStart(2, "0")).join("").toUpperCase();
}

// ---- text-height estimator (used by the page planner) ----
const cwidth = (ch, fsz) => {
  const u = fsz / 72;
  if (ch.codePointAt(0) >= 0x2e80) return u;
  if (ch === " ") return u * 0.3;
  if (/[.,·:;()\[\]\-]/.test(ch)) return u * 0.38;
  return u * 0.56;
};
const PITCH = 0.0225;               // inches of line pitch per pt at line spacing 1.2 (Korean fonts)
const nLines = (text, fsz, w) => String(text).split("\n").reduce((a, p) =>
  a + Math.max(1, Math.ceil(([...p].reduce((s, ch) => s + cwidth(ch, fsz), 0) * 1.1) / w)), 0);
const textH = (text, fsz, w) => nLines(text, fsz, w) * fsz * PITCH;

function chip(s, text, x, y, color, fsz = 12) {
  const w = [...text].reduce((a, ch) => a + cwidth(ch, fsz), 0) * 1.08 + 0.2;
  s.addText(text, {
    x, y, w, h: 0.27, shape: "roundRect", rectRadius: 0.1, fontFace: FONT, fontSize: fsz, bold: true, color: C.white,
    fill: { color }, line: { color, width: 0 }, align: "center", valign: "middle", margin: 0, wrap: false,
  });
  return w;
}

// small Microsoft logo (four-colour mark + wordmark), top-right of every content slide
function logo(s) {
  const x = W - MX - 1.08, y = 0.2, d = 0.085, g = 0.012;
  [["F25022", 0, 0], ["7FBA00", 1, 0], ["00A4EF", 0, 1], ["FFB900", 1, 1]].forEach(([c, i, j]) =>
    s.addShape("rect", { x: x + i * (d + g), y: y + j * (d + g), w: d, h: d, fill: { color: c }, line: { color: c, width: 0 } }));
  s.addText("MICROSOFT", { x: x + 0.22, y: y - 0.01, w: 0.86, h: 0.2, fontFace: "Segoe UI", fontSize: 9, bold: true, color: "5E5E5E", margin: 0, valign: "middle", wrap: false });
}

function footer(s, n, prog) {
  s.addText("상용 한자 박살내기 · Microsoft Korea STU", { x: MX, y: 9.68, w: 3.6, h: 0.2, fontFace: FONT, fontSize: 10, color: C.mute, margin: 0 });
  s.addText(String(n), { x: W - MX - 0.8, y: 9.68, w: 0.8, h: 0.2, fontFace: FONT, fontSize: 10, color: C.mute, align: "right", margin: 0 });
  if (prog != null) {
    s.addShape("rect", { x: MX, y: 9.92, w: CW, h: 0.035, fill: { color: C.line }, line: { color: C.line, width: 0 } });
    s.addShape("rect", { x: MX, y: 9.92, w: Math.max(0.03, CW * prog), h: 0.035, fill: { color: C.seal }, line: { color: C.seal, width: 0 } });
  }
}

module.exports = { W, H, MX, CW, FONT, HANJA, LS, C, GROUP, LEVEL, tint, textH, chip, logo, footer };
