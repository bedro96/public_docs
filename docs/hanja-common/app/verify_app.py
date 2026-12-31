#!/usr/bin/env python3
"""Playwright checks for hanja-common.html (offline, file://). Usage: python3 verify_app.py --artifacts /tmp/dir
Screenshots must go outside the repo (like the other lessons' verifiers)."""
import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
URL = (HERE.parent / "hanja-common.html").as_uri()
ap = argparse.ArgumentParser()
ap.add_argument("--artifacts", required=True)
args = ap.parse_args()
ART = Path(args.artifacts).resolve()
if str(ART).startswith(str(HERE.parent.parent.parent)):
    sys.exit("--artifacts must be outside the repository")
ART.mkdir(parents=True, exist_ok=True)

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


with sync_playwright() as p:
    chrome = "/usr/bin/google-chrome"  # system Chrome when present; otherwise Playwright's bundled Chromium
    b = p.chromium.launch(executable_path=chrome if Path(chrome).exists() else None, args=["--no-sandbox"])

    def new_page(w=390, h=844, mobile=True, scheme="light"):
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if mobile else 1, is_mobile=mobile, has_touch=mobile,
                            locale="ko-KR", color_scheme=scheme)
        ctx.set_offline(True)
        pg = ctx.new_page()
        pg.errs = []
        pg.reqs = []
        pg.on("console", lambda m: pg.errs.append(m.text) if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.on("request", lambda r: pg.reqs.append(r.url))
        return ctx, pg

    ctx, pg = new_page()
    pg.goto(URL)
    pg.wait_for_selector(".hero")
    check("home renders", pg.locator(".gcard").count() == 6)
    check("no console errors on load", not pg.errs, str(pg.errs))
    check("no network request besides the file", all(u.startswith(("file:", "data:", "blob:")) for u in pg.reqs), str([u for u in pg.reqs if not u.startswith(("file:", "data:"))][:3]))
    check("CSP meta present", "script-src 'sha256-" in pg.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content"))

    # every character opens, has the sections, never overflows a phone-width screen
    bad = []
    for no in range(1, 289):
        pg.evaluate("(n)=>{location.hash='#/r/'+n}", no)
        pg.wait_for_function("(n)=>document.querySelector('.r-hero .pos')?.textContent.includes(' '+n+'/288')", arg=no)
        info = pg.evaluate("""()=>({h:document.querySelector('.r-hero h1').textContent.trim(),
            parts:document.querySelectorAll('.part').length, words:document.querySelectorAll('.word').length,
            tips:document.querySelectorAll('.tip').length, news:document.querySelectorAll('.news mark').length,
            stroke:document.querySelectorAll('figure.stroke img').length,
            ow:document.documentElement.scrollWidth-window.innerWidth})""")
        if not (info["h"] and info["parts"] >= 2 and info["words"] == 3 and info["tips"] == 1 and info["news"] >= 1 and info["stroke"] == 1 and info["ow"] <= 0):
            bad.append((no, info))
    check("288 character pages complete and not wider than the screen", not bad, str(bad[:3]))
    check("no console errors across 288 pages", not pg.errs, str(pg.errs[:3]))
    pg.evaluate("()=>{location.hash='#/r/9'}")
    pg.wait_for_selector(".r-hero h1")
    pg.screenshot(path=str(ART / "m-reader-9.png"), full_page=True)
    for route, sel, name in (("news", ".news", "news"), ("words", ".word", "words"), ("guide", ".steps", "guide"), ("strokes", "h1", "strokes"), ("about", ".src", "about"), ("g/B", ".group-head h1", "group")):
        pg.evaluate("(r)=>{location.hash='#/'+r}", route)
        pg.wait_for_selector(sel)
        check(f"{name} view renders without horizontal scroll", pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
        pg.screenshot(path=str(ART / f"m-{name}.png"))
    pg.evaluate("()=>{location.hash='#/r/9'}")
    pg.wait_for_selector(".r-hero h1")

    # keyboard + swipe navigation
    pg.keyboard.press("ArrowRight")
    pg.wait_for_function("()=>location.hash==='#/r/10'")
    check("ArrowRight goes to the next radical in book order (9 → 10)", True)
    pg.keyboard.press("ArrowLeft")
    pg.wait_for_function("()=>location.hash==='#/r/9'")
    cdp = ctx.new_cdp_session(pg)

    def swipe(x0, x1, y=420):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y}]})
        for i in range(1, 6):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + (x1 - x0) * i / 5, "y": y}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    swipe(330, 60)
    pg.wait_for_function("()=>location.hash==='#/r/10'")
    check("swipe left = next", True)
    swipe(60, 330)
    pg.wait_for_function("()=>location.hash==='#/r/9'")
    check("swipe right = previous", True)

    # learned / star persist across reload
    pg.locator(".learn").click()
    pg.locator(".star").click()
    pg.reload()
    pg.wait_for_selector(".r-hero h1")
    check("learned + star survive reload", pg.locator(".learn").get_attribute("aria-pressed") == "true" and pg.locator(".star").get_attribute("aria-pressed") == "true")
    pg.evaluate("()=>{location.hash='#/'}")
    pg.wait_for_selector(".hero")
    check("home shows 1/288 and a resume button", "1 / 288" in pg.locator(".progress b").inner_text() and "이어 읽기" in pg.locator(".hero .btn.seal").inner_text())

    # search: by character, newspaper word and meaning
    pg.evaluate("()=>{location.hash='#/q'}")
    pg.wait_for_selector(".search input")
    pg.fill(".search input", "國")
    pg.wait_for_selector(".res")
    check("search 國 finds 國 first", pg.locator(".res").first.get_attribute("href") == "#/r/1", pg.locator(".res").first.inner_text())
    pg.fill(".search input", "국회")
    pg.wait_for_timeout(300)
    check("search by newspaper word 국회", pg.locator(".res").count() >= 1)
    pg.fill(".search input", "물")
    pg.wait_for_timeout(300)
    shown = pg.locator(".res").count()
    check("search count text equals the number of rows (no silent truncation)", shown >= 1 and f"{shown}개 찾았어요" in pg.locator(".results").inner_text(), str(shown))
    pg.fill(".search input", "國")
    pg.wait_for_timeout(300)
    pg.locator(".res").first.click()
    pg.wait_for_selector(".r-hero h1")
    pg.go_back()
    pg.wait_for_selector(".search input")
    check("Back restores the search query", pg.locator(".search input").input_value() == "國", pg.locator(".search input").input_value())
    pg.fill(".search input", "zzzz없는말")
    pg.wait_for_timeout(300)
    check("empty search result message", "맞는 글자가 없어요" in pg.locator(".results").inner_text())

    # study flow
    pg.evaluate("()=>{location.hash='#/study/all'}")
    pg.wait_for_selector(".flash")
    before = pg.evaluate("()=>window.__hanja.S.learned.size")
    pg.locator(".flash").click()
    pg.wait_for_selector(".flash.back")
    pg.get_by_role("button", name="알아요").click()
    after = pg.evaluate("()=>window.__hanja.S.learned.size")
    check("study: 알아요 marks a character learned", after >= before and pg.locator(".count").inner_text().count("안 것 1장") == 1, f"{before}->{after}")
    pg.screenshot(path=str(ART / "m-study.png"))

    pg.evaluate("()=>{location.hash='#/study/all'}")
    pg.wait_for_selector(".flash-front")
    pg.locator(".flash-front").click()
    check("study: focus moves to the answer after flipping", pg.evaluate("()=>document.activeElement.classList.contains('back')"))
    pg.get_by_role("button", name="다시 볼래요").click()
    check("study: focus moves to the next card after answering", pg.evaluate("()=>document.activeElement.classList.contains('flash-front')"))
    pg.evaluate("()=>{location.hash='#/g/A'}")
    pg.wait_for_selector(".group-head h1")
    check("group page has an h1", pg.locator("h1").count() == 1)
    pg.evaluate("()=>{location.hash='#/'}")
    pg.wait_for_selector(".hero")
    pg.locator(".skip").focus()
    pg.keyboard.press("Enter")
    check("skip link keeps the route", pg.evaluate("()=>location.hash") == "#/" and pg.evaluate("()=>document.activeElement.id") == "view")

    # TOC dialog, prefs dialog
    pg.evaluate("()=>{location.hash='#/r/85'}")
    pg.wait_for_selector(".r-hero h1")
    pg.get_by_role("button", name="목차 열기").click()
    pg.wait_for_selector("#toc[open] .tile", state="attached")
    check("TOC lists all 288 characters and marks the current one", pg.locator("#toc .tile").count() == 288 and pg.locator("#toc .tile[aria-current=page]").count() == 1)
    pg.screenshot(path=str(ART / "m-toc.png"))
    pg.keyboard.press("Escape")
    check("Esc closes TOC", pg.locator("#toc[open]").count() == 0)
    pg.get_by_role("button", name="읽기 설정").click()
    pg.wait_for_selector("#prefs[open]")
    pg.get_by_role("button", name="먹(어둡게)").click()
    check("night theme applied", pg.evaluate("()=>document.documentElement.dataset.theme") == "night")
    pg.locator("#prefs input[type=range]").fill("22")
    check("font size slider applied", pg.evaluate("()=>getComputedStyle(document.documentElement).getPropertyValue('--fs').trim()") == "22px")
    pg.get_by_role("button", name="고딕(화면)").click()
    pg.screenshot(path=str(ART / "m-prefs-night.png"))
    pg.keyboard.press("Escape")
    pg.screenshot(path=str(ART / "m-reader-night.png"))
    check("no console errors in interactions", not pg.errs, str(pg.errs[:3]))
    ctx.close()

    # storage blocked: progress must still work and the user must be told
    ctx = b.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR")
    ctx.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('denied')}})")
    pg = ctx.new_page()
    pg.goto(URL + "#/r/9"); pg.wait_for_selector(".learn")
    pg.locator(".learn").click()
    pg.evaluate("()=>{location.hash='#/'}")
    pg.wait_for_selector(".progress")
    check("storage denied: still counts and warns", "1 / 288" in pg.locator(".progress b").inner_text() and "저장하지 못해요" in pg.locator(".progress").inner_text())
    ctx.close()

    # small phone + desktop + dark scheme default
    ctx, pg = new_page(320, 640)
    pg.goto(URL + "#/r/9"); pg.wait_for_selector(".r-hero h1")
    check("320px: no horizontal scroll", pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
    pg.set_viewport_size({"width": 195, "height": 640})
    pg.goto(URL + "#/r/204"); pg.wait_for_selector(".r-hero h1")
    check("195px (200% zoom): character page does not overflow", pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"), str(pg.evaluate("()=>document.documentElement.scrollWidth")))
    pg.evaluate("()=>{location.hash='#/study/all'}"); pg.wait_for_selector(".flash")
    check("195px: study page does not overflow", pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
    pg.screenshot(path=str(ART / "s320-reader.png"))
    ctx.close()
    ctx, pg = new_page(1280, 900, mobile=False)
    pg.goto(URL); pg.wait_for_selector(".hero")
    pg.screenshot(path=str(ART / "d-home.png"))
    pg.evaluate("()=>{location.hash='#/r/9'}"); pg.wait_for_selector(".r-hero h1")
    pg.screenshot(path=str(ART / "d-reader.png"))
    check("desktop: no horizontal scroll", pg.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
    ctx.close()
    ctx, pg = new_page(390, 844, scheme="dark")
    pg.goto(URL); pg.wait_for_selector(".hero")
    check("auto theme follows prefers-color-scheme: dark", pg.evaluate("()=>document.documentElement.dataset.theme") == "night")
    pg.screenshot(path=str(ART / "m-home-dark.png"))
    ctx.close()
    b.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
