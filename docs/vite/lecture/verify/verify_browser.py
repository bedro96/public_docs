#!/usr/bin/env python3
"""Real-browser verification of vite-lecture.html (headless Chrome via Playwright, offline).

  python3 verify/verify_browser.py [--origin file|http|both] [--out DIR] [--only a,b] [--skip-full]
                                   [--speed 16] [--chrome /usr/bin/google-chrome]

Sections (--only): load, playback, controls, failclip, viewports, motion, full
Each section runs against file:// and/or a local http.server that serves docs/ like GitHub Pages
(Accept-Ranges/206) and opens /vite/lecture/vite-lecture.html. Only ONE browser is used; contexts are
closed after every section. Chrome is started with a resolver/proxy that refuses everything except
127.0.0.1, and every request is also recorded: any non-local request fails the run.

Artifacts (screenshots, JSON reports) go to --out / $VERIFY_OUT, never into the repository.
"""
import argparse
import contextlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
from playwright.sync_api import TimeoutError as PWTimeout  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = common.LECTURE_DIR
AUDIO = common.load_json(ROOT / "audio" / "manifest.json")
DATA = common.embedded_data(common.HTML.read_text(encoding="utf-8"))
SL = DATA["slides"]
CH = DATA["chapters"]
COUNT = len(SL)
TOTAL = DATA["meta"]["total"]
STARTS = [s["start"] for s in SL]
DUR = {s["n"]: s["duration"] for s in SL}
SENTS = {s["n"]: s["sentences"] for s in SL}
ALL_SECTIONS = ["load", "playback", "controls", "failclip", "viewports", "motion", "full"]
VIEWPORTS = [("1440x900", 1440, 900, False), ("1024x768", 1024, 768, False), ("390x844", 390, 844, True)]
CHROME_ARGS = [
    "--no-sandbox", "--disable-dev-shm-usage",
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",  # offline: only loopback resolves
    "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=127.0.0.1",  # ...and IP literals have no route either
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows",
]


def fmt_time(sec):
    s = int(max(0, sec))
    h, m, ss = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02d}:{ss:02d}" if h else f"{m}:{ss:02d}"


def idx_at(f):
    t = min(1.0, max(0.0, f)) * TOTAL
    return max(i for i, s in enumerate(STARTS) if s <= t)


# ------------------------------------------------------------------------------------------------ probes
class Probe:
    """Collects console messages, page errors and every request of one page."""

    def __init__(self, page, env):
        self.env = env
        self.console, self.pageerrors, self.requests, self.failed, self.bad = [], [], [], [], []
        self.crashed = False
        page.on("console", lambda m: self.console.append((m.type, m.text)))
        page.on("pageerror", lambda e: self.pageerrors.append(str(e)))
        page.on("request", lambda r: self.requests.append(r.url))
        page.on("requestfailed", lambda r: self.failed.append((r.url, r.failure)))
        page.on("response", lambda r: self.bad.append((r.url, r.status)) if r.status >= 400 else None)
        page.on("crash", lambda *_: setattr(self, "crashed", True))

    def is_local(self, url):
        if url.startswith(("file:", "data:", "blob:", "about:")):
            return self.env.origin == "file" or url.startswith(("data:", "blob:", "about:"))
        return self.env.origin == "http" and url.startswith(self.env.base + "/")

    def mark(self):
        return (len(self.console), len(self.pageerrors), len(self.requests), len(self.failed), len(self.bad))

    def console_problems(self, since=None):
        return [c for c in self.console[(since or (0,))[0]:] if c[0] in ("error", "warning")]

    def hard_failures(self, since=None, allow=()):
        """Failed requests other than cancellations (ERR_ABORTED when media/images are replaced) and `allow` substrings."""
        i = (since or (0, 0, 0, 0, 0))
        fails = [(u, f) for u, f in self.failed[i[3]:] if "ERR_ABORTED" not in (f or "") and not any(a in u for a in allow)]
        fails += [(u, s) for u, s in self.bad[i[4]:] if not any(a in u for a in allow)]
        return fails

    def aborted(self, since=None):
        i = (since or (0, 0, 0, 0, 0))
        return [u for u, f in self.failed[i[3]:] if "ERR_ABORTED" in (f or "")]

    def nonlocal_requests(self, since=None):
        i = (since or (0, 0, 0, 0, 0))
        return [u for u in self.requests[i[2]:] if not self.is_local(u)]


class Env:
    def __init__(self, browser, origin, base, out, R):
        self.browser, self.origin, self.base, self.out, self.R = browser, origin, base, out, R
        self.shots = out / "shots"
        self.shots.mkdir(parents=True, exist_ok=True)

    def url(self, hash=""):
        return (common.HTML.as_uri() if self.origin == "file" else self.base + common.HTTP_PATH) + hash

    @contextlib.contextmanager
    def page(self, viewport=(1440, 900), mobile=False, hash="", routes=(), init_scripts=(), reduced_motion=None, ready=True):
        kw = dict(viewport={"width": viewport[0], "height": viewport[1]}, service_workers="block", locale="ko-KR", device_scale_factor=1)
        if mobile:
            kw.update(is_mobile=True, has_touch=True)
        if reduced_motion:
            kw["reduced_motion"] = reduced_motion
        ctx = self.browser.new_context(**kw)
        try:
            for s in init_scripts:
                ctx.add_init_script(s)
            for pattern, handler in routes:
                ctx.route(pattern, handler)
            page = ctx.new_page()
            probe = Probe(page, self)
            page.goto(self.url(hash))
            if ready:
                page.wait_for_function("() => Boolean(window.__lecture && window.__lecture.ready)", timeout=20000)
            yield page, probe
        finally:
            ctx.close()

    def probe_checks(self, section, probe, since=None, allow=(), expect_console=False):
        """The standard trio every section reports: console clean, no failed requests, every request local."""
        R = self.R
        con = probe.console_problems(since)
        i = since or (0, 0, 0, 0, 0)
        errs = probe.pageerrors[i[1]:]
        if not expect_console:
            R.check(f"{section}: zero console errors/warnings and no uncaught exceptions", not con and not errs and not probe.crashed, (con + errs)[:4])
        fails = probe.hard_failures(since, allow)
        R.check(f"{section}: zero failed requests (no 4xx/5xx, no network errors)", not fails, fails[:4])
        ext = probe.nonlocal_requests(since)
        R.check(f"{section}: every request is local ({self.origin})", not ext, ext[:4])
        ab = probe.aborted(since)
        if ab:
            R.info(f"{section}: {len(ab)} requests cancelled by the browser (media/image replaced mid-load; not failures)", sorted({u.rsplit('/', 1)[-1] for u in ab})[:8])


# ------------------------------------------------------------------------------------------------ page helpers
def S(page):
    return page.evaluate("() => window.__lecture.state()")


def A(page):
    return page.evaluate("""() => { const a = document.getElementById('voice'); return {
        src: (a.getAttribute('src') || ''), t: a.currentTime, paused: a.paused, muted: a.muted, vol: a.volume, rate: a.playbackRate,
        rs: a.readyState, dur: a.duration, ended: a.ended, err: a.error ? a.error.code : null,
        dec: typeof a.webkitAudioDecodedByteCount === 'number' ? a.webkitAudioDecodedByteCount : null }; }""")


def until(page, js_fn, timeout=10.0, arg=None):
    try:
        page.wait_for_function(js_fn, arg=arg, timeout=int(timeout * 1000), polling=50)
        return True
    except PWTimeout:
        return False


def playing_at(page, n, min_t=0.3, timeout=20.0):
    return until(page, "([n, t]) => { const s = window.__lecture.state(); return s.n === n && s.status === 'playing' && s.time >= t; }", timeout, [n, min_t])


def blur(page):
    page.evaluate("() => { if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); }")


def start(page, tap=False):
    (page.tap if tap else page.click)("#veil-start")
    return until(page, "() => window.__lecture.state().status === 'playing'", 20)


def goto_play(page, n, min_t=0.3, speed=None):
    if speed is not None:
        page.evaluate("(v) => window.__lecture.setSpeed(v)", speed)
    page.evaluate("(n) => window.__lecture.goto(n, {play: true})", n)
    return playing_at(page, n, min_t)


def link_ok(env, href_abs):
    if env.origin == "file":
        return Path(unquote(urlparse(href_abs).path)).is_file()
    req = urllib.request.Request(href_abs, method="HEAD")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status == 200 and int(r.headers.get("Content-Length", "0")) > 0


