#!/usr/bin/env python3
"""Playwright verifier for english-quiz.html (offline, file://, strict CSP).

    python3 verify_quiz.py --artifacts /tmp/eq                                   # real data: ./english-quiz.html
    python3 verify_quiz.py --html /tmp/eq/english-quiz.fixtures.html --root tests/fixtures --artifacts /tmp/eq/fx

It plays whole games like a child would (clicks and keys, no API shortcuts). The correct option is found black-box:
the page's own embedded #data JSON tells which English word matches the shown Korean meaning / the shown sentence.
The app has no test hooks. Screenshots and the JSON report go to --artifacts (must be outside the repo).
Needs python3 + playwright and /usr/bin/google-chrome.
"""
import argparse
import base64
import hashlib
import json
import random
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
CHROME = "/usr/bin/google-chrome"
KST = timezone(timedelta(hours=9))
ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
SERIAL_RE = re.compile(r"^RBX-[%s]{4}-[%s]{4}-[%s]{4}-[%s]{4}$" % ((ALPHA,) * 4))
ENCOURAGE = "괜찮아, 다음엔 맞힐 수 있어!"
EMPTY_BANNER = "아직 100 로벅스를 받은 친구가 없어요. 9개 이상 맞히면 여기에 이름이 날아다녀요!"
FINE_PRINT = "이 쿠폰은 가족 쿠폰이에요. Roblox 공식 코드가 아니고, 부모님이 확인한 뒤 로벅스를 충전해 줘요."
FOLDER_RE = re.compile(r"^day(\d+)_(\d+)$")


