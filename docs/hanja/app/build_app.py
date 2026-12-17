#!/usr/bin/env python3
"""Build hanja-radicals.html: one offline file (data, pictures and subset fonts inside).

Run from docs/hanja/app with a Python that has Pillow, fontTools and brotli:
    ~/.venvs/hanja-app/bin/python build_app.py            # writes ../hanja-radicals.html
    ~/.venvs/hanja-app/bin/python build_app.py --check    # validate data only

Why one file: every other lesson in docs/ is a single HTML that opens from disk or from Pages
without a network, so this reader is too. Pictures become WebP data URIs (the 36 MB of 1536x768
JPEGs shrink to a few MB), and the font is a subset of Noto Serif CJK KR cut to the glyphs the app
actually draws, so the embedded font stays small.
"""
import argparse
import base64
import glob
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image
from fontTools import subset
from fontTools.ttLib import TTCollection, TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # docs/hanja
OUT = ROOT / "hanja-radicals.html"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
KR_INDEX = 1  # "Noto Serif CJK KR" inside the .ttc


def load_data():
    tax = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf-8"))
    base = {b["no"]: b for b in json.loads((ROOT / "data/radicals_base.json").read_text(encoding="utf-8"))}
    edu = json.loads((ROOT / "data/edu1800.json").read_text(encoding="utf-8"))
    content = {}
    for f in sorted(glob.glob(str(ROOT / "data/content/*.json"))):
        for rec in json.loads(Path(f).read_text(encoding="utf-8")):
            content[rec["no"]] = rec
    return tax, base, edu, content


# U+24514 (a rare CJK Ext-B component, "엉킨 실") is in no font that ships with phones or in the embedded
# subset, so it would show as a box. The sentence reads fine without it, so the app drops the parenthesis.
MISSING_GLYPH = "(\U00024514)"


def clean(text):
    return text.replace(MISSING_GLYPH, "")


def compose(tax, base, edu, content):
    groups, order = [], []
    for g in tax["groups"]:
        children = []
        for c in g["children"]:
            children.append({"id": c["id"], "name": c["name"], "nos": list(c["nos"])})
            order.extend(c["nos"])
        groups.append({"id": g["id"], "name": g["name"], "sub": g["sub"], "color": g["color"], "children": children})
    if sorted(order) != list(range(1, 215)):
        sys.exit(f"taxonomy does not cover 1..214 exactly once: {len(order)} entries")
    r = {}
    for no in order:
        if no not in content:
            sys.exit(f"missing content for radical {no}")
        c, b = content[no], base[no]
        r[str(no)] = {
            "n": no, "c": c["char"], "s": b["strokes"], "d": b.get("stroke_count_drawn") or b["strokes"],
            "lv": b["level"], "hun": c["hun_eum"], "names": c["names"], "u": c["usage"], "un": c.get("usage_note", ""),
            "f": c["formation"], "o": clean(c["origin"]),
            "v": [{"form": v["form"], "name": v["name"], "where": v["where"], "example": v.get("example", "")} for v in c.get("variants", [])],
            "fam": [{"c": f["char"], "h": f["hun_eum"], "w": clean(f["why"]), "lv": edu.get(f["char"], "none")} for f in c["family"]],
            "words": [{"word": w["word"], "reading": w["reading"], "meaning": w["meaning"]} for w in c["words"]],
            "tips": [clean(t) for t in c["tips"]],
            "conf": [{"c": x["char"], "d": x["diff"]} for x in c.get("confusable", [])],
            "exp": clean(c["expand"]),
        }
    return {"groups": groups, "order": order, "r": r}


