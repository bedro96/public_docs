"""Browser end-to-end check for every Bookshelf implementation (Vite and Next.js).

Usage: python e2e.py <base-url> [--name label]
Contract (data-testid values every Bookshelf app exposes):
  app-name, book-row (12 on "/"), book-title, like, reviews, review-form
  (inputs author/rating/text + submit), login (button on /login), admin-title,
  admin guard cookie: bookshelf_session=demo.
Prints PASS/FAIL per check, a final JSON line, exit code 1 on any FAIL.
"""
import json
import os
import re
import sys
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
results = []


def check(name, ok, detail=""):
    results.append({"check": name, "pass": bool(ok), "detail": detail})
    print(("PASS" if ok else "FAIL") + f" browser: {name}" + (f" ({detail})" if detail else ""), flush=True)


errors = []
# Optional regex of console errors to ignore (e.g. React Router's aborted "/__manifest" fetch when the test navigates mid-flight).
ignore = re.compile(os.environ["E2E_IGNORE_CONSOLE"]) if os.environ.get("E2E_IGNORE_CONSOLE") else None


def on_console(m):
    if m.type != "error" or "favicon" in (m.location.get("url") or "") or "favicon" in m.text:
        return
    if ignore and ignore.search(m.text):
        return
    errors.append(f"console.{m.type}: {m.text}")


with sync_playwright() as p:
    browser = None
    for kwargs in ({"executable_path": os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")}, {}):
        try:
            browser = p.chromium.launch(**kwargs)
            break
        except Exception as exc:  # bundled chromium revision may not match this playwright build
            launch_err = exc
    if browser is None:
        raise launch_err
    ctx = browser.new_context()
    page = ctx.new_page()
    # Cold dev servers (first transform of every module) are slow on a loaded machine.
    page.set_default_navigation_timeout(int(os.environ.get("E2E_NAV_TIMEOUT_MS", "90000")))
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", on_console)

    page.goto(base + "/", wait_until="networkidle")
    page.wait_for_selector('[data-testid="book-row"]', timeout=30000)
    check("home lists 12 books", page.locator('[data-testid="book-row"]').count() == 12,
          f"count={page.locator('[data-testid=book-row]').count()}")
    check("app name rendered", len(page.locator('[data-testid="app-name"]').inner_text().strip()) > 0,
          page.locator('[data-testid="app-name"]').inner_text().strip())

    page.locator('[data-testid="book-row"] a').first.click()
    page.wait_for_selector('[data-testid="book-title"]', timeout=30000)
    check("detail route /books/:id", "/books/" in page.url and page.locator('[data-testid="book-title"]').inner_text() != "",
          page.url.replace(base, ""))

    like = page.locator('[data-testid="like"]')
    # Clicks before hydration are lost (SSR HTML has no handlers yet); retry until the first click registers.
    for _ in range(40):
        like.click()
        page.wait_for_timeout(250)
        if "(0)" not in like.inner_text():
            break
    like.click()
    page.wait_for_timeout(100)
    check("client widget works (like x2)", "(2)" in like.inner_text(), like.inner_text())

    before = page.locator('[data-testid="reviews"] li').count()
    form = page.locator('[data-testid="review-form"]')
    form.locator('[name="author"]').fill("e2e-bot")
    form.locator('[name="text"]').fill("added by e2e.py")
    form.locator('button[type="submit"]').click()
    page.wait_for_function(
        "n => document.querySelectorAll('[data-testid=reviews] li').length > n", arg=before, timeout=30000)
    check("mutation: review appears in list", "added by e2e.py" in page.locator('[data-testid="reviews"]').inner_text(),
          f"{before}->{page.locator('[data-testid=reviews] li').count()}")

    page.goto(base + "/about", wait_until="networkidle")
    check("/about renders", page.locator("h2").first.inner_text().lower().startswith("about"))

    page.goto(base + "/admin", wait_until="networkidle")
    check("/admin without cookie redirects to /login", page.url.endswith("/login"), page.url.replace(base, ""))
    page.locator('[data-testid="login"]').click()
    page.wait_for_selector('[data-testid="admin-title"]', timeout=30000)
    check("login -> /admin accessible", page.url.endswith("/admin"), page.url.replace(base, ""))
    cookies = {c["name"]: c["value"] for c in ctx.cookies()}
    check("guard cookie set", cookies.get("bookshelf_session") == "demo")

    check("no console/page errors", not errors, "; ".join(errors)[:300])
    browser.close()

failed = [r for r in results if not r["pass"]]
print("E2E_JSON " + json.dumps({"base": base, "total": len(results), "failed": len(failed), "results": results}))
sys.exit(1 if failed else 0)