# ───────────────────────── reporting ─────────────────────────
class Report:
    def __init__(self):
        self.results = []

    def check(self, name, ok, detail=""):
        self.results.append((name, bool(ok), str(detail)))
        print(("  PASS " if ok else "  FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
        return bool(ok)

    @property
    def failed(self):
        return [r for r in self.results if not r[1]]


R = Report()


# ───────────────────────── data helpers (Python port of the page's rules) ─────────────────────────
def meaning_tokens(text):
    raw = unicodedata.normalize("NFC", text)
    stripped = re.sub(r"[(（][^)）]*[)）]", "", raw)
    if not re.sub(r"[\s,;·、/~～…]+", "", stripped):
        stripped = re.sub(r"[()（）]", "", raw)
    toks = [re.sub(r"[\s~～…!?.]+", "", t) for t in re.split(r"[,;·、/]", stripped)]
    return {t for t in toks if t}


def expected_sets(root: Path):
    """Folders under root that have both data files, sorted numerically: [(key, label)]."""
    out = []
    for d in root.iterdir():
        m = FOLDER_RE.match(d.name)
        if m and d.is_dir() and (d / "data/words.json").is_file() and (d / "data/cloze.json").is_file():
            out.append((int(m.group(1)), int(m.group(2)), d.name, f"Day{m.group(1)} and {m.group(2)}"))
    out.sort()
    return [(k, lbl) for _, _, k, lbl in out]


class SetData:
    def __init__(self, raw):
        self.key = raw["key"]
        self.label = raw["label"]
        self.words = {w["id"]: w for w in raw["words"]}
        self.by_en = {w["en"]: w for w in raw["words"]}
        self.cloze = {c["word"]: c for c in raw["cloze"]}
        self.cloze_by_text = {re.sub(r"_{4,}", "\u3000", c["text"]).strip(): c for c in raw["cloze"]}

    def excl_ids(self, word_id):
        """Ids listed in this word's cloze `exclude` (empty if the word has no cloze)."""
        return set(self.cloze.get(word_id, {}).get("exclude", []))

    def pair_excluded(self, a_id, b_id):
        """True if either word's cloze `exclude` lists the other (bidirectional; the QA 'previous'/'former' case)."""
        return b_id in self.excl_ids(a_id) or a_id in self.excl_ids(b_id)

    def solve(self, q):
        """Return (answer_index, answer_word) for the question dict read from the page."""
        opts = q["options"]
        if q["type"] == "meaning":
            hits = [i for i, en in enumerate(opts) if q["ko"] in self.by_en[en]["meanings"]]
            R_ok = len(hits) == 1
            return (hits[0] if hits else 0), R_ok
        c = self.cloze_by_text.get(q["text"].strip())
        if not c:
            return 0, False
        ans = self.words[c["word"]]["en"]
        return (opts.index(ans) if ans in opts else 0), ans in opts


# ───────────────────────── browser plumbing ─────────────────────────
INIT_JS = """
(() => {
  window.__osc = 0;
  window.__csp = [];
  const AC = window.AudioContext || window.webkitAudioContext;
  if (AC && AC.prototype.createOscillator) {
    const orig = AC.prototype.createOscillator;
    AC.prototype.createOscillator = function () { window.__osc++; return orig.apply(this, arguments); };
  }
  document.addEventListener('securitypolicyviolation', (e) => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI));
})();
"""

# For every option button under `sel`: is the English word on ONE line (never broken inside the word),
# inside its column and inside the button, is the CSS free of mid-word-break rules, and does the
# '정답 / 내 답' badge sit clear of the word?
WORD_REPORT_JS = """
(sel) => {
  const out = [];
  document.querySelectorAll(sel).forEach((box) => {
    const cols = getComputedStyle(box).gridTemplateColumns.trim().split(/\\s+/).length;
    box.querySelectorAll('.opt').forEach((btn) => {
      const w = btn.querySelector('.opt-w');
      const cs = getComputedStyle(w);
      const range = document.createRange();
      range.selectNodeContents(w);
      const lines = [...range.getClientRects()].filter((r) => r.width > 0).length;
      const tr = range.getBoundingClientRect();
      const br = btn.getBoundingClientRect();
      const m = btn.querySelector('.opt-m');
      const problems = [];
      if (lines !== 1) problems.push('wraps into ' + lines + ' lines');
      if (w.scrollWidth - w.clientWidth > 1) problems.push('overflows its column by ' + (w.scrollWidth - w.clientWidth) + 'px');
      if (tr.right > br.right - 3 || tr.left < br.left) problems.push('text pokes out of the button');
      if (cs.overflowWrap !== 'normal' || cs.wordBreak !== 'keep-all') problems.push('css allows a mid-word break: ' + cs.overflowWrap + '/' + cs.wordBreak);
      if (m && m.textContent.trim()) {
        const mr = m.getBoundingClientRect();
        if (mr.top < tr.bottom - 1 || mr.right > br.right) problems.push('badge overlaps the word or leaves the button');
      } else {
        const off = Math.abs((tr.top + tr.bottom) / 2 - (br.top + br.bottom) / 2);
        if (off > 4) problems.push('word is ' + off.toFixed(1) + 'px off the vertical centre of its button');
      }
      out.push({ word: w.textContent, fs: parseFloat(cs.fontSize), cols, wordW: Math.round(w.clientWidth), problems });
    });
  });
  return out;
}
"""

# Worst case: clone the real option box (real CSS, real fit code), put the longest words in it, show the
# badges on two of them, and fire 'resize' so app.js fits the clone exactly as it fits a real question.
LONGEST_JS = """
(words) => {
  const orig = document.querySelector('.qcard .opts');
  const old = document.getElementById('wc-test');
  if (old) old.remove();
  if (!orig) return false;
  const clone = orig.cloneNode(true);
  clone.id = 'wc-test';
  for (const a of ['role', 'aria-labelledby', 'aria-describedby']) clone.removeAttribute(a);
  clone.classList.remove('is-done', 'is-one-col');
  clone.style.removeProperty('--fit');
  clone.querySelectorAll('.opt').forEach((b, i) => {
    b.className = 'opt' + (i === 0 ? ' is-right' : i === 1 ? ' is-wrong' : '');
    b.removeAttribute('data-i');
    b.removeAttribute('aria-keyshortcuts');
    b.querySelector('.opt-w').textContent = words[i];
    b.querySelector('.opt-m').textContent = i === 0 ? '\\u2713 정답' : i === 1 ? '\\u2715 내 답' : '';
  });
  orig.after(clone);
  window.dispatchEvent(new Event('resize'));
  return new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(() => res(true))));
}
"""


# WCAG contrast audit of every visible text element on the current screen: colour vs the background actually behind it
# (walks up to the first opaque background; for gradients it takes every stop, i.e. the worst case; applies opacity).
# Needs >= 4.5:1, or >= 3:1 for large text (>= 24px, or >= 18.66px bold). Disabled controls are exempt (WCAG 1.4.3).
CONTRAST_JS = """
() => {
  const parse = (s) => { const m = /rgba?\\(([^)]+)\\)/.exec(s || ''); if (!m) return null; const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(parseFloat); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const over = (f, b) => ({ r: f.r * f.a + b.r * (1 - f.a), g: f.g * f.a + b.g * (1 - f.a), b: f.b * f.a + b.b * (1 - f.a), a: 1 });
  const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const key = (c) => [c.r, c.g, c.b].map((v) => Math.round(v)).join(',');
  function gradColors(img) {
    const out = []; let i = 0;
    while ((i = img.indexOf('linear-gradient(', i)) >= 0) {
      let depth = 0, j = i + 15;
      for (; j < img.length; j++) { if (img[j] === '(') depth++; else if (img[j] === ')') { depth--; if (depth === 0) break; } }
      for (const m of img.slice(i, j + 1).matchAll(/rgba?\\([^)]+\\)/g)) { const c = parse(m[0]); if (c && c.a > 0.5) out.push(c); }
      i = j;
    }
    return out;
  }
  function backgrounds(el) {
    const stack = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      const g = cs.backgroundImage && cs.backgroundImage !== 'none' ? gradColors(cs.backgroundImage) : [];
      const c = parse(cs.backgroundColor);
      if (g.length) { stack.push(g.map((x) => ({ ...x, a: 1 }))); break; }
      if (c && c.a > 0) { stack.push([c]); if (c.a === 1) break; }
    }
    let cands = [{ r: 255, g: 255, b: 255, a: 1 }];
    for (const layer of stack.reverse()) {
      const next = new Map();
      for (const l of layer) for (const base of cands) { const m = over(l, base); next.set(key(m), m); }
      cands = [...next.values()];
    }
    return cands;
  }
  const fails = []; let n = 0; const worst = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (el.closest('.sr, svg, .fx-layer, [hidden], script, style, noscript, option')) continue;
    if (!el.getClientRects().length) continue;
    let own = '';
    for (const t of el.childNodes) if (t.nodeType === 3) own += t.nodeValue;
    own = own.trim();
    const isField = el.tagName === 'INPUT' && el.getAttribute('placeholder');
    if (!own && !isField) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || el.matches(':disabled') || el.closest(':disabled')) continue;
    let op = 1;
    for (let e = el; e; e = e.parentElement) op *= parseFloat(getComputedStyle(e).opacity);
    const bgs = backgrounds(el);
    const probes = [];
    if (own) probes.push([parse(cs.color), own, parseFloat(cs.fontSize), parseInt(cs.fontWeight, 10)]);
    if (isField) { const pc = parse(getComputedStyle(el, '::placeholder').color); if (pc && !el.value) probes.push([pc, 'placeholder: ' + el.getAttribute('placeholder'), parseFloat(cs.fontSize), parseInt(cs.fontWeight, 10)]); }
    for (const [fg0, label, fs, fw] of probes) {
      if (!fg0) continue;
      const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
      const need = large ? 3 : 4.5;
      let min = 99;
      for (const bg of bgs) min = Math.min(min, ratio(over({ ...fg0, a: fg0.a * op }, bg), bg));
      n++;
      worst.push(min);
      if (min < need) fails.push((el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' "' + label.slice(0, 28) + '" ' + min.toFixed(2) + ':1 (need ' + need + ', ' + fs + 'px/' + fw + ')'));
    }
  }
  return { n, fails, min: worst.length ? Math.min(...worst) : null };
}
"""


class Page:
    """One page in its own context, with console/network capture."""

    def __init__(self, browser, url, label, width=390, height=844, reduced=False, tz="America/Los_Angeles", seed_records=None, shots=None, init_js=None):
        self.label, self.url, self.shots = label, url, shots
        self.errors, self.bad_requests, self.requests = [], [], 0
        self.ctx = browser.new_context(
            viewport={"width": width, "height": height},
            locale="ko-KR",
            timezone_id=tz,  # the page must show KST no matter what the device clock zone is
            reduced_motion="reduce" if reduced else "no-preference",
            device_scale_factor=1,
        )
        self.ctx.add_init_script(INIT_JS)
        if init_js:  # e.g. break localStorage before the app starts
            self.ctx.add_init_script(init_js)
        if seed_records:
            self.ctx.add_init_script(
                "try { if (!localStorage.getItem('eq.records.v1')) localStorage.setItem('eq.records.v1', %s); } catch (e) {}" % json.dumps(json.dumps(seed_records))
            )
        self.ctx.set_offline(True)
        self.page = self.ctx.new_page()
        p = self.page
        p.on("console", lambda m: self.errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        p.on("pageerror", lambda e: self.errors.append(f"pageerror: {e}"))
        p.on("request", self._on_request)
        p.goto(url)
        p.wait_for_selector("#game .lcd")
        self.data = p.evaluate("() => JSON.parse(document.getElementById('data').textContent)")
        self.sets = {s["key"]: SetData(s) for s in self.data["sets"]}

    def _on_request(self, req):
        self.requests += 1
        if not (req.url.startswith("file://") or req.url.startswith("data:")):
            self.bad_requests.append(req.url)

    def reload(self):
        self.page.reload()
        self.page.wait_for_selector("#game .lcd")

    def shot(self, name):
        if self.shots:
            self.page.screenshot(path=str(self.shots / f"{self.label}-{name}.png"), full_page=True)

    # ---- reading the screen
    def question(self):
        return self.page.evaluate(
            """() => { const c = document.querySelector('.qcard'); if (!c) return null;
              return { type: c.dataset.qtype, n: +c.dataset.qn,
                       ko: (c.querySelector('.q-ko') || {}).textContent || null,
                       text: (c.querySelector('.q-text') || {}).textContent || null,
                       options: [...c.querySelectorAll('.opt .opt-w')].map((e) => e.textContent) }; }"""
        )

    def wait_question(self, n):
        self.page.wait_for_function("(n) => { const c = document.querySelector('.qcard'); return !!c && +c.dataset.qn === n; }", arg=n)

    def word_report(self, sel=".qcard .opts", min_fs=14):
        """-> (problems, report). min_fs: smallest readable font for an option word (None = don't check)."""
        rep = self.page.evaluate(WORD_REPORT_JS, sel)
        problems = []
        for r in rep:
            probs = list(r["problems"])
            if min_fs and r["fs"] < min_fs:
                probs.append(f"font too small ({r['fs']}px)")
            if probs:
                problems.append(f"{r['word']}: {'; '.join(probs)} [font {r['fs']}px, word column {r['wordW']}px, {r['cols']} col]")
        return problems, rep

    def text(self, sel):
        el = self.page.query_selector(sel)
        return el.inner_text() if el else None

    def layout_ok(self, tag):
        """No horizontal scroll and nothing poking out past the viewport on the right."""
        r = self.page.evaluate(
            """() => { const W = document.documentElement.clientWidth; const bad = [];
              for (const e of document.querySelectorAll('body *')) {
                if (!e.getClientRects().length) continue;
                const cs = getComputedStyle(e);
                if (cs.position === 'fixed' || e.closest('.sr') || e.closest('.sky-track') || e.closest('.fx-layer') || e.closest('.fx') || e.closest('.confetti') || e.closest('.spark')) continue; // .sr = visually hidden (1px, clipped) screen-reader text
                const b = e.getBoundingClientRect();
                if (b.right > W + 1 || b.left < -1) bad.push((e.className && e.className.baseVal === undefined ? e.className : e.tagName) + ':' + Math.round(b.left) + '..' + Math.round(b.right));
              }
              return { sw: document.documentElement.scrollWidth, W, bad: bad.slice(0, 6) }; }"""
        )
        return R.check(f"[{self.label}] no horizontal overflow: {tag}", r["sw"] <= r["W"] and not r["bad"], r)

    def contrast_ok(self, tag):
        """Every visible text/background pair on the current screen meets WCAG AA (see CONTRAST_JS)."""
        r = self.page.evaluate(CONTRAST_JS)
        return R.check(f"[{self.label}] text contrast >= 4.5:1 (large text 3:1): {tag} ({r['n']} texts, worst {r['min'] and round(r['min'], 2)}:1)", r["n"] > 0 and not r["fails"], r["fails"][:6])

    def close(self):
        self.ctx.close()


def kst_now():
    return datetime.now(KST)


# ───────────────────────── long-word fitting ─────────────────────────
def check_longest_words(P: Page, S: SetData):
    """Worst-case option words (longest in the set, + a 20-letter stress word) in the real option box."""
    pg, lab = P.page, P.label
    longest = sorted(S.by_en, key=lambda e: (-len(e), e))[:5]
    named = ["enthusiasm", "presentation", "accomplish", "distinguish", "competent"]
    cases = [(f"5 longest words ({', '.join(longest)})", longest, 14)]
    if all(w in S.by_en for w in named) and sorted(named) != sorted(longest):
        cases.append((f"enthusiasm/presentation/accomplish/distinguish/competent", named, 14))
    if "desirable" in S.by_en:  # the case that was reported: 2-column desktop grid + the '✓ 정답' badge
        cases.append(("desirable (reported case) + longer words", ["desirable", "presentation", "enthusiasm", "competent", "distinguish"], 14))
    cases.append(("20-letter stress word", ["internationalization", longest[0], longest[1], "ab", "cat"], None))
    for ci, (name, words, min_fs) in enumerate(cases):
        pg.evaluate(LONGEST_JS, words)
        problems, rep = P.word_report("#wc-test", min_fs=min_fs)
        fsz = sorted(r["fs"] for r in rep)
        info = f"font {fsz[0]:g}-{fsz[-1]:g}px, {rep[0]['cols']} col" if rep else "no box"
        R.check(f"[{lab}] longest words, {name}: never broken inside a word, no overflow, badge clear ({info})", bool(rep) and not problems, problems)
        pg.evaluate("() => { const c = document.getElementById('wc-test'); if (c) c.scrollIntoView({block: 'center'}); }")
        P.shot(f"longwords-{ci + 1}")
    pg.evaluate("() => { const c = document.getElementById('wc-test'); if (c) c.remove(); }")


# ───────────────────────── screen-reader text: English must be marked lang=en ─────────────────────────
LIVE_JS = """
() => {
  const live = document.getElementById('live');
  const en = [...live.querySelectorAll('span[lang=en]')].map((s) => s.textContent);
  const rest = live.cloneNode(true);
  rest.querySelectorAll('span[lang=en]').forEach((s) => s.remove());
  const latinLabels = [...document.querySelectorAll('[aria-label]')].map((e) => e.getAttribute('aria-label')).filter((t) => /[A-Za-z]{2,}/.test(t));
  const optionsNotEn = [...document.querySelectorAll('#setSel option')].filter((o) => o.getAttribute('lang') !== 'en').length;
  return { en, rest: rest.textContent, text: live.textContent, latinLabels, optionsNotEn };
}
"""


def live_lang_problems(P: Page, expect_en=None, cloze=False):
    """The #live region (what a screen reader reads out) may hold English only inside <span lang=en>;
    no aria-label may contain an English word (a Korean voice would mangle it); the set <option>s are lang=en."""
    pg = P.page
    pg.wait_for_function("() => document.getElementById('live').textContent.trim().length > 0")
    pg.wait_for_timeout(80)
    r = pg.evaluate(LIVE_JS)
    probs = []
    if re.search(r"[A-Za-z]{2,}", r["rest"]):
        probs.append(f"English outside a lang=en span: {r['rest']!r}")
    if expect_en is not None and expect_en not in r["en"]:
        probs.append(f"answer word {expect_en!r} not in a lang=en span (spans: {r['en']})")
    if cloze and not any(len(t.strip()) > 3 for t in r["en"]):
        probs.append(f"cloze sentence not announced in lang=en spans: {r['en']}")
    if r["latinLabels"]:
        probs.append(f"aria-label with English: {r['latinLabels'][:3]}")
    if r["optionsNotEn"]:
        probs.append(f"{r['optionsNotEn']} set <option>(s) without lang=en")
    return probs


# ───────────────────────── coupon popup must fit a small phone without scrolling ─────────────────────────
POPUP_RECTS_JS = """
(ids) => {
  const dlg = document.getElementById('coupon');
  const rect = (e) => { const b = e.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
  const out = { W: document.documentElement.clientWidth, H: innerHeight, scrollTop: dlg.scrollTop, overflowY: dlg.scrollHeight - dlg.clientHeight, rects: {} };
  for (const id of ids) { const e = document.getElementById(id); out.rects[id] = e ? rect(e) : null; }
  const warn = document.getElementById('cpSaveWarn');
  out.warn = warn ? rect(warn) : null;
  out.warnText = warn ? warn.textContent.replace(/^!/, '') : null;
  return out;
}
"""
SAVE_WARN = "이 기기에 기록이 저장되지 않았어요. 이 화면을 꼭 캡처해 주세요!"
POPUP_MUST_SEE = ["cpTitle", "cpNick", "cpAt", "cpSet", "cpScore", "serialText", "fineprint"]


def check_popup_fits(P: Page, tag, unsaved=False, buttons=False):
    """Nickname, date/time, set, score, serial and the family-coupon fine print (+ the save warning, + optionally the
    close button) are all inside the viewport at once, with the dialog not scrolled."""
    pg, lab = P.page, P.label
    pg.wait_for_timeout(150)
    ids = POPUP_MUST_SEE + (["closeCoupon"] if buttons else [])
    r = pg.evaluate(POPUP_RECTS_JS, ids)
    bad = {k: v for k, v in r["rects"].items() if not v or v[1] < 0 or v[3] > r["H"] or v[0] < 0 or v[2] > r["W"]}
    R.check(
        f"[{lab}] {tag}: popup shows nickname, date/time, set, score, serial and fine print together inside the {r['W']}x{r['H']} viewport" + (" (and the close button)" if buttons else ""),
        not bad and r["scrollTop"] == 0,
        {"outside": bad, "scrollTop": r["scrollTop"], "overflowY": r["overflowY"], "rects": r["rects"]},
    )
    if unsaved:
        w = r["warn"]
        R.check(f"[{lab}] {tag}: 'not saved on this device - take a screenshot' warning is on the win popup, inside the viewport", r["warnText"] == SAVE_WARN and w is not None and w[1] >= 0 and w[3] <= r["H"] and w[2] <= r["W"], {"text": r["warnText"], "rect": w})
    else:
        R.check(f"[{lab}] {tag}: no 'not saved' warning when storage works", r["warn"] is None and pg.locator("#resSaveWarn").count() == 0)
    return r


# ───────────────────────── paused / reduced-motion banner must wrap, never clip ─────────────────────────
BANNER_JS = """
() => {
  const track = document.getElementById('skyTrack');
  const s = track.querySelector('.streamer');
  const tr = track.getBoundingClientRect();
  const sr = s.getBoundingClientRect();
  const cs = getComputedStyle(s);
  return { text: s.textContent, W: document.documentElement.clientWidth, doc: document.documentElement.scrollWidth,
    track: [tr.left, tr.right], s: [sr.left, sr.right], sSW: s.scrollWidth, sCW: s.clientWidth,
    tSW: track.scrollWidth, tCW: track.clientWidth, tSH: track.scrollHeight, tCH: track.clientHeight,
    lines: Math.round(sr.height / parseFloat(cs.lineHeight)), ellipsis: cs.textOverflow, isStatic: track.classList.contains('is-static') };
}
"""


def check_banner_fits(P: Page, tag, expect_text):
    r = P.page.evaluate(BANNER_JS)
    probs = []
    if not r["isStatic"]:
        probs.append("banner is not in static mode")
    if r["text"] != expect_text:
        probs.append(f"text {r['text']!r} != {expect_text!r}")
    if r["s"][0] < r["track"][0] - 0.5 or r["s"][1] > r["track"][1] + 0.5:
        probs.append(f"streamer {r['s']} pokes out of its track {r['track']}")
    if r["s"][0] < -0.5 or r["s"][1] > r["W"] + 0.5:
        probs.append(f"streamer {r['s']} pokes out of the {r['W']}px viewport")
    if r["sSW"] > r["sCW"] + 1:
        probs.append(f"text overflows its box ({r['sSW']} > {r['sCW']})")
    if r["tSW"] > r["tCW"] + 1 or r["tSH"] > r["tCH"] + 1:
        probs.append(f"track clips its content ({r['tSW']}x{r['tSH']} in {r['tCW']}x{r['tCH']})")
    if "ellipsis" in r["ellipsis"]:
        probs.append("text-overflow: ellipsis (nickname/time could be cut)")
    if r["doc"] > r["W"]:
        probs.append(f"page scrolls horizontally ({r['doc']} > {r['W']})")
    R.check(f"[{P.label}] static banner shows the whole text, wrapped, inside its track ({tag}; {r['lines']} line(s))", not probs, probs)


# ───────────────────────── one full game ─────────────────────────
def play_game(P: Page, set_key, nick, wrong_at=(), keyboard=False, layout=False, shot_points=(), start_via_enter=False, contrast=False, lang=False):
    """Play 10 questions. wrong_at: question numbers (1-based) to answer wrongly. Returns summary dict.
    contrast: audit text contrast on Q1/Q6 (before + after answering) and after every wrong answer.
    lang: check every screen-reader announcement marks English in lang=en spans (and no aria-label carries English)."""
    pg = P.page
    S = P.sets[set_key]
    lab = P.label
    pg.select_option("#setSel", set_key)
    pg.fill("#nick", nick)
    if layout:
        P.layout_ok("start screen")
    if start_via_enter:
        pg.press("#nick", "Enter")
    else:
        pg.click("#startBtn")
    seen_words, kinds, all_ok, word_probs, lang_probs = [], [], True, [], []
    for n in range(1, 11):
        P.wait_question(n)
        q = P.question()
        if lang:
            lang_probs += [f"Q{n} question: {p}" for p in live_lang_problems(P, cloze=q["type"] == "cloze")]
        if contrast and n in (1, 6):
            P.contrast_ok(f"question {n} ({q['type']}) before answering")
        exp_type = "meaning" if n <= 5 else "cloze"
        type_ok = q["type"] == exp_type
        if not type_ok:
            R.check(f"[{lab}] Q{n} type is {exp_type}", False, q["type"])
        all_ok &= type_ok
        opts = q["options"]
        ok5 = len(opts) == 5 and len(set(opts)) == 5 and all(o in S.by_en for o in opts)
        if not ok5:
            R.check(f"[{lab}] Q{n} has 5 distinct options from the set's words", False, opts)
        idx, found = S.solve(q)
        if not found:
            R.check(f"[{lab}] Q{n} could be solved from the embedded data (exactly one match)", False, q)
        ans_word = S.by_en[opts[idx]]
        # distractor rules (SCHEMA 4)
        bad_rule = []
        if q["type"] == "meaning":
            asked = meaning_tokens(q["ko"])
            for i, en in enumerate(opts):
                if i == idx:
                    continue
                w = S.by_en[en]
                same_meaning = any(meaning_tokens(m) & asked for m in w["meanings"])
                near_synonym = S.pair_excluded(ans_word["id"], w["id"])  # e.g. previous / former
                if same_meaning or near_synonym:
                    bad_rule.append(en)
        else:
            cz = S.cloze[ans_word["id"]]
            excl = {S.words[x]["en"] for x in cz.get("exclude", []) if x in S.words}
            for i, en in enumerate(opts):
                if i != idx and (en in excl or re.search(r"(^|[^A-Za-z])" + re.escape(en) + r"($|[^A-Za-z])", cz["text"], re.I)):
                    bad_rule.append(en)
        if bad_rule:
            R.check(f"[{lab}] Q{n} distractor rules hold", False, {"bad": bad_rule, "q": q})
        seen_words.append(ans_word["id"])
        kinds.append(q["type"])
        if layout and n in (1, 6):
            P.layout_ok(f"question {n} before answering")
        wp, _ = P.word_report()
        word_probs += [f"Q{n} before answering: {p}" for p in wp]
        if (n, "q") in shot_points:
            P.shot(f"q{n}")
        # answer
        want_wrong = n in wrong_at
        pick = idx if not want_wrong else (idx + 1 + random.randrange(4)) % 5
        if keyboard:
            pg.keyboard.press(str(pick + 1))
        else:
            pg.click(f".opt[data-i='{pick}']")
        pg.wait_for_selector(".fb")
        fb_text = pg.inner_text(".fb")
        right_text = pg.inner_text(".opt.is-right .opt-w")
        details = {
            "one right marker": pg.locator(".opt.is-right").count() == 1,
            "right marker on correct word": right_text == ans_word["en"],
            "all options aria-disabled": pg.locator(".opt[aria-disabled='true']").count() == 5,
            "marker text": ("정답" in pg.inner_text(".opt.is-right .opt-m")),
            "learn card shows word": ans_word["en"] in pg.inner_text(".learn-word"),
            "learn card shows meaning": any(m in pg.inner_text(".learn") for m in ans_word["meanings"][:1]),
            "focus on next": pg.evaluate("() => document.activeElement && document.activeElement.id") == "nextBtn",
            "live region says something": len(pg.inner_text("#live").strip()) > 3,
            "answer word in the feedback is a lang=en span": pg.locator(".fb-sub span[lang=en]").count() == 1,
        }
        if want_wrong:
            details["encouragement text"] = ENCOURAGE in fb_text
            details["picked wrong marked"] = pg.locator(".opt.is-wrong").count() == 1 and "내 답" in pg.inner_text(".opt.is-wrong .opt-m")
            details["no scolding words"] = not re.search(r"틀렸|땡|실패|오답", pg.inner_text(".fb-msg") + " " + pg.inner_text(".fb-sub"))  # the app's own wording (the learn card shows book data, which may contain e.g. '실패' as a word meaning)
        else:
            details["no encouragement text on success"] = ENCOURAGE not in fb_text
            details["creature shown"] = pg.locator(".fb .react-pet svg.sprite").count() == 1
        if q["type"] == "cloze":
            cz = S.cloze[ans_word["id"]]
            details["cloze ko translation shown"] = cz["ko"][:12] in fb_text or cz["ko"] in fb_text
            details["blank filled with answer"] = pg.inner_text(".blank").strip() == ans_word["en"]
        if ans_word.get("example_en"):
            details["example shown"] = ans_word["example_en"][:20] in fb_text
        failed = [k for k, v in details.items() if not v]
        if failed:
            R.check(f"[{lab}] Q{n} feedback: {failed}", False, fb_text[:200])
        all_ok &= not failed and ok5 and found and not bad_rule
        if (n, "fb") in shot_points:
            P.shot(f"q{n}-feedback")
        if lang:
            lang_probs += [f"Q{n} feedback: {p}" for p in live_lang_problems(P, expect_en=ans_word["en"])]
        if contrast and (n in (1, 6) or want_wrong):
            P.contrast_ok(f"question {n} after a {'wrong' if want_wrong else 'right'} answer ({q['type']})")
        wp, _ = P.word_report()
        word_probs += [f"Q{n} after answering: {p}" for p in wp]
        if layout and (n in (1, 6) or want_wrong):
            P.layout_ok(f"question {n} after answering (feedback visible)")
        # pips and egg
        correct_so_far = n - len([w for w in wrong_at if w <= n])
        pips_right = pg.locator(".pip.is-right").count()
        egg_label = pg.get_attribute(".eggpet", "aria-label") or ""
        if pips_right != correct_so_far or f"{correct_so_far}단계" not in egg_label:
            R.check(f"[{lab}] Q{n} progress strip updates (pips/egg)", False, {"pips": pips_right, "want": correct_so_far, "egg": egg_label})
            all_ok = False
        # next
        if n < 10:
            if keyboard:
                pg.keyboard.press("Enter")
            else:
                pg.click("#nextBtn")
        else:
            if not keyboard:
                last_label = pg.inner_text("#nextBtn")
                R.check(f"[{lab}] last question's button says 결과 보기", "결과" in last_label, last_label)
            if keyboard:
                pg.keyboard.press("Enter")
            else:
                pg.click("#nextBtn")
    R.check(f"[{lab}] 10 distinct words in one game", len(set(seen_words)) == 10, seen_words)
    R.check(f"[{lab}] option words never broken inside a word / never overflow, before and after answering (20 states)", not word_probs, word_probs[:6])
    if lang:
        R.check(f"[{lab}] screen-reader announcements: every English word/sentence is in a lang=en span (20 states), no aria-label carries English", not lang_probs, lang_probs[:6])
    R.check(f"[{lab}] 5 meaning then 5 cloze questions in sequence", kinds == ["meaning"] * 5 + ["cloze"] * 5, kinds)
    pg.wait_for_function("() => !document.querySelector('.qcard')")
    return {"words": seen_words, "ok": all_ok, "score": 10 - len(wrong_at)}


def read_coupon(P: Page):
    pg = P.page
    return {
        "serial": pg.inner_text("#serialText").strip(),
        "nick": pg.inner_text("#cpNick"),
        "at": pg.inner_text("#cpAt"),
        "set": pg.inner_text("#cpSet"),
        "score": pg.inner_text("#cpScore"),
        "title": pg.inner_text("#cpTitle"),
        "full": pg.inner_text("#coupon"),
    }


def check_popup(P: Page, nick, set_label, score, tag, motion=True, layout=False, unsaved=False, buttons=False, audit=False):
    """audit: also run the contrast + lang checks on the popup."""
    pg, lab = P.page, P.label
    pg.wait_for_selector("#coupon[open]")
    c = read_coupon(P)
    R.check(f"[{lab}] {tag}: popup says 'You earned 100 Robux!'", c["title"] == "You earned 100 Robux!", c["title"])
    R.check(f"[{lab}] {tag}: Korean congratulation", "축하해요! 100 로벅스를 받았어요!" in c["full"])
    R.check(f"[{lab}] {tag}: serial format RBX-AAAA-BBBB-CCCC-DDDD from the 32-char alphabet", SERIAL_RE.match(c["serial"]), c["serial"])
    R.check(f"[{lab}] {tag}: nickname shown literally", c["nick"] == nick, c["nick"])
    R.check(f"[{lab}] {tag}: set label + score shown", c["set"] == set_label and c["score"] == f"{score} / 10", (c["set"], c["score"]))
    m = re.match(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) \(한국 시간\)$", c["at"])
    near = False
    if m:
        t = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=KST)
        near = abs((kst_now() - t).total_seconds()) < 240
    R.check(f"[{lab}] {tag}: date/time is KST 'YYYY-MM-DD HH:mm' and current (device zone is not KST)", near, c["at"])
    R.check(f"[{lab}] {tag}: family-coupon fine print, not an official code", FINE_PRINT in c["full"])
    R.check(f"[{lab}] {tag}: big creature in popup", pg.locator("#coupon .cp-petwrap svg.sprite").count() == 1)
    fx = pg.locator("#coupon .fx-layer .spark, #coupon .fx-layer .confetti").count()
    if motion:
        R.check(f"[{lab}] {tag}: fireworks/confetti present (normal motion)", fx > 20, fx)
    else:
        R.check(f"[{lab}] {tag}: no fireworks/confetti with reduced motion", fx == 0, fx)
    R.check(f"[{lab}] {tag}: focus is inside the dialog (title)", pg.evaluate("() => document.activeElement && document.activeElement.id") == "cpTitle")
    serial_font = pg.evaluate("() => parseFloat(getComputedStyle(document.getElementById('serialText')).fontSize)")
    R.check(f"[{lab}] {tag}: serial is big (>=16px)", serial_font >= 16, serial_font)
    one_line = pg.evaluate("() => { const e = document.getElementById('serialText'); const cs = getComputedStyle(e); const inner = e.getBoundingClientRect().height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom) - parseFloat(cs.borderTopWidth) - parseFloat(cs.borderBottomWidth); return [Math.round(inner), parseFloat(cs.fontSize)]; }")
    R.check(f"[{lab}] {tag}: serial fits on ONE line (easy to read from a screenshot)", one_line[0] < one_line[1] * 1.3 * 1.5, one_line)
    if layout:
        P.layout_ok(f"coupon popup ({tag})")
        box = pg.evaluate("() => { const b = document.getElementById('coupon').getBoundingClientRect(); return [b.left, b.right, innerWidth]; }")
        R.check(f"[{lab}] {tag}: dialog fits the screen width", box[0] >= -0.5 and box[1] <= box[2] + 0.5, box)
    check_popup_fits(P, tag, unsaved=unsaved, buttons=buttons)
    if audit:
        P.contrast_ok(f"coupon popup ({tag})")
        lp = live_lang_problems(P, expect_en=c["serial"])
        spans = pg.evaluate("() => [...document.querySelectorAll('#cpSet span[lang=en]')].map((s) => s.textContent)")
        R.check(f"[{lab}] {tag}: popup announcement marks the serial as English; set label is a lang=en span", not lp and spans == [set_label], {"live": lp, "spans": spans})
        if unsaved:
            R.check(f"[{lab}] {tag}: the unsaved warning is also announced", SAVE_WARN in pg.inner_text("#live"))
    return c


def run_checker(P: Page, serial, nick, at, expect_valid, name):
    pg = P.page
    pg.fill("#ckSerial", serial)
    pg.fill("#ckNick", nick)
    pg.fill("#ckAt", at)
    pg.click("#ckGo")
    pg.wait_for_function("() => !document.getElementById('ckGo').disabled && !!document.querySelector('#ckVerdict .verdict')")
    v = pg.get_attribute("#ckVerdict .verdict", "data-valid")
    R.check(f"[{P.label}] checker: {name} -> {'valid' if expect_valid else 'invalid'}", v == ("true" if expect_valid else "false"), pg.inner_text("#ckVerdict"))


def flip_char(s, pos):
    c = s[pos]
    alt = ALPHA[(ALPHA.index(c) + 1) % len(ALPHA)] if c in ALPHA else "A"
    return s[:pos] + alt + s[pos + 1:]


# ───────────────────────── static checks of the built file ─────────────────────────
def static_checks(html_path: Path):
    html = html_path.read_text(encoding="utf-8")
    body = html.replace("http://www.w3.org/2000/svg", "")
    R.check("single file: no http(s):// anywhere (SVG namespace aside)", not re.search(r"https?://", body))
    R.check("no <link>, <img src>, <iframe>, <script src>", not re.search(r"<link\b|<img\b|<iframe\b|<script[^>]+src=", html, re.I))
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "fetch(", "XMLHttpRequest", "document.write"):
        R.check(f"source has no {bad}", bad not in body)
    R.check("no inline event-handler attributes or style attributes in the template", not re.search(r"\son[a-z]+\s*=|\sstyle\s*=", re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)))
    csp = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)
    R.check("CSP meta present", bool(csp))
    if csp:
        pol = csp.group(1)
        script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
        style = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
        sh = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        yh = base64.b64encode(hashlib.sha256(style.encode()).digest()).decode()
        R.check("CSP: script-src is exactly the sha256 of the inline script", f"script-src 'sha256-{sh}'" in pol, pol[:160])
        R.check("CSP: style-src is exactly the sha256 of the inline style", f"style-src 'sha256-{yh}'" in pol)
        R.check("CSP: default-src 'none', no unsafe-inline/unsafe-eval", "default-src 'none'" in pol and "unsafe" not in pol)
    R.check(f"file size reasonable ({len(html) / 1e3:.0f} KB)", len(html) < 3_000_000)


