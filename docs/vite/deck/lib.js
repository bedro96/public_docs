// Shared design tokens + helpers for "Vite 완전 가이드: Next.js 16 개발자를 위한 기술 문서" (KO).
// Design world: "dev tooling blueprint" - cool lavender-white paper, deep ink, Vite violet (vite) = Vite / client side,
// Next.js slate-black (nxt) = Next.js 16 / server framework, amber = lightning/caution/measured, moss = compatible/verified,
// clay = risk/breaking change, pal = neutral. Repo rules (.github/copilot-instruction.md): text LEFT, generated infographic RIGHT,
// Microsoft logo TOP-RIGHT, headline 24-32pt, title 16-18pt, body 12-14pt (never < 12pt except footer / page no / source caption),
// line spacing 1.2 on text boxes, hanging indent on bullets.
const path = require("path");
const fs = require("fs");

const C = {
  paper: "F5F4FA", ink: "15132B", ink2: "2E2C4A", mute: "5F5E78", line: "D8D6E6", white: "FFFFFF",
  vite: "4F46E5", viteFill: "646CFF", viteSoft: "E6E7FF",
  clay: "B4532F", clayFill: "D97757", claySoft: "F8E3DA",
  moss: "1F7A52", mossFill: "2E9E6B", mossSoft: "DDF0E5",
  amber: "8A5F00", amberFill: "F5B400", amberSoft: "FBEFC4",
  nxt: "1F2430", nxtFill: "4A5262", nxtSoft: "E4E6EC",
  pal: "3B4358", palFill: "5B6684", palSoft: "E1E4EC",
  zebra: "ECEAF6",
  code: "100E22", codeTxt: "E8E6F5", codeCmt: "8C8AAE", codeHi: "FFC933", codeOk: "7FD8B0", codeBad: "FF8F7A",
};
const FONT = "Malgun Gothic";
const MONO = "Consolas";
const SW = 13.333, SH = 7.5;
const LX = 0.55, LW = 7.85;                       // left text column
const PX = 8.78, PY = 0.85, PW = 4.1, PH = 6.1;   // right infographic panel (ratio fixed in gen_images.py)
const LS = 1.2;                                   // repo rule: line spacing multiple 1.2 on text boxes
const IMG = path.join(__dirname, "images");
const IMG_PH = path.join(__dirname, "images_ph"); // layout-only placeholders (make_placeholders.py); real images win
const imgPath = (name) => {
  const real = path.join(IMG, name + ".png");
  return fs.existsSync(real) ? real : path.join(IMG_PH, name + ".png");
};

// Microsoft logo (4 colour squares + "Microsoft" wordmark), TOP-RIGHT, on every slide except cover/ending.
function logo(slide) {
  const x = 11.5, y = 0.3, s = 0.103;
  [["F25022", 0, 0], ["7FBA00", 1, 0], ["00A4EF", 0, 1], ["FFB900", 1, 1]].forEach(([col, i, j]) =>
    slide.addShape("rect", { x: x + i * (s + 0.0176), y: y + j * (s + 0.0176), w: s, h: s, fill: { color: col }, line: { color: col, width: 0 } }));
  slide.addText("Microsoft", { x: x + 0.29, y: y - 0.02, w: 1.1, h: 0.27, fontFace: FONT, fontSize: 11, color: "5E5E5E", bold: true, margin: 0, valign: "middle" });
}

// Standard content slide: headline + subtitle on the left, infographic panel on the right.
// opts: {title, sub, img (basename in images/ without .png), source, notes, section}
function base(pptx, state, { title, sub, img, source, notes, section, labels }) {
  state.n += 1;
  const s = pptx.addSlide();
  s.background = { color: C.paper };
  // Headline 24pt: keep <= ~26 Korean chars so it stays on ONE line in the 7.85in column.
  s.addText(title, { x: LX, y: 0.32, w: LW, h: 0.6, fontFace: FONT, fontSize: 24, bold: true, color: C.ink, margin: 0, valign: "middle" });
  // Sub-title 16pt: ONE line, <= ~36 Korean chars.
  s.addText(sub, { x: LX, y: 0.94, w: LW, h: 0.38, fontFace: FONT, fontSize: 16, color: C.vite, margin: 0, valign: "middle" });
  s.addImage({ path: imgPath(img), x: PX, y: PY, w: PW, h: PH, altText: `${title} - 흐름/아키텍처 인포그래픽` });
  if (labels) panelLabels(s, labels);
  // Dim reference statement (repo rule: grounding at the bottom of every page): up to TWO 10pt lines, bottom-anchored.
  if (source) s.addText(source, { x: LX, y: 6.6, w: 8.0, h: 0.42, fontFace: FONT, fontSize: 10, color: C.mute, margin: 0, valign: "bottom" });
  s.addText(`Microsoft Korea STU${section ? "  ·  " + section : ""}`, { x: LX, y: 7.05, w: 8.0, h: 0.24, fontFace: FONT, fontSize: 10, color: C.mute, margin: 0, valign: "middle" });
  s.addText(String(state.n).padStart(2, "0"), { x: 12.48, y: 7.05, w: 0.4, h: 0.24, fontFace: FONT, fontSize: 10, color: C.mute, margin: 0, align: "right", valign: "middle" });
  logo(s);
  if (notes) s.addNotes(notes);
  return s;
}

