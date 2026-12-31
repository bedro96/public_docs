#!/usr/bin/env python3
"""Build hanja-common.html: one offline file (data, pictures and subset fonts inside).

Run from docs/hanja-common/app with a Python that has Pillow, fontTools and brotli:
    python3 build_app.py            # writes ../hanja-common.html
    python3 build_app.py --check    # validate data only

Why one file: every other lesson in docs/ is a single HTML that opens from disk or from Pages
without a network, so this reader is too. The font is a subset of Noto Serif CJK KR cut to the
glyphs the app actually draws, so the embedded font stays small.
"""
import argparse
import base64
import glob
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image
from fontTools import subset
from fontTools.ttLib import TTCollection, TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # docs/hanja-common
OUT = ROOT / "hanja-common.html"
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
KR_INDEX = 1  # "Noto Serif CJK KR" inside the .ttc
GLYPH = {"A": "政", "B": "經", "C": "社", "D": "國", "E": "科", "F": "文"}


def load_data():
    tax = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf-8"))
    facts = json.loads((ROOT / "data/facts.json").read_text(encoding="utf-8"))
    content = {}
    for f in sorted(glob.glob(str(ROOT / "data/content/*.json"))):
        for rec in json.loads(Path(f).read_text(encoding="utf-8")):
            content[rec["id"]] = rec
    return tax, facts, content


def compose(tax, facts, content):
    groups, order, r = [], [], {}
    for g in tax["groups"]:
        children = []
        for c in g["children"]:
            if c["id"] not in content:
                sys.exit(f"missing content for bundle {c['id']}")
            bundle = content[c["id"]]
            chars = [x["char"] for x in bundle["chars"]]
            if "".join(chars) != "".join(c["chars"]):
                sys.exit(f"{c['id']}: content characters do not match the taxonomy")
            nos = []
            for x in bundle["chars"]:
                no = len(order) + 1
                nos.append(no)
                order.append(no)
                f = facts[x["char"]]
                rec = {"n": no, "c": x["char"], "hun": f"{x['hun']} {x['eum']}", "eum": x["eum"], "rad": f["radical"],
                       "s": f["strokes"], "lv": f["level"], "f": x["formation"], "p": x["parts"], "o": x["origin"],
                       "w": x["words"], "tip": x["tip"]}
                if x.get("confusable"):
                    rec["conf"] = x["confusable"]
                r[str(no)] = rec
            children.append({"id": c["id"], "name": c["name"], "nos": nos, "hook": bundle["hook"], "news": bundle["news"]})
        groups.append({"id": g["id"], "name": g["name"], "sub": g["sub"], "color": g["color"], "glyph": GLYPH[g["id"]], "children": children})
    if len({x["c"] for x in r.values()}) != len(order):
        sys.exit("a character appears more than once")
    return {"groups": groups, "order": order, "r": r}


def webp_uri(path, width=None, quality=72, lossless=False):
    # Stroke strips leave the unused cells of the last row transparent. A plain RGB conversion would turn
    # them black, so composite over the figure's paper colour (app.css: figure.stroke img) first.
    im = Image.open(path).convert("RGBA")
    im = Image.alpha_composite(Image.new("RGBA", im.size, "#fffdf8"), im).convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=4, lossless=lossless)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build_assets(data):
    img = ROOT / "images"
    assets = {"cover": webp_uri(img / "cover.jpg", 600, 66)}
    strokes_idx = json.loads((img / "strokes/index.json").read_text(encoding="utf-8"))
    for no_s, rec in data["r"].items():
        fn = strokes_idx.get(rec["c"])
        if not fn:
            sys.exit(f"missing stroke strip for {rec['c']}")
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

    tax, facts, content = load_data()
    data = compose(tax, facts, content)
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    print(f"characters {len(data['r'])}, text {len(data_json):,} chars")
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
