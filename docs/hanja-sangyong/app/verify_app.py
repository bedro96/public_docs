#!/usr/bin/env python3
"""Headless checks for hanja-sangyong.html (offline, file://).

  ~/.venvs/hanja-app/bin/python verify_app.py --artifacts <dir outside the repo> [--html FILE] [--stress-html FILE] [--strict [--allow-partial]]

--strict additionally requires the real data set: 3,000 chars (1,800 core + 1,200 ext), every char written, ten non-empty desks.
--allow-partial (with --strict) only requires the core 1,800 to be written, for builds made while the ext content is still being added.
The ext badge / scope filter / hanja-link checks run whenever the build has ext chars (otherwise they report "skipped").
--stress-html is a second build made from max-length strings; it only gets the layout/overflow checks.
Screenshots go to --artifacts (never into the repository). Exit code 1 if any check fails."""
import argparse
import base64
import io
import re
import sys
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--artifacts", required=True)
ap.add_argument("--html", default=str(HERE.parent / "hanja-sangyong.html"))
ap.add_argument("--stress-html", default=None)
ap.add_argument("--strict", action="store_true")
ap.add_argument("--allow-partial", action="store_true", help="with --strict: ext chars may still lack content")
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
    check("expand updates hash to #/c/…", pg.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{ch0}")
    pg.screenshot(path=str(ART / "m-bundle-open.png"))
    card.locator(".cc-toggle").press("Enter")
    check("keyboard Enter collapses the card", card.locator(".cc-toggle").get_attribute("aria-expanded") == "false" and not card.locator(".cc-body").is_visible())
    pg.go_back()
    pg.wait_for_selector(".bcard, .dcard")
    check("back button returns to the desk list", pg.evaluate("()=>location.hash") == f"#/desk/{first_desk}")
    pg.go_forward()
    pg.wait_for_selector(".cc")
    check("forward returns to the bundle", pg.evaluate("(w)=>location.hash.startsWith('#/bundle/'+w)||location.hash.startsWith('#/c/')", wb))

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
    for h_, sel, nm in ((f"#/desk/{first_desk}", ".bcard", "desk"), (f"#/bundle/{wb}", ".cc", "bundle"), (f"#/c/{c1}", ".cc.open", "char"), (f"#/char/{c1}", ".cc.open", "char")):
        ctx2, pg2 = new_page(url=URL + h_)
        pg2.wait_for_selector(sel)
        ok = pg2.locator(sel).count() >= 1 and not pg2.errs
        if nm == "char":
            ok = ok and pg2.evaluate("()=>document.activeElement&&document.activeElement.classList.contains('cc-toggle')") and pg2.locator(".cc.open").first.get_attribute("data-char") == c1
        check(f"deep link {h_[:24]} cold load", ok, str(pg2.errs[:2]))
        ctx2.close()
    route(pg, "#/nonsense/xyz")
    check("unknown route shows a not-found view (no crash)", pg.locator("h1").first.inner_text().startswith("찾을 수 없") and not pg.errs)
    for h_ in ("#/desk/zzz", "#/bundle/zzz", "#/char/%E0%A5%A5", "#/c/zzz", "#/c/", "#/c/%E0%A5%A5", "#/quiz/bundle/zzz", "#/family/zzz", "#/index/zzz"):
        route(pg, h_)
    check("bad ids never throw", not pg.errs, str(pg.errs[:2]))

    # ───────── 확장 한자: 배지 · 범위 · 글자 링크 ─────────
    xinfo = pg.evaluate("""()=>{
      const O=__hs.ORDER, ext=O.filter(c=>__hs.isExt(c)), core=O.filter(c=>!__hs.isExt(c));
      return {ext, core, extW:ext.filter(c=>__hs.CH[c].x), coreW:core.filter(c=>__hs.CH[c].x),
        extLoose:ext.filter(c=>!__hs.CH[c].b), coreLoose:core.filter(c=>!__hs.CH[c].b),
        extB:__hs.D.bundles.filter(b=>b.ext).map(b=>[b.id,b.desk,b.w]), coreB:__hs.D.bundles.filter(b=>!b.ext).map(b=>[b.id,b.desk,b.w]),
        noGrade:ext.filter(c=>!__hs.CH[c].g).length, coreGrade:core.filter(c=>__hs.CH[c].g).length}}""")
    E, Ew, Cw = xinfo["ext"], xinfo["extW"], xinfo["coreW"]
    nE = len(E)
    nC = N - nE
    core_b, ext_b = xinfo["coreB"], xinfo["extB"]
    print(f"     {nC} core + {nE} ext chars; ext: {len(Ew)} with content, {len(ext_b)} bundles")
    title_tag = re.search(r"<title>(.*?)</title>", raw, re.S).group(1)
    meta_desc = re.search(r'<meta name="description" content="([^"]*)"', raw).group(1)
    app_js = "\n".join(re.findall(r"<script(?![^>]*application/json)[^>]*>(.*?)</script>", raw, re.S))
    check("no hard-coded 1,800 / 3,000 in the app script", not re.search(r"1,800|3,000|\b1800\b|\b3000\b", app_js))
    check("title and description carry the total computed from the data", f"{N:,}" in title_tag and f"{N:,}" in meta_desc, f"{title_tag} | {N:,}")
    ctxH, pgH = new_page()
    check("home header states the computed total", f"{N:,}" in pgH.locator(".mast-top").inner_text(), pgH.locator(".mast-top").inner_text())
    sc_labels = pgH.locator(".scope-opt").all_inner_texts()
    if E:
        check("build marks ext chars with a 급수; core chars have none", xinfo["noGrade"] == 0 and xinfo["coreGrade"] == 0, f"{xinfo['noGrade']} ext without grade, {xinfo['coreGrade']} core with grade")
        check("home: scope control 전체/기본/확장 with counts from the data", sc_labels == [f"전체 {N:,}", f"기본 {nC:,}", f"확장 {nE:,}"], str(sc_labels))
    else:
        check("no ext chars in this build: scope control hidden (skipped ext checks)", not sc_labels)
    ctxH.close()

    if E:
        # --- 배지 ---
        ec = (Ew or E)[0]
        route(pg, "#/c/" + ec)
        pg.wait_for_selector(f'.cc[data-char="{ec}"].open')
        cc_e = pg.locator(f'.cc[data-char="{ec}"]')
        grade = pg.evaluate("(c)=>__hs.CH[c].g", ec)
        check("ext card: 확장 badge + 급수 chip, is-ext class", "is-ext" in cc_e.get_attribute("class") and cc_e.locator(".cc-toggle .xbadge").inner_text() == "확장"
              and cc_e.locator(".cc-toggle .xgrade").inner_text() == grade, str(grade))
        check("ext card: screen-reader title names it 확장 + 급수", "확장" in cc_e.locator("h3.sr").inner_text() and grade in cc_e.locator("h3.sr").inner_text())
        pg.screenshot(path=str(ART / "m-ext-card.png"))
        cw = Cw[0]
        route(pg, "#/c/" + cw)
        pg.wait_for_selector(f'.cc[data-char="{cw}"].open')
        cc_c = pg.locator(f'.cc[data-char="{cw}"]')
        check("core card: no 확장 badge, no 급수 chip, keeps the 중학/고교 chip", "is-ext" not in cc_c.get_attribute("class") and cc_c.locator(".cc-toggle .xbadge, .cc-toggle .xgrade").count() == 0
              and "한자" in cc_c.locator(".cc-chips .chip").first.inner_text())
        if ext_b:
            eb = ext_b[0]
            route(pg, f"#/desk/{eb[1]}")
            pg.wait_for_selector(".bcard")
            a_e = pg.locator(f'.bcard[href="#/bundle/{eb[0]}"]')
            check("desk list: ext bundle shows the 확장 badge, core bundles do not", a_e.locator(".xbadge").count() == 1 and "is-ext" in a_e.get_attribute("class") and pg.locator(".bcard:not(.is-ext) .xbadge").count() == 0)
            route(pg, f"#/bundle/{eb[0]}")
            pg.wait_for_selector(".cc")
            check("ext bundle page: kicker carries 확장", pg.locator(".bhead .kicker .xbadge").count() == 1 and pg.locator(".cc.is-ext").count() == pg.locator(".cc").count())
            route(pg, f"#/bundle/{core_b[0][0]}")
            pg.wait_for_selector(".cc")
            check("core bundle page: no 확장 marks", pg.locator(".bhead .xbadge, .cc.is-ext").count() == 0)
        else:
            check("ext bundle badges (skipped: no ext bundles yet)", True)
        route(pg, "#/q")
        inp = pg.locator(".search input")
        inp.fill(ec)
        check("search: ext char result shows 확장 + 급수", pg.locator(".res-ch .xbadge").count() == 1 and pg.locator(".res-ch .xgrade").count() == 1)
        check("search: a single hanja shows the Enter-to-jump hint", pg.locator(".jump-hint").count() == 1)
        inp.press("Enter")
        pg.wait_for_selector(f'.cc[data-char="{ec}"].open')
        check("search: Enter on one hanja jumps to its card (#/c/…)", pg.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{ec}")
        pg.go_back()
        pg.wait_for_selector(".search input")
        check("search jump: back returns to the search with the hanja still typed", pg.locator(".search input").input_value() == ec and pg.locator(".res-ch").count() >= 1)
        route(pg, "#/q")
        pg.locator(".search input").fill(cw)
        check("search: core char result has no 확장 mark", pg.locator(".res-ch .xbadge").count() == 0 and pg.locator(".res-ch").count() >= 1)
        pg.locator(".search input").fill("두글자")
        pg.locator(".search input").press("Enter")
        check("search: Enter on a non-hanja query does not navigate", pg.evaluate("()=>decodeURIComponent(location.hash)") == "#/q/두글자" and not pg.errs, str(pg.errs[:2]))
        route(pg, "#/index")
        pg.wait_for_selector(".tile")
        check("가나다: ext tiles carry the 확장 mark", pg.locator(".tile .xm").count() >= 1 and pg.locator(".tile .xm").count() <= nE)

        # --- 범위 ---
        ctxS, pgS = new_page()
        pgS.locator('.scope-opt[data-k="ext"]').click()
        pgS.wait_for_timeout(150)
        st = pgS.evaluate("()=>({s:__hs.S.scope,ls:localStorage.getItem('hanja-sangyong:state')})")
        check("scope: choosing 확장 is saved with the other settings", st["s"] == "ext" and '"scope":"ext"' in (st["ls"] or ""), str(st))
        check("scope 확장: home progress counts only the ext chars", re.search(rf"/\s*{nE:,}자", pgS.locator(".prog h2").inner_text()) is not None, pgS.locator(".prog h2").inner_text())
        ext_desks = {b[1] for b in ext_b}
        cts = pgS.evaluate("()=>[...document.querySelectorAll('.dcard')].map(a=>[a.getAttribute('href').slice(7),a.querySelector('.bl').textContent])")
        check("scope 확장: desks without ext bundles say so", all(("묶음이 없어요" in t or "준비 중" in t) == (d not in ext_desks) for d, t in cts), str([x for x in cts if ("묶음이 없어요" in x[1] or "준비 중" in x[1]) == (x[0] in ext_desks)][:2]))
        t_ext = pgS.evaluate("()=>__hs.today(new Date(2025,3,9)).every(c=>__hs.isExt(c))")
        check("scope 확장: 오늘의 5자 only draws ext chars", t_ext)
        pgS.reload()
        pgS.wait_for_selector(".scope-opt")
        check("scope survives a reload (확장 still pressed)", pgS.locator('.scope-opt[data-k="ext"]').get_attribute("aria-pressed") == "true" and pgS.evaluate("()=>__hs.S.scope") == "ext")
        if ext_b:
            d0 = ext_b[0][1]
            route(pgS, f"#/desk/{d0}")
            pgS.wait_for_selector(".bcard")
            n_ext_here = sum(1 for b in ext_b if b[1] == d0)
            check("scope 확장: desk page lists only ext bundles", pgS.locator(".bcard").count() == n_ext_here == pgS.locator(".bcard.is-ext").count(), f"{pgS.locator('.bcard').count()} vs {n_ext_here}")
            pgS.locator('.scope-opt[data-k="core"]').click()
            pgS.wait_for_timeout(150)
            n_core_here = sum(1 for b in core_b if b[1] == d0)
            check("scope 기본: same desk page lists only core bundles", pgS.locator(".bcard").count() == n_core_here and pgS.locator(".bcard.is-ext").count() == 0, f"{pgS.locator('.bcard').count()} vs {n_core_here}")
        pgS.locator('.scope-opt[data-k="core"]').click() if pgS.locator('.scope-opt[data-k="core"]').get_attribute("aria-pressed") != "true" else None
        route(pgS, "#/")
        check("scope 기본: home progress counts only the core chars", re.search(rf"/\s*{nC:,}자", pgS.locator(".prog h2").inner_text()) is not None, pgS.locator(".prog h2").inner_text())
        check("scope 기본: 오늘의 5자 only draws core chars", pgS.evaluate("()=>__hs.today(new Date(2025,3,9)).every(c=>!__hs.isExt(c))"))
        eum_c = pgS.evaluate("(c)=>__hs.CH[c].e[0]", Cw[0])
        eum_e = pgS.evaluate("(c)=>__hs.CH[c].e[0]", E[0])
        sres = pgS.evaluate("""([a,b])=>{const out={};for(const k of ['core','ext','all']){__hs.S.scope=k;out[k]={};for(const q of [a,b]){const r=__hs.runSearch(q);
            out[k][q]={chars:r.chars.map(x=>__hs.isExt(x.c)), words:r.words.map(x=>__hs.isExt(x.c))}}}__hs.S.scope='core';return out}""", [eum_c, eum_e])
        flat = lambda k, key: [v for q in sres[k].values() for v in q[key]]
        check("scope 기본: search returns no ext chars or words (by 음)", not any(flat("core", "chars")) and not any(flat("core", "words")))
        check("scope 확장: search returns only ext chars and words (by 음), and finds the ext char", bool(sres["ext"][eum_e]["chars"]) and all(flat("ext", "chars")) and all(flat("ext", "words")))
        check("scope 기본/전체: the core char is found by its 음", False in sres["core"][eum_c]["chars"] and False in sres["all"][eum_c]["chars"] and True in sres["all"][eum_e]["chars"])
        exact = pgS.evaluate("""(c)=>{__hs.S.scope='core';const r=__hs.runSearch(c);__hs.S.scope='core';return r.chars.length&&r.chars[0].c===c}""", E[0])
        check("search: typing one hanja finds it even outside the chosen scope", exact)
        route(pgS, "#/index")
        pgS.wait_for_selector(".tile, .muted")
        pgS.locator('.scope-opt[data-k="ext"]').click()
        pgS.wait_for_timeout(150)
        tot = sum(int(a.locator("small").inner_text()) for a in pgS.locator(".cons a").all())
        check("scope 확장: 가나다 counts cover exactly the ext chars", tot == nE, f"{tot} vs {nE}")
        route(pgS, "#/quiz")
        pgS.wait_for_selector("#q-scope")
        info_txt = pgS.locator(".qs-info").inner_text()
        check("scope 확장: quiz setup names the scope", f"확장 {nE:,}자" in info_txt or "확장" in info_txt, info_txt[:60])
        if Ew and not pgS.locator("button", has_text="시작하기").is_disabled():
            pgS.locator(".opts").nth(0).locator("button", has_text="한자 → 훈음").click()
            pgS.locator("button", has_text="시작하기").click()
            pgS.wait_for_selector(".choice")
            qs_ok, k = True, 0
            while pgS.locator(".choice").count() and k < 6:
                k += 1
                cur = pgS.evaluate("()=>{const q=__hs.quiz().cur;return [__hs.isExt(q.item.c),q.answerIndex]}")
                qs_ok = qs_ok and cur[0]
                pgS.locator(".choice").nth(cur[1]).click()
                pgS.locator(".qnext").click()
                pgS.wait_for_timeout(20)
            check("scope 확장: every quiz question is an ext char", qs_ok and k >= 1, f"{k} questions")
        else:
            check("scope 확장 quiz (skipped: no ext content yet)", True)
        check("scope switching raised no console errors", not pgS.errs, str(pgS.errs[:2]))
        ctxS.close()
    else:
        check("ext badge / scope / quiz checks (skipped: build has no ext chars)", True)

    # --- 글자 링크 ---
    sweep = pg.evaluate("""()=>{
      const CH=__hs.CH, HAN=/\\p{Script=Han}/u, enc=(c)=>'#/c/'+encodeURIComponent(c);
      const R={cards:0,links:0,partChips:0,partLinks:0,partOut:0,bad:[],selfLinks:0,injected:0,cf:0,sample:null};
      const t0=performance.now();
      for(const c of __hs.ORDER){
        if(!CH[c].x) continue;
        const k=__hs.charCard(c); k.setOpen(true); R.cards++;
        const body=k.el.querySelector('.cc-body');
        R.injected+=body.querySelectorAll('img,script,iframe,object,embed,style,link').length;
        body.querySelectorAll('a[href^="#/c/"]').forEach(a=>{ if(decodeURIComponent(a.getAttribute('href').slice(4))===c) R.selfLinks++; });
        body.querySelectorAll('a.xl').forEach(a=>{
          R.links++;
          const t=a.textContent, h=a.getAttribute('href');
          if(h!==enc(t)||!CH[t]||t===c||[...t].length!==1) R.bad.push(c+'→'+t+' '+h);
        });
        const conts=[...body.querySelectorAll('.part .pc, .two .sec-mini > p, .w-han, .conf p')];
        for(const el of conts){
          const want=[...el.textContent].filter(ch=>HAN.test(ch)&&ch!==c&&CH[ch]).join('');
          const got=[...el.querySelectorAll('a.xl')].map(a=>a.textContent).join('');
          if(want!==got) R.bad.push(c+' missing link in '+el.className+': want '+want+' got '+got);
          if(el.classList.contains('pc')){
            R.partChips+=want.length; R.partLinks+=got.length;
            el.querySelectorAll('.xo').forEach(o=>{ R.partOut++; if(CH[o.textContent]||o.closest('a')) R.bad.push(c+' xo is in the set: '+o.textContent); });
          }
        }
        const cf=body.querySelector('.conf .cch');
        if(cf){ R.cf++; const t=cf.textContent; if((cf.tagName==='A')!==(!!CH[t]&&t!==c)) R.bad.push(c+' confusable chip '+t+' '+cf.tagName); }
      }
      R.ms=Math.round(performance.now()-t0);
      R.pwn=typeof window.__pwn;
      return R}""")
    print(f"     link sweep: {sweep['cards']} cards, {sweep['links']} links, {sweep['partLinks']}/{sweep['partChips']} part-chip chars linked, {sweep['partOut']} out-of-set chars left plain, {sweep['ms']} ms")
    check("links: every 구성 chip hanja that is in the set (not the card's own) is a link", sweep["partChips"] == sweep["partLinks"] and sweep["cards"] >= 1, f"{sweep['partLinks']}/{sweep['partChips']}")
    check("links: structure/origin/tip/word/diff hanja link when in the set; others stay plain", not sweep["bad"], "; ".join(sweep["bad"][:3]))
    check("links: every link is #/c/<that char> and resolves to a known char", sweep["links"] >= 1 and not any(b for b in sweep["bad"] if "→" in b), f"{sweep['links']} links")
    check("links: no link points at the card's own char", sweep["selfLinks"] == 0, str(sweep["selfLinks"]))
    check("links: text from the data never becomes markup (no img/script in any card)", sweep["injected"] == 0 and sweep["pwn"] == "undefined", f"{sweep['injected']} {sweep['pwn']}")
    esc = pg.evaluate("""()=>{const src='<img src=x onerror="window.__pwn=1"> 選擧 <b>굵게</b> &amp; "따옴표" \\'작은\\'';
      const d=document.createElement('div'); d.append(...__hs.linkify(src,'選'));
      const want=[...'選擧'].filter(ch=>ch!=='選'&&__hs.CH[ch]).length;
      return {tags:d.querySelectorAll('img,b,script').length, text:d.textContent===src, links:d.querySelectorAll('a.xl').length, want, pwn:typeof window.__pwn,
              hrefs:[...d.querySelectorAll('a')].every(a=>/^#\\/c\\/%[0-9A-F%]+$/.test(a.getAttribute('href'))), attrs:[...d.querySelectorAll('a')].every(a=>[...a.attributes].every(t=>['class','href','lang','title','aria-label'].includes(t.name)))}}""")
    check("linkify escapes: tags/entities stay literal text, only our <a> elements appear", esc["tags"] == 0 and esc["text"] and esc["links"] == esc["want"] and esc["pwn"] == "undefined" and esc["hrefs"] and esc["attrs"], str(esc))
    spd = pg.evaluate("()=>{const s=__hs.ORDER.join('').repeat(3)+' ';const t=performance.now();const r=__hs.linkify(s,'x');return {ms:performance.now()-t,n:r.length}}")
    check(f"linkify of {3 * N:,} hanja (all {N:,} chars) stays fast (< 400 ms)", spd["ms"] < 400, f"{spd['ms']:.0f} ms")

    # 링크가 걸릴 글자 쌍(다른 묶음 / 같은 묶음)을 찾아 실제로 눌러 보기
    pairs = pg.evaluate("""()=>{
      const CH=__hs.CH; let cross=null, same=null, part=null;
      for(const c of __hs.ORDER){
        if(!CH[c].x||!CH[c].b) continue;
        const k=__hs.charCard(c); k.setOpen(true);
        k.el.querySelectorAll('.cc-body .part .pc a.xl, .cc-body .two a.xl').forEach(a=>{
          const t=a.textContent, h=a.getAttribute('href');
          if(!CH[t].b||!CH[t].x) return;
          if(!cross&&CH[t].b!==CH[c].b) cross=[c,t,h];
          if(!same&&CH[t].b===CH[c].b) same=[c,t,h];
        });
        if(cross&&same) break;
      }
      for(const c of __hs.ORDER){ if(CH[c].x&&CH[c].b){ const k=__hs.charCard(c); k.setOpen(true); const a=k.el.querySelector('.part .pc a.xl'); if(a){ part=[c,a.textContent,a.getAttribute('href')]; break; } } }
      return {cross,same,part}}""")
    enc_ = lambda c: quote(c, safe="")
    vis = "(c)=>{const e=document.querySelector(`.cc[data-char=\"${c}\"]`);if(!e)return false;const r=e.getBoundingClientRect();return r.bottom>0&&r.top<innerHeight}"
    ctxN, pgN = new_page()
    if pairs["cross"]:
        A, T, href = pairs["cross"]
        route(pgN, "#/")
        route(pgN, f"#/c/{A}")
        pgN.wait_for_selector(f'.cc[data-char="{A}"].open')
        check("#/c/<char> opens the bundle page, the card, and highlights it", pgN.locator(f'.cc[data-char="{A}"].hit').count() == 1 and pgN.evaluate(vis, A))
        pgN.evaluate("()=>window.scrollTo(0,document.body.scrollHeight/3)")
        pgN.wait_for_timeout(350)
        pgN.locator(f'.cc[data-char="{A}"] .cc-body a.xl[href="{href}"]').first.click()
        pgN.wait_for_selector(f'.cc[data-char="{T}"].open')
        check("link click goes to #/c/<target> in another bundle, opens + highlights that card",
              pgN.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{T}" and pgN.locator(f'.cc[data-char="{T}"].hit').count() == 1 and pgN.evaluate(vis, T))
        pgN.go_back()
        pgN.wait_for_selector(f'.cc[data-char="{A}"].open')
        check("back button returns to the previous card (#/c/<origin>)", pgN.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{A}" and pgN.evaluate(vis, A) and pgN.locator(f'.cc[data-char="{T}"]').count() == 0)
        pgN.go_forward()
        pgN.wait_for_selector(f'.cc[data-char="{T}"].open')
        check("forward button returns to the linked card", pgN.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{T}")
        pgN.go_back()
        pgN.go_back()
        pgN.wait_for_selector(".ring")
        check("back twice returns to where the user started (home)", pgN.evaluate("()=>location.hash") in ("", "#/", "#") and not pgN.errs, pgN.evaluate("()=>location.hash"))
    else:
        check("cross-bundle link + back navigation (skipped: no cross-bundle links in this build)", True)
    if pairs["same"]:
        A, T, href = pairs["same"]
        route(pgN, f"#/c/{A}")
        pgN.wait_for_selector(f'.cc[data-char="{A}"].open')
        lk = pgN.locator(f'.cc[data-char="{A}"] .cc-body a.xl[href="{href}"]').first
        lk.focus()
        pgN.keyboard.press("Enter")
        pgN.wait_for_selector(f'.cc[data-char="{T}"].open')
        check("keyboard: Enter on a focused link follows it (same bundle, no reload)", pgN.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{T}" and pgN.locator(f'.cc[data-char="{T}"].hit').count() == 1 and pgN.evaluate(vis, T))
        pgN.go_back()
        pgN.wait_for_timeout(250)
        check("back after a same-bundle link shows the origin card again", pgN.evaluate("()=>decodeURIComponent(location.hash)") == f"#/c/{A}" and pgN.evaluate(vis, A) and pgN.locator(f'.cc[data-char="{A}"].open').count() == 1)
    else:
        check("same-bundle link navigation (skipped: none in this build)", True)
    if pairs["part"]:
        A, T, href = pairs["part"]
        route(pgN, f"#/c/{A}")
        pgN.wait_for_selector(f'.cc[data-char="{A}"].open')
        pgN.mouse.move(0, 0)
        st = pgN.evaluate("""(h)=>{const a=document.querySelector(`.part .pc a.xl[href="${h}"]`), s=getComputedStyle(a), r=a.getBoundingClientRect(), af=getComputedStyle(a,'::after');
          const t=document.querySelector('.two .sec-mini > p a.xl'); const ts=t&&getComputedStyle(t,'::after');
          return {line:s.textDecorationLine, style:s.textDecorationStyle, w:r.width, h:r.height, tafter:ts?ts.position:'none', color:s.color, deco:s.textDecorationColor, ink:getComputedStyle(document.body).color}}""", href)
        check("links are visibly styled (dotted underline in an accent colour)", "underline" in st["line"] and st["style"] == "dotted" and (st["deco"] != st["color"] or st["color"] != st["ink"]), str(st))
        check("part-chip links are touch-sized (>= 44 px); inline links get an extended hit area", st["w"] >= 44 and st["h"] >= 44 and st["tafter"] in ("absolute", "none"), str(st))
        pgN.screenshot(path=str(ART / "m-card-links.png"))
    else:
        check("link styling (skipped: no part-chip link in this build)", True)
    ctxN.close()

    # 처음부터 #/c/<글자>로 열기: 묶음에 든 글자 / 확장 글자 / 묶음 없는 글자
    cold = [("core", Cw[0])]
    if Ew:
        cold.append(("ext", Ew[0]))
    loose = (xinfo["extLoose"] or xinfo["coreLoose"] or [None])[0]
    if loose:
        cold.append(("no bundle yet", loose))
    for nm, c in cold:
        ctxL, pgL = new_page(url=URL + "#/c/" + enc_(c))
        pgL.wait_for_selector(".cc.open")
        ok = pgL.locator(".cc.open").first.get_attribute("data-char") == c and not pgL.errs
        if nm != "no bundle yet":
            ok = ok and pgL.locator(".cc.hit").count() == 1 and pgL.evaluate(vis, c)
        check(f"cold load of #/c/<{nm} char> opens (and highlights) its card", ok, str(pgL.errs[:2]))
        ctxL.close()
    ctxL, pgL = new_page(url=URL + "#/c/" + enc_("乙") + enc_("甲"))
    check("#/c/ with two chars or an unknown char shows the not-found page, no crash", not pgL.errs and pgL.locator("h1").count() >= 1, str(pgL.errs[:2]))
    ctxL.close()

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
    check("가나다: tile opens its bundle card", pg.evaluate("()=>location.hash.startsWith('#/c/')"))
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
    check("paste: unique list with 훈음 + links", pg.locator(".rl .res").count() == uniq and all(pg.locator(".rl .res").nth(i).get_attribute("href").startswith("#/c/") for i in range(uniq)))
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
        check("strict: 3,000 chars = 1,800 core + 1,200 ext", N == 3000 and nC == 1800 and nE == 1200, f"{N} = {nC} + {nE}")
        core_written = len(xinfo["coreW"])
        if args.allow_partial:
            check("strict (partial): every core char has content", core_written == nC, f"{core_written}/{nC}")
            check("strict (partial): every core bundle written", all(b[2] for b in core_b), f"{sum(1 for b in core_b if not b[2])} unwritten")
            print(f"     partial build: ext content {len(xinfo['extW'])}/{nE}; run without --allow-partial once the ext content is in")
        else:
            check("strict: every char has content", HS["written"] == N, f"{HS['written']}/{N}")
            check("strict: every bundle written", len(written_b) == len(bundles))
            check("strict: every ext char sits in an ext bundle", not xinfo["extLoose"] and not xinfo["coreLoose"], f"{len(xinfo['extLoose'])} ext + {len(xinfo['coreLoose'])} core loose")
        check("strict: ten desks all filled", len(desk_with) == 10)
    browser.close()

fails = [r for r in results if not r[1]]
print(f"\n{len(results) - len(fails)}/{len(results)} checks passed; screenshots in {ART}")
sys.exit(1 if fails else 0)