class Steps:
    """Runs named steps; an exception becomes a FAIL for that step instead of aborting the section."""

    def __init__(self, R):
        self.R = R

    def run(self, name, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            self.R.check(name, False, f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}")


# ------------------------------------------------------------------------------------------------ audits (JS)
JS_AUDIT_LAYOUT = """() => {
  const W = window.innerWidth, H = window.innerHeight;
  const de = document.documentElement, bd = document.body;
  const clippedByAncestor = (el) => { for (let p = el.parentElement; p && p !== bd && p !== de; p = p.parentElement) {
      const cs = getComputedStyle(p); if (cs.overflowX !== 'visible') { const r = p.getBoundingClientRect(); if (r.right <= W + 1 && r.left >= -1) return true; } } return false; };
  const cut = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('[inert],[hidden],svg symbol,defs') || (el.closest('dialog') && !el.closest('dialog').open)) continue;
    if (!el.checkVisibility({checkVisibilityCSS: true})) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (r.left < W - 1 && r.right > W + 1 && !clippedByAncestor(el)) cut.push((el.id || el.className || el.tagName).toString().slice(0, 40) + ' r=' + Math.round(r.right));
    if (r.left < -1 && r.right > 1 && !clippedByAncestor(el)) cut.push((el.id || el.className || el.tagName).toString().slice(0, 40) + ' l=' + Math.round(r.left));
  }
  return { W, H, innerW: W, docScrollW: de.scrollWidth, bodyScrollW: bd.scrollWidth, docScrollH: de.scrollHeight, cut: cut.slice(0, 8) };
}"""

JS_CONTROLS = """(ids) => ids.map((id) => {
  const el = document.getElementById(id);
  if (!el) return { id, missing: true };
  const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
  const vis = el.checkVisibility({checkVisibilityCSS: true}) && r.width > 0 && r.height > 0 && !el.closest('[inert]');
  const inView = r.left >= -0.5 && r.top >= -0.5 && r.right <= window.innerWidth + 0.5 && r.bottom <= window.innerHeight + 0.5;
  const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return { id, vis, inView, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10, hit: !!top && (top === el || el.contains(top) || top.contains(el)), pe: cs.pointerEvents };
})"""

JS_TOUCH = """() => {
  const W = window.innerWidth, H = window.innerHeight, out = [];
  const sel = 'button, a[href], input, [role=slider], [role=switch], [role=tab], select, summary';
  for (const el of document.querySelectorAll(sel)) {
    if (el.closest('[inert],[hidden]') || (el.closest('dialog') && !el.closest('dialog').open)) continue;
    if (!el.checkVisibility({checkVisibilityCSS: true})) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1 || r.right <= 0 || r.left >= W || r.bottom <= 0 || r.top >= H) continue;
    out.push({ n: (el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0]) + (el.getAttribute('aria-label') ? ' "' + el.getAttribute('aria-label').slice(0, 24) + '"' : ''), w: Math.round(r.width), h: Math.round(r.height) });
  }
  return out;
}"""

JS_FONTS = """() => {
  const small = {}; let checked = 0;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.nodeValue.trim()) continue;
    const el = node.parentElement;
    if (!el || el.closest('[inert],[hidden],svg,script,style,noscript') || (el.closest('dialog') && !el.closest('dialog').open)) continue;
    if (!el.checkVisibility({checkVisibilityCSS: true})) continue;
    checked++;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 14) small[(el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0]) + ' ' + fs + 'px'] = node.nodeValue.trim().slice(0, 20);
  }
  return { checked, small };
}"""

JS_NAMES = """() => {
  const out = [];
  for (const el of document.querySelectorAll('button, a[href], input, [role=slider], [role=switch], [role=tab], dialog, aside')) {
    let name = el.getAttribute('aria-label') || '';
    const lb = el.getAttribute('aria-labelledby');
    if (!name && lb) name = lb.split(' ').map((i) => (document.getElementById(i) || {}).textContent || '').join(' ');
    if (!name && el.labels && el.labels.length) name = el.labels[0].textContent;
    if (!name) name = el.textContent.trim() || el.getAttribute('title') || '';
    out.push({ n: (el.id ? '#' + el.id : el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0]), name: name.trim().slice(0, 40) });
  }
  return out;
}"""

JS_STYLE_SCAN = """() => {
  const bad = [];
  for (const el of document.querySelectorAll('*')) {
    const cs = getComputedStyle(el);
    const td = Math.max(...cs.transitionDuration.split(',').map((s) => parseFloat(s) * (s.includes('ms') ? 0.001 : 1)));
    const ad = cs.animationName !== 'none' ? Math.max(...cs.animationDuration.split(',').map((s) => parseFloat(s) * (s.includes('ms') ? 0.001 : 1))) : 0;
    if (td > 0.02 || ad > 0.02) bad.push((el.id || el.className || el.tagName).toString().slice(0, 30) + ' t=' + td + ' a=' + ad);
  }
  return bad.slice(0, 8);
}"""


# ------------------------------------------------------------------------------------------------ sections
def sec_load(env):
    R = env.R
    with env.page() as (page, probe):
        until(page, "() => document.fonts.status === 'loaded'", 5)
        page.evaluate("() => document.fonts.ready.then(() => 0)")
        page.wait_for_timeout(1500)
        env.probe_checks("load", probe)
        reqs = probe.requests
        n_audio = sum(1 for u in reqs if u.endswith(".mp3"))
        n_img = sum(1 for u in reqs if u.endswith(".webp"))
        R.check("load: media is lazy (<=3 audio and <=8 image requests before the lecture starts)", n_audio <= 3 and n_img <= 8, f"{len(reqs)} requests: audio={n_audio} webp={n_img}")
        s = S(page)
        R.check("load: idle state with the start veil showing", s["status"] == "idle" and s["veil"] and s["n"] == 1, {k: s[k] for k in ("status", "veil", "n")})
        R.check("load: start button is focused and labelled 강의 시작", page.evaluate("() => document.activeElement && document.activeElement.id") == "veil-start" and page.inner_text("#veil-start-label").strip() == "강의 시작")
        img = page.evaluate("() => { const i = document.getElementById('slide-img'); return {c: i.complete, w: i.naturalWidth, h: i.naturalHeight, ready: i.classList.contains('is-ready'), src: i.getAttribute('src')}; }")
        R.check("load: slide 1 image decoded at 1920x1080", img["c"] and (img["w"], img["h"]) == (1920, 1080) and img["ready"], img)
        fonts = page.evaluate("() => [...document.fonts].map((f) => f.family + ':' + f.status)")
        R.check("load: embedded fonts did not error", fonts and all(not f.endswith(":error") for f in fonts), fonts)
        meta = page.evaluate("() => ({lang: document.documentElement.lang, title: document.title, h1: document.getElementById('lecture-title').textContent, viewport: (document.querySelector('meta[name=viewport]') || {}).content})")
        R.check("load: lang=ko, Korean title, viewport meta", meta["lang"] == "ko" and "Vite" in meta["title"] and meta["viewport"] and "width=device-width" in meta["viewport"], meta)
        R.check("load: veil shows title, slide count and total length", re.search(r"89장.*1시간 18분", page.inner_text("#veil-sub")) is not None, page.inner_text("#veil-sub"))
        R.check("load: credit Microsoft Korea STU on the veil", "Microsoft Korea STU" in page.inner_text("#veil-credit"), page.inner_text("#veil-credit"))
        page.click("#btn-materials")
        about = page.inner_text("#pane-settings")
        R.check("load: settings pane credits Microsoft Korea STU, says the voice is AI (MAI-Voice-2) and slides are the v2 deck", "Microsoft Korea STU" in about and "MAI-Voice-2" in about and "v2" in about, re.sub(r"\s+", " ", about)[-160:])
        links = page.evaluate("() => [...document.querySelectorAll('#download-list a')].map((a) => ({href: a.href, dl: a.hasAttribute('download'), text: a.textContent.trim()}))")
        ok = len(links) == 2 and all(l["dl"] and link_ok(env, l["href"]) for l in links)
        R.check("load: two PPTX download links resolve (v2 deck + references deck)", ok, [(l["href"].rsplit("/", 1)[-1]) for l in links])
        names = page.evaluate(JS_NAMES)
        nameless = [x["n"] for x in names if not x["name"]]
        non_ko = [(x["n"], x["name"]) for x in names if x["name"] and not re.search(r"[가-힣]", x["name"])]
        R.check("load: every control has an accessible name, in Korean", not nameless and not non_ko, (nameless + non_ko)[:6])
        page.keyboard.press("Escape")
        env.probe_checks("load(after panel open)", probe)


JS_SYNC_ON = """() => {
  const a = document.getElementById('voice'), dots = document.getElementById('cap-dots'), txt = document.getElementById('cap-text'), list = document.getElementById('script-list');
  const Z = window.__sync = { out: [], on: true };
  const tick = () => { if (!Z.on) return;
    const k = Array.prototype.findIndex.call(dots.children, (d) => d.classList.contains('is-now'));
    const sl = Array.prototype.findIndex.call(list.querySelectorAll('.sent'), (b) => b.classList.contains('is-now'));
    Z.out.push([a.currentTime, k, txt.textContent, sl, performance.now()]);
    setTimeout(tick, 20); };
  tick();
}"""


def sec_playback(env):
    R = env.R
    st = Steps(R)
    with env.page() as (page, probe):
        # real click, real sound
        R.check("playback: click on 강의 시작 starts playback", start(page), S(page))
        s = S(page)
        R.check("playback: veil hidden once playing", not s["veil"])
        until(page, "() => window.__lecture.state().time > 1.0", 15)
        a1 = A(page)
        w1 = time.monotonic()
        page.wait_for_timeout(2000)
        a2 = A(page)
        w2 = time.monotonic()
        dm, dw = a2["t"] - a1["t"], w2 - w1
        R.check("playback: audio.currentTime advances in real time (not paused/muted/silent-volume)",
                a2["src"].endswith("audio/01.mp3") and not a2["paused"] and not a2["muted"] and a2["vol"] > 0 and a2["err"] is None and 0.7 * dw < dm < 1.3 * dw, f"Δmedia {dm:.2f}s over {dw:.2f}s wall; {a2}")
        R.check("playback: browser-decoded clip duration == manifest (±0.15 s)", abs(a2["dur"] - DUR[1]) < 0.15, f"{a2['dur']} vs {DUR[1]}")
        if a1["dec"] is not None:
            R.check("playback: audio decoder consumed bytes while playing (webkitAudioDecodedByteCount grows)", a2["dec"] > a1["dec"] > 0, f"{a1['dec']} -> {a2['dec']}")
        s = S(page)
        R.check("playback: state clock tracks audio.currentTime (master clock)", abs(s["time"] - A(page)["t"]) < 0.4, f"state.time={s['time']:.2f}")
        R.check("playback: play button shows 일시정지 while playing", page.inner_text("#play-label").strip() == "일시정지")
        env.probe_checks("playback(start)", probe)

        # subtitle sentence highlight vs manifest offsets on 5 slides
        total_samples, all_bad, lags = 0, [], []
        for n in (1, 23, 47, 66, 89):
            def one(n=n):
                nonlocal total_samples
                sents = SENTS[n]
                cands = range(1, len(sents) - 1) if len(sents) >= 3 else range(0, len(sents) - 1)
                k = min(cands, key=lambda j: sents[j]["end"] - sents[j]["start"])
                t0 = max(0.0, sents[k]["start"] - 1.2)
                t_stop = min(sents[k + 1]["start"] + 1.0, DUR[n] - 0.6)
                if not goto_play(page, n, 0.2, speed=1):
                    R.check(f"playback: slide {n} starts", False, S(page))
                    return
                page.evaluate("(t) => window.__lecture.seek(t)", t0)
                until(page, "(t) => Math.abs(document.getElementById('voice').currentTime - t) < 1.2", 8, t0)
                page.evaluate(JS_SYNC_ON)
                ok = until(page, "(t) => document.getElementById('voice').currentTime >= t", t_stop - t0 + 12, t_stop)
                out = page.evaluate("() => { window.__sync.on = false; return window.__sync.out; }")
                bad, last_k = [], None
                for t, kd, text, sl, _ in out:
                    if t < t0 + 0.05 or t > t_stop + 0.3:
                        continue
                    total_samples += 1
                    lower = float("-inf") if kd <= 0 else sents[kd]["start"]
                    upper = float("inf") if kd >= len(sents) - 1 else sents[kd + 1]["start"]
                    if kd < 0 or not (lower - 0.3 <= t <= upper + 0.3) or text != sents[kd]["text"]:
                        bad.append((round(t, 2), kd, text[:12]))
                    if sl >= 0 and sl != kd:
                        bad.append((round(t, 2), "script-panel", sl, kd))
                    if last_k is not None and kd != last_k:
                        if kd == last_k + 1:
                            lags.append(t - sents[kd]["start"])
                        else:
                            bad.append((round(t, 2), "non-sequential", last_k, kd))
                    last_k = kd
                R.check(f"playback: slide {n}: caption + 대본 highlight follow manifest offsets (±0.3 s)", ok and not bad and len(out) > 20,
                        bad[:3] or f"{len(out)} samples over {t_stop - t0:.1f}s media, sentence {k}->{k + 1} (manifest start {sents[k + 1]['start']:.2f}s)")
                all_bad.extend(bad)
            st.run(f"playback: slide {n} sync", one)
        if lags:
            R.check("playback: caption switch lag vs manifest start within [-0.3, +0.3] s", -0.3 <= min(lags) and max(lags) <= 0.3, f"{len(lags)} transitions, lag {min(lags) * 1000:.0f}..{max(lags) * 1000:.0f} ms")
        R.info("playback: sync samples", total_samples)
        # script panel text == manifest (display form) on a sample slide
        goto_play(page, 47, 0.2, speed=1)
        page.evaluate("() => window.__lecture.pause()")
        texts = page.evaluate("() => [...document.querySelectorAll('#script-list .sent')].map((b) => b.textContent.replace(/^\\d+:\\d+/, '').trim())")
        R.check("playback: 대본 panel lists the manifest sentences of slide 47 verbatim", texts == [x["text"] for x in SENTS[47]], f"{len(texts)} vs {len(SENTS[47])}")
        env.probe_checks("playback(sync)", probe)


def sec_controls(env):
    R = env.R
    st = Steps(R)
    with env.page(hash="#s=12") as (page, probe):
        R.check("controls: deep link #s=12 opens slide 12 and the veil offers it", S(page)["n"] == 12 and "12번 슬라이드부터 시작" in page.inner_text("#veil-start-label"), page.inner_text("#veil-start-label"))
        R.check("controls: start from deep link plays audio/12.mp3", start(page) and A(page)["src"].endswith("audio/12.mp3"), A(page)["src"])
        until(page, "() => window.__lecture.state().time > 2.0", 15)

        def pause_resume():
            blur(page)
            page.keyboard.press("Space")
            until(page, "() => window.__lecture.state().status === 'paused'", 3)
            a1 = A(page)
            page.wait_for_timeout(1500)
            a2 = A(page)
            s = S(page)
            R.check("controls: pause (Space) freezes audio and slide position", s["status"] == "paused" and a2["paused"] and abs(a2["t"] - a1["t"]) < 0.05 and s["n"] == 12, f"t {a1['t']:.2f}->{a2['t']:.2f}, n={s['n']}")
            R.check("controls: play button shows 재생 while paused", page.inner_text("#play-label").strip() == "재생")
            page.keyboard.press("k")
            until(page, "(t) => window.__lecture.state().status === 'playing' && document.getElementById('voice').currentTime > t + 0.5", 8, a2["t"])
            a3 = A(page)
            R.check("controls: resume (K) continues from the paused position (not from 0)", a2["t"] - 0.05 <= a3["t"] <= a2["t"] + 5 and S(page)["n"] == 12, f"paused at {a2['t']:.2f}s, now {a3['t']:.2f}s")
            page.click("#btn-play")
            until(page, "() => window.__lecture.state().status === 'paused'", 3)
            b1 = A(page)["t"]
            page.click("#btn-play")
            until(page, "(t) => document.getElementById('voice').currentTime > t + 0.4", 8, b1)
            R.check("controls: play/pause button click pauses and resumes in place", abs(A(page)["t"] - b1) < 5 and S(page)["status"] == "playing")
        st.run("controls: pause/resume", pause_resume)

        def prev_next():
            goto_play(page, 12, 0.3)
            blur(page)
            page.keyboard.press("ArrowRight")
            R.check("controls: → goes to slide 13 and keeps playing its clip", playing_at(page, 13, 0.2) and A(page)["src"].endswith("audio/13.mp3"), S(page))
            page.keyboard.press("l")
            R.check("controls: L goes to slide 14", playing_at(page, 14, 0.1), S(page)["n"])
            page.keyboard.press("j")
            R.check("controls: J goes back to slide 13", playing_at(page, 13, 0.1), S(page)["n"])
            page.keyboard.press("ArrowLeft")
            R.check("controls: ← goes back to slide 12", playing_at(page, 12, 0.1), S(page)["n"])
            page.click("#btn-next")
            R.check("controls: next button → 13", playing_at(page, 13, 0.1), S(page)["n"])
            page.click("#btn-prev")
            R.check("controls: prev button → 12", playing_at(page, 12, 0.1), S(page)["n"])
            blur(page)
            page.keyboard.press("Home")
            R.check("controls: Home → slide 1", playing_at(page, 1, 0.1), S(page)["n"])
            R.check("controls: prev is aria-disabled on slide 1", page.get_attribute("#btn-prev", "aria-disabled") == "true")
            page.keyboard.press("End")
            R.check("controls: End → slide 89", playing_at(page, 89, 0.1), S(page)["n"])
            R.check("controls: next is aria-disabled on slide 89", page.get_attribute("#btn-next", "aria-disabled") == "true")
        st.run("controls: prev/next/home/end", prev_next)

        def replay():
            goto_play(page, 12, 2.5)
            t_before = A(page)["t"]
            page.click("#btn-replay")
            until(page, "() => window.__lecture.state().time < 1.5 && window.__lecture.state().status === 'playing'", 6)
            s = S(page)
            R.check("controls: replay restarts the slide from 0:00 and keeps playing", s["n"] == 12 and s["time"] < 1.8 and s["status"] == "playing" and t_before > 2.0, f"was {t_before:.2f}s, now {s['time']:.2f}s")
        st.run("controls: replay", replay)

        def seekbar():
            goto_play(page, 12, 0.3)
            box = page.locator("#seek").bounding_box()
            y = box["y"] + box["height"] / 2
            for f in (0.1, 0.5, 0.9):
                page.mouse.click(box["x"] + box["width"] * f, y)
                until(page, "() => window.__lecture.state().status !== 'loading'", 6)
                n = S(page)["n"] - 1
                okset = {idx_at(f - 0.0015), idx_at(f + 0.0015)}
                R.check(f"controls: progress-bar click at {int(f * 100)}% jumps to slide {idx_at(f) + 1}", n in okset, f"got {n + 1}, aria-valuenow={page.get_attribute('#seek', 'aria-valuenow')}")
                R.check(f"controls: hash follows slide ({f:.0%})", page.evaluate("() => location.hash") == f"#s={n + 1}")
            R.check("controls: playback continues after a seek click", S(page)["status"] in ("playing", "loading"), S(page)["status"])
            page.mouse.move(box["x"] + 12, y)
            page.mouse.down()
            page.mouse.move(box["x"] + box["width"] * 0.4, y, steps=6)
            tip = page.evaluate("() => ({hidden: document.getElementById('seek-tip').hidden, text: document.getElementById('seek-tip-text').textContent})")
            page.mouse.move(box["x"] + box["width"] * 0.75, y, steps=6)
            page.mouse.up()
            until(page, "() => window.__lecture.state().status !== 'loading'", 6)
            n = S(page)["n"] - 1
            R.check("controls: progress-bar drag to 75% lands on the matching slide", n in {idx_at(0.7485), idx_at(0.7515)} and not tip["hidden"], f"got {n + 1}, expected {idx_at(0.75) + 1}; tip={tip['text'][:30]}")
            blur(page)
            page.focus("#seek")
            page.keyboard.press("Home")
            R.check("controls: seek bar keyboard Home → 1", playing_at(page, 1, 0.0, 6), S(page)["n"])
            page.keyboard.press("ArrowRight")
            R.check("controls: seek bar keyboard → advances one slide", playing_at(page, 2, 0.0, 6), S(page)["n"])
            page.keyboard.press("End")
            R.check("controls: seek bar keyboard End → 89", S(page)["n"] == 89 and page.get_attribute("#seek", "aria-valuenow") == "89")
        st.run("controls: seek via progress bar", seekbar)

        def chapters():
            if S(page)["panel"] != "open":
                page.click("#btn-panel")
            page.click("#tab-chapters")
            cnt = page.evaluate("() => document.querySelectorAll('#chapter-list > li').length")
            R.check("controls: chapter list shows all chapters", cnt == len(CH) == 10, cnt)
            metas = page.evaluate("() => [...document.querySelectorAll('#chapter-list > li > .chap')].map((b) => b.querySelector('.chap-meta').textContent)")
            want = [(f"슬라이드 {c['from']}" if c["from"] == c["to"] else f"슬라이드 {c['from']}–{c['to']}") + f" · {fmt_time(c['start'])}–{fmt_time(c['end'])}" for c in CH]
            R.check("controls: chapter rows show slide range and time range from the manifest", metas == want, [m for m, w in zip(metas, want) if m != w][:2])
            bad = []
            for ci in range(len(CH)):
                page.click(f"#chapter-list .chap[data-ci='{ci}']")
                ok = until(page, "(n) => window.__lecture.state().n === n", 5, CH[ci]["from"])
                s = S(page)
                if not (ok and s["status"] in ("playing", "loading") and A(page)["src"].endswith(f"audio/{CH[ci]['from']:02d}.mp3")):
                    bad.append((ci, CH[ci]["from"], s["n"], s["status"]))
            R.check("controls: clicking each of the 10 chapters jumps to its first slide and plays that clip", not bad, bad[:3])
            page.click("#tab-chapters")
            ch_i = next(i for i, c in enumerate(CH) if c["first"] <= S(page)["index"] <= c["last"])
            want_i = CH[ch_i]["last"]
            page.click(f"#chapter-list .chap-slide[data-i='{want_i}']")
            R.check("controls: a slide row inside the current chapter jumps to that slide", until(page, "(n) => window.__lecture.state().n === n", 5, want_i + 1), S(page)["n"])
        st.run("controls: chapter list", chapters)

        def speed():
            goto_play(page, 12, 0.3, speed=1)
            blur(page)
            page.keyboard.press("]")
            R.check("controls: ] speeds up to 1.25× and audio.playbackRate follows", S(page)["speed"] == 1.25 and abs(A(page)["rate"] - 1.25) < 0.01, (S(page)["speed"], A(page)["rate"]))
            for _ in range(8):
                page.keyboard.press("]")
            R.check("controls: speed is capped at 2× from the keyboard", S(page)["speed"] == 2 and abs(A(page)["rate"] - 2) < 0.01, S(page)["speed"])
            js = "async (ms) => { const a = document.getElementById('voice'); const t0 = a.currentTime, w0 = performance.now(); await new Promise((r) => setTimeout(r, ms)); return [a.currentTime - t0, (performance.now() - w0) / 1000, a.playbackRate]; }"
            dm, dw, rate = page.evaluate(js, 2500)
            R.check("controls: at 2× the audio clock really runs ~2× wall time", 1.6 <= dm / dw <= 2.4, f"{dm:.2f}s media / {dw:.2f}s wall = {dm / dw:.2f}")
            for _ in range(9):
                page.keyboard.press("[")
            R.check("controls: [ slows down to the 0.75× floor", S(page)["speed"] == 0.75 and abs(A(page)["rate"] - 0.75) < 0.01, S(page)["speed"])
            dm, dw, rate = page.evaluate(js, 2500)
            R.check("controls: at 0.75× the audio clock runs ~0.75× wall time", 0.6 <= dm / dw <= 0.9, f"{dm / dw:.2f}")
            page.click("#btn-speed")
            R.check("controls: speed button cycles to the next speed (1×)", S(page)["speed"] == 1 and page.inner_text("#speed-label").strip() == "1×", page.inner_text("#speed-label"))
            page.click("#tab-settings")
            page.click("#speed-seg button[data-v='1.5']")
            R.check("controls: settings speed buttons set 1.5×", S(page)["speed"] == 1.5 and abs(A(page)["rate"] - 1.5) < 0.01)
            page.click("#speed-seg button[data-v='1']")
        st.run("controls: speed", speed)

        def mute_volume():
            blur(page)
            page.keyboard.press("m")
            R.check("controls: M mutes (audio.muted, switch, button label)", A(page)["muted"] is True and page.get_attribute("#set-mute", "aria-checked") == "true" and "해제" in page.get_attribute("#btn-mute", "aria-label"), A(page)["muted"])
            R.check("controls: mute does not pause playback", S(page)["status"] == "playing")
            page.keyboard.press("m")
            R.check("controls: M again unmutes", A(page)["muted"] is False)
            page.click("#btn-mute")
            R.check("controls: mute button click mutes", A(page)["muted"] is True)
            page.click("#btn-mute")
            page.fill("#vol", "30")
            R.check("controls: volume slider sets audio.volume (0.3)", abs(A(page)["vol"] - 0.3) < 0.01, A(page)["vol"])
            page.fill("#vol", "90")
        st.run("controls: mute/volume", mute_volume)

        def captions():
            blur(page)
            page.keyboard.press("c")
            hidden = page.evaluate("() => { const c = document.getElementById('captions'); const cs = getComputedStyle(c); const r = c.getBoundingClientRect(); return cs.display === 'none' || cs.visibility === 'hidden' || r.height < 2; }")
            R.check("controls: C hides the subtitle bar (button aria-pressed=false)", hidden and page.get_attribute("#btn-captions", "aria-pressed") == "false", hidden)
            page.click("#btn-captions")
            shown = page.evaluate("() => document.getElementById('captions').getBoundingClientRect().height > 10")
            R.check("controls: captions button shows them again", shown and page.get_attribute("#btn-captions", "aria-pressed") == "true")
        st.run("controls: captions", captions)

        def auto_off():
            blur(page)
            page.keyboard.press("a")
            R.check("controls: A turns auto-advance off (state, button, switch)", S(page)["auto"] is False and page.get_attribute("#btn-auto", "aria-pressed") == "false" and page.get_attribute("#set-auto", "aria-checked") == "false")
            goto_play(page, 5, 0.2, speed=1)
            page.evaluate("(t) => window.__lecture.seek(t)", DUR[5] - 2.0)
            ended = until(page, "() => document.getElementById('voice').ended && window.__lecture.state().status === 'paused'", 12)
            page.wait_for_timeout(3000)
            s, a = S(page), A(page)
            R.check("controls: auto off → slide 5 stays at the end of its clip for >3× the 0.9 s gap, no advance", ended and s["n"] == 5 and s["status"] == "paused" and a["src"].endswith("audio/05.mp3") and a["t"] >= DUR[5] - 0.3, f"n={s['n']} status={s['status']} t={a['t']:.2f}/{DUR[5]}")
            page.click("#btn-play")
            R.check("controls: pressing play after the end continues to slide 6", playing_at(page, 6, 0.1, 8), S(page))
            page.keyboard.press("a")
        st.run("controls: auto-advance off", auto_off)

        def gap():
            blur(page)
            R.check("controls: A turns auto-advance back on", S(page)["auto"] is True)
            goto_play(page, 7, 0.2, speed=1)
            page.evaluate("""() => { const a = document.getElementById('voice'), cnt = document.getElementById('slide-count'); const Z = window.__gap = {te: null, tn: null};
              a.addEventListener('ended', () => { Z.te = performance.now(); }, {once: true});
              new MutationObserver(() => { if (Z.te !== null && Z.tn === null) Z.tn = performance.now(); }).observe(cnt, {childList: true, characterData: true, subtree: true}); }""")
            page.evaluate("(t) => window.__lecture.seek(t)", DUR[7] - 2.5)
            ok = until(page, "() => window.__gap.tn !== null", 14)
            g = page.evaluate("() => window.__gap.tn - window.__gap.te")
            R.check("controls: auto on → next slide starts 0.9 s after the clip ends (0.8–1.4 s)", ok and 800 <= g <= 1400, f"{g:.0f} ms")
            R.check("controls: slide 8 plays after the automatic advance", playing_at(page, 8, 0.1, 10), S(page))
        st.run("controls: auto-advance gap", gap)

        def keyboard_dialogs():
            blur(page)
            page.keyboard.press("g")
            R.check("controls: G opens the slide grid with 89 thumbnails", page.evaluate("() => document.getElementById('grid-dialog').open") and page.evaluate("() => document.querySelectorAll('#grid-body .thumb').length") == COUNT)
            n0 = S(page)["n"]
            page.keyboard.press("ArrowRight")
            R.check("controls: slide shortcuts are inert while the grid is open", S(page)["n"] == n0)
            page.keyboard.press("Escape")
            R.check("controls: Esc closes the grid", not page.evaluate("() => document.getElementById('grid-dialog').open"))
            page.keyboard.press("g")
            page.click("#grid-body .thumb[data-i='46']")
            R.check("controls: clicking thumbnail 47 closes the grid and jumps to slide 47", until(page, "() => window.__lecture.state().n === 47", 5) and not page.evaluate("() => document.getElementById('grid-dialog').open"), S(page)["n"])
            blur(page)
            page.keyboard.press("?")
            R.check("controls: ? opens the help dialog", page.evaluate("() => document.getElementById('help-dialog').open"))
            help_text = page.inner_text("#help-dialog")
            R.check("controls: help lists the shortcuts (Space, ←/→, Home/End, [ ], M, C, A, G, F, ?)", all(k in help_text for k in ("Space", "Home", "End", "[", "]", "M", "C", "A", "G", "F", "?")), re.sub(r"\s+", " ", help_text)[:120])
            page.keyboard.press("Escape")
            R.check("controls: Esc closes help (no keyboard trap)", not page.evaluate("() => document.getElementById('help-dialog').open"))
            before = S(page)["panel"]
            blur(page)
            page.keyboard.press("p")
            R.check("controls: P toggles the script/chapter panel", S(page)["panel"] != before)
            page.keyboard.press("p")
            R.check("controls: P toggles it back", S(page)["panel"] == before)
        st.run("controls: grid/help/panel", keyboard_dialogs)

        def fullscreen():
            m = probe.mark()
            R.check("controls: fullscreen button exists", page.evaluate("() => !document.getElementById('btn-full').hidden"))
            blur(page)
            page.keyboard.press("f")
            page.wait_for_timeout(800)
            entered = page.evaluate("() => !!document.fullscreenElement")
            page.click("#btn-full")
            page.wait_for_timeout(800)
            after = page.evaluate("() => !!document.fullscreenElement")
            if after:
                page.click("#btn-full")
                page.wait_for_timeout(500)
            alive = S(page)["n"] >= 1
            con = probe.console_problems(m)
            R.check("controls: F / fullscreen button do not throw (no console errors, page alive)", not con and not probe.pageerrors[m[1]:] and alive, f"entered via F={entered}; after click={after}; {con[:2]}")
            # Browsers may refuse fullscreen (iOS, embedded frames, permissions policy): the returned promise rejects.
            page.evaluate("() => document.fullscreenElement ? document.exitFullscreen() : null")
            page.wait_for_timeout(500)
            page.evaluate("() => { const deny = () => Promise.reject(new TypeError('Permissions check failed')); Element.prototype.requestFullscreen = deny; document.documentElement.requestFullscreen = deny; }")
            m = probe.mark()
            blur(page)
            page.keyboard.press("f")
            page.click("#btn-full")
            page.wait_for_timeout(600)
            con = probe.console_problems(m)
            R.check("controls: a refused fullscreen request (rejected promise) is swallowed, not an uncaught error", not con and not probe.pageerrors[m[1]:] and S(page)["n"] >= 1, (con + probe.pageerrors[m[1]:])[:2])
        st.run("controls: fullscreen", fullscreen)

        def stale():
            goto_play(page, 10, 0.5)
            tok = S(page)["token"]
            page.evaluate("(t) => { window.__lecture.dispatch({type: 'media-ended', token: t - 1}); window.__lecture.dispatch({type: 'media-error', token: t - 1}); }", tok)
            page.wait_for_timeout(300)
            s = S(page)
            R.check("controls: stale ended/error events from an older slide are ignored", s["n"] == 10 and s["status"] == "playing" and not s["fallback"], s)
        st.run("controls: stale events", stale)

        def persistence():
            goto_play(page, 36, 0.3, speed=1)
            blur(page)
            page.keyboard.press("]")
            page.keyboard.press("]")
            page.keyboard.press("c")
            page.keyboard.press("a")
            page.fill("#vol", "40")
            page.evaluate("() => window.__lecture.pause()")
            page.reload()
            page.wait_for_function("() => Boolean(window.__lecture && window.__lecture.ready)", timeout=20000)
            s = S(page)
            R.check("controls: speed/captions/auto/volume survive a reload (localStorage)", s["speed"] == 1.5 and s["captions"] is False and s["auto"] is False and abs(s["volume"] - 0.4) < 0.01, {k: s[k] for k in ("speed", "captions", "auto", "volume")})
            R.check("controls: reload resumes at the last slide (36) after #s=36 + offers 이어서 보기", s["n"] == 36 and "36번" in page.inner_text("#veil-start-label"), page.inner_text("#veil-start-label"))
            stored = page.evaluate("() => localStorage.getItem('vite-lecture:v1')")
            R.check("controls: localStorage entry is valid JSON with the expected keys", stored and all(k in json.loads(stored) for k in ("speed", "volume", "muted", "captions", "auto", "last")), stored)
        st.run("controls: persistence", persistence)
        env.probe_checks("controls", probe)

    # deep links in a fresh page, with a saved slide that must lose against #s=47
    save = "() => { try { localStorage.setItem('vite-lecture:v1', JSON.stringify({last: 19, speed: 1})); } catch (e) {} }"
    with env.page(hash="#s=47", init_scripts=[save]) as (page, probe):
        def deep():
            s = S(page)
            R.check("controls: deep link #s=47 wins over the saved slide", s["n"] == 47 and s["status"] == "idle", {k: s[k] for k in ("n", "status")})
            R.check("controls: start plays audio/47.mp3 and keeps #s=47", start(page) and A(page)["src"].endswith("audio/47.mp3") and page.evaluate("() => location.hash") == "#s=47", A(page)["src"])
            page.evaluate("() => { location.hash = '#s=60'; }")
            R.check("controls: changing the hash to #s=60 jumps while playing", playing_at(page, 60, 0.1, 10) and A(page)["src"].endswith("audio/60.mp3"), S(page)["n"])
        st.run("controls: deep link 47", deep)
        env.probe_checks("controls(deep link)", probe)
    for bad_hash in ("#s=0", "#s=999", "#s=abc", "#x"):
        with env.page(hash=bad_hash) as (page, probe):
            s = S(page)
            R.check(f"controls: invalid hash {bad_hash} is ignored (starts at slide 1, no errors)", s["n"] == 1 and not probe.console_problems() and not probe.pageerrors, s["n"])
    deny = "Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('denied', 'SecurityError'); }});"
    with env.page(init_scripts=[deny]) as (page, probe):
        R.check("controls: works when localStorage throws (try/catch)", start(page) and not probe.pageerrors and not probe.console_problems(), probe.pageerrors[:2] or probe.console_problems()[:2])


def sec_failclip(env):
    R = env.R
    abort = lambda route: route.abort()  # noqa: E731
    with env.page(hash="#s=29", routes=[("**/audio/30.mp3", abort)]) as (page, probe):
        R.check("failclip: start at slide 29 (healthy clip)", start(page) and A(page)["src"].endswith("audio/29.mp3"), S(page)["status"])
        page.evaluate("() => window.__lecture.setSpeed(8)")
        est = DUR[30]  # the fallback timer runs on the slide's known/estimated duration, which is close to the clip length
        t0 = time.monotonic()
        got = until(page, "() => window.__lecture.state().n === 30 && window.__lecture.state().fallback === true", 20 + DUR[29] / 8)
        s = S(page)
        R.check("failclip: slide 30 falls back to the reading-time timer when its clip cannot load", got and s["fallback"] and s["notice"] == "clip-failed", {k: s[k] for k in ("n", "fallback", "notice", "status")})
        notice = page.evaluate("() => ({hidden: document.getElementById('notice').hidden, text: document.getElementById('notice-text').textContent})")
        R.check("failclip: Korean notice is shown", not notice["hidden"] and re.search(r"[가-힣]", notice["text"]) and "읽기 시간" in notice["text"], notice["text"])
        t1 = S(page)["time"]
        page.wait_for_timeout(1200)
        s = S(page)
        R.check("failclip: fallback clock advances (not stalled) and the slide keeps playing", s["time"] > t1 + 1.0 and s["status"] == "playing" and s["n"] == 30, f"{t1:.2f}->{s['time']:.2f}")
        adv = until(page, "() => window.__lecture.state().n === 31", est / 8 + 12)
        waited = time.monotonic() - t0
        R.check("failclip: fallback timer advances to slide 31 on its own (no stall)", adv, f"slide 30 est {est:.1f}s at 8× = {est / 8:.1f}s; S={S(page)['n']}")
        s31 = playing_at(page, 31, 0.2, 10)
        s = S(page)
        R.check("failclip: slide 31 plays real audio again, notice cleared", s31 and not s["fallback"] and page.evaluate("() => document.getElementById('notice').hidden") and A(page)["src"].endswith("audio/31.mp3"), {k: s[k] for k in ("n", "fallback", "notice")})
        page.evaluate("() => window.__lecture.pause()")
        page.screenshot(path=str(env.shots / f"{env.origin}-failclip.png"))
        env.probe_checks("failclip", probe, allow=("audio/30.mp3",), expect_console=True)
        aborted = [u for u in probe.requests if u.endswith("audio/30.mp3")]
        failed30 = [u for u, f in probe.failed if u.endswith("audio/30.mp3")]
        R.check("failclip: the only failures are the simulated audio/30.mp3 ones", bool(failed30) and all(u.endswith("audio/30.mp3") for u, _ in probe.failed) and all("30.mp3" in c[1] or "Failed to load resource" in c[1] for c in probe.console_problems()), f"{len(aborted)} requests for 30.mp3, console={probe.console_problems()[:2]}")
        stale = page.evaluate("() => window.__lecture.state().failed")
        R.check("failclip: failure is remembered for that slide only", stale == 1, stale)
        # replay button retries the clip
        page.unroute_all() if hasattr(page, "unroute_all") else None


def audit_state(env, page, vp, tag, R, mobile, check_hits=False):
    lay = page.evaluate(JS_AUDIT_LAYOUT)
    R.check(f"viewport {vp} {tag}: no horizontal overflow (innerWidth {lay['innerW']})", lay["docScrollW"] <= lay["W"] + 1 and lay["bodyScrollW"] <= lay["W"] + 1 and not lay["cut"], f"doc={lay['docScrollW']} body={lay['bodyScrollW']} cut={lay['cut'][:3]}")
    fonts = page.evaluate(JS_FONTS)
    R.check(f"viewport {vp} {tag}: no UI text below 14 px ({fonts['checked']} text nodes)", not fonts["small"], fonts["small"])
    return lay


def sec_viewports(env):
    R = env.R
    st = Steps(R)
    primary = ["btn-prev", "btn-play", "btn-next", "btn-replay", "btn-captions", "btn-auto", "btn-speed", "btn-mute", "btn-grid", "btn-full", "btn-panel", "seek"]
    for vp, w, h, mobile in VIEWPORTS:
        tap = mobile
        with env.page(viewport=(w, h), mobile=mobile) as (page, probe):
            def run_vp():
                page.evaluate("() => document.fonts.ready.then(() => 0)")
                page.wait_for_timeout(600)
                audit_state(env, page, vp, "cover/veil", R, mobile)
                vb = page.evaluate("() => ({w: innerWidth, h: innerHeight, dpr: devicePixelRatio})")
                R.check(f"viewport {vp}: layout viewport matches the device ({vb['w']}x{vb['h']})", vb["w"] == w and vb["h"] == h, vb)
                vs = page.evaluate(JS_CONTROLS, ["veil-start"])[0]
                R.check(f"viewport {vp}: 강의 시작 button visible, in view, hit-testable ({vs['w']}x{vs['h']})", vs["vis"] and vs["inView"] and vs["hit"] and (not mobile or (vs["w"] >= 44 and vs["h"] >= 44)), vs)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-1-cover-veil.png"))
                R.check(f"viewport {vp}: start by {'tap' if tap else 'click'}", start(page, tap))
                goto_play(page, 36, 2.0, speed=1)
                page.evaluate("() => window.__lecture.pause()")
                page.wait_for_timeout(300)
                if S(page)["panel"] == "open" and S(page)["dock"] == "drawer":
                    page.click("#panel-close")
                    page.wait_for_timeout(400)
                lay = audit_state(env, page, vp, "mid-lecture", R, mobile)
                ctl = page.evaluate(JS_CONTROLS, primary)
                miss = [c["id"] for c in ctl if c.get("missing") or not c["vis"]]
                R.check(f"viewport {vp}: all 12 tray controls visible", not miss, miss)
                outside = [c["id"] for c in ctl if c["vis"] and not c["inView"]]
                covered = [c["id"] for c in ctl if c["vis"] and not c["hit"]]
                R.check(f"viewport {vp}: controls lie inside the viewport and nothing covers them (tappable)", not outside and not covered, f"outside={outside} covered={covered}")
                small = [(c["id"], c["w"], c["h"]) for c in ctl if c["vis"] and (c["w"] < 44 or c["h"] < 44)]
                if mobile:
                    R.check(f"viewport {vp}: tray touch targets are >= 44x44 px", not small, small)
                else:
                    R.info(f"viewport {vp}: tray targets below 44 px (desktop, informational)", small)
                touch = page.evaluate(JS_TOUCH)
                tsmall = [t for t in touch if t["w"] < 44 or t["h"] < 44]
                if mobile:
                    R.check(f"viewport {vp}: every visible interactive element is >= 44x44 px ({len(touch)} checked)", not tsmall, tsmall[:6])
                card = page.evaluate("() => { const c = document.getElementById('slide-card').getBoundingClientRect(), i = document.getElementById('slide-img'); return {w: Math.round(c.width), h: Math.round(c.height), ratio: c.width / c.height, ready: i.classList.contains('is-ready'), nat: i.naturalWidth + 'x' + i.naturalHeight}; }")
                R.check(f"viewport {vp}: slide card is 16:9, large and fully decoded ({card['w']}x{card['h']})", 1.7 < card["ratio"] < 1.85 and card["ready"] and card["nat"] == "1920x1080" and card["w"] >= min(300, w * 0.6), card)
                cap = page.evaluate("() => { const t = document.getElementById('cap-text'); const r = t.getBoundingClientRect(); return {clipped: t.scrollHeight > t.clientHeight + 1, fs: getComputedStyle(t).fontSize, h: Math.round(r.height), inView: r.bottom <= innerHeight + 1 && r.top >= 0}; }")
                R.check(f"viewport {vp}: caption text is fully visible and unclipped", not cap["clipped"] and cap["inView"] and float(cap["fs"][:-2]) >= 14, cap)
                tit = page.evaluate("() => { const e = document.getElementById('slide-title'); return {clipped: e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1, fs: getComputedStyle(e).fontSize}; }")
                R.info(f"viewport {vp}: slide 36 title fits ({tit['fs']})", tit)
                R.info(f"viewport {vp}: page height {lay['docScrollH']} vs viewport {lay['H']}", "no vertical scroll" if lay["docScrollH"] <= lay["H"] + 1 else "scrolls vertically")
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-2-mid-lecture.png"))

                # long caption + long title stress (longest sentence of the deck, longest title)
                longest = max(((len(x["text"]), s["n"], i) for s in SL for i, x in enumerate(s["sentences"])))
                page.evaluate("([n, t]) => { window.__lecture.goto(n, {play: true}); }", [longest[1], 0])
                playing_at(page, longest[1], 0.2, 15)
                page.evaluate("([t]) => window.__lecture.seek(t)", [SENTS[longest[1]][longest[2]]["start"] + 0.4])
                page.wait_for_timeout(700)
                cap = page.evaluate("() => { const t = document.getElementById('cap-text'); const r = t.getBoundingClientRect(); return {clipped: t.scrollHeight > t.clientHeight + 1, fs: getComputedStyle(t).fontSize, len: t.textContent.length, inView: r.bottom <= innerHeight + 1}; }")
                R.check(f"viewport {vp}: the longest caption of the deck ({longest[0]} chars, slide {longest[1]}) is unclipped", not cap["clipped"] and cap["inView"], cap)
                page.evaluate("() => window.__lecture.pause()")

                # panel / chapters
                if S(page)["panel"] != "open":
                    page.click("#btn-panel")
                    page.wait_for_timeout(500)
                page.click("#tab-chapters")
                page.wait_for_timeout(500)
                audit_state(env, page, vp, "chapter list", R, mobile)
                items = page.evaluate("() => document.querySelectorAll('#chapter-list > li').length")
                R.check(f"viewport {vp}: chapter list shows 10 chapters", items == 10, items)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-3-chapter-list.png"))
                page.click("#tab-settings")
                page.wait_for_timeout(300)
                audit_state(env, page, vp, "settings tab", R, mobile)
                page.click("#tab-script")
                page.wait_for_timeout(300)
                audit_state(env, page, vp, "script tab", R, mobile)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-3b-script.png"))
                if S(page)["dock"] == "drawer":
                    page.click("#panel-close")
                    page.wait_for_timeout(400)
                    R.check(f"viewport {vp}: drawer closes (no keyboard/touch trap)", S(page)["panel"] == "closed")
                # grid
                page.click("#btn-grid")
                page.wait_for_timeout(900)
                audit_state(env, page, vp, "grid", R, mobile)
                gt = page.evaluate("() => { const t = [...document.querySelectorAll('#grid-body .thumb')]; const loaded = t.filter((b) => b.querySelector('img') && b.querySelector('img').complete && b.querySelector('img').naturalWidth > 0).length; return {n: t.length, loaded}; }")
                R.check(f"viewport {vp}: grid lists 89 thumbnails (lazy: only the visible ones loaded)", gt["n"] == COUNT and 0 < gt["loaded"] < COUNT, gt)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-4-grid.png"))
                gtouch = [t for t in page.evaluate(JS_TOUCH) if t["w"] < 44 or t["h"] < 44]
                if mobile:
                    R.check(f"viewport {vp}: grid controls are >= 44 px", not gtouch, gtouch[:4])
                page.keyboard.press("Escape")
                page.wait_for_timeout(300)
                page.keyboard.press("?")
                page.wait_for_timeout(400)
                audit_state(env, page, vp, "help", R, mobile)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-5-help.png"))
                page.keyboard.press("Escape")
                # end state
                page.evaluate("() => window.__lecture.setSpeed(16)")
                page.evaluate("() => window.__lecture.goto(89, {play: true})")
                fin = until(page, "() => window.__lecture.state().status === 'finished'", 25)
                page.wait_for_timeout(700)
                audit_state(env, page, vp, "end state", R, mobile)
                vt = page.inner_text("#veil-title")
                R.check(f"viewport {vp}: end state reached, Korean end message + replay", fin and "강의가 끝났습니다" in vt and page.inner_text("#veil-start-label").strip() == "처음부터 다시 보기", vt)
                page.screenshot(path=str(env.shots / f"{env.origin}-{vp}-6-end.png"))
            st.run(f"viewport {vp}", run_vp)
            env.probe_checks(f"viewport {vp}", probe)


def sec_motion(env):
    R = env.R
    with env.page(reduced_motion="reduce") as (page, probe):
        bad = page.evaluate(JS_STYLE_SCAN)
        R.check("motion: prefers-reduced-motion removes transitions/animations (start veil)", not bad, bad)
        start(page)
        page.evaluate("() => window.__lecture.goto(12, {play: true})")
        playing_at(page, 12, 0.5)
        bad = page.evaluate(JS_STYLE_SCAN)
        R.check("motion: ...and while playing a slide", not bad, bad)
        env.probe_checks("motion", probe)
    with env.page() as (page, probe):
        anim = page.evaluate(JS_STYLE_SCAN)
        R.info("motion: elements animating with normal motion preference", len(anim))


JS_E2E_ON = """() => {
  const a = document.getElementById('voice'), cnt = document.getElementById('slide-count');
  const E = window.__e2e = { ev: [], maxStall: 0, stallAt: null, t0: performance.now() };
  const nOf = () => parseInt(cnt.textContent, 10) || 0;
  const push = (type, extra) => E.ev.push(Object.assign({ type, w: performance.now() - E.t0, n: nOf(), t: a.currentTime, src: (a.getAttribute('src') || '').slice(-9) }, extra || {}));
  new MutationObserver(() => push('slide')).observe(cnt, { childList: true, characterData: true, subtree: true });
  ['loadedmetadata', 'playing', 'ended', 'error', 'stalled', 'waiting', 'emptied', 'ratechange'].forEach((t) => a.addEventListener(t, () => push(t, { dur: a.duration, ended: a.ended, err: a.error ? a.error.code : null, rate: a.playbackRate })));
  let lastKey = '', lastAt = performance.now();
  E.timer = setInterval(() => {
    const s = window.__lecture.state();
    const key = s.n + ':' + a.currentTime.toFixed(2) + ':' + s.status;
    const now = performance.now();
    if (key !== lastKey) { lastKey = key; lastAt = now; }
    else if (s.status !== 'finished') { const d = now - lastAt; if (d > E.maxStall) { E.maxStall = d; E.stallAt = { n: s.n, status: s.status, t: a.currentTime }; } }
  }, 50);
  if (a.readyState >= 1) push('loadedmetadata', { dur: a.duration, ended: a.ended, err: null, rate: a.playbackRate }); // slide 1 is preloaded before the hook
}"""


def sec_full(env, speed):
    R = env.R
    out = env.out
    speed = int(speed) if float(speed).is_integer() else speed
    attempt_speeds = [speed] + ([8] if speed > 8 else [])
    for attempt, spd in enumerate(attempt_speeds):
        ok = run_full(env, spd, attempt == len(attempt_speeds) - 1, out)
        if ok != "stalled":
            return
        R.warn(f"full: stalled at {spd}× — retrying at {attempt_speeds[attempt + 1]}×", "")


def run_full(env, spd, final, out):
    R = env.R
    label = f"full@{spd}x"
    with env.page(hash="#s=1") as (page, probe):
        m0 = probe.mark()
        page.evaluate("(v) => window.__lecture.setSpeed(v)", spd)
        page.evaluate(JS_E2E_ON)
        t_click = time.monotonic()
        page.click("#veil-start")
        rate_ok = until(page, "() => window.__lecture.state().status === 'playing'", 30)
        R.check(f"{label}: lecture starts from slide 1 by click at {spd}×", rate_ok and abs(A(page)["rate"] - spd) < 0.01, f"playbackRate={A(page)['rate']}")
        deadline = t_click + max(900, TOTAL / spd * 3 + 300)
        last_prog, last_key, status = time.monotonic(), None, None
        next_print = time.monotonic() + 30
        stalled = False
        while time.monotonic() < deadline:
            s = S(page)
            key = (s["n"], round(s["time"], 1), s["status"])
            if key != last_key:
                last_key, last_prog = key, time.monotonic()
            status = s["status"]
            if status == "finished":
                break
            if time.monotonic() - last_prog > 45:
                stalled = True
                break
            if time.monotonic() >= next_print:
                print(f"     ...{label}: slide {s['n']}/{COUNT} lecture time {s['globalTime']:.0f}/{TOTAL:.0f}s wall {time.monotonic() - t_click:.0f}s", flush=True)
                next_print += 30
            time.sleep(0.5)
        wall = time.monotonic() - t_click
        if stalled and not final:
            return "stalled"
        finished = status == "finished"
        R.check(f"{label}: end-of-lecture state reached", finished, f"status={status} slide={S(page)['n']} after {wall:.0f}s")
        data = page.evaluate("() => { clearInterval(window.__e2e.timer); return {ev: window.__e2e.ev, maxStall: window.__e2e.maxStall, stallAt: window.__e2e.stallAt}; }")
        ev = data["ev"]
        (out / f"full-{env.origin}-{spd}x.json").write_text(json.dumps({"wall_s": wall, "speed": spd, "events": ev, "maxStall_ms": data["maxStall"], "stallAt": data["stallAt"]}, ensure_ascii=False))
        visits = [1] + [e["n"] for e in ev if e["type"] == "slide"]
        R.check(f"{label}: all 89 slides visited exactly once, in order (no skips, no repeats)", visits == list(range(1, COUNT + 1)), f"{len(visits)} visits; first mismatch " + str(next(((i + 1, v) for i, v in enumerate(visits) if v != i + 1), None)))
        ended = [(e["n"], e["t"]) for e in ev if e["type"] == "ended"]
        R.check(f"{label}: every clip ran to its natural end (89 'ended' events, one per slide, in order)", [n for n, _ in ended] == list(range(1, COUNT + 1)), f"{len(ended)} ended; missing={sorted(set(range(1, COUNT + 1)) - {n for n, _ in ended})[:6]}")
        short = [(n, round(t, 2), DUR[n]) for n, t in ended if t < DUR[n] - 0.3 or t > DUR[n] + 0.3]
        R.check(f"{label}: slides advance only after the clip's end (currentTime at 'ended' == manifest duration ±0.3 s)", not short, short[:4])
        meta = {}
        for e in ev:
            if e["type"] == "loadedmetadata":
                mm = re.search(r"(\d{2})\.mp3$", e["src"])
                if mm:
                    meta.setdefault(int(mm.group(1)), []).append(e["dur"])
        bad_meta = [(n, d) for n, ds in meta.items() for d in ds if abs(d - DUR[n]) > 0.15]
        R.check(f"{label}: browser-decoded duration == manifest (±0.15 s) for every slide that loaded", len(meta) == COUNT and not bad_meta, f"{len(meta)} clips loaded; bad={bad_meta[:3]}")
        errs = [e for e in ev if e["type"] == "error"]
        R.check(f"{label}: no media 'error' events", not errs, errs[:2])
        stalled_ev = [e for e in ev if e["type"] in ("stalled",)]
        waiting_ev = [e for e in ev if e["type"] == "waiting"]
        R.info(f"{label}: media 'waiting'/'stalled' events (buffering at high speed)", f"waiting={len(waiting_ev)} stalled={len(stalled_ev)}")
        R.check(f"{label}: no stall longer than 5 s wall (longest idle stretch of slide/clock/status)", data["maxStall"] <= 5000, f"{data['maxStall'] / 1000:.2f}s at {data['stallAt']}")
        # gap between 'ended' and the next slide
        gaps = []
        by_ended = {e["n"]: e["w"] for e in ev if e["type"] == "ended"}
        for e in ev:
            if e["type"] == "slide" and e["n"] - 1 in by_ended:
                gaps.append(e["w"] - by_ended[e["n"] - 1])
        if gaps:
            exp = max(40, round(1800 / spd)) if spd > 2 else 900
            R.check(f"{label}: the inter-slide gap is honoured (>= expected {exp} ms) and never long", min(gaps) >= exp * 0.6 and max(gaps) < 3000, f"{len(gaps)} gaps: min {min(gaps):.0f} median {sorted(gaps)[len(gaps) // 2]:.0f} max {max(gaps):.0f} ms")
        slide_w = {e["n"]: e["w"] for e in ev if e["type"] == "slide"}
        ideal = TOTAL / spd + 88 * (max(40, round(1800 / spd)) / 1000 if spd > 2 else 0.9)
        R.info(f"{label}: total wall {wall:.1f}s for {TOTAL:.0f}s of audio", f"ideal {ideal:.0f}s (+{wall - ideal:.0f}s load/seek overhead = {(wall - ideal) / COUNT:.2f}s/slide)")
        # end state
        s = S(page)
        a = A(page)
        R.check(f"{label}: final state is slide 89, status finished, audio stopped", s["n"] == 89 and s["status"] == "finished" and (a["paused"] or a["ended"]), {k: s[k] for k in ("n", "status", "veil")})
        vt, vs, lbl, pl = page.inner_text("#veil-title"), page.inner_text("#veil-sub"), page.inner_text("#veil-start-label"), page.inner_text("#play-label")
        R.check(f"{label}: end message shown in Korean (강의가 끝났습니다)", s["veil"] and "강의가 끝났습니다" in vt and "마지막 슬라이드까지" in vs, f"{vt!r} / {vs[:40]!r}")
        R.check(f"{label}: play button becomes replay (처음부터 다시 보기 / 처음부터)", lbl.strip() == "처음부터 다시 보기" and pl.strip() == "처음부터" and "다시" in page.get_attribute("#btn-play", "aria-label"), f"{lbl!r} {pl!r}")
        R.check(f"{label}: end-of-lecture links (2 PPTX downloads) are shown", page.evaluate("() => !document.getElementById('veil-links').hidden && document.querySelectorAll('#veil-links a').length === 2"))
        el, tt = page.inner_text("#t-elapsed"), page.inner_text("#t-total")
        R.check(f"{label}: progress bar is full at the end ({el} / {tt})", el == tt.replace("약 ", "") and page.get_attribute("#seek", "aria-valuenow") == "89", f"{el} vs {tt}")
        page.screenshot(path=str(env.shots / f"{env.origin}-full-end-{spd}x.png"))
        # replay from the finished state
        page.click("#veil-start")
        until(page, "() => window.__lecture.state().n === 1 && ['playing', 'loading'].includes(window.__lecture.state().status)", 10)
        s = S(page)
        R.check(f"{label}: replay button restarts the lecture at slide 1", s["n"] == 1 and s["status"] in ("playing", "loading") and not s["veil"], {k: s[k] for k in ("n", "status", "veil")})
        page.evaluate("() => window.__lecture.pause()")
        env.probe_checks(label, probe, since=m0)
        R.info(f"{label}: wall time", f"{wall:.1f}s")
    return "ok"


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--origin", choices=["file", "http", "both"], default="both")
    ap.add_argument("--out", type=Path, default=common.default_out())
    ap.add_argument("--only", default="", help="comma list of: " + ",".join(ALL_SECTIONS))
    ap.add_argument("--skip-full", action="store_true")
    ap.add_argument("--speed", type=float, default=16.0, help="speed for the full playback (falls back to 8 if Chrome stalls)")
    ap.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    wanted = [s for s in (args.only.split(",") if args.only else ALL_SECTIONS) if s]
    if args.skip_full and "full" in wanted:
        wanted.remove("full")
    unknown = [s for s in wanted if s not in ALL_SECTIONS]
    if unknown:
        ap.error(f"unknown sections {unknown}")
    origins = ["file", "http"] if args.origin == "both" else [args.origin]
    srv, base = common.start_server()
    rc, summaries = 0, {}
    t_all = time.monotonic()
    pw = sync_playwright().start()
    browser = None
    try:
        browser = pw.chromium.launch(executable_path=args.chrome, headless=True, args=CHROME_ARGS)
        print(f"Chrome {browser.version}; serving {common.DOCS_DIR} at {base}{common.HTTP_PATH}; artifacts -> {args.out}", flush=True)
        for origin in origins:
            R = common.Results(origin)
            env = Env(browser, origin, base, args.out, R)
            timings = {}
            for sec in wanted:
                t0 = time.monotonic()
                print(f"\n=== [{origin}] section: {sec}", flush=True)
                try:
                    if sec == "full":
                        sec_full(env, args.speed)
                    else:
                        globals()["sec_" + sec](env)
                except Exception as e:  # noqa: BLE001
                    R.check(f"{sec}: section completed without an unexpected exception", False, f"{type(e).__name__}: {str(e)[:240]}")
                timings[sec] = round(time.monotonic() - t0, 1)
                print(f"=== [{origin}] {sec} took {timings[sec]}s", flush=True)
            R.save(args.out / f"report-browser-{origin}.json")
            summaries[origin] = {**R.summary(), "section_wall_s": timings}
            rc |= 1 if R.failures else 0
    finally:
        if browser:
            browser.close()
        pw.stop()
        srv.shutdown()
    print("\n=== SUMMARY ===")
    for o, s in summaries.items():
        print(f"{o}: {s['PASS']} passed, {s['FAIL']} failed, {s['WARN']} warnings; section wall times: {s['section_wall_s']}")
    print(f"total wall {time.monotonic() - t_all:.0f}s")
    (args.out / "summary-browser.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=1))
    return rc


if __name__ == "__main__":
    sys.exit(main())
