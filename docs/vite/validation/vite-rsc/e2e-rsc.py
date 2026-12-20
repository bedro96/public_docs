"""Browser check for vite-rsc: Server Component list, Client Component widget, server action without full reload.
Usage: python e2e-rsc.py <base-url>
"""
import json
import os
import sys
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
results = []
errors = []


def check(name, ok, detail=""):
    results.append({"check": name, "pass": bool(ok), "detail": detail})
    print(("PASS" if ok else "FAIL") + f" browser: {name}" + (f" ({detail})" if detail else ""), flush=True)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"))
    page = browser.new_context().new_page()
    page.set_default_navigation_timeout(90000)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and "favicon" not in m.text and errors.append(f"console: {m.text}"))

    page.goto(base + "/", wait_until="networkidle")
    page.wait_for_selector('[data-testid="book-row"]', timeout=30000)
    check("home lists 12 books", page.locator('[data-testid="book-row"]').count() == 12)
    check("app name from import.meta.env.VITE_APP_NAME", "Bookshelf (Vite RSC)" in page.locator('[data-testid="app-name"]').inner_text())

    page.locator('[data-testid="book-title"]').nth(2).click()
    page.wait_for_url("**/books/3", timeout=30000)
    page.wait_for_selector('[data-testid="like"]', timeout=30000)
    check("detail route /books/3 is rendered by the server", "Server Components in Practice" in page.content())

    like = page.locator('[data-testid="like"]')
    # Retry: a click before hydration is lost (the button is already in the SSR HTML).
    for _ in range(20):
        like.click()
        page.wait_for_timeout(300)
        if "(" in like.inner_text():
            break
    like.click()
    page.wait_for_timeout(200)
    check("client component works (state is hydrated)", "Like (" in like.inner_text() and like.inner_text().strip() != "♥ Like", like.inner_text())

    page.evaluate("window.__marker = 'same-document'")
    before = page.locator('[data-testid="reviews"] li').count()
    page.fill('input[name="author"]', "e2e")
    page.fill('textarea[name="text"]', "added through a server action")
    page.click('button[type="submit"]')
    page.wait_for_function(
        "n => document.querySelectorAll('[data-testid=reviews] li').length > n", arg=before, timeout=30000)
    check("server action adds a review", page.locator('[data-testid="reviews"] li').count() == before + 1, f"{before}->{before + 1}")
    check("server action did not reload the document (RSC payload merged in place)", page.evaluate("window.__marker") == "same-document")

    page.goto(base + "/about", wait_until="networkidle")
    check("/about renders", page.locator('[data-testid="about"]').count() == 1)
    check("no console/page errors", not errors, "; ".join(errors)[:300])
    browser.close()

fails = [r for r in results if not r["pass"]]
print("E2E_JSON " + json.dumps({"results": results}))
sys.exit(1 if fails else 0)
