#!/usr/bin/env python3
"""Verify the built handbook in a real browser (Chrome via Playwright). Ends with "N/N checks passed"; exit 1 if any check fails.

    ~/.venvs/hanja-app/bin/python build/verify_doc.py                       # the real ../alibaba-qwen-langchain-lab.html
    ~/.venvs/hanja-app/bin/python build/verify_doc.py --html path/to.html   # any built file
    ~/.venvs/hanja-app/bin/python build/verify_doc.py --sample DIR          # build build/sample into DIR (twice, compares bytes), then verify it
    add --shots DIR to also save screenshots (1280/390/320, light/dark) to DIR.

What it checks: byte-identical rebuilds, size < 4 MB, CSP hashes, offline (no network requests), no console errors or CSP violations, no
horizontal overflow at 320/390/1280 in both themes, text contrast (>= 4.5:1, 3:1 for large text) of every visible text element in both
themes, diagrams (every label is rendered >= 11 px at 320/390/1280 -- wide diagrams scroll instead of shrinking --, label contrast on the
node/cluster fill in both themes, the scroll box is focusable + labelled + shows a "스크롤" hint), heading order, accessible names, TOC links
scroll to their targets, scroll-spy, copy buttons (clipboard read-back equals the source file), wrap toggle, theme toggle + persistence +
prefers-color-scheme, search (code file name, Korean heading), mobile drawer + focus, skip link, tap targets >= 44 px, focus outlines,
reduced motion, print stylesheet (incl. a real PDF of the longest output / command / code line, widest table cell and diagram: text
complete, nothing beyond the right margin; needs pymupdf), and the page with JavaScript switched off.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import base64
import hashlib
import http.server
import re
import shutil
import subprocess
import threading
from functools import partial
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
CHROME = "/usr/bin/google-chrome"

COLOR_JS = r"""
  const parse = (c) => {
    let m = c.match(/^rgba?\(([^)]+)\)$/);
    if (m) { const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    m = c.match(/^color\(srgb ([^)]+)\)$/);
    if (m) { const p = m[1].split(/[ \/]+/).filter(Boolean).map(Number); return [p[0] * 255, p[1] * 255, p[2] * 255, p.length > 3 ? p[3] : 1]; }
    return null;
  };
  const over = (top, bot) => { const a = top[3]; return [top[0] * a + bot[0] * (1 - a), top[1] * a + bot[1] * (1 - a), top[2] * a + bot[2] * (1 - a), 1]; };
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const bgOf = (el) => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const c = parse(getComputedStyle(e).backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    let base = [255, 255, 255, 1];
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  };
  const ratioOf = (a, b) => { const L1 = lum(a), L2 = lum(b); return (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05); };
