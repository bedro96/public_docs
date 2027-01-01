"use strict";
// Makes a pptxgenjs portrait deck portrait everywhere, not only for the slides.
//
// pptxgenjs writes <p:notesSz> and the notes master as a 16:9 LANDSCAPE page no matter
// what defineLayout() says. For this phone-format deck (5.625 x 10 in slides) that leaves
// a portrait slide inside a landscape notes page; PowerPoint then shows the slide turned
// 90 degrees in notes/presentation views. Setting notesSz and the notes-master slide-image
// and body placeholders to a portrait page (the PowerPoint default 6858000 x 9144000 EMU)
// removes the mismatch. Slide size is left untouched. Idempotent: running it again is a no-op.
//
// Also repairs a pptxgenjs 3.12 quirk: a text paragraph made of several runs gets one <a:pPr> per run, but OOXML allows
// exactly one, as the first child of <a:p> (LibreOffice ignores the extras, PowerPoint may ask to repair the file).
// Every slide keeps the first <a:pPr> of each paragraph, moved to the front, and drops the rest.
// It also moves <p:notesMasterIdLst> to its schema position (right after <p:sldMasterIdLst>).
//
// Finally it re-colours the theme's hyperlink / followed-hyperlink colours (pptxgenjs hard-codes the Office blue and purple)
// to the deck's seal red. Card links carry an explicit run colour (plus the hlinkClr extension, which PowerPoint 365 honours);
// the theme colour is only what older viewers fall back to, so it must not be the default blue/purple.
//
// Usage: node fix-portrait.js deck.pptx [more.pptx ...]
const fs = require("fs");
const path = require("path");
const JSZip = require("jszip");

const NOTES_W = 6858000;
const NOTES_H = 9144000;
const LINK_CLR = "AE3620";

function slideRatio(presXml) {
  const m = presXml.match(/<p:sldSz[^>]*\bcx="(\d+)"[^>]*\bcy="(\d+)"/);
  if (!m) throw new Error("presentation.xml has no <p:sldSz>");
  return { cx: +m[1], cy: +m[2] };
}

// Place the slide thumbnail centred on the portrait notes page, keeping the slide's aspect ratio.
function geometry(sld) {
  const maxW = Math.round(NOTES_W * 0.62);
  const maxH = Math.round(NOTES_H * 0.5);
  const scale = Math.min(maxW / sld.cx, maxH / sld.cy);
  const w = Math.round(sld.cx * scale);
  const h = Math.round(sld.cy * scale);
  const x = Math.round((NOTES_W - w) / 2);
  const y = 457200;
  const bodyY = y + h + 228600;
  return { img: { x, y, w, h }, body: { x: 685800, y: bodyY, w: NOTES_W - 2 * 685800, h: 8458200 - bodyY } };
}

function setXfrm(spXml, g) {
  return spXml.replace(/<a:off x="\d+" y="\d+"\/><a:ext cx="\d+" cy="\d+"\/>/, `<a:off x="${g.x}" y="${g.y}"/><a:ext cx="${g.w}" cy="${g.h}"/>`);
}

function fixNotesMaster(xml, geo) {
  return xml.replace(/<p:sp>[\s\S]*?<\/p:sp>/g, (sp) => {
    if (/<p:ph[^>]*type="sldImg"/.test(sp)) return setXfrm(sp, geo.img);
    if (/<p:ph[^>]*type="body"/.test(sp)) return setXfrm(sp, geo.body);
    return sp;
  });
}

function dedupePPr(xml) {
  return xml.replace(/<a:p>([\s\S]*?)<\/a:p>/g, (m, body) => {
    let first = null;
    const rest = body.replace(/<a:pPr\b[^>]*?(?:\/>|>[\s\S]*?<\/a:pPr>)/g, (x) => { if (first === null) first = x; return ""; });
    return first === null ? m : `<a:p>${first}${rest}</a:p>`;
  });
}

function fixTheme(xml) {
  return xml
    .replace(/<a:hlink>\s*<a:srgbClr val="[0-9A-Fa-f]{6}"\s*\/>\s*<\/a:hlink>/, `<a:hlink><a:srgbClr val="${LINK_CLR}"/></a:hlink>`)
    .replace(/<a:folHlink>\s*<a:srgbClr val="[0-9A-Fa-f]{6}"\s*\/>\s*<\/a:folHlink>/, `<a:folHlink><a:srgbClr val="${LINK_CLR}"/></a:folHlink>`);
}

async function fix(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const presPath = "ppt/presentation.xml";
  let pres = await zip.file(presPath).async("string");
  const sld = slideRatio(pres);
  if (sld.cy <= sld.cx) throw new Error(`${file}: slide is not portrait (${sld.cx} x ${sld.cy})`);
  const nm = pres.match(/<p:notesMasterIdLst>[\s\S]*?<\/p:notesMasterIdLst>/);
  if (nm && /<\/p:sldMasterIdLst>/.test(pres)) {
    pres = pres.replace(nm[0], "").replace("</p:sldMasterIdLst>", `</p:sldMasterIdLst>${nm[0]}`);
  }
  pres = pres.replace(/<p:notesSz[^>]*\/>/, `<p:notesSz cx="${NOTES_W}" cy="${NOTES_H}"/>`);
  zip.file(presPath, pres);
  const geo = geometry(sld);
  const masters = Object.keys(zip.files).filter((n) => /^ppt\/notesMasters\/notesMaster\d+\.xml$/.test(n));
  for (const n of masters) zip.file(n, fixNotesMaster(await zip.file(n).async("string"), geo));
  const themes = Object.keys(zip.files).filter((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n));
  for (const n of themes) {
    const xml = await zip.file(n).async("string");
    const fixed = fixTheme(xml);
    if (fixed !== xml) zip.file(n, fixed);
  }
  const slides = Object.keys(zip.files).filter((n) => /^ppt\/slides\/slide\d+\.xml$/.test(n));
  for (const n of slides) {
    const xml = await zip.file(n).async("string");
    const fixed = dedupePPr(xml);
    if (fixed !== xml) zip.file(n, fixed);
  }
  const out = await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE", compressionOptions: { level: 6 } });
  fs.writeFileSync(file, out);
  console.log(`portrait notes page applied: ${path.basename(file)} (slide ${sld.cx}x${sld.cy}, notes ${NOTES_W}x${NOTES_H}, ${masters.length} notes master, ${themes.length} theme link colours, ${slides.length} slides checked)`);
}

module.exports = { fix };

if (require.main === module) {
  const files = process.argv.slice(2);
  if (!files.length) {
    console.error("usage: node fix-portrait.js deck.pptx [more.pptx ...]");
    process.exit(2);
  }
  files.reduce((p, f) => p.then(() => fix(f)), Promise.resolve()).catch((e) => {
    console.error(e.message);
    process.exit(1);
  });
}
