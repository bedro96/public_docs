#!/usr/bin/env python3
"""Render a .pptx to 1920x1080 WebP slide images + 320x180 thumbnails + manifest.json (soffice -> pdftoppm -> Pillow).

Usage: python3 render_slides.py deck.pptx OUT_DIR [--work WORK_DIR] [--quality 85]
  OUT_DIR   receives NN.webp, thumbs/NN.webp and manifest.json   (e.g. ../lecture/slides)
  WORK_DIR  scratch for the PDF and PNGs (default deck/out/render, git-ignored)
Needs soffice, pdftoppm (poppler) and Pillow. Fonts: Malgun Gothic falls back to NanumGothic.
"""
import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("pptx")
ap.add_argument("out")
ap.add_argument("--work", default=str(Path(__file__).resolve().parent.parent / "out" / "render"))
ap.add_argument("--quality", type=int, default=85)
a = ap.parse_args()

pptx, out, work = Path(a.pptx).resolve(), Path(a.out), Path(a.work)
(out / "thumbs").mkdir(parents=True, exist_ok=True)
work.mkdir(parents=True, exist_ok=True)

subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(work), str(pptx)], check=True, capture_output=True)
pdf = work / (pptx.stem + ".pdf")
for old in work.glob("s-*.png"):
    old.unlink()
subprocess.run(["pdftoppm", "-r", "144", "-png", str(pdf), str(work / "s")], check=True)  # 13.333in x 144 dpi = 1920 px

pngs = sorted(work.glob("s-*.png"))
files = []
for i, png in enumerate(pngs, 1):
    name = f"{i:02d}.webp"
    full = Image.open(png).convert("RGB").resize((1920, 1080), Image.LANCZOS)  # pdftoppm rounds to 1921 px
    full.save(out / name, "WEBP", quality=a.quality, method=6)
    full.resize((320, 180), Image.LANCZOS).save(out / "thumbs" / name, "WEBP", quality=80, method=6)
    files.append(name)
(out / "manifest.json").write_text(json.dumps({"count": len(files), "width": 1920, "height": 1080, "files": files}, indent=1) + "\n")
print(f"{len(files)} slides -> {out} ({sum((out / f).stat().st_size for f in files) / 1e6:.1f} MB + thumbs)")