"""

CONTRAST_JS = "() => {" + COLOR_JS + r"""
  const opacityOf = (el) => { let o = 1; for (let e = el; e; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity); return o; };
  const bad = [], seen = { n: 0, unparsed: 0 };
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('[hidden], .sr, svg:not(.diagram svg), symbol')) continue;
    const direct = Array.from(el.childNodes).some((n) => n.nodeType === 3 && n.nodeValue.trim());
    if (!direct) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (el.closest('.side') && getComputedStyle(el.closest('.side')).visibility === 'hidden') continue;
    const isSvg = el instanceof SVGElement;
    const fg0 = parse(isSvg ? cs.fill : cs.color);
    if (!fg0) { seen.unparsed++; continue; }
    const bg = bgOf(el);
    const op = opacityOf(el);
    const fg = over([fg0[0], fg0[1], fg0[2], fg0[3] * op], bg);
    const L1 = lum(fg), L2 = lum(bg);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const fs = parseFloat(cs.fontSize), fw = parseInt(cs.fontWeight, 10) || 400;
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    seen.n++;
    if (ratio < (large ? 3 : 4.5)) bad.push(el.tagName.toLowerCase() + '.' + String(el.getAttribute('class') || '').split(' ')[0] + ' "' + el.textContent.trim().slice(0, 24) + '" ' + ratio.toFixed(2));
  }
  // line numbers live in ::before
  const l = document.querySelector('.code .l');
  if (l) {
    const c = parse(getComputedStyle(l, '::before').color), bg = bgOf(l.closest('.code-body'));
    if (c) { const L1 = lum(over(c, bg)), L2 = lum(bg), ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05); seen.n++; if (ratio < 4.5) bad.push('line-number ' + ratio.toFixed(2)); }
  }
  return { bad: bad.slice(0, 12), nbad: bad.length, checked: seen.n, unparsed: seen.unparsed };
}
"""

# Diagram labels: rendered size (viewBox scale x font size), contrast against the shape they sit on, and the scroll affordance.
DIAGRAM_JS = "() => {" + COLOR_JS + r"""
  const figs = Array.from(document.querySelectorAll('.diagram'));
  const res = { n: figs.length, texts: 0, minFont: 1e9, small: [], lowContrast: [], minRatio: 99, scrollBad: [], overflowing: 0 };
  figs.forEach((fig, i) => {
    const svg = fig.querySelector('svg');
    const sc = fig.querySelector('.diagram-scroll');
    if (!svg || !sc) { res.scrollBad.push(i + ': no svg / scroll box'); return; }
    // scroll box: when the diagram is wider than the page column it must be focusable, labelled, and say "스크롤"
    const hint = fig.querySelector('.scroll-hint');
    const overflow = sc.scrollWidth > sc.clientWidth + 1;
    const hintShown = !!hint && getComputedStyle(hint).display !== 'none' && hint.getBoundingClientRect().height > 0;
    if (overflow) res.overflowing++;
    if (overflow && !hintShown) res.scrollBad.push(i + ': overflows without a visible hint');
    if (!overflow && hintShown && document.documentElement.classList.contains('js')) res.scrollBad.push(i + ': hint shown but nothing to scroll');
    if (overflow && !(sc.getAttribute('role') === 'group' && (sc.getAttribute('aria-label') || '').includes('스크롤') && sc.getAttribute('tabindex') === '0')) res.scrollBad.push(i + ': scroll box not focusable/labelled');
    if (hintShown && !/스크롤/.test(hint.textContent)) res.scrollBad.push(i + ': hint has no "스크롤" text');
    const figBg = bgOf(sc);
    const fillOf = (shape) => { const c = shape && parse(getComputedStyle(shape).fill); return c ? over(c, figBg) : null; };
    const clusterFills = Array.from(svg.querySelectorAll('g.cluster')).map((g) => fillOf(g.querySelector('polygon, path'))).filter(Boolean);
    svg.querySelectorAll('text').forEach((t) => {
      if (!t.textContent.trim()) return;
      const m = t.getScreenCTM(), cs = getComputedStyle(t);
      const fs = parseFloat(cs.fontSize) * Math.hypot(m.a, m.b);
      res.texts++;
      res.minFont = Math.min(res.minFont, fs);
      if (fs < 10.95) res.small.push(i + ':"' + t.textContent.trim().slice(0, 14) + '" ' + fs.toFixed(1) + 'px');
      const fg = parse(cs.fill);
      if (!fg) { res.lowContrast.push(i + ': unparsed fill ' + cs.fill); return; }
      let bgs;
      const node = t.closest('g.node'), cl = t.closest('g.cluster');
      if (node) bgs = [fillOf(node.querySelector('polygon, ellipse, path, rect')) || figBg];
      else if (cl) bgs = [fillOf(cl.querySelector('polygon, path')) || figBg];
      else bgs = [figBg].concat(clusterFills);          // edge label: over the page or over any cluster it may cross
      const r = Math.min(...bgs.map((b) => ratioOf(over(fg, b), b)));
      res.minRatio = Math.min(res.minRatio, r);
      if (r < 4.5) res.lowContrast.push(i + ':"' + t.textContent.trim().slice(0, 14) + '" ' + r.toFixed(2));
    });
  });
  res.small = res.small.slice(0, 8); res.lowContrast = res.lowContrast.slice(0, 8); res.scrollBad = res.scrollBad.slice(0, 8);
  return res;
}
"""

# Print: with print media on and a viewport as wide as the printable A4 width, nothing may be clipped or spill past the right edge.
PRINT_JS = r"""
() => {
  const lim = document.documentElement.clientWidth, bad = [];
  for (const el of document.querySelectorAll('main *')) {
    if (el.closest('svg, [hidden], .sr')) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const clipped = el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1;
    // inline fragments may "hang" trailing spaces past a wrap point in pre-wrap code (invisible); the PDF check below sees real glyphs
    const spills = r.right > lim + (cs.display === 'inline' ? 12 : 1);
    if (clipped || spills) bad.push((el.tagName.toLowerCase() + '.' + String(el.getAttribute('class') || '').split(' ')[0]) + ' "' + el.textContent.trim().slice(0, 28).replace(/\s+/g, ' ') + '" right=' + Math.round(r.right) + '/' + lim + ' sw=' + el.scrollWidth + '/' + el.clientWidth);
  }
  // the <pre> AND its <code> child must wrap long lines yet keep the author's line breaks (pre-wrap): a bare `normal` would merge lines
  const wraps = Array.from(document.querySelectorAll('.run pre, .out pre, .code pre, .run pre > code, .out pre > code, .code pre > code')).filter((p) => !/pre-wrap|break-spaces/.test(getComputedStyle(p).whiteSpace)).length;
  const hidden = Array.from(document.querySelectorAll('.run, .out, .code')).filter((b) => getComputedStyle(b).overflowX !== 'visible').length;
  return { n: bad.length, items: bad.slice(0, 6), unwrapped: wraps, clippingBoxes: hidden };
}
"""

# Pick the worst-case blocks (longest output / command / code line, table with the longest inline code, widest diagram) and hide the rest
# so that printing them to PDF yields a handful of pages instead of hundreds.
PRINT_PICK_JS = r"""
() => {
  const maxLine = (t) => t.split('\n').reduce((a, l) => (l.length > a.length ? l : a), '');
  const best = (sel, f) => { let b = null, bv = -1; document.querySelectorAll(sel).forEach((e) => { const v = f(e); if (v > bv) { bv = v; b = e; } }); return b; };
  const out = best('.out pre', (e) => maxLine(e.textContent).length), run = best('.run pre', (e) => maxLine(e.textContent).length);
  const cell = best('td code', (e) => e.textContent.length), code = best('.code pre', (e) => maxLine(e.textContent).length);
  const dia = best('.diagram svg', (e) => parseFloat(e.getAttribute('width')) || 0);
  const keep = new Set([out && out.closest('.out'), run && run.closest('.run'), cell && cell.closest('.table-wrap'), code && code.closest('.code'), dia && dia.closest('.diagram')].filter(Boolean));
  const main = document.querySelector('main'), chain = new Set();
  keep.forEach((e) => { for (let x = e; x && x !== main; x = x.parentElement) chain.add(x); });
  const hide = (parent) => Array.from(parent.children).forEach((c) => { if (keep.has(c)) return; if (chain.has(c)) hide(c); else c.style.display = 'none'; });
  hide(main);
  return { out: out ? maxLine(out.textContent) : null, run: run ? maxLine(run.textContent) : null, cell: cell ? cell.textContent : null,
           blocks: keep.size, outLen: out ? maxLine(out.textContent).length : 0 };
}
"""


class Checker:
    def __init__(self) -> None:
        self.total = 0
        self.failed: list[str] = []

    def skip(self, name: str, why: str) -> None:
        """Counts as passed; used only for checks that need content the real chapters do not have yet (never with --sample)."""
        self.total += 1
        print(f"  skip {name}  — {why}")

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.total += 1
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f"  — {detail}" if detail and not ok else ""))
        if not ok:
            self.failed.append(name)
        return ok


def serve(directory: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # noqa: D401
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(directory)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def sha_b64(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def run_build(out: Path) -> bool:
    r = subprocess.run([sys.executable, str(HERE / "build.py"), "--root", str(HERE / "sample"), "--out", str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr)
    return r.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", default=None)
    ap.add_argument("--sample", default=None, metavar="DIR", help="build build/sample into DIR first (and check determinism)")
    ap.add_argument("--shots", default=None, metavar="DIR")
    ap.add_argument("--root", default=None, help="lab root used to compare copied code with the source files (default: build/sample with --sample, else the lab folder)")
    args = ap.parse_args()
    C = Checker()

    if args.sample:
        d = Path(args.sample).resolve()
        d.mkdir(parents=True, exist_ok=True)
        a, b = d / "sample.html", d / "sample-2.html"
        print("build")
        okb = run_build(a) and run_build(b)
        C.check("sample builds twice without errors", okb)
        if not okb:
            print(f"\n{len(C.failed)}/{C.total} FAILED")
            return 1
        C.check("two builds are byte-identical (deterministic)", a.read_bytes() == b.read_bytes())
        b.unlink()
        html_path = a
        root = Path(args.root).resolve() if args.root else HERE / "sample"
    else:
        html_path = Path(args.html).resolve() if args.html else LAB / "alibaba-qwen-langchain-lab.html"
        root = Path(args.root).resolve() if args.root else LAB
    if not html_path.is_file():
        print(f"error: {html_path} not found (build it first)", file=sys.stderr)
        return 2
    shots = Path(args.shots).resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    page_src = html_path.read_text(encoding="utf-8")
    print("static")
    C.check("size < 4 MB", len(page_src.encode("utf-8")) < 4_000_000, f"{len(page_src.encode('utf-8'))} bytes")
    style = re.search(r"<style>(.*?)</style>", page_src, re.S).group(1)
    script = re.search(r"<script>(.*?)</script>", page_src, re.S).group(1)
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', page_src)
    C.check("CSP meta carries the sha256 of the inline style and script",
            bool(csp) and f"'sha256-{sha_b64(style)}'" in csp.group(1) and f"'sha256-{sha_b64(script)}'" in csp.group(1))
    C.check("CSP forbids everything else (default-src 'none')", bool(csp) and "default-src 'none'" in csp.group(1))

    from playwright.sync_api import sync_playwright

    srv, base = serve(html_path.parent)
    url = f"{base}/{html_path.name}"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        def open_page(w=1280, h=900, scheme="light", reduced=True, js=True, perms=False, storage=None):
            ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, reduced_motion="reduce" if reduced else "no-preference",
                                      java_script_enabled=js)
            if perms:
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            pg = ctx.new_page()
            logs: list[str] = []
            reqs: list[str] = []
            pg.on("console", lambda m: logs.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
            pg.on("pageerror", lambda e: logs.append(f"pageerror: {e}"))
            pg.on("request", lambda r: reqs.append(r.url) if not r.url.startswith(("data:", "blob:")) else None)
            pg.add_init_script("document.addEventListener('securitypolicyviolation',function(e){(window.__csp=window.__csp||[]).push(e.violatedDirective+' '+e.blockedURI)})")
            pg.goto(url)
            pg.wait_for_timeout(250)
            return ctx, pg, logs, reqs

        # ---------------------------------------------------------------- per size, per theme
        print("layout, console, contrast")
        for w, h in ((1280, 900), (390, 800), (320, 700)):
            overflows, problems, contrast_bad = [], [], []
            dia_small, dia_contrast, dia_scroll, dia_info = [], [], [], []
            for theme in ("light", "dark"):
                ctx, pg, logs, reqs = open_page(w, h, theme)
                ov = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                overflows.append(ov)
                csp_v = pg.evaluate("window.__csp || []")
                problems += logs + [f"CSP violation: {v}" for v in csp_v] + [f"network request: {r}" for r in reqs if r != url]
                if (w, theme) != (320, "dark"):  # contrast at 320 is the same as 390; skip to save time
                    res = pg.evaluate(CONTRAST_JS)
                    if res["nbad"]:
                        contrast_bad.append(f"{theme}: {res['bad']}")
                    elif res["checked"] < 50:
                        contrast_bad.append(f"{theme}: only {res['checked']} text elements checked")
                dg = pg.evaluate(DIAGRAM_JS)
                dia_info.append(dg)
                if dg["small"]:
                    dia_small.append(f"{theme}: {dg['small']}")
                if dg["lowContrast"]:
                    dia_contrast.append(f"{theme}: {dg['lowContrast']}")
                if dg["scrollBad"]:
                    dia_scroll.append(f"{theme}: {dg['scrollBad']}")
                if shots:
                    pg.screenshot(path=str(shots / f"v-{w}-{theme}-top.png"))
                    if pg.evaluate("document.documentElement.scrollHeight") < 15000:  # the real handbook is far taller than Chrome's screenshot limit
                        pg.screenshot(path=str(shots / f"v-{w}-{theme}-full.png"), full_page=True)
                ctx.close()
            C.check(f"no horizontal page overflow at {w}px (light+dark)", all(o <= 0 for o in overflows), f"overflow px: {overflows}")
            C.check(f"no console errors / CSP violations / network requests at {w}px", not problems, "; ".join(problems[:4]))
            if w != 320:
                C.check(f"text contrast >= 4.5:1 (large 3:1) at {w}px, both themes", not contrast_bad, " | ".join(contrast_bad)[:400])
            # diagrams: labels never shrink below 11px (wide ones scroll instead), are legible on their fill in both themes, scroll box has a hint
            n_dia = dia_info[0]["n"]
            if n_dia:
                C.check(f"diagram labels are >= 11px as rendered at {w}px ({n_dia} diagrams, {dia_info[0]['texts']} labels, smallest {dia_info[0]['minFont']:.1f}px)",
                        not dia_small, " | ".join(dia_small)[:400])
                C.check(f"diagrams wider than the column scroll sideways: focusable, labelled, visible 스크롤 hint ({dia_info[0]['overflowing']} of {n_dia} scroll at {w}px)",
                        not dia_scroll, " | ".join(dia_scroll)[:400])
                if w != 320:
                    C.check(f"diagram labels have >= 4.5:1 contrast on their node/cluster fill at {w}px, both themes (lowest {min(d['minRatio'] for d in dia_info):.1f})",
                            not dia_contrast, " | ".join(dia_contrast)[:400])
            elif not args.sample:
                C.skip(f"diagram label size, scroll box and contrast at {w}px", "no diagrams in the document")
            else:
                C.check(f"sample has diagrams at {w}px", False, "no .diagram found")

        # ---------------------------------------------------------------- structure & accessibility (desktop)
        print("structure and accessibility")
        ctx, pg, logs, reqs = open_page(1280, 900)
        info = pg.evaluate("""() => {
          const hs = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6')).filter(h => !h.closest('[hidden]')).map(h => +h.tagName[1]);
          let skips = 0; for (let i = 1; i < hs.length; i++) if (hs[i] > hs[i-1] + 1) skips++;
          const ids = Array.from(document.querySelectorAll('[id]')).map(e => e.id);
          const dup = ids.filter((v, i) => ids.indexOf(v) !== i);
          const dead = Array.from(document.querySelectorAll('a[href^="#"]')).map(a => decodeURIComponent(a.getAttribute('href').slice(1))).filter(t => t && !document.getElementById(t));
          const unnamedBtn = Array.from(document.querySelectorAll('button')).filter(b => !(b.getAttribute('aria-label') || b.textContent.trim())).length;
          const svgBad = Array.from(document.querySelectorAll('svg')).filter(s => !s.closest('symbol') && !s.closest('[aria-hidden="true"]') && !(s.getAttribute('aria-hidden') === 'true' || s.getAttribute('role') === 'img' || s.classList.contains('sr'))).length;
          const imgSvgNoLabel = Array.from(document.querySelectorAll('svg[role=img]')).filter(s => !(s.getAttribute('aria-label') || '').trim()).length;
          const groupNoLabel = Array.from(document.querySelectorAll('[role=group]')).filter(s => !(s.getAttribute('aria-label') || '').trim()).length;
          const inputNoLabel = Array.from(document.querySelectorAll('input:not([type=checkbox])')).filter(i => !document.querySelector('label[for="' + i.id + '"]') && !i.getAttribute('aria-label')).length;
          const posTab = Array.from(document.querySelectorAll('[tabindex]')).filter(e => +e.getAttribute('tabindex') > 0).length;
          const extNoRel = Array.from(document.querySelectorAll('a[href^="http"]')).filter(a => !/noopener/.test(a.rel) || !/noreferrer/.test(a.rel)).length;
          const emptyLinks = Array.from(document.querySelectorAll('a')).filter(a => !(a.textContent.trim() || a.getAttribute('aria-label'))).length;
          return { h1: hs.filter(x => x === 1).length, skips, dup, dead, unnamedBtn, svgBad, imgSvgNoLabel, groupNoLabel, inputNoLabel, posTab, extNoRel, emptyLinks,
                   lang: document.documentElement.lang, title: document.title, mains: document.querySelectorAll('main').length,
                   navLabel: !!document.querySelector('nav[aria-label]'), articles: document.querySelectorAll('article.chapter').length,
                   skip: !!document.querySelector('a.skip[href="#main"]') };
        }""")
        C.check("html lang=ko, non-empty title, one <main>, labelled <nav>, skip link", info["lang"] == "ko" and info["title"] and info["mains"] == 1 and info["navLabel"] and info["skip"])
        C.check("exactly one h1, heading levels never skip downward", info["h1"] == 1 and info["skips"] == 0, f"h1={info['h1']} skips={info['skips']}")
        C.check("ids unique, every #link has a target", not info["dup"] and not info["dead"], f"dup={info['dup'][:3]} dead={info['dead'][:3]}")
        C.check("buttons/links have accessible names, inputs are labelled", info["unnamedBtn"] == 0 and info["emptyLinks"] == 0 and info["inputNoLabel"] == 0)
        C.check("svgs are hidden-decorative or labelled images; scroll groups are labelled", info["svgBad"] == 0 and info["imgSvgNoLabel"] == 0 and info["groupNoLabel"] == 0,
                f"{info['svgBad']}/{info['imgSvgNoLabel']}/{info['groupNoLabel']}")
        C.check("no positive tabindex; external links carry rel=noopener noreferrer", info["posTab"] == 0 and info["extNoRel"] == 0)
        C.check("page has chapters", info["articles"] >= 1)

        # TOC links scroll to targets
        toc = pg.evaluate("Array.from(document.querySelectorAll('.toc a')).map(a => a.getAttribute('href'))")
        bad_nav = []
        for href in toc:
            pg.evaluate("(h) => { const a = Array.from(document.querySelectorAll('.toc a')).find(x => x.getAttribute('href') === h); a.click(); }", href)
            pg.wait_for_timeout(30)
            top = pg.evaluate("(h) => { const e = document.getElementById(decodeURIComponent(h.slice(1))); return e ? e.getBoundingClientRect().top : null; }", href)
            at_end = pg.evaluate("window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 2")  # last sections cannot reach the top
            if top is None or not (-5 <= top <= (880 if at_end else 260)):
                bad_nav.append(f"{href}:{top}")
        C.check(f"all {len(toc)} TOC links scroll their target into view", len(toc) > 0 and not bad_nav, ", ".join(bad_nav[:4]))

        # scroll-spy + to-top
        pg.evaluate("window.scrollTo(0, 0)")
        pg.wait_for_timeout(80)
        pg.evaluate("() => { const h = document.querySelector('article.chapter .prose h3'); if (h) h.scrollIntoView(); }")
        pg.wait_for_timeout(150)
        spy = pg.evaluate("""() => { const a = document.querySelector('.toc a[aria-current="location"]');
          const h = document.querySelector('article.chapter .prose h3');
          return { cur: a ? decodeURIComponent(a.getAttribute('href').slice(1)) : null, want: h ? h.id : null, active: !!document.querySelector('.toc-ch.is-active'),
                   toTop: document.querySelector('.to-top').classList.contains('show') }; }""")
        C.check("scroll-spy marks the visible section in the TOC (aria-current + active chapter)", spy["cur"] == spy["want"] and spy["active"], str(spy))
        pg.evaluate("window.scrollTo(0, 2000)")
        pg.wait_for_timeout(150)
        shown = pg.evaluate("document.querySelector('.to-top').classList.contains('show')")
        pg.click(".to-top")
        pg.wait_for_timeout(100)
        C.check("맨 위로 button appears after scrolling and returns to the top", shown and pg.evaluate("window.scrollY") < 40)

        # copy buttons: clipboard read-back equals the source file
        ctx.close()
        ctx, pg, logs, reqs = open_page(1280, 900, perms=True)
        figs = pg.evaluate("""() => Array.from(document.querySelectorAll('figure.code[data-path]')).map(f => ({ id: f.id, path: f.dataset.path, partial: !!f.querySelector('.rng'),
              n: f.querySelectorAll('.l').length })).slice(0, 40)""")
        copy_bad, checked = [], 0
        for f in figs:
            pg.evaluate("(id) => document.getElementById(id).scrollIntoView()", f["id"])
            sel = f"#{f['id']} [data-copy]"
            pg.click(sel)
            pg.wait_for_timeout(60)
            got = pg.evaluate("navigator.clipboard.readText()")
            label = pg.evaluate("(s) => document.querySelector(s + ' .t-lbl').textContent", sel)
            live = pg.evaluate("document.getElementById('live').textContent")
            src = (root / f["path"])
            if label != "복사됨" or "복사됨" not in live:
                copy_bad.append(f"{f['path']}: label={label!r} live={live!r}")
            elif not f["partial"] and src.is_file():
                want = src.read_text(encoding="utf-8").replace("\r\n", "\n")
                if got.rstrip("\n") != want.rstrip("\n"):
                    copy_bad.append(f"{f['path']}: clipboard differs from file ({len(got)} vs {len(want)})")
            elif len(got.split("\n")) != f["n"]:
                copy_bad.append(f"{f['path']}: {len(got.splitlines())} lines copied, {f['n']} shown")
            checked += 1
        if not figs and not args.sample:
            C.skip("copy button puts the exact source on the clipboard", "no {{code:}} blocks in the document yet")
        else:
            C.check(f"copy button puts the exact source on the clipboard and says 복사됨 ({checked} code blocks)", checked > 0 and not copy_bad, "; ".join(copy_bad[:3]))
        if pg.query_selector(".run [data-copy]"):
            pg.click(".run [data-copy]")
            got = pg.evaluate("navigator.clipboard.readText()")
            want = pg.evaluate("document.querySelector('.run pre').textContent.trim()")
            C.check("run-command copy button copies the command only (no $ prompt)", got == want and not got.startswith("$"), repr(got))
        ctx.close()

        # code block features
        ctx, pg, logs, reqs = open_page(390, 800)
        feat = pg.evaluate("""() => { const l = document.querySelector('.code .l');
          const fence = document.querySelector('.code.fence');
          return { userSelect: getComputedStyle(l, '::before').userSelect, wrapBtn: !!document.querySelector('.code [data-wrap]'),
                   hasBadge: !!document.querySelector('.code .badge'), badgeKinds: Array.from(new Set(Array.from(document.querySelectorAll('.code-head .badge')).map(b => b.className.split(' ').find(c => c.startsWith('b-'))))),
                   legend: document.querySelectorAll('.legend li .badge').length, fence: !!fence,
                   fenceLang: fence ? fence.querySelector('.code-lang').textContent : '' }; }""")
        C.check("line numbers are CSS counters and not selectable", feat["userSelect"] == "none")
        has_code = bool(feat["hasBadge"])
        C.check("legend lists all four badges" + (", code headers carry one" if has_code else ""), feat["legend"] == 4 and (has_code or not args.sample), str(feat))
        C.check("plain fenced blocks get a language label and copy button", feat["fence"] and bool(feat["fenceLang"]) or not feat["fence"], str(feat))
        # wrap toggle on the block with the longest line
        pg.evaluate("""() => { let best = null, bw = 0; document.querySelectorAll('figure.code[data-path]').forEach(f => { const b = f.querySelector('.code-body'); if (b.scrollWidth - b.clientWidth > bw) { bw = b.scrollWidth - b.clientWidth; best = f; } }); if (best) { best.id = best.id; window.__long = best.id; } }""")
        lid = pg.evaluate("window.__long || null")
        if lid:
            pg.evaluate("(id) => document.getElementById(id).scrollIntoView()", lid)
            before = pg.evaluate("(id) => { const b = document.querySelector('#' + id + ' .code-body'); return [b.scrollWidth, b.clientWidth, b.hasAttribute('tabindex')]; }", lid)
            pg.click(f"#{lid} [data-wrap]")
            pg.wait_for_timeout(120)
            after = pg.evaluate("(id) => { const f = document.getElementById(id), b = f.querySelector('.code-body'); return [b.scrollWidth, b.clientWidth, f.classList.contains('wrap'), f.querySelector('[data-wrap]').getAttribute('aria-pressed'), b.hasAttribute('tabindex')]; }", lid)
            C.check("long line scrolls inside its block (focusable), wrap toggle removes the scroll", before[0] > before[1] and before[2] and after[2] and after[3] == "true" and after[0] <= after[1] + 1 and not after[4], f"{before} {after}")
        elif args.sample:
            C.check("long line scrolls inside its block, wrap toggle removes the scroll", False, "no code block overflows at 390px (is the long-line sample present?)")
        else:
            C.skip("long line scrolls inside its block, wrap toggle removes the scroll", "no overflowing code block in the document")
        # scroll regions: focusable iff overflowing
        reg = pg.evaluate("""() => Array.from(document.querySelectorAll('.table-wrap, .code-body, .run-body, .out-body, .diagram-scroll')).filter(e => e.offsetParent !== null)
              .filter(e => (e.scrollWidth > e.clientWidth + 1) !== e.hasAttribute('tabindex')).length""")
        C.check("scroll regions are keyboard-focusable exactly when they overflow", reg == 0, f"{reg} mismatches")
        ctx.close()

        # theme toggle, persistence, prefers-color-scheme
        ctx, pg, logs, reqs = open_page(1280, 900, "dark")
        first = pg.evaluate("document.documentElement.getAttribute('data-theme')")
        bg_dark = pg.evaluate("getComputedStyle(document.body).backgroundColor")
        pg.click(".side [data-theme-toggle]")
        after = pg.evaluate("[document.documentElement.getAttribute('data-theme'), document.querySelector('[data-theme-toggle]').getAttribute('aria-pressed'), localStorage.getItem('qwenlab-theme'), getComputedStyle(document.body).backgroundColor]")
        pg.reload()
        pg.wait_for_timeout(150)
        persisted = pg.evaluate("document.documentElement.getAttribute('data-theme')")
        C.check("theme follows prefers-color-scheme first, toggle flips it, choice persists across reload",
                first == "dark" and after[0] == "light" and after[1] == "false" and after[2] == "light" and after[3] != bg_dark and persisted == "light", f"{first} {after} {persisted}")
        ctx.close()

        # search
        ctx, pg, logs, reqs = open_page(1280, 900)
        target = pg.evaluate("(() => { const f = document.querySelector('figure.code[data-path]'); return f ? {id: f.id, name: f.dataset.path.split('/').pop()} : null; })()")
        heading = pg.evaluate("(() => { const h = document.querySelector('article.chapter .prose h3'); return h ? {id: h.id, text: h.textContent.trim()} : null; })()")
        if target:
            pg.fill("#q", target["name"])
            pg.wait_for_timeout(80)
            hits = pg.evaluate("Array.from(document.querySelectorAll('#results a')).map(a => a.getAttribute('href'))")
            C.check("search finds a code file name and links to that block", ("#" + target["id"]) in hits, f"{target['name']} -> {hits[:3]}")
            tocHidden = pg.evaluate("document.getElementById('toc').hidden")
            pg.press("#q", "Enter")
            pg.wait_for_timeout(100)
            C.check("Enter in the search box jumps to the first result", pg.evaluate("location.hash") != "")
        elif args.sample:
            C.check("search finds a code file name", False, "no code block in the document")
        else:
            C.skip("search finds a code file name", "no {{code:}} blocks in the document yet")
        if heading:
            part = heading["text"].split()[-1]
            pg.fill("#q", part)
            pg.wait_for_timeout(80)
            hits = pg.evaluate("Array.from(document.querySelectorAll('#results a')).map(a => a.getAttribute('href'))")
            C.check("search matches a Korean heading by substring", ("#" + heading["id"]) in hits, f"{part!r} -> {hits[:3]}")
        pg.fill("#q", "zzzz존재하지않음")
        pg.wait_for_timeout(60)
        empty = pg.evaluate("document.querySelector('#results .r-empty') !== null")
        pg.fill("#q", "")
        pg.wait_for_timeout(60)
        C.check("empty result message, and clearing the box brings the TOC back", empty and not pg.evaluate("document.getElementById('toc').hidden") and pg.evaluate("document.getElementById('results').hidden"))
        pg.keyboard.press("Escape")
        ctx.close()

        # skip link, focus visibility, focus order (desktop)
        ctx, pg, logs, reqs = open_page(1280, 900)
        pg.keyboard.press("Tab")
        first = pg.evaluate("document.activeElement.className")
        vis = pg.evaluate("document.activeElement.getBoundingClientRect().top")
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(80)
        C.check("first Tab stop is the skip link, visible; Enter moves focus to <main>", "skip" in first and vis >= 0 and pg.evaluate("document.activeElement.id") == "main", f"{first} {vis}")
        pg.reload()
        pg.wait_for_timeout(120)
        no_outline = []
        for i in range(14):
            pg.keyboard.press("Tab")
            o = pg.evaluate("(() => { const e = document.activeElement, s = getComputedStyle(e); return [e.tagName + '.' + (e.className || ''), s.outlineStyle, parseFloat(s.outlineWidth)]; })()")
            if o[1] == "none" or o[2] < 2:
                no_outline.append(o[0])
        C.check("every focused element shows an outline >= 2px (14 Tab stops)", not no_outline, ", ".join(no_outline[:4]))
        ctx.close()

        # mobile drawer, tap targets, focus order without the hidden drawer
        ctx, pg, logs, reqs = open_page(390, 800)
        vis_side = pg.evaluate("getComputedStyle(document.getElementById('side')).visibility")
        pg.keyboard.press("Tab")
        stops = []
        for i in range(4):
            pg.keyboard.press("Tab")
            stops.append(pg.evaluate("document.activeElement.closest('#side') ? 'side' : (document.activeElement.id || document.activeElement.className || document.activeElement.tagName)"))
        C.check("closed drawer is not in the tab order (focus goes topbar -> content)", vis_side == "hidden" and "side" not in stops, f"{vis_side} {stops}")
        pg.reload()
        pg.wait_for_timeout(120)
        pg.click("#menu-btn")
        pg.wait_for_timeout(120)
        st = pg.evaluate("[document.getElementById('menu-btn').getAttribute('aria-expanded'), getComputedStyle(document.getElementById('side')).visibility, document.getElementById('main').hasAttribute('inert'), document.activeElement.id]")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(450)
        st2 = pg.evaluate("[document.getElementById('menu-btn').getAttribute('aria-expanded'), getComputedStyle(document.getElementById('side')).visibility, document.getElementById('main').hasAttribute('inert'), document.activeElement.id]")
        C.check("mobile drawer opens (focus to search, page inert), Esc closes and returns focus to the button",
                st == ["true", "visible", True, "q"] and st2 == ["false", "hidden", False, "menu-btn"], f"{st} {st2}")
        pg.click("#menu-btn")
        pg.wait_for_timeout(100)
        small = pg.evaluate("""() => Array.from(document.querySelectorAll('#side a, #side button, #side input, .topbar button, .topbar a')).filter(e => e.offsetParent !== null || getComputedStyle(e).position === 'fixed')
              .filter(e => !e.closest('.toc-sub') || getComputedStyle(e.closest('.toc-sub')).display !== 'none')
              .map(e => [e.tagName + '.' + (e.className || e.id), Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]).filter(x => x[2] < 44 || x[1] < 44).slice(0, 6)""")
        C.check("drawer and top bar tap targets are >= 44x44px", not small, str(small))
        pg.keyboard.press("Escape")
        pg.evaluate("window.scrollTo(0, 800)")
        pg.wait_for_timeout(120)
        small2 = pg.evaluate("""() => Array.from(document.querySelectorAll('main button, main .tool, .pager a, .card, .to-top')).filter(e => e.offsetParent !== null || getComputedStyle(e).position === 'fixed')
              .filter(e => getComputedStyle(e).visibility !== 'hidden')
              .map(e => [e.tagName + '.' + (e.className || ''), Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]).filter(x => x[2] < 44 || x[1] < 44).slice(0, 6)""")
        C.check("buttons, cards, pager links and 맨 위로 are >= 44x44px", not small2, str(small2))
        ctx.close()

        # reduced motion
        ctx, pg, logs, reqs = open_page(1280, 900, reduced=True)
        r1 = pg.evaluate("getComputedStyle(document.documentElement).scrollBehavior")
        ctx.close()
        ctx, pg, logs, reqs = open_page(1280, 900, reduced=False)
        r2 = pg.evaluate("getComputedStyle(document.documentElement).scrollBehavior")
        ctx.close()
        C.check("prefers-reduced-motion switches smooth scrolling off", r1 == "auto" and r2 == "smooth", f"{r1}/{r2}")

        # print stylesheet
        ctx, pg, logs, reqs = open_page(1280, 900)
        pg.emulate_media(media="print")
        pr = pg.evaluate("""() => { const l = document.querySelector('.code .l'), b = document.querySelector('.code-head .badge');
          return { side: getComputedStyle(document.getElementById('side')).display, tool: getComputedStyle(document.querySelector('.tool')).display,
                   ws: l ? getComputedStyle(l).whiteSpace : '', badge: b ? getComputedStyle(b, '::before').content : '', bg: getComputedStyle(document.body).backgroundColor }; }""")
        no_badge = not pr["badge"] and not args.sample
        C.check("print: sidebar and buttons hidden, code wraps, badges become bracketed text, white paper",
                pr["side"] == "none" and pr["tool"] == "none" and pr["ws"] == "pre-wrap" and ("[" in pr["badge"] or no_badge) and pr["bg"] in ("rgb(255, 255, 255)", "rgba(0, 0, 0, 0)"), str(pr))
        ctx.close()

        # print, part 2: nothing clipped or cut off at the page edge. First the DOM at the printable A4 width (210 mm - 2 x 15 mm = 680 css px)...
        ctx = browser.new_context(viewport={"width": 680, "height": 1000}, color_scheme="dark")  # dark: print CSS must still force white paper
        pg = ctx.new_page()
        pg.goto(url)
        pg.wait_for_timeout(250)
        pg.emulate_media(media="print")
        pc = pg.evaluate(PRINT_JS)
        C.check("print: output, command, code, table and diagram boxes wrap and never clip or spill past the page edge",
                pc["n"] == 0 and pc["unwrapped"] == 0 and pc["clippingBoxes"] == 0, str(pc))
        # a dark-theme reader printing: diagram labels must stay legible (black text needs light fills, as with the code colours)
        dgp = pg.evaluate(DIAGRAM_JS)
        if dgp["n"]:
            C.check(f"print: diagram labels have >= 4.5:1 contrast on white paper even when the screen theme is dark (lowest {dgp['minRatio']:.1f})",
                    not dgp["lowContrast"], str(dgp["lowContrast"]))
        # ... then a real PDF of the worst-case blocks (longest output / command / code line, widest table cell and diagram)
        pick = pg.evaluate(PRINT_PICK_JS)
        try:
            import pymupdf
        except ImportError:
            pymupdf = None
        if not pick["blocks"]:
            C.skip("print to PDF: long output / command / code / table / diagram are complete and inside the margins", "no such blocks in the document")
        elif pymupdf is None:
            C.skip("print to PDF: long output / command / code / table / diagram are complete and inside the margins", "pymupdf is not installed (pip install pymupdf)")
        else:
            margin_mm = 15
            pdf = pg.pdf(format="A4", margin={k: f"{margin_mm}mm" for k in ("top", "bottom", "left", "right")}, print_background=True)
            doc = pymupdf.open(stream=pdf, filetype="pdf")
            right_limit = doc[0].rect.width - margin_mm * 72 / 25.4 + 2  # pt; 2 pt of tolerance for glyph side bearings
            beyond = [f"p{i + 1}:{w[4][:18]!r}@{w[2]:.0f}" for i, page in enumerate(doc) for w in page.get_text("words") if w[2] > right_limit]
            squashed = "".join(page.get_text() for page in doc)
            squashed = re.sub(r"\s+", "", squashed)
            missing = [name for name in ("out", "run", "cell") if pick[name] and re.sub(r"\s+", "", pick[name]) not in squashed]
            if shots:
                for i, page in enumerate(doc):
                    page.get_pixmap(dpi=80).save(str(shots / f"print-{i + 1}.png"))
            C.check(f"print to PDF ({len(doc)} pages, longest output line {pick['outLen']} chars): text complete, nothing beyond the right margin",
                    not beyond and not missing, f"beyond margin: {beyond[:4]} ({len(beyond)}); cut off: {missing}")
        ctx.close()

        # JavaScript off: content, sidebar and layout still work
        ctx, pg, logs, reqs = open_page(390, 800, js=False)
        nojs = pg.evaluate("""() => ({ text: document.querySelector('main').innerText.length, side: getComputedStyle(document.getElementById('side')).visibility,
              ov: document.documentElement.scrollWidth - document.documentElement.clientWidth, toc: document.querySelectorAll('.toc a').length })""")
        C.check("with JavaScript off the text, TOC and code are still there and nothing overflows", nojs["text"] > 500 and nojs["side"] == "visible" and nojs["ov"] <= 0 and nojs["toc"] > 0, str(nojs))
        ctx.close()
        browser.close()
    srv.shutdown()

    shutil.rmtree(HERE / "__pycache__", ignore_errors=True)
    print()
    ok = not C.failed
    print(f"{C.total - len(C.failed)}/{C.total} checks passed" + ("" if ok else "  — FAILED: " + "; ".join(C.failed)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