// Labels drawn as REAL text boxes over the blank boxes of the generated panel (repo rule: images carry no text).
// labels: [{x, y, w, h, t, tone?, fs?}] with x/y/w/h as FRACTIONS (0..1) of the panel (PX,PY,PW,PH).
// tone: "dark" (default, navy pill + white text, for light boxes/background) | "light" (white pill + navy text,
// for dark/teal/vite boxes) | "vite"|"nxt"|"clay"|"moss"|"amber"|"pal" (solid tone fill + white text).
// Keep t <= ~14 Korean chars per line (max 2 lines) and fs >= 10. Positions are verified by eye after the image
// exists (see SPEC.md "라벨 QA"); the prompt for the image must therefore describe where the boxes are.
const LABEL_FILL = { vite: "viteFill", nxt: "nxtFill", clay: "clayFill", moss: "mossFill", amber: "amberFill", pal: "palFill" };
function panelLabels(s, labels) {
  labels.forEach((l) => {
    const x = PX + l.x * PW, y = PY + l.y * PH, w = l.w * PW, h = l.h * PH;
    const tone = l.tone || "dark";
    let fill = C.ink, ink = C.white, tr = 12;
    if (tone === "light") { fill = C.white; ink = C.ink; tr = 8; }
    else if (LABEL_FILL[tone]) { fill = C[LABEL_FILL[tone]]; ink = C.white; tr = 8; }
    s.addText(l.t, { x, y, w, h, shape: "roundRect", rectRadius: 0.05, objectName: "ImgLabel", fill: { color: fill, transparency: tr }, line: { color: fill, width: 0.5, transparency: tr },
      fontFace: FONT, fontSize: Math.max(l.fs || 12, 12), bold: true, color: ink, align: "center", valign: "middle", margin: [0.02, 0.05, 0.02, 0.05], lineSpacingMultiple: 1.0, fit: "none" });
  });
}

// code block. lines: string | [string, kind]; kind: "c" comment, "h" highlight, "ok" good, "bad" bad
// Keep every line <= 78 chars (Consolas 12pt in the 7.85in column). Single line spacing is the one
// deliberate exception to the 1.2 rule: code must stay dense.
function code(s, lines, { x = LX, y, w = LW, h, fs = 12 }) {
  s.addShape("roundRect", { x, y, w, h, rectRadius: 0.07, fill: { color: C.code }, line: { color: C.code, width: 0 } });
  const col = { c: C.codeCmt, h: C.codeHi, ok: C.codeOk, bad: C.codeBad };
  const runs = lines.map((l, i) => {
    const [t, k] = Array.isArray(l) ? l : [l, ""];
    return { text: t === "" ? " " : t, options: { color: col[k] || C.codeTxt, breakLine: i < lines.length - 1 } };
  });
  s.addText(runs, { x: x + 0.05, y: y + 0.04, w: w - 0.1, h: h - 0.08, fontFace: MONO, fontSize: fs, valign: "top", margin: [0.06, 0.12, 0.06, 0.12], lineSpacingMultiple: 1.0, fit: "none" });
}

// table: rows = arrays of strings | {t, b, c, mono}; first row is the header.
// LibreOffice grows rows past rowH: budget head + n*rowH + slack before the next shape.
function table(s, rows, { x = LX, y, w = LW, colW, fs = 12, rowH = 0.5, rowHs, headH = 0.4, zebra = true }) {
  const cell = (v, head, ri) => {
    const o = typeof v === "object" && !Array.isArray(v) ? v : { t: v };
    return {
      text: o.t,
      options: {
        fontFace: o.mono ? MONO : FONT, fontSize: fs, bold: head || !!o.b,
        color: head ? C.white : (o.c || C.ink), valign: "middle", margin: [0.04, 0.1, 0.04, 0.1],
        fill: { color: head ? C.ink : (zebra && ri % 2 === 0 ? C.zebra : C.white) },
        border: [{ type: "none" }, { type: "none" }, { type: "solid", pt: 0.75, color: C.line }, { type: "none" }],
      },
    };
  };
  const data = rows.map((r, ri) => r.map((v) => cell(v, ri === 0, ri)));
  s.addTable(data, { x, y, w, colW, rowH: [headH, ...rows.slice(1).map((_, i) => (rowHs ? rowHs[i] : rowH))] });
}

// bullets: items = string | [boldLead, text]. Hanging indent via bullet.indent; line spacing 1.2.
function bullets(s, items, { x = LX, y, w = LW, h, fs = 13, gap = 6, marker = true }) {
  const runs = [];
  items.forEach((it, i) => {
    const last = i === items.length - 1;
    const [b, t] = Array.isArray(it) ? it : ["", it];
    const para = { paraSpaceAfter: gap, lineSpacingMultiple: LS, ...(marker ? { bullet: { indent: 16 } } : {}) };
    if (b) {
      runs.push({ text: b, options: { bold: true, color: C.ink, ...para } });
      runs.push({ text: " " + t, options: { color: C.ink2, breakLine: !last } });
    } else {
      runs.push({ text: t, options: { color: C.ink2, ...para, breakLine: !last } });
    }
  });
  s.addText(runs, { x, y, w, h, fontFace: FONT, fontSize: fs, valign: "top", margin: 0 });
}

