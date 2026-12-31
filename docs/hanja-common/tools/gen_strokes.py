#!/usr/bin/env python3
"""Render stroke-order strips (필순) for every character in data/taxonomy.json.

Data: makemeahanzi graphics.txt (strokes in the order they are written; 1024-unit em box, y axis up, baseline at y=900).
Output: images/strokes/<U+HEX>.png - RGBA strip, one cell per stroke (cumulative: written strokes grey, current stroke vermilion),
        a last cell shows the finished character. No dependencies other than Pillow.

usage: python3 tools/gen_strokes.py [--force]
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
# the raw stroke file is large, so it is shared with the radical book instead of being copied
RAW = ROOT.parent / "hanja" / "data" / "raw" / "graphics.txt"
OUT = ROOT / "images" / "strokes"
CELL = 200            # px per cell (final PNG is scaled down by pptx; high-res keeps phone zoom crisp)
COLS = 10             # max cells per row; small cells keep a whole character page on one portrait slide
SS = 3                # supersampling for smooth outlines
INK = (31, 26, 23, 255)
DONE = (140, 128, 118, 255)
CUR = (200, 55, 45, 255)
GUIDE = (205, 190, 170, 255)
CELL_BG = (255, 253, 247, 255)
EDGE = (222, 208, 186, 255)

NUM_FONT = None
for cand in ("/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"):
    if Path(cand).exists():
        NUM_FONT = cand
        break


def flatten(path: str, scale: float):
    """SVG path (M L Q C Z only) -> list of polygons [(x, y)...] in image px (y flipped)."""
    toks = re.findall(r"[MLQCZ]|-?\d+(?:\.\d+)?", path)
    polys, cur, i, pos = [], [], 0, (0.0, 0.0)

    def pt(x, y):
        return (float(x) * scale, (900.0 - float(y)) * scale)

    while i < len(toks):
        t = toks[i]
        if t == "M":
            if cur:
                polys.append(cur)
            pos = (float(toks[i + 1]), float(toks[i + 2]))
            cur = [pt(*pos)]
            i += 3
        elif t == "L":
            pos = (float(toks[i + 1]), float(toks[i + 2]))
            cur.append(pt(*pos))
            i += 3
        elif t == "Q":
            x1, y1, x2, y2 = (float(v) for v in toks[i + 1:i + 5])
            x0, y0 = pos
            for k in range(1, 13):
                u = k / 12
                x = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * x1 + u * u * x2
                y = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * y1 + u * u * y2
                cur.append(pt(x, y))
            pos = (x2, y2)
            i += 5
        elif t == "C":
            x1, y1, x2, y2, x3, y3 = (float(v) for v in toks[i + 1:i + 7])
            x0, y0 = pos
            for k in range(1, 13):
                u = k / 12
                a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
                cur.append(pt(a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
            pos = (x3, y3)
            i += 7
        elif t == "Z":
            i += 1
        else:
            i += 1
    if cur:
        polys.append(cur)
    return polys


def draw_cell(strokes, upto, final):
    """One cell: strokes[:upto] written; the last of them highlighted unless `final`."""
    px = CELL * SS
    s = px / 1024.0
    img = Image.new("RGBA", (px, px), CELL_BG)
    d = ImageDraw.Draw(img)
    # centre cross guide (dashed)
    for k in range(0, px, 22 * SS):
        d.line([(k, px // 2), (k + 11 * SS, px // 2)], fill=GUIDE, width=SS)
        d.line([(px // 2, k), (px // 2, k + 11 * SS)], fill=GUIDE, width=SS)
    for n in range(upto):
        col = INK if final else (CUR if n == upto - 1 else DONE)
        for poly in flatten(strokes[n], s):
            d.polygon(poly, fill=col)
    img = img.resize((CELL, CELL), Image.LANCZOS)
    d2 = ImageDraw.Draw(img)
    d2.rectangle([0, 0, CELL - 1, CELL - 1], outline=EDGE, width=2)
    if NUM_FONT and not final:
        f = ImageFont.truetype(NUM_FONT, 34)
        d2.text((10, 6), str(upto), font=f, fill=CUR)
    return img


def render(ch, entry, force):
    out = OUT / f"U{ord(ch):04X}.png"
    if out.exists() and not force:
        return out
    strokes = entry["strokes"]
    n = len(strokes)
    cells = [draw_cell(strokes, k, False) for k in range(1, n + 1)]
    if n > 1:
        cells.append(draw_cell(strokes, n, True))
    cols = min(COLS, len(cells))
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * CELL, rows * CELL), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        sheet.paste(c, ((i % cols) * CELL, (i // cols) * CELL))
    # The strips use only a few flat colours, so a 64-colour palette keeps them sharp at a fraction of the size.
    sheet.quantize(colors=64, method=Image.Quantize.FASTOCTREE).save(out, optimize=True)
    return out


# Fallback glyphs for the stroke data only.
# Why: makemeahanzi indexes these four characters under a different Unicode code point than the Korean
# standard form used in this book, so a direct lookup finds nothing and the page would have no 필순 strip.
# Trigger: the book's character is absent from graphics.txt and has an entry here.
# Effect: the strip is drawn from the variant's strokes (same character, minor glyph-shape differences)
# but is still saved under the book character's code point. Every text on the page keeps the Korean form.
VARIANT = {"擧": "舉", "査": "查", "汚": "污", "敎": "教"}


def wanted_chars():
    tax = json.loads((ROOT / "data" / "taxonomy.json").read_text(encoding="utf8"))
    return [c for g in tax["groups"] for s in g["children"] for c in s["chars"]]


def main():
    force = "--force" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    g = {}
    for ln in RAW.read_text(encoding="utf8").splitlines():
        d = json.loads(ln)
        g[d["character"]] = d
    made = missing = 0
    miss = []
    for ch in wanted_chars():
        entry = g.get(ch) or g.get(VARIANT.get(ch, ""))
        if entry:
            render(ch, entry, force)
            made += 1
        else:
            missing += 1
            miss.append(ch)
    print(f"strips: {made}, no stroke data: {missing} {''.join(miss)}")
    index = {ch: f"U{ord(ch):04X}.png" for ch in wanted_chars() if ch not in miss}
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf8")


if __name__ == "__main__":
    main()
