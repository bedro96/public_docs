#!/usr/bin/env python3
"""Build assets/ChalkPen-subset.woff2 (or .woff) — a small subset of NanumPenScript for the chalk headings.

Usage (from docs/vite/lecture):
    python3 assets/subset_font.py --text "빌드가 모은 글자들"        # build.mjs calls it like this when a glyph is missing
    python3 assets/subset_font.py --text-file chars.txt

Needs fontTools (pip install fonttools); WOFF2 output additionally needs brotli, otherwise WOFF (zlib) is written.
Source font: ../../linear-function/assets/NanumPenScript-Regular.ttf (SIL OFL 1.1, see OFL-NanumPenScript.txt).
OFL: the subset is a Modified Version, so its family name is changed (the Reserved Font Name "Nanum" is not reused);
copyright and license records stay in the font's name table.
"""
import argparse
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2] / "linear-function" / "assets" / "NanumPenScript-Regular.ttf"
FAMILY = "ChalkPen Subset"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--text-file")
    args = ap.parse_args()
    text = args.text
    if args.text_file:
        text += Path(args.text_file).read_text(encoding="utf-8")
    chars = sorted(set(text) | {chr(c) for c in range(0x20, 0x7F)})
    if not SOURCE.exists():
        sys.exit(f"source font not found: {SOURCE}")

    try:
        import brotli  # noqa: F401
        flavor, ext = "woff2", "woff2"
    except ImportError:
        flavor, ext = "woff", "woff"

    font = TTFont(SOURCE)
    cmap = font.getBestCmap()
    absent = [c for c in chars if ord(c) not in cmap and not c.isspace()]

    opts = subset.Options()
    opts.flavor = flavor
    opts.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
    opts.name_IDs = list(range(0, 15))
    opts.notdef_outline = True
    opts.hinting = False
    opts.desubroutinize = True
    sub = subset.Subsetter(options=opts)
    sub.populate(text="".join(chars))
    sub.subset(font)

    for rec in font["name"].names:
        if rec.nameID in (1, 16):
            rec.string = FAMILY
        elif rec.nameID in (4, 18):
            rec.string = FAMILY + " Regular"
        elif rec.nameID == 6:
            rec.string = "ChalkPenSubset-Regular"
        elif rec.nameID == 3:
            rec.string = "ChalkPenSubset-Regular;subset"
        elif rec.nameID == 17:
            rec.string = "Regular"

    out = HERE / f"ChalkPen-subset.{ext}"
    font.flavor = flavor
    font.save(out)
    for other in ("woff2", "woff"):
        if other != ext:
            (HERE / f"ChalkPen-subset.{other}").unlink(missing_ok=True)
    (HERE / "ChalkPen-subset.chars.txt").write_text("".join(chars), encoding="utf-8")
    print(f"{out.name}: {out.stat().st_size / 1024:.0f} KiB, {len(chars)} characters requested"
          + (f", not in the font: {''.join(absent)}" if absent else ""))


if __name__ == "__main__":
    main()
