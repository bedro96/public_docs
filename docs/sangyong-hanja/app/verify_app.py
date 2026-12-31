#!/usr/bin/env python3
"""Drive ../sangyong-hanja.html in Chrome and check every page. Needs playwright and a local Chrome.

    python3 app/verify_app.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PAGE = (Path(__file__).resolve().parent.parent / "sangyong-hanja.html").as_uri()


def main():
    errors = []

    def check(ok, what):
        if not ok:
            errors.append(what)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for width, height in ((360, 740), (1280, 800)):
            page = browser.new_page(viewport={"width": width, "height": height})
            page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type in ("error", "warning") else None)
            page.on("pageerror", lambda e: errors.append(f"page error: {e}"))
            page.goto(PAGE)

            def overflow():
                return page.evaluate("document.documentElement.scrollWidth > innerWidth")

            check(page.locator("a.tile").count() == 64, "home: 64 bundle tiles")
            check(not overflow(), f"home overflows at {width}")
            seen = 0
            for theme in "ABCDEFGH":
                for n in range(1, 9):
                    page.evaluate(f"location.hash = '#/b/{theme}{n}'")
                    page.wait_for_function(f"document.querySelector('main .soft').textContent.endsWith('{theme}{n}')")
                    seen += page.locator("article.char").count()
                    check(not overflow(), f"{theme}{n} overflows at {width}")
            check("[object" not in page.inner_text("main"), "a node was rendered as text")
            check(seen == 384, f"expected 384 character cards, saw {seen}")

            page.evaluate("location.hash = '#/b/A1'")
            page.locator("button.done").first.click()
            page.reload()
            check(page.locator("button.done").first.get_attribute("aria-pressed") == "true", "progress survives reload")
            page.keyboard.press("ArrowRight")
            page.wait_for_function("location.hash === '#/b/A2'")

            page.evaluate("location.hash = '#/search'")
            page.fill("input[type=search]", "선거")
            check(page.locator("a.tile").count() >= 1, "search by word reading")
            page.locator("a.tile").first.click()
            page.wait_for_selector("article.char")
            check(page.locator("article.char").count() == 6, "search result opens its bundle")

            page.evaluate("location.hash = '#/review'")
            page.locator("button.flash").click()
            check(page.locator("button.flash strong").count() == 1, "review card flips")
            page.get_by_role("button", name="알아요").click()
            check(page.locator("main .soft").inner_text().startswith("2 /"), "review advances")

            page.click("#theme")
            check(not overflow(), f"review overflows at {width}")
            page.close()
        browser.close()

    print(f"{len(errors)} problems")
    for e in errors:
        print("-", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
