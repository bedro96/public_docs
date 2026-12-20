"""Browser checks for rr-lab (React Router framework mode on Vite 8). Usage: python browser.py <base-url>
Prints one `BROWSER_JSON {...}` line: [{check, pass, detail}]."""
import json
import os
import sys
from playwright.sync_api import sync_playwright

base = sys.argv[1].rstrip("/")
out = []


def check(name, ok, detail=""):
    out.append({"check": name, "pass": bool(ok), "detail": str(detail)})
    print(("PASS" if ok else "FAIL") + f" browser: {name} {detail}", flush=True)


errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"))
    ctx = browser.new_context()
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" and "favicon" not in m.text and "favicon" not in (m.location.get("url") or "") else None)
    reqs = []
    page.on("request", lambda r: reqs.append(r.url))

    # hooks lab: every Next navigation hook has a React Router counterpart
    page.goto(base + "/lab/1?q=first", wait_until="networkidle")
    t = lambda tid: page.locator(f'[data-testid="{tid}"]').inner_text()
    check("useLocation().pathname / useParams().id / useSearchParams().get", (t("pathname"), t("param-id"), t("q")) == ("/lab/1", "1", "first"), (t("pathname"), t("param-id"), t("q")))
    page.wait_for_selector('[data-testid="widget"]', timeout=5000)
    check("React.lazy + Suspense widget renders after mount (next/dynamic ssr:false)", True)
    page.click('[data-testid="push"]')
    page.wait_for_function("document.querySelector('[data-testid=param-id]').textContent === '2' && document.querySelector('[data-testid=q]').textContent === 'pushed'")
    check("useNavigate(): push /lab/2?q=pushed updates param + query", (t("param-id"), t("q")) == ("2", "pushed"), (page.url, t("param-id"), t("q")))
    page.click('[data-testid="setq"]')
    page.wait_for_function("document.querySelector('[data-testid=q]').textContent === 'set'")
    check("setSearchParams({q}) updates URL without reload", t("q") == "set", page.url)
    page.click('[data-testid="refresh"]')
    page.wait_for_timeout(300)
    check("useRevalidator().revalidate() (router.refresh) runs without error", t("param-id") == "2")
    page.click('[data-testid="replace"]')
    page.wait_for_function("location.pathname === '/about'")
    check("navigate('/about', {replace:true})", True, page.url)
    check("<img src> from static import is a hashed asset URL, not /_next/image", "/assets/shelf-" in page.locator('[data-testid="about-img"]').get_attribute("src"), page.locator('[data-testid="about-img"]').get_attribute("src"))

    # book page: like button, env inlining, action + automatic revalidation without full reload
    page.goto(base + "/books/2", wait_until="networkidle")
    label = page.locator('[data-testid="like-button"]').get_attribute("aria-label")
    check("import.meta.env.VITE_APP_NAME inlined in client component", "Bookshelf-RR8" in label, label)
    page.click('[data-testid="like-button"]')
    check("client state works (like button)", "Like (1)" in page.locator('[data-testid="like-button"]').inner_text())
    marker = page.evaluate("window.__marker = 'same-document'; 1")
    before = int(t("review-count"))
    page.fill('input[name="author"]', "tester")
    page.fill('textarea[name="text"]', "migrated review")
    page.click('[data-testid="review-submit"]')
    page.wait_for_selector('[data-testid="review-status"]', timeout=5000)
    page.wait_for_function(f"document.querySelector('[data-testid=review-count]').textContent === '{before + 1}'")
    check("action + automatic loader revalidation: list updates, same document (no full reload)", page.evaluate("window.__marker") == "same-document" and int(t("review-count")) == before + 1, f"{before}->{t('review-count')}")

    # code splitting: histogram chunk only after click
    page.goto(base + "/", wait_until="networkidle")
    n0 = len([u for u in reqs if "histogram" in u])
    page.click('[data-testid="histogram-button"]')
    page.wait_for_selector('[data-testid="histogram"]', timeout=5000)
    n1 = len([u for u in reqs if "histogram" in u])
    check("dynamic import(): histogram chunk requested only after click", n0 == 0 and n1 >= 1, f"before={n0} after={n1}")

    check("no console/page errors during the happy path", not errors, errors[:3])
    errors.clear()

    # a missing book: document request answers 404 (the browser logs that resource error itself)
    resp = page.goto(base + "/books/999", wait_until="networkidle")
    check("/books/999: HTTP 404 + ErrorBoundary UI", resp.status == 404 and "Not found" in page.locator('[data-testid="error-status"]').inner_text(), resp.status)

    # login flow
    page.goto(base + "/admin", wait_until="networkidle")
    check("/admin without cookie lands on /login", page.url.endswith("/login"), page.url)
    page.fill('input[name="user"]', "kim")
    page.click('[data-testid="login-submit"]')
    page.wait_for_url("**/admin")
    ck = [c for c in ctx.cookies() if c["name"] == "session"]
    check("login action sets HttpOnly cookie and redirects to /admin", bool(ck) and ck[0]["httpOnly"] and page.locator('[data-testid="admin-welcome"]').count() == 1, ck[0]["httpOnly"] if ck else "no cookie")
    check("no unexpected console errors after login (the 404 resource log is expected)", all("404" in e for e in errors), errors[:3])
    browser.close()

print("BROWSER_JSON " + json.dumps(out))
sys.exit(1 if any(not r["pass"] for r in out) else 0)