// callout: tinted fill + thin full outline (no side stripe). tone: clay | vite | moss | amber
function callout(s, text, { x = LX, y, w = LW, h, tone = "amber", fs = 13, label }) {
  const [fill, edge, ink] = TONE[tone];
  s.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: fill }, line: { color: edge, width: 0.75 } });
  const runs = [];
  if (label) runs.push({ text: label + "  ", options: { bold: true, color: ink, lineSpacingMultiple: LS } });
  runs.push({ text, options: { color: C.ink, lineSpacingMultiple: LS } });
  s.addText(runs, { x: x + 0.18, y, w: w - 0.32, h, fontFace: FONT, fontSize: fs, valign: "middle", margin: 0 });
}

// numbered steps with a disc marker
function steps(s, items, { x = LX, y, w = LW, rowH = 0.6, fs = 13, tone = "vite" }) {
  const fill = { vite: C.viteFill, clay: C.clayFill, moss: C.mossFill, amber: C.amberFill, nxt: C.nxtFill, pal: C.palFill, ink: C.ink }[tone];
  items.forEach((t, i) => {
    const yy = y + i * rowH;
    s.addShape("ellipse", { x, y: yy + (rowH - 0.36) / 2, w: 0.36, h: 0.36, fill: { color: fill }, line: { color: fill, width: 0 } });
    s.addText(String(i + 1), { x, y: yy + (rowH - 0.36) / 2, w: 0.36, h: 0.36, fontFace: FONT, fontSize: 12, bold: true, color: C.white, align: "center", valign: "middle", margin: 0 });
    const runs = Array.isArray(t)
      ? [{ text: t[0], options: { bold: true, color: C.ink, lineSpacingMultiple: LS } }, { text: " " + t[1], options: { color: C.ink2, lineSpacingMultiple: LS } }]
      : [{ text: t, options: { color: C.ink2, lineSpacingMultiple: LS } }];
    s.addText(runs, { x: x + 0.52, y: yy, w: w - 0.52, h: rowH - 0.04, fontFace: FONT, fontSize: fs, valign: "middle", margin: 0 });
  });
}

// section sub-title (16-18pt "Title" level inside a slide)
function head(s, text, { x = LX, y, w = LW, tone = "ink" }) {
  s.addText(text, { x, y, w, h: 0.34, fontFace: FONT, fontSize: 16, bold: true, color: { ink: C.ink, clay: C.clay, vite: C.vite, moss: C.moss, nxt: C.nxt, pal: C.pal, amber: C.amber }[tone], margin: 0, valign: "middle" });
}

// tone map used by card(): [soft fill, edge, ink]
const TONE = {
  vite: [C.viteSoft, C.viteFill, C.vite], clay: [C.claySoft, C.clayFill, C.clay],
  moss: [C.mossSoft, C.mossFill, C.moss], amber: [C.amberSoft, C.amberFill, C.amber],
  nxt: [C.nxtSoft, C.nxtFill, C.nxt], pal: [C.palSoft, C.palFill, C.pal],
};

// card: tinted panel with a 16pt title and a bullet list inside. tone: vite|clay|moss|amber|nxt|pal
function card(s, { x, y, w, h, tone, title, items, fs = 12, marker = true }) {
  const [fill, edge, ink] = TONE[tone];
  s.addShape("roundRect", { x, y, w, h, rectRadius: 0.06, fill: { color: fill }, line: { color: edge, width: 0.75 } });
  s.addText(title, { x: x + 0.18, y: y + 0.08, w: w - 0.36, h: 0.36, fontFace: FONT, fontSize: 16, bold: true, color: ink, margin: 0, valign: "middle" });
  bullets(s, items, { x: x + 0.18, y: y + 0.54, w: w - 0.36, h: h - 0.64, fs, gap: 5, marker });
}

// legend lines: [lead, leadColor, text]
function legend(s, items, { x, y, w, h, fs = 12 }) {
  const runs = [];
  items.forEach(([lead, col, text], i) => {
    const last = i === items.length - 1;
    runs.push({ text: lead, options: { bold: true, color: col, lineSpacingMultiple: LS, paraSpaceAfter: 5 } });
    runs.push({ text: "  " + text, options: { color: C.ink2, breakLine: !last } });
  });
  s.addText(runs, { x, y, w, h, fontFace: FONT, fontSize: fs, valign: "top", margin: 0 });
}

const M = (t) => ({ t, mono: true });
const B = (t) => ({ t, b: true });

module.exports = { panelLabels, C, FONT, MONO, SW, SH, LX, LW, PX, PY, PW, PH, LS, IMG, imgPath, logo, base, code, table, bullets, callout, steps, head, card, legend, TONE, M, B };
