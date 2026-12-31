#!/usr/bin/env python3
"""Build sangyong-hanja.html: one offline file (data, cover picture and subset fonts inside).

Run from anywhere with a Python that has Pillow, fontTools and brotli:
    python3 app/build_app.py            # writes ../sangyong-hanja.html

The data is validated first, and the picture/font helpers are the ones the radicals reader uses
(../../hanja/app/build_app.py), so both books embed assets the same way.
"""
import base64
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # docs/sangyong-hanja
OUT = ROOT / "sangyong-hanja.html"
sys.path.insert(0, str(ROOT.parent / "hanja" / "app"))
sys.path.insert(1, str(ROOT / "tools"))

from build_app import FONT_BOLD, FONT_REG, make_font, used_chars, webp_uri  # noqa: E402
import validate_content  # noqa: E402

LEVEL = {"mid": "중학교 기초한자", "high": "고등학교 기초한자", "none": "교육용 1800자 밖"}


def compose():
    tax = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf-8"))
    facts = json.loads((ROOT / "data/facts.json").read_text(encoding="utf-8"))["chars"]
    content = {b["id"]: b for f in sorted((ROOT / "data/content").glob("*.json"))
               for b in json.loads(f.read_text(encoding="utf-8"))}
    themes = []
    for t in tax["themes"]:
        bundles = []
        for b in t["bundles"]:
            rec = content[b["id"]]
            chars = []
            for c in rec["chars"]:
                fact = facts[c["char"]]
                radical = f"{fact['radical']['char']}({fact['radical']['hun_eum']})"
                chars.append({**c, "radical": radical, "strokes": fact["strokes"], "level": LEVEL[fact["level"]]})
            bundles.append({"id": b["id"], "name": b["name"], "intro": rec["intro"], "headline": rec["headline"], "chars": chars})
        themes.append({**{k: t[k] for k in ("id", "name", "sub", "color")}, "bundles": bundles})
    return {"themes": themes}


def main():
    if validate_content.main([]):
        sys.exit("content does not validate")
    data = compose()
    data["cover"] = webp_uri(ROOT / "images/cover.jpg", 900, 70)

    css = (HERE / "app.css").read_text(encoding="utf-8")
    js = (HERE / "app.js").read_text(encoding="utf-8")
    template = (HERE / "template.html").read_text(encoding="utf-8")
    text = json.dumps({"themes": data["themes"]}, ensure_ascii=False, separators=(",", ":"))
    chars = used_chars(text, css, js, template)
    reg, missing, n1 = make_font(FONT_REG, chars, False)
    bold, _, n2 = make_font(FONT_BOLD, chars, True)
    if missing:
        sys.exit(f"glyphs missing from the font: {''.join(missing)}")
    print(f"font: regular {n1 / 1e3:.0f} KB, bold {n2 / 1e3:.0f} KB")
    fonts = (
        "/* Noto Serif CJK KR (SIL Open Font License 1.1), subset to the glyphs this app draws */\n"
        f"@font-face{{font-family:HanjaSerif;font-weight:400;font-display:swap;src:url(data:font/woff2;base64,{reg}) format('woff2')}}\n"
        f"@font-face{{font-family:HanjaSerif;font-weight:700 900;font-display:swap;src:url(data:font/woff2;base64,{bold}) format('woff2')}}"
    )
    script_hash = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
    csp = ("default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; "
           f"script-src 'sha256-{script_hash}'; base-uri 'none'; form-action 'none'")
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    html = (template.replace("__CSP__", csp).replace("/*__FONTS__*/", fonts).replace("/*__CSS__*/", css)
            .replace("__DATA__", data_json).replace("/*__SCRIPT__*/", js))
    for bad in ("http://", "https://", "innerHTML", "eval(", "fetch("):
        if bad in html:
            sys.exit(f"forbidden token in output: {bad}")
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