def webp_uri(path, width=None, quality=72, lossless=False):
    im = Image.open(path).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=4, lossless=lossless)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_assets(data):
    img = ROOT / "images"
    assets = {"cover": webp_uri(img / "cover.jpg", 600, 66)}
    for g in data["groups"]:
        assets["g" + g["id"]] = webp_uri(img / f"div_{g['id']}.jpg", 600, 62)
    strokes_idx = json.loads((img / "strokes/index.json").read_text(encoding="utf-8"))
    for no_s, rec in data["r"].items():
        no = int(no_s)
        scene = img / f"scene_r{no:03d}.jpg"
        if scene.exists():
            assets["s" + no_s] = webp_uri(scene, 800, 62)
        fn = strokes_idx.get(rec["c"])
        if fn:
            assets["k" + no_s] = webp_uri(img / "strokes" / fn, None, 84)
    return assets


def used_chars(*texts):
    chars = set()
    for t in texts:
        chars.update(t)
    chars.update(chr(c) for c in range(0x20, 0x7F))
    chars.update("·…—–→←↑↓●★◀▶「」『』“”‘’①②③④⑤⑥⑦⑧⑨ ")
    return sorted(c for c in chars if c not in "\n\r\t\u00a0" and ord(c) >= 0x20)


def make_font(ttc, text_chars, bold):
    tt = TTCollection(ttc).fonts[KR_INDEX]
    cmap = tt.getBestCmap()
    keep = [c for c in text_chars if ord(c) in cmap]
    missing = [c for c in text_chars if ord(c) not in cmap and ord(c) > 0x2FF]
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "locl", "vert", "vrt2", "ccmp"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    opts.notdef_outline = True
    opts.hinting = False
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(keep))
    sub.subset(tt)
    buf = io.BytesIO()
    tt.flavor = "woff2"
    tt.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii"), missing, len(buf.getvalue())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    tax, base, edu, content = load_data()
    data = compose(tax, base, edu, content)
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    print(f"radicals {len(data['r'])}, text {len(data_json):,} chars")
    if "\U00024514" in data_json:
        sys.exit("U+24514 still present in the data; it has no glyph in any shipped font")
    if args.check:
        return

    assets = build_assets(data)
    assets_json = json.dumps(assets, separators=(",", ":"))
    print(f"pictures {len(assets)}, {len(assets_json) / 1e6:.1f} MB as data URIs")

    css = (HERE / "app.css").read_text(encoding="utf-8")
    js = (HERE / "app.js").read_text(encoding="utf-8")
    template = (HERE / "template.html").read_text(encoding="utf-8")
    chars = used_chars(data_json, css, js, template)
    reg, miss, n1 = make_font(FONT_REG, chars, False)
    bold, _, n2 = make_font(FONT_BOLD, chars, True)
    print(f"font glyphs {len(chars)} -> regular {n1 / 1e3:.0f} KB, bold {n2 / 1e3:.0f} KB; missing in font: {''.join(miss) or 'none'}")
    fonts = (
        "/* Noto Serif CJK KR (SIL Open Font License 1.1), subset to the glyphs this app draws */\n"
        f"@font-face{{font-family:HanjaSerif;font-weight:400;font-display:swap;src:url(data:font/woff2;base64,{reg}) format('woff2')}}\n"
        f"@font-face{{font-family:HanjaSerif;font-weight:700 900;font-display:swap;src:url(data:font/woff2;base64,{bold}) format('woff2')}}"
    )

    script_hash = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
    csp = ("default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; "
           f"script-src 'sha256-{script_hash}'; base-uri 'none'; form-action 'none'")

    def safe(s):  # keep JSON inside <script> from ending the element
        return s.replace("</", "<\\/")

    html = (template.replace("__CSP__", csp).replace("/*__FONTS__*/", fonts).replace("/*__CSS__*/", css)
            .replace("__DATA__", safe(data_json)).replace("__ASSETS__", safe(assets_json)).replace("/*__SCRIPT__*/", js))
    for bad in ("http://", "https://", "innerHTML", "eval(", "fetch("):
        # the SVG namespace URI in app.js is the only allowed http:// (createElementNS, not a request)
        body = html.replace("http://www.w3.org/2000/svg", "")
        if bad in body:
            sys.exit(f"forbidden token in output: {bad}")
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
