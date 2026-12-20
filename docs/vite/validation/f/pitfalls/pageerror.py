"""Print page errors / console errors of one page load. Usage: python pageerror.py <url>"""
import json, os, sys
from playwright.sync_api import sync_playwright

errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"))
    pg = b.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)[:160]))
    pg.on("console", lambda m: errs.append(m.text[:160]) if m.type == "error" and "favicon" not in m.text else None)
    pg.goto(sys.argv[1], wait_until="networkidle")
    color = pg.evaluate("(() => { const e = document.querySelector('.box'); return e ? getComputedStyle(e).color : null })()")
    b.close()
print("PAGE_JSON " + json.dumps({"errors": errs, "color": color}))
