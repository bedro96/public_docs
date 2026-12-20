#!/usr/bin/env python3
"""Create layout-only placeholder panels for every prompt name that has no real image yet.
Placeholders go to images_ph/ (never to images/), so real MAI images always win (see lib.js imgPath)."""
import json, glob
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE / "images_ph"
OUT.mkdir(exist_ok=True)
W, H = int(4.1 * 200), int(6.1 * 200)
for f in sorted(glob.glob(str(HERE / "prompts" / "*.json"))):
    for name, spec in json.loads(Path(f).read_text(encoding="utf-8")).items():
        if spec.get("kind") != "panel" or (HERE / "images" / f"{name}.png").exists():
            continue
        im = Image.new("RGB", (W, H), "#E6E4F2")
        d = ImageDraw.Draw(im)
        d.rectangle((6, 6, W - 7, H - 7), outline="#15132B", width=4)
        d.text((40, H // 2 - 10), f"PLACEHOLDER  {name}", fill="#15132B")
        im.save(OUT / f"{name}.png")
print("ok")
