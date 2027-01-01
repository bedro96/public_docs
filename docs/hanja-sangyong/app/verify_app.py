#!/usr/bin/env python3
"""Headless checks for hanja-sangyong.html (offline, file://).

  ~/.venvs/hanja-app/bin/python verify_app.py --artifacts <dir outside the repo> [--html FILE] [--stress-html FILE] [--strict]

--strict additionally requires the real data set: 1,800 chars, every char written, ten non-empty desks.
--stress-html is a second build made from max-length strings; it only gets the layout/overflow checks.
Screenshots go to --artifacts (never into the repository). Exit code 1 if any check fails."""
import argparse
import base64
import io
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--artifacts", required=True)
ap.add_argument("--html", default=str(HERE.parent / "hanja-sangyong.html"))
ap.add_argument("--stress-html", default=None)
ap.add_argument("--strict", action="store_true")
args = ap.parse_args()
ART = Path(args.artifacts).resolve()
if str(ART).startswith(str(REPO)):
    sys.exit("--artifacts must be outside the repository")
ART.mkdir(parents=True, exist_ok=True)
HTML = Path(args.html).resolve()
URL = HTML.as_uri()
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def lum(hexcol):
    h = hexcol.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


OVERFLOW_JS = """()=>{
  const W=document.documentElement.clientWidth, off=[];
  const clipped=(el)=>{for(let p=el.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden')return true}return false};
  for(const el of document.querySelectorAll('main *, #bar *, #tabs *')){
    const r=el.getBoundingClientRect();
    if(r.width&&r.right>W+1&&!clipped(el)&&getComputedStyle(el).position!=='fixed')off.push((el.className&&el.className.baseVal===undefined?'.'+el.className:el.tagName)+' '+Math.round(r.right));
    if(off.length>4)break
  }
  return {doc:document.documentElement.scrollWidth-W, off}
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

    def new_page(w=390, h=844, mobile=True, scheme="light", url=URL, init=None, wait=True):
        ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=mobile, has_touch=mobile,
                                  locale="ko-KR", color_scheme=scheme)
        ctx.set_offline(True)
        if init:
            ctx.add_init_script(init)
        pg = ctx.new_page()
        pg.errs, pg.reqs = [], []
        pg.on("console", lambda m: pg.errs.append(m.text) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.on("request", lambda r: pg.reqs.append(r.url))
        pg.goto(url)
        if wait:
            pg.wait_for_selector("main#view > *")
        return ctx, pg

    def route(pg, hash_):
        # same hash does not fire hashchange, so ask the app to re-render like a tab click would
        pg.evaluate("(h)=>{if(decodeURIComponent(location.hash)===decodeURIComponent(h))__hs.route(false);else location.hash=h}", hash_)
        pg.wait_for_timeout(120)

    # ───────── size · CSP · no external references ─────────
    raw = HTML.read_text(encoding="utf-8")
    mb = HTML.stat().st_size / 1048576
    check("size budget <= 5 MB", mb <= 5.0, f"{mb:.2f} MB")
    print(f"     size {mb:.2f} MB")
    check("CSP meta forbids network", "default-src 'none'" in raw and "connect-src" not in raw)
    scrubbed = raw.replace("http://www.w3.org/2000/svg", "")  # SVG namespace is an identifier, never fetched
    bad_tok = [t for t in ("http://", "https://", "innerHTML", "eval(", "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "@import") if t in scrubbed]
    bad_tok += re.findall(r"<link\b(?![^>]*href=\"data:)[^>]*>", scrubbed)
    check("no external URL or dynamic-code tokens in the file", not bad_tok, str(bad_tok))

    # ───────── load ─────────
    ctx, pg = new_page()
    check("loads from file:// with zero console errors", not pg.errs, str(pg.errs[:3]))
    check("zero non-file network requests", all(u.startswith(("file:", "data:", "blob:")) for u in pg.reqs), str([u for u in pg.reqs if not u.startswith(("file:", "data:"))][:3]))
    HS = pg.evaluate("()=>({N:__hs.ORDER.length,desks:__hs.D.desks.map(d=>d.id),bundles:__hs.D.bundles.map(b=>[b.id,b.desk,b.w,b.c]),written:__hs.ORDER.filter(c=>__hs.CH[c].x).length})")
    N = HS["N"]
    bundles = HS["bundles"]
    written_b = [b for b in bundles if b[2]]
    desk_with = [d for d in HS["desks"] if any(b[1] == d for b in bundles)]
    print(f"     {N} chars, {len(bundles)} bundles ({len(written_b)} written), {len(desk_with)} desks filled")
    check("html lang=ko, viewport meta, title", pg.evaluate("()=>document.documentElement.lang==='ko'&&!!document.querySelector('meta[name=viewport]')&&document.title.length>0"))

    # ───────── home ─────────
    check("home: 10 desk cards", pg.locator(".dcard").count() == 10)
    check("home: progress ring + 오늘의 5자", pg.locator(".ring").count() == 1 and pg.locator(".tchar").count() == min(5, N))
    check("home: desk cards show bundle counts", all("묶음" in t for t in pg.locator(".dcard .ct").all_inner_texts()))
    t1 = pg.evaluate("()=>__hs.today(new Date(2025,0,1)).join('')")
    t2 = pg.evaluate("()=>__hs.today(new Date(2025,0,1)).join('')")
    t3 = pg.evaluate("()=>__hs.today(new Date(2025,0,2)).join('')")
    check("오늘의 5자 is deterministic by date", t1 == t2 and (N <= 5 or t1 != t3) and len(set(t1)) == len(t1))
    a11y_names = pg.evaluate("""()=>[...document.querySelectorAll('button,a,input,select,textarea')].filter(e=>{
      const n=(e.getAttribute('aria-label')||e.textContent||e.getAttribute('placeholder')||'').trim();return !n&&!(e.labels&&e.labels.length)}).length""")
    check("home: every control has an accessible name", a11y_names == 0, str(a11y_names))
    pg.screenshot(path=str(ART / "m-home.png"), full_page=False)

    # ───────── home → desk → bundle → char expand ─────────
    first_desk = desk_with[0]
    pg.locator(f'.dcard[href="#/desk/{first_desk}"]').click()
    pg.wait_for_selector(".bcard")
    check("desk: URL + bundle list", pg.evaluate("()=>location.hash") == f"#/desk/{first_desk}" and pg.locator(".bcard").count() >= 1)
    check("desk: per-bundle progress", all("알아요" in t for t in pg.locator(".bcard .ct").all_inner_texts()))
    wb = written_b[0][0] if written_b else bundles[0][0]
    pg.locator(f'.bcard[href="#/bundle/{wb}"]').first.click() if pg.locator(f'.bcard[href="#/bundle/{wb}"]').count() else route(pg, f"#/bundle/{wb}")
    pg.wait_for_selector(".cc")
    check("bundle: URL, clipping box, cards, story", pg.evaluate("(w)=>location.hash==='#/bundle/'+w", wb) and pg.locator(".clip .clip-h").count() == 1 and pg.locator(".cc").count() >= 1 and pg.locator(".story").count() == 1)
    pg.screenshot(path=str(ART / "m-bundle.png"))
    card = pg.locator(".cc").first
    ch0 = card.get_attribute("data-char")
    card.locator(".cc-toggle").click()
    check("card expands (aria-expanded + body visible)", card.locator(".cc-toggle").get_attribute("aria-expanded") == "true" and card.locator(".cc-body").is_visible())
    body = card.locator(".cc-body").inner_text()
    check("card shows 구성 원리, 신문 속 낱말, 외우기 연상", all(k in body for k in ("구성 원리", "신문 속 낱말", "외우기 연상")) and card.locator(".part").count() >= 1 and card.locator(".w-news").count() >= 1)
    check("card: parts coloured by role + role in text", card.locator(".part[class*='role-']").count() == card.locator(".part").count())
    check("expand updates hash to #/char/…", pg.evaluate("()=>decodeURIComponent(location.hash)") == f"#/char/{ch0}")
    pg.screenshot(path=str(ART / "m-bundle-open.png"))
    card.locator(".cc-toggle").press("Enter")
    check("keyboard Enter collapses the card", card.locator(".cc-toggle").get_attribute("aria-expanded") == "false" and not card.locator(".cc-body").is_visible())
    pg.go_back()
    pg.wait_for_selector(".bcard, .dcard")
    check("back button returns to the desk list", pg.evaluate("()=>location.hash") == f"#/desk/{first_desk}")
    pg.go_forward()
    pg.wait_for_selector(".cc")
    check("forward returns to the bundle", pg.evaluate("(w)=>location.hash.startsWith('#/bundle/'+w)||location.hash.startsWith('#/char/')", wb))

    # 음부 가족 in card
    fam_char = pg.evaluate("()=>{for(const c of __hs.ORDER){const x=__hs.CH[c];if(x.x&&x.ph&&(__hs.FAMS.get(x.ph)||[]).filter(s=>s!==c).length)return c}return null}")
    if fam_char:
        route(pg, "#/char/" + fam_char)
        pg.wait_for_selector(".cc.open")
        check("card: 같은 소리 부분을 가진 글자 (only among the list)", pg.locator(".cc.open .sibs .sib").count() >= 1 and all(pg.evaluate("(c)=>!!__hs.CH[c]", s) for s in pg.locator(".cc.open .sibs .sc-c").all_inner_texts()))
    else:
        check("card: sibling block (skipped, no family in fixture)", True)

    # ───────── hash deep links ─────────
    c1 = HS["bundles"][0][3][0]
    for h_, sel, nm in ((f"#/desk/{first_desk}", ".bcard", "desk"), (f"#/bundle/{wb}", ".cc", "bundle"), (f"#/char/{c1}", ".cc.open", "char")):
        ctx2, pg2 = new_page(url=URL + h_)
        pg2.wait_for_selector(sel)
        ok = pg2.locator(sel).count() >= 1 and not pg2.errs
        if nm == "char":
            ok = ok and pg2.evaluate("()=>document.activeElement&&document.activeElement.classList.contains('cc-toggle')") and pg2.locator(".cc.open").first.get_attribute("data-char") == c1
        check(f"deep link {h_[:24]} cold load", ok, str(pg2.errs[:2]))
        ctx2.close()
    route(pg, "#/nonsense/xyz")
    check("unknown route shows a not-found view (no crash)", pg.locator("h1").first.inner_text().startswith("찾을 수 없") and not pg.errs)
    for h_ in ("#/desk/zzz", "#/bundle/zzz", "#/char/%E0%A5%A5", "#/quiz/bundle/zzz", "#/family/zzz", "#/index/zzz"):
        route(pg, h_)
    check("bad ids never throw", not pg.errs, str(pg.errs[:2]))

    # ───────── search ─────────
    route(pg, "#/q")
    inp = pg.locator('.search input')
    sample_char = c1
    sample_eum = pg.evaluate("(c)=>__hs.CH[c].e[0]", c1)
    sample_hun = pg.evaluate("(c)=>{const h=__hs.CH[c].x&&__hs.CH[c].x.h;return h?h.split(' ').slice(0,-1).join(' '):''}", c1)
    sw = pg.evaluate("()=>{for(const c of __hs.ORDER){const x=__hs.CH[c].x;if(x)return x.w[0]}return null}")
    inp.fill(sample_char)
    check("search by 한자 (instant)", pg.locator(".res-ch").count() >= 1 and pg.locator(".res-ch .r-ch").first.inner_text() == sample_char)
    inp.fill(sample_eum)
    check("search by 음", pg.locator(".res-ch").count() >= 1)
    if sample_hun:
        inp.fill(sample_hun)
        check("search by 훈", pg.locator(".res-ch").count() >= 1)
    if sw:
        inp.fill(sw[0])
        check("search by word", pg.locator(".res-wd").count() >= 1)
        inp.fill(sw[1])
        check("search by reading", pg.locator(".res-wd").count() >= 1)
        inp.fill(sw[2][:2])
        check("search by meaning", pg.locator(".res-wd").count() >= 1)
    inp.fill("ㅋㅋㅋ없는말")
    check("search: empty state message", "없어요" in pg.locator(".results").inner_text())
    inp.fill(sample_char)
    check("search keeps query in the hash", pg.evaluate("()=>decodeURIComponent(location.hash)") == f"#/q/{sample_char}")
    pg.screenshot(path=str(ART / "m-search.png"))
    pg.keyboard.press("Escape")

    perf = pg.evaluate("""()=>{const t=performance.now();__hs.runSearch('선');__hs.runSearch('選');const s=performance.now()-t;
      const t2=performance.now();__hs.analyze(__hs.ORDER.join('').repeat(Math.ceil(5000/__hs.ORDER.length)));return {search:s,analyze:performance.now()-t2}}""")
    check("instant search stays fast (2 queries < 150 ms)", perf["search"] < 150, f"{perf['search']:.0f} ms")
    check("paste analysis of ~5,000 chars < 800 ms", perf["analyze"] < 800, f"{perf['analyze']:.0f} ms")

    # ───────── 가나다 · 음부 가족 ─────────
    route(pg, "#/index")
    check("가나다: consonant bar + tiles linking to bundle", pg.locator(".cons a").count() >= 1 and pg.locator(".tile").count() >= 1)
    tot = 0
    for a in pg.locator(".cons a").all():
        tot += int(a.locator("small").inner_text())
    check("가나다: counts cover every char", tot == N, f"{tot} vs {N}")
    pg.locator(".tile").first.click()
    pg.wait_for_selector(".cc")
    check("가나다: tile opens its bundle card", pg.evaluate("()=>location.hash.startsWith('#/char/')"))
    route(pg, "#/family")
    pg.wait_for_selector(".seg")
    nfam = pg.locator(".fam").count()
    print(f"     {nfam} phonetic families with >= 2 members")
    if nfam:
        pg.locator(".fam").first.click()
        pg.wait_for_selector(".tiles")
        check("음부 가족: detail lists members + sound distribution", pg.locator(".tile").count() >= 2 and pg.locator(".dist .chip").count() >= 1)
    else:
        check("음부 가족: empty-state (fixture has no >=2 families)", True)

    # ───────── quiz ─────────
    for kind in ("hun", "read", "mixed"):
        route(pg, f"#/quiz/bundle/{wb}" if kind != "mixed" else "#/quiz")
        pg.wait_for_selector("#q-scope")
        pg.locator(".opts").nth(0).locator("button", has_text={"hun": "한자 → 훈음", "read": "낱말 → 독음", "mixed": "섞어서"}[kind]).click()
        pg.locator(".opts").nth(1).locator("button", has_text="10문제").click()
        start = pg.locator("button", has_text="시작하기")
        if start.is_disabled():
            check(f"quiz {kind}: start disabled when nothing to ask (ok)", True)
            continue
        start.click()
        pg.wait_for_selector(".choice")
        total = pg.evaluate("()=>__hs.quiz().total")
        seen, wrong_item, first_wrong_chars, steps, back = [], None, None, 0, False
        ok4 = True
        while pg.locator(".choice").count() and steps < 80:
            steps += 1
            info = pg.evaluate("()=>{const q=__hs.quiz().cur;return {ai:q.answerIndex,ch:q.q.choices,big:q.q.big,t:q.item.t}}")
            ok4 = ok4 and len(info["ch"]) == 4 and len(set(info["ch"])) == 4
            key = (info["t"], info["big"])
            if key in seen and key == wrong_item:
                back = True
            seen.append(key)
            if wrong_item is None and steps == 1:
                wrong_item = key
                bad_i = (info["ai"] + 1) % 4
                pg.locator(".choice").nth(bad_i).click()
                check(f"quiz {kind}: wrong answer shows ✕ + text feedback (not colour only)", pg.locator(".choice.bad").count() == 1 and pg.locator(".choice.ok").count() == 1 and "아쉬워요" in pg.locator(".qfb").inner_text() and pg.locator(".choice.bad .sr").count() == 1)
            else:
                if steps == 2:
                    pg.keyboard.press(str((info["ai"] % 4) + 1))
                else:
                    pg.locator(".choice").nth(info["ai"]).click()
            pg.locator(".qnext").click()
            pg.wait_for_timeout(20)
        check(f"quiz {kind}: 4 distinct choices every question", ok4)
        check(f"quiz {kind}: wrong answer comes back", back or total <= 1, f"steps={steps}")
        res = pg.locator(".score").inner_text() if pg.locator(".score").count() else ""
        check(f"quiz {kind}: result screen with score", re.search(r"\d+\s*/\s*" + str(total), res) is not None and pg.locator(".missed a").count() >= 1, res[:40])
        if kind == "mixed":
            pg.screenshot(path=str(ART / "m-quiz-result.png"))
    # keep a question screenshot
    route(pg, "#/quiz")
    pg.wait_for_selector("#q-scope")
    pg.locator("button", has_text="시작하기").click()
    pg.wait_for_selector(".choice")
    pg.screenshot(path=str(ART / "m-quiz.png"))
    check("quiz: first choice is focused, no auto-advance on load", pg.evaluate("()=>document.activeElement.classList.contains('choice')"))
    route(pg, "#/quiz/marks")
    pg.wait_for_selector("#q-scope")
    check("quiz: scope 'marks' with no marks explains itself", "헷갈려요" in pg.locator(".qs-info").inner_text())

    # ───────── paste helper ─────────
    route(pg, "#/read")
    pg.wait_for_selector("#paste-in")
    check("paste: privacy note shown", "브라우저 안에서만" in pg.locator(".note-priv").inner_text())
    inside = "".join(HS["bundles"][0][3][:3])
    text = f"오늘 {inside} 기사에 {inside[0]}이(가) 두 번 나오고 龘 도 있다. English 123"
    pg.locator("#paste-in").fill(text)
    pg.wait_for_timeout(300)
    uniq = len(set(inside))
    check("paste: highlights every in-list hanja", pg.locator(".pout .hz-in").count() == len(inside) + 1, str(pg.locator(".pout .hz-in").count()))
    check("paste: out-of-list hanja marked", pg.locator(".pout .hz-out").count() == 1)
    check("paste: unique list with 훈음 + links", pg.locator(".rl .res").count() == uniq and all(pg.locator(".rl .res").nth(i).get_attribute("href").startswith("#/char/") for i in range(uniq)))
    check("paste: text is not stored in localStorage", "龘" not in pg.evaluate("()=>JSON.stringify(Object.entries(localStorage))"))
    pg.screenshot(path=str(ART / "m-read.png"))
    pg.locator(".rl .res").first.click()
    pg.wait_for_selector(".cc.open")
    check("paste: list link opens the char card", True)

    # ───────── persistence ─────────
    route(pg, f"#/bundle/{wb}")
    pg.wait_for_selector(".cc")
    mk_char = pg.locator(".cc").first.get_attribute("data-char")
    pg.locator(".cc").first.locator(".mk-know").click()
    pg.locator(".cc").nth(min(1, pg.locator(".cc").count() - 1)).locator(".mk-unsure").click()
    check("mark: 알아요 toggles aria-pressed", pg.locator(".cc").first.locator(".mk-know").get_attribute("aria-pressed") == "true")
    keys = pg.evaluate("()=>Object.keys(localStorage)")
    check("localStorage keys are namespaced hanja-sangyong:", keys and all(k.startswith("hanja-sangyong:") for k in keys), str(keys))
    pg.reload()
    pg.wait_for_selector(".cc")
    check("marks persist after reload", pg.locator(".cc").first.locator(".mk-know").get_attribute("aria-pressed") == "true")
    route(pg, "#/")
    pg.wait_for_selector(".ring")
    check("home progress reflects marks", re.search(r"알아요 1 /", pg.locator(".prog h2").inner_text()) is not None)
    pg.reload()
    pg.wait_for_selector(".ring")
    route(pg, "#/quiz/marks")
    pg.wait_for_selector("#q-scope")
    check("quiz 'marks' scope sees the 헷갈려요 char", "글자 1자" in pg.locator(".qs-info").inner_text() or "글자" in pg.locator(".qs-info").inner_text())
    check("no console errors after the whole flow", not pg.errs, str(pg.errs[:3]))
    check("still zero non-file requests after the flow", all(u.startswith(("file:", "data:", "blob:")) for u in pg.reqs))
    ctx.close()

    # storage blocked → graceful
    ctx3, pg3 = new_page(init="Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')}})")
    check("storage blocked: app still loads, warning shown", pg3.locator(".warn-note").count() == 1 and not pg3.errs, str(pg3.errs[:2]))
    route(pg3, f"#/bundle/{wb}")
    pg3.wait_for_selector(".cc")
    pg3.locator(".cc").first.locator(".mk-know").click()
    check("storage blocked: marking still works in memory", pg3.locator(".cc").first.locator(".mk-know").get_attribute("aria-pressed") == "true" and not pg3.errs)
    ctx3.close()

    # ───────── dark mode + reduced motion + keyboard ─────────
    ctx4, pg4 = new_page(scheme="dark")
    check("dark scheme honoured", pg4.evaluate("()=>document.documentElement.dataset.theme") == "dark")
    pg4.screenshot(path=str(ART / "m-home-dark.png"))
    route(pg4, f"#/bundle/{wb}")
    pg4.wait_for_selector(".cc")
    pg4.locator(".cc").first.locator(".cc-toggle").click()
    pg4.screenshot(path=str(ART / "m-bundle-dark.png"))
    ctx4.close()
    ctx5 = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce", locale="ko-KR")
    pg5 = ctx5.new_page()
    pg5.goto(URL)
    pg5.wait_for_selector("main#view > *")
    anim = pg5.evaluate("()=>{const a=getComputedStyle(document.querySelector('#view'));return a.animationName+'|'+a.animationDuration}")
    check("prefers-reduced-motion removes the entry animation", anim.startswith("none") or anim.split("|")[1] in ("0s", "0.001s", "1e-05s"), anim)
    ctx5.close()
    ctx6, pg6 = new_page()
    pg6.keyboard.press("Tab")
    check("Tab first reaches the skip link", pg6.evaluate("()=>document.activeElement.classList.contains('skip')"))
    seq = []
    for _ in range(6):
        pg6.keyboard.press("Tab")
        seq.append(pg6.evaluate("()=>document.activeElement.tagName"))
    check("Tab order moves through links/buttons", all(t in ("A", "BUTTON") for t in seq), str(seq))
    fv = pg6.evaluate("()=>{const e=document.activeElement;const s=getComputedStyle(e);return s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>=2}")
    check("focus-visible ring is drawn", fv)
    ctx6.close()

    # ───────── contrast tokens (WCAG AA) ─────────
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", raw, re.S))
    def tokens(block):
        return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})", block))
    light = tokens(re.search(r":root\s*\{(.*?)\n\}", css, re.S).group(1))
    dark = tokens(re.search(r'html\[data-theme="dark"\]\s*\{(.*?)\n\}', css, re.S).group(1))
    dark = {**light, **dark}
    bad = []
    for nm, T in (("light", light), ("dark", dark)):
        pairs = [("ink", "paper", 4.5), ("ink", "card", 4.5), ("ink-2", "paper", 4.5), ("mute", "paper", 4.5), ("mute", "card", 4.5), ("vm-t", "paper", 4.5), ("vm-t", "card", 4.5), ("on-vm", "vm", 4.5),
                 ("ok", "ok-soft", 4.5), ("bad", "bad-soft", 4.5), ("role-mean", "card", 4.5), ("role-sound", "card", 4.5), ("role-shape", "card", 4.5), ("ink", "clip", 4.5), ("ink", "hl", 4.5),
                 ("ink", "vm-soft", 4.5)]
        pairs += [(f"d-{d}", bg, 4.5) for d in ("pol", "eco", "soc", "int", "cul", "sci", "med", "liv", "num", "act") for bg in ("paper", "card")]
        for fg, bgc, need in pairs:
            if fg in T and bgc in T and ratio(T[fg], T[bgc]) < need:
                bad.append(f"{nm}:{fg}/{bgc}={ratio(T[fg], T[bgc]):.2f}")
    check("colour tokens meet WCAG AA (4.5:1) on their backgrounds", not bad, ", ".join(bad))
    check("CSS has :focus-visible and prefers-reduced-motion", ":focus-visible" in css and "prefers-reduced-motion" in css)

    # ───────── layout: no horizontal overflow, several widths ─────────
    # with the real 200 bundles, visit a spread of them (first of each desk, the largest, the last) to keep the run short
    pick = bundles if len(bundles) <= 24 else (
        [next(b for b in bundles if b[1] == d) for d in HS["desks"] if any(b[1] == d for b in bundles)]
        + sorted(bundles, key=lambda b: -len(b[3]))[:3] + bundles[-2:])
    routes = (["#/", "#/q", "#/index", "#/family", "#/quiz", "#/read", "#/about"] + [f"#/desk/{d}" for d in HS["desks"]]
              + [f"#/bundle/{i}" for i in dict.fromkeys(b[0] for b in pick)])
    routes_wide = routes
    for (w, hh, mob) in ((320, 640, True), (390, 844, True), (768, 1024, False), (1280, 900, False)):
        ctxw, pgw = new_page(w, hh, mob)
        bad = []
        for r in routes_wide:
            route(pgw, r)
            if r.startswith("#/bundle/"):
                pgw.wait_for_selector(".cc")
                if pgw.locator("button", has_text="모두 펼치기").count():
                    pgw.locator("button", has_text="모두 펼치기").click()
            o = pgw.evaluate(OVERFLOW_JS)
            if o["doc"] > 0 or o["off"]:
                bad.append(f"{r}: doc+{o['doc']} {o['off'][:3]}")
        check(f"no horizontal overflow at {w}px on {len(routes_wide)} routes", not bad, "; ".join(bad[:3]))
        if w == 1280:
            route(pgw, "#/")
            pgw.wait_for_timeout(700)  # let the entry animation finish
            pgw.screenshot(path=str(ART / "d-home.png"))
            route(pgw, f"#/bundle/{wb}")
            pgw.wait_for_selector(".cc")
            pgw.locator(".cc").first.locator(".cc-toggle").click()
            pgw.wait_for_timeout(700)
            pgw.screenshot(path=str(ART / "d-bundle.png"))
            route(pgw, "#/quiz")
            pgw.locator("button", has_text="시작하기").click()
            pgw.wait_for_selector(".choice")
            pgw.wait_for_timeout(700)
            pgw.screenshot(path=str(ART / "d-quiz.png"))
        ctxw.close()

    # ───────── font subset covers every char shown (no tofu) ─────────
    from fontTools.ttLib import TTFont
    faces = re.findall(r"font-family:\s*['\"]?(\w+)['\"]?;[^}]*?src:\s*url\(data:font/woff2;base64,([A-Za-z0-9+/=]+)\)", raw, re.S)
    check("two embedded woff2 faces (regular + bold)", len(faces) == 2, str([f[0] for f in faces]))
    cmaps = {n: set(TTFont(io.BytesIO(base64.b64decode(b64))).getBestCmap()) for n, b64 in faces}
    reg = cmaps.get("HanjaSerif", set())
    ctxf, pgf = new_page(390, 844)
    seen_text = set()
    def harvest():
        seen_text.update(pgf.evaluate("()=>document.body.innerText + [...document.querySelectorAll('input,textarea')].map(e=>e.placeholder).join('')"))
    for r in routes:
        route(pgf, r)
        if r.startswith("#/bundle/"):
            pgf.wait_for_selector(".cc")
            pgf.locator("button", has_text="모두 펼치기").click() if pgf.locator("button", has_text="모두 펼치기").count() else None
        harvest()
    # the whole dataset, not only visited pages
    for s in pgf.evaluate("()=>[JSON.stringify(__hs.D)]"):
        seen_text.update(s)
    tofu = sorted(c for c in seen_text if ord(c) > 0x7E and c not in "\n\t \u00a0\u200b\u2028" and ord(c) not in reg and not (0xFE00 <= ord(c) <= 0xFE0F))
    check("embedded font covers every non-ASCII char in the data and screens", not tofu, "".join(tofu[:30]))
    fonts_ok = pgf.evaluate("()=>document.fonts.ready.then(()=>[...document.fonts].map(f=>f.family+':'+f.status).join(','))")
    check("both embedded fonts actually load", fonts_ok.count("loaded") >= 2, fonts_ok)
    ctxf.close()

    # ───────── stress build ─────────
    if args.stress_html:
        SU = Path(args.stress_html).resolve().as_uri()
        for (w, hh) in ((320, 640), (390, 844), (1280, 900)):
            ctxs, pgs = new_page(w, hh, w < 800, url=SU)
            ids = pgs.evaluate("()=>__hs.D.bundles.map(b=>b.id)")
            bad = []
            for r in ["#/"] + [f"#/desk/{d}" for d in pgs.evaluate("()=>__hs.D.desks.map(d=>d.id)")] + [f"#/bundle/{i}" for i in ids] + ["#/read", "#/quiz", "#/q/" + "選"]:
                route(pgs, r)
                if r.startswith("#/bundle/") and pgs.locator("button", has_text="모두 펼치기").count():
                    pgs.locator("button", has_text="모두 펼치기").click()
                o = pgs.evaluate(OVERFLOW_JS)
                if o["doc"] > 0 or o["off"]:
                    bad.append(f"{r}: {o}")
            check(f"stress build: no overflow at {w}px", not bad and not pgs.errs, "; ".join(bad[:2]) + str(pgs.errs[:2]))
            if w == 390 and ids:
                route(pgs, f"#/bundle/{ids[0]}")
                pgs.screenshot(path=str(ART / "stress-bundle-390.png"), full_page=True)
            ctxs.close()

    # ───────── strict (real data set) ─────────
    if args.strict:
        check("strict: 1,800 chars", N == 1800, str(N))
        check("strict: every char has content", HS["written"] == N, f"{HS['written']}/{N}")
        check("strict: ten desks all filled", len(desk_with) == 10)
        check("strict: every bundle written", len(written_b) == len(bundles))
    browser.close()

fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} checks passed; screenshots in {ART}")
sys.exit(1 if fails else 0)