# ───────────────────────── main ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", default=str(HERE / "english-quiz.html"))
    ap.add_argument("--root", default=str(HERE), help="folder with the dayA_B data folders the page was built from")
    ap.add_argument("--artifacts", required=True, help="screenshots + report.json go here (outside the repo)")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--quick", action="store_true", help="skip the slower extra games (still plays 6 full games)")
    args = ap.parse_args()
    art = Path(args.artifacts).resolve()
    if art == REPO or REPO in art.parents:
        sys.exit(f"--artifacts must be outside the repo ({REPO})")
    art.mkdir(parents=True, exist_ok=True)
    html_path, root = Path(args.html).resolve(), Path(args.root).resolve()
    if not html_path.is_file():
        sys.exit(f"missing {html_path} (build it first: ~/.venvs/hanja-app/bin/python build.py)")
    seed = args.seed if args.seed is not None else random.randrange(1 << 30)
    random.seed(seed)
    print(f"seed {seed}; html {html_path}; root {root}; artifacts {art}")
    url = html_path.as_uri()

    print("\n== static checks")
    static_checks(html_path)
    want_sets = expected_sets(root)

    all_errors, all_bad_requests, all_pages = [], [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])

        def open_page(**kw):
            P = Page(browser, url, **kw)
            all_pages.append(P)
            return P

        # ---------- A. desktop: dropdown, nickname rules, game 1 (all correct, keyboard) ----------
        print("\n== A. desktop 1280x800: dropdown, nickname, full game via keyboard (10/10)")
        A = open_page(label="desktop", width=1280, height=800, shots=art)
        pg = A.page
        labels = pg.eval_on_selector_all("#setSel option", "(os) => os.map((o) => [o.value, o.textContent])")
        R.check("dropdown options == folders with both data files, numerically sorted", [tuple(x) for x in labels] == want_sets, {"page": labels, "want": want_sets})
        R.check("page title/brand present", "영어 단어 퀴즈" in pg.inner_text("h1"))
        R.check("banner empty state text is exact", A.text("#skyTrack .streamer") == EMPTY_BANNER, A.text("#skyTrack .streamer"))
        R.check("banner says records are per-device", "이 기기" in pg.inner_text("#skyCap"))
        A.shot("start")
        A.contrast_ok("start screen + empty banner (flying)")
        R.check("set <option>s and the start-screen set label are marked lang=en", pg.eval_on_selector_all("#setSel option", "(os) => os.every((o) => o.getAttribute('lang') === 'en')") and pg.locator(".meta span[lang=en]").count() >= 1)
        # which sets does the page consider playable? (black-box: the start button is enabled)
        playable, unplayable = [], []
        for key, _lab in want_sets:
            pg.select_option("#setSel", key)
            (playable if pg.is_enabled("#startBtn") else unplayable).append(key)
        R.check("at least one set is playable", len(playable) >= 1, {"playable": playable, "unplayable": unplayable})
        first = playable[0]
        second = playable[1] if len(playable) > 1 else first
        third = playable[2] if len(playable) > 2 else first
        print(f"  (playable: {playable}; too small: {unplayable})")
        # nickname validation
        pg.select_option("#setSel", first)
        for raw, expect in (("", "별명을 적어 주세요."), ("   ", "별명을 적어 주세요."), ("가나다라마바사아자차카타파", "12글자까지")):
            pg.fill("#nick", raw)
            pg.click("#startBtn")
            msg = pg.inner_text("#nickErr")
            R.check(f"nickname {raw!r} rejected with message", expect in msg and pg.locator(".qcard").count() == 0, msg)
        R.check("invalid nickname sets aria-invalid + keeps focus on the field", pg.get_attribute("#nick", "aria-invalid") == "true" and pg.evaluate("() => document.activeElement.id") == "nick")
        A.shot("start-nick-error")
        A.contrast_ok("start screen with the nickname error")
        res = play_game(A, first, "  하늘이  ", keyboard=True, start_via_enter=True, shot_points={(1, "fb"), (6, "fb"), (3, "q")}, contrast=True, lang=True)
        c = check_popup(A, "하늘이", dict(want_sets)[first], 10, "10/10", layout=False, buttons=True, audit=True)
        A.shot("popup")
        # banner shows the record (page behind the popup)
        banner = f"🎉 하늘이님이 {c['at'].split(' (')[0]}에 100 로벅스를 받았어요!"
        R.check("banner shows the new record text (textContent)", A.text("#skyTrack .streamer") == banner, A.text("#skyTrack .streamer"))
        R.check("banner has a flying plane/rocket in normal motion", pg.locator("#skyTrack .flyer .plane svg").count() == 1 and pg.evaluate("() => document.getAnimations().some((a) => a.effect && a.effect.target && a.effect.target.classList.contains('flyer'))"))
        # coupon checker
        pg.click("#couponToChecker")
        pg.wait_for_selector("#checker[open]")
        at = c["at"].split(" (")[0]
        A.shot("checker-empty")
        A.contrast_ok("coupon checker (empty form)")
        run_checker(A, c["serial"], "하늘이", at, True, "exact values")
        A.shot("checker-valid")
        A.contrast_ok("coupon checker (valid verdict + saved list)")
        run_checker(A, c["serial"].lower().replace("-", " "), "하늘이", at.replace(" ", "T"), True, "lowercase serial, spaces, 'T' date separator")
        run_checker(A, c["serial"], "하늘이", at.replace("-", "/"), True, "slash date separators")
        run_checker(A, c["serial"], "하늘", at, False, "wrong nickname")
        mm = int(at[-2:])
        run_checker(A, c["serial"], "하늘이", at[:-2] + f"{(mm + 1) % 60:02d}", False, "time off by one minute")
        run_checker(A, flip_char(c["serial"], len(c["serial"]) - 1), "하늘이", at, False, "tampered checksum char")
        run_checker(A, flip_char(c["serial"], 6), "하늘이", at, False, "tampered random char")
        run_checker(A, "RBX-1234", "하늘이", at, False, "malformed serial")
        run_checker(A, c["serial"], "하늘이", "내일 3시", False, "malformed date")
        A.shot("checker-invalid")
        A.contrast_ok("coupon checker (invalid verdict)")
        saved = pg.inner_text("#savedBox")
        R.check("checker lists the locally saved coupon", c["serial"] in saved and "하늘이" in saved, saved[:120])
        rec = pg.evaluate("() => JSON.parse(localStorage.getItem('eq.records.v1'))")
        R.check("record saved to localStorage (nick trimmed, serial, KST time, set)", len(rec) == 1 and rec[0]["nick"] == "하늘이" and rec[0]["serial"] == c["serial"] and rec[0]["setKey"] == first, rec)
        pg.click("#closeChecker")
        R.check("dialogs closed and focus is not lost to <body>", pg.evaluate("() => !document.querySelector('dialog[open]') && document.activeElement !== document.body"))
        # result screen after popup
        R.check("result screen shows 10 / 10 and the 'all right' note", "10" in pg.inner_text(".res-score") and pg.locator(".allright").count() == 1)
        R.check("result screen: coupon can be viewed again", pg.locator("#showCoupon").count() == 1)
        pg.click("#showCoupon")
        pg.wait_for_selector("#coupon[open]")
        R.check("re-viewed coupon shows the same serial (no new fireworks)", read_coupon(A)["serial"] == c["serial"] and pg.locator("#coupon .fx-layer").count() == 0)
        pg.keyboard.press("Escape")
        pg.wait_for_function("() => !document.querySelector('dialog[open]')")
        A.shot("result-pass")
        A.contrast_ok("result screen (10/10)")
        # mute: sound plays when unmuted, silent when muted, preference remembered
        R.check("sound played during the game when not muted (Web Audio oscillators created)", pg.evaluate("() => window.__osc") > 0)
        R.check("mute button starts unmuted (aria-pressed=true)", pg.get_attribute("#muteBtn", "aria-pressed") == "true")
        pg.click("#muteBtn")
        R.check("mute button toggles (aria-pressed=false)", pg.get_attribute("#muteBtn", "aria-pressed") == "false")
        osc0 = pg.evaluate("() => window.__osc")
        pg.click("#again")
        A.wait_question(1)
        q = A.question()
        S = A.sets[first]
        idx, _ = S.solve(q)
        pg.click(f".opt[data-i='{idx}']")
        pg.wait_for_selector(".fb")
        R.check("muted: a correct answer makes no sound", pg.evaluate("() => window.__osc") == osc0)
        A.reload()
        R.check("mute choice remembered after reload", pg.get_attribute("#muteBtn", "aria-pressed") == "false")
        R.check("last set choice + nickname remembered after reload", pg.input_value("#setSel") == first and pg.input_value("#nick") == "하늘이", (pg.input_value("#setSel"), pg.input_value("#nick")))
        R.check("banner now shows the saved record after reload", "하늘이님이" in (A.text("#skyTrack .streamer") or ""), A.text("#skyTrack .streamer"))
        R.check("no CSP violations on desktop page", pg.evaluate("() => window.__csp.length") == 0, pg.evaluate("() => window.__csp"))

        # ---------- B. phone 390: 8/10 (no popup) then 9/10 (popup), second set, unplayable set ----------
        print("\n== B. phone 390x844: 8/10 -> no coupon; play again 9/10 -> coupon; remembered choices")
        B = open_page(label="phone", width=390, height=844, shots=art)
        pg = B.page
        res = play_game(B, second, "민준", wrong_at=(3, 8), shot_points={(3, "fb"), (6, "q"), (8, "fb")}, contrast=True)
        pg.wait_for_selector(".res-title")
        R.check("8/10: no coupon popup", pg.locator("dialog[open]").count() == 0 and pg.locator("#coupon .serial").count() == 0)
        R.check("8/10: result shows score 8", pg.inner_text(".res-score").split("/")[0].strip() == "8", pg.inner_text(".res-score"))
        R.check("8/10: the 2 missed questions are listed with right answers", pg.locator(".missed li").count() == 2 and all("정답" in t for t in pg.locator(".missed li").all_inner_texts()))
        R.check("8/10: friendly message, 'play again' offered", pg.locator("#again").count() == 1 and "9개 이상" in pg.inner_text("#game"))
        R.check("8/10: nothing added to the banner records", pg.evaluate("() => (JSON.parse(localStorage.getItem('eq.records.v1') || '[]')).length") == 0)
        R.check("8/10: focus moved to the result heading", pg.evaluate("() => document.activeElement.className") == "res-title")
        B.shot("result-fail")
        B.layout_ok("result screen (8/10)")
        B.contrast_ok("result screen (8/10, missed list)")
        pg.click("#again")
        B.wait_question(1)
        R.check("'play again' starts a new game at question 1", pg.locator(".qcard[data-qn='1']").count() == 1)
        pg.click("text=그만하고 처음으로")
        pg.wait_for_selector("#startBtn")
        res2 = play_game(B, second, "민준", wrong_at=(10,), shot_points=set())
        c2 = check_popup(B, "민준", dict(want_sets)[second], 9, "9/10")
        B.shot("popup")
        B.contrast_ok("coupon popup (9/10)")
        pg.click("#closeCoupon")
        recs = pg.evaluate("() => JSON.parse(localStorage.getItem('eq.records.v1'))")
        R.check("9/10 earns the coupon (boundary) and the record is saved with score 9", len(recs) == 1 and recs[0]["score"] == 9, recs)
        # a different game gives different words / order (randomised)
        R.check("games are randomised (two 10-word draws differ)", res["words"] != res2["words"])
        # unplayable set
        small = unplayable
        if small:
            pg.click("text=처음 화면으로")
            pg.select_option("#setSel", small[0])
            R.check(f"set with too few words ({small[0]}): clear message, start disabled, no crash", pg.locator("#unplayable").count() == 1 and pg.is_disabled("#startBtn") and "부족" in pg.inner_text("#unplayable"), pg.inner_text("#game")[:200])
            B.shot("unplayable")
            B.layout_ok("unplayable set message")
            B.contrast_ok("unplayable set message")
        else:
            print("  (no too-small set in this data; degrade check skipped)")
        R.check("no CSP violations on phone page", pg.evaluate("() => window.__csp.length") == 0, pg.evaluate("() => window.__csp"))

        # ---------- C. 320px: layout of every screen ----------
        print("\n== C. 320x640 phone: every screen fits, targets are big")
        C = open_page(label="w320", width=320, height=640, shots=art)
        pg = C.page
        C.layout_ok("start screen")
        C.shot("start")
        C.contrast_ok("start screen at 320px")
        play_game(C, third, "아주아주긴별명열두글자", layout=True, shot_points={(1, "q"), (1, "fb"), (6, "q"), (6, "fb")})
        sizes = pg.evaluate("() => [...document.querySelectorAll('button')].filter((b) => b.offsetParent).map((b) => [b.className, Math.round(b.getBoundingClientRect().height)])")
        C.layout_ok("coupon popup")
        c3 = check_popup(C, "아주아주긴별명열두글자", dict(want_sets)[third], 10, "320px", layout=True)
        C.shot("popup")
        pg.evaluate("() => document.getElementById('coupon').scrollTo(0, 99999)")
        C.shot("popup-scrolled")
        pg.click("#couponToChecker")
        pg.wait_for_selector("#checker[open]")
        C.layout_ok("checker dialog")
        C.shot("checker")
        pg.click("#closeChecker")
        C.layout_ok("result screen (pass)")
        C.shot("result-pass")
        # a wrong answer at 320
        pg.click("#again")
        C.wait_question(1)
        q = C.question()
        sd = C.sets[third]
        idx, _ = sd.solve(q)
        pg.click(f".opt[data-i='{(idx + 1) % 5}']")
        pg.wait_for_selector(".fb")
        C.layout_ok("wrong-answer feedback")
        C.shot("q1-wrong-feedback")
        opt_h = pg.evaluate("() => [...document.querySelectorAll('.opt')].map((b) => b.getBoundingClientRect().height)")
        R.check("option buttons >= 56px tall at 320px", all(h >= 56 for h in opt_h), opt_h)
        pg.click("#nextBtn")
        C.wait_question(2)
        prim = pg.evaluate("() => [...document.querySelectorAll('.btn, .icon-btn, select.sel, .opt')].filter((b) => b.offsetParent).map((b) => Math.round(b.getBoundingClientRect().height))")
        R.check("buttons/select/options >= 56px tall (question screen)", all(h >= 56 for h in prim), prim)
        R.check("no CSP violations at 320px", pg.evaluate("() => window.__csp.length") == 0)

        # ---------- D. reduced motion ----------
        print("\n== D. prefers-reduced-motion: no flying, no animation, banner text rotates")
        seeded = [
            {"nick": "나나", "at": "2026-03-01 10:00", "setKey": first, "setLabel": "Day3 and 4", "score": 10, "serial": "RBX-AAAA-BBBB-CCCC-DDDD"},
            {"nick": "다다", "at": "2026-03-02 11:30", "setKey": first, "setLabel": "Day3 and 4", "score": 9, "serial": "RBX-EEEE-FFFF-GGGG-HHHH"},
        ]
        D = open_page(label="reduced", width=390, height=844, reduced=True, shots=art, seed_records=seeded)
        pg = D.page
        R.check("reduced motion: banner is static text, no flying animation", pg.locator(".flyer.is-static").count() == 1 and pg.locator("#skyTrack .plane").count() == 0 and pg.evaluate("() => document.getAnimations().length") == 0, pg.evaluate("() => document.getAnimations().length"))
        t0 = D.text("#skyTrack .streamer")
        R.check("reduced motion: banner shows a seeded record", t0 in ("🎉 나나님이 2026-03-01 10:00에 100 로벅스를 받았어요!", "🎉 다다님이 2026-03-02 11:30에 100 로벅스를 받았어요!"), t0)
        R.check("seeded records are shown newest first (first item in list)", t0 == "🎉 나나님이 2026-03-01 10:00에 100 로벅스를 받았어요!", t0)
        D.shot("start")
        D.contrast_ok("start screen with the static banner (reduced motion)")
        try:
            pg.wait_for_function("(old) => document.querySelector('#skyTrack .streamer').textContent !== old", arg=t0, timeout=9000)
            R.check("reduced motion: banner text rotates to the next record", True)
        except Exception:
            R.check("reduced motion: banner text rotates to the next record", False, D.text("#skyTrack .streamer"))
        pg.click("#skyPause")
        R.check("pause button works (label flips to 계속)", pg.inner_text("#skyPause") == "계속")
        pg.click("#skyPause")
        R.check("banner pause button toggles back (멈춤)", pg.inner_text("#skyPause") == "멈춤")
        osc_before = pg.evaluate("() => window.__osc")
        pg.fill("#nick", "별이")
        pg.select_option("#setSel", first)
        R.check("typed nickname survives changing the set dropdown", pg.input_value("#nick") == "별이", pg.input_value("#nick"))
        pg.click("#startBtn")
        # answer Q1 right, check static pose + no animations
        D.wait_question(1)
        q = D.question()
        idx, _ = D.sets[first].solve(q)
        pg.click(f".opt[data-i='{idx}']")
        pg.wait_for_selector(".fb")
        n_anim = pg.evaluate("() => document.getAnimations().length")
        R.check("reduced motion: celebration is a static pose (0 running animations)", n_anim == 0, n_anim)
        R.check("reduced motion: static creature + hearts drawn", pg.locator(".fb svg.sprite").count() == 1)
        vis = pg.evaluate("() => { const g = document.querySelector('.fb .sprite .f1'); return g ? getComputedStyle(g).visibility : 'none'; }")
        R.check("reduced motion: only frame 0 visible (no bounce)", vis == "hidden", vis)
        D.shot("q1-feedback")
        D.contrast_ok("feedback with the static pose (reduced motion)")
        # finish this game quickly (all correct) and check the popup has no fireworks
        pg.click("#nextBtn")
        for n in range(2, 11):
            D.wait_question(n)
            q = D.question()
            idx, _ = D.sets[first].solve(q)
            pg.click(f".opt[data-i='{idx}']")
            pg.wait_for_selector(".fb")
            pg.click("#nextBtn")
        cD = check_popup(D, "별이", dict(want_sets)[first], 10, "reduced", motion=False)
        D.shot("popup")
        D.contrast_ok("coupon popup (reduced motion)")
        R.check("reduced motion: dialog opens with 0 running animations", pg.evaluate("() => document.getAnimations().length") == 0, pg.evaluate("() => document.getAnimations().length"))
        R.check("reduced motion: new win is first in the banner", pg.inner_text("#skyTrack .streamer").startswith("🎉 별이님이"), pg.inner_text("#skyTrack .streamer"))
        R.check("no CSP violations (reduced)", pg.evaluate("() => window.__csp.length") == 0)

        # ---------- E. special characters in nickname: literal text, never HTML ----------
        if not args.quick:
            print("\n== E. nickname with HTML-ish characters is shown literally (textContent only)")
            E = open_page(label="xss", width=390, height=844, shots=art)
            pg = E.page
            nick = "<i>별</i>&lt;"  # exactly 12 chars (the maximum)
            play_game(E, first, nick, shot_points=set())
            c4 = check_popup(E, nick, dict(want_sets)[first], 10, "special chars")
            R.check("no element was created from the nickname", pg.locator("#coupon i, #skyTrack i").count() == 0)
            R.check("banner shows nickname literally", nick in (E.text("#skyTrack .streamer") or ""), E.text("#skyTrack .streamer"))
            pg.click("#couponToChecker")
            pg.wait_for_selector("#checker[open]")
            run_checker(E, c4["serial"], nick, c4["at"].split(" (")[0], True, "special-char nickname")
            R.check("no CSP violations (special chars)", pg.evaluate("() => window.__csp.length") == 0)

        # ---------- E2. longest words at 1280 / 390 / 320: never broken inside a word ----------
        print("\n== E2. longest option words at 1280 / 390 / 320 (real option box, real fit code)")
        long_key = max(playable, key=lambda k: sorted(len(e) for e in B.sets[k].by_en)[-1])
        for w_, h_ in ((1280, 800), (390, 844), (320, 640)):
            L = open_page(label=f"long{w_}", width=w_, height=h_, shots=art)
            L.page.select_option("#setSel", long_key)
            L.page.fill("#nick", "긴단어")
            L.page.click("#startBtn")
            L.wait_question(1)
            check_longest_words(L, L.sets[long_key])
            L.layout_ok("long words clone in place")

        # ---------- G. coupon popup on the smallest phones ----------
        print("\n== G. coupon popup on small phones: nickname, date/time, set, score, serial and fine print visible together")
        for w_, h_, nick_, btn_ in ((320, 568, "WWWWWWWWWWWW", False), (360, 640, "가나다라마바사아자차카타", True)):
            G = open_page(label=f"pop{w_}x{h_}", width=w_, height=h_, shots=art)
            play_game(G, first, nick_, shot_points=set())
            check_popup(G, nick_, dict(want_sets)[first], 10, f"{w_}x{h_}", layout=True, buttons=btn_)
            G.shot("popup")
            G.contrast_ok(f"coupon popup at {w_}x{h_}")

        # ---------- H. storage denied / full / corrupt ----------
        print("\n== H. localStorage denied, full or corrupt: warn on the win popup; reset corrupt values")
        DENY = "Object.defineProperty(window, 'localStorage', { configurable: true, get() { throw new DOMException('denied', 'SecurityError'); } });"
        FULL = "Storage.prototype.setItem = function () { throw new DOMException('full', 'QuotaExceededError'); };"
        for name, js in (("storage-denied", DENY), ("storage-full", FULL)):
            H = open_page(label=name, width=320, height=568, shots=art, init_js=js)
            pg = H.page
            R.check(f"[{name}] page still loads: start screen + empty banner", pg.locator("#startBtn").count() == 1 and H.text("#skyTrack .streamer") == EMPTY_BANNER)
            play_game(H, first, "저장실패", shot_points=set())
            ch = check_popup(H, "저장실패", dict(want_sets)[first], 10, name, layout=True, unsaved=True, audit=True)
            H.shot("popup-unsaved")
            R.check(f"[{name}] the coupon itself is still fully shown (serial valid format)", SERIAL_RE.match(ch["serial"]) is not None)
            R.check(f"[{name}] banner shows the new win from memory", "저장실패님이" in (H.text("#skyTrack .streamer") or ""), H.text("#skyTrack .streamer"))
            pg.click("#closeCoupon")
            R.check(f"[{name}] result screen repeats the warning (role=alert)", pg.locator("#resSaveWarn[role=alert]").count() == 1 and "저장되지 않았어요" in pg.inner_text("#resSaveWarn"), pg.inner_text("#game")[:200])
            H.shot("result-unsaved")
            H.contrast_ok(f"result screen with the save warning ({name})")
            H.layout_ok(f"result screen with the save warning ({name})")
            pg.click("#showCoupon")
            pg.wait_for_selector("#coupon[open]")
            R.check(f"[{name}] re-opened coupon still shows the warning", pg.locator("#cpSaveWarn").count() == 1)
            pg.click("#couponToChecker")
            pg.wait_for_selector("#checker[open]")
            saved = pg.inner_text("#savedBox")
            R.check(f"[{name}] the checker says storage is blocked and still lists this visit's coupon", "저장이 막혀" in saved and ch["serial"] in saved, saved[:200])
            H.contrast_ok(f"coupon checker with the storage-blocked note ({name})")
            pg.click("#closeChecker")
        corrupt_js = (
            "try { if (!sessionStorage.getItem('__corrupt')) { sessionStorage.setItem('__corrupt', '1');"
            " localStorage.setItem('eq.records.v1', '[{bad'); localStorage.setItem('eq.prefs.v1', '[1]'); } } catch (e) {}"
        )
        K = open_page(label="corrupt", width=320, height=568, shots=art, init_js=corrupt_js)
        pg = K.page
        raw = pg.evaluate("() => [localStorage.getItem('eq.records.v1'), localStorage.getItem('eq.prefs.v1')]")
        R.check("[corrupt] corrupt records value was reset (not kept, page did not break)", raw[0] in (None, "[]"), raw)
        R.check("[corrupt] wrong-shape prefs value was reset or rewritten as a valid object", raw[1] is None or isinstance(json.loads(raw[1]), dict), raw)
        R.check("[corrupt] page works: start screen, empty banner", pg.locator("#startBtn").count() == 1 and K.text("#skyTrack .streamer") == EMPTY_BANNER)
        play_game(K, second, "복구", shot_points=set())
        ck = check_popup(K, "복구", dict(want_sets)[second], 10, "after corrupt reset", layout=True, unsaved=False)
        pg.click("#closeCoupon")
        K.reload()
        R.check("[corrupt] storage stayed usable: record, set choice and nickname survive a reload", "복구님이" in (K.text("#skyTrack .streamer") or "") and pg.input_value("#setSel") == second and pg.input_value("#nick") == "복구", (K.text("#skyTrack .streamer"), pg.input_value("#setSel"), pg.input_value("#nick")))
        rec_after = pg.evaluate("() => JSON.parse(localStorage.getItem('eq.records.v1'))")
        R.check("[corrupt] exactly the new record is stored", len(rec_after) == 1 and rec_after[0]["serial"] == ck["serial"], rec_after)

        # ---------- I. paused / reduced-motion banner at 320px ----------
        print("\n== I. static banner at 320px wraps instead of clipping (reduced motion and paused)")
        mk = lambda nick: {"nick": nick, "at": "2026-03-02 11:30", "setKey": first, "setLabel": "Day3 and 4", "score": 10, "serial": "RBX-EEEE-FFFF-GGGG-HHHH"}
        for i, (name, recs, text) in enumerate(
            [
                ("empty message", None, EMPTY_BANNER),
                ("12-char Korean nickname", [mk("가나다라마바사아자차카타")], "🎉 가나다라마바사아자차카타님이 2026-03-02 11:30에 100 로벅스를 받았어요!"),
                ("12-char wide Latin nickname", [mk("WWWWWWWWWWWW")], "🎉 WWWWWWWWWWWW님이 2026-03-02 11:30에 100 로벅스를 받았어요!"),
            ]
        ):
            Q = open_page(label=f"banner320-{i}", width=320, height=568, reduced=True, shots=art, seed_records=recs)
            check_banner_fits(Q, f"reduced motion, {name}", text)
            Q.contrast_ok(f"static banner ({name})")
            Q.layout_ok(f"static banner ({name})")
            Q.shot("banner")
        Q = open_page(label="banner320-paused", width=320, height=568, shots=art, seed_records=[mk("WWWWWWWWWWWW")])
        R.check("normal motion at 320: the banner flies (plane present)", Q.page.locator("#skyTrack .flyer .plane svg").count() == 1)
        Q.contrast_ok("moving banner at 320px")
        Q.page.click("#skyPause")
        check_banner_fits(Q, "paused with the pause button, 12-char Latin nickname", "🎉 WWWWWWWWWWWW님이 2026-03-02 11:30에 100 로벅스를 받았어요!")
        Q.contrast_ok("paused banner at 320px")
        Q.shot("banner-paused")
        Q.page.click("#skyPause")
        R.check("resuming flies again", Q.page.locator("#skyTrack .flyer .plane svg").count() == 1 and Q.page.locator(".flyer.is-static").count() == 0)

        # collect console errors / network over all pages
        for P in all_pages:
            all_errors += [f"[{P.label}] {e}" for e in P.errors]
            all_bad_requests += [f"[{P.label}] {u}" for u in P.bad_requests]
        total_requests = sum(P.requests for P in all_pages)
        browser.close()

    print("\n== F. console + network")
    R.check("no console errors / page errors / CSP violations on any page", not all_errors, all_errors[:5])
    R.check(f"no network requests (only file:// and data:; {total_requests} seen)", not all_bad_requests, all_bad_requests[:5])

    (art / "report.json").write_text(json.dumps({"seed": seed, "html": str(html_path), "results": R.results}, ensure_ascii=False, indent=1), encoding="utf-8")
    n_fail = len(R.failed)
    print(f"\n{len(R.results) - n_fail}/{len(R.results)} checks passed; screenshots + report.json in {art}")
    if n_fail:
        print("FAILED:")
        for name, _, detail in R.failed:
            print(" -", name, "|", detail[:300])
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
