#!/usr/bin/env python3
"""Generate and post-process the deck images with MAI-Image-2.6-Flash.

* Reads ``prompts/*.json`` ({name: {"kind": "cover"|"panel", "prompt": "..."}}).
* Generates sequentially (the deployment is throttled), skips files that already exist
  (resumable) and honours ``retry-after-ms`` through the skill's own client.
* ``panel``  -> 768x1143 portrait (the panel ratio), centre-cropped by at most a pixel and given
  rounded corners (pptxgenjs ``cover`` sizing is unreliable, so we crop with Pillow).
* ``cover``  -> 2048x1152 full-bleed 16:9, saved as JPEG for a small deck.

Usage: python gen_images.py [name ...] [--force] [--recrop]
  --force   regenerate through the API even if the files exist
  --recrop  rebuild the final PNG/JPG from the saved raw images only (no API calls), e.g. after changing the crop
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

# The skill lives under ~/.agents/skills (system-wide) or ~/.copilot/skills depending on the host.
for cand in (Path.home() / ".agents/skills/mai-image-2-6-flash/examples",
             Path.home() / ".copilot/skills/mai-image-2-6-flash/examples"):
    if cand.exists():
        sys.path.insert(0, str(cand))
        break
from mai_image import MAIImageClient  # noqa: E402

HERE = Path(__file__).resolve().parent
RAW = HERE / "images" / "raw"
OUT = HERE / "images"

# Panel geometry on the slide (inches) - must match lib.js (PW, PH).
PANEL_W_IN, PANEL_H_IN = 4.1, 6.1
PANEL_RATIO = PANEL_W_IN / PANEL_H_IN
CORNER_PX = 28
# Generate directly at the panel ratio (4.1 : 6.1). The model's limits are min 768 px per side and max 2,359,296
# pixels in total, so 768x1143 is valid. An earlier 768x1344 (9:16-ish) render had to be centre-cropped by ~15 %
# of its height, which cut icons at the top and bottom edges on about a third of the slides.
PANEL_GEN_SIZE = (768, round(768 / PANEL_RATIO))

# The repo rule says "if a label is required the image should have a blank box and the real word comes
# from a pptx text box". We therefore forbid ANY text inside the panels and leave blank rounded boxes;
# lib.js panelLabels() then draws the captions as real text boxes over those boxes (labels option of base()).
STYLE = (
    "Clean modern flat vector infographic poster in portrait orientation, drawn like a software-architecture blueprint "
    "on cool lavender-white paper (#F5F4FA). Deep-ink (#15132B) thin outlines and rounded boxes with connector arrows. "
    "Vite violet (#646CFF) fills for Vite, the browser and client-side code, slate dark grey (#4A5262) for Next.js and "
    "server-side frameworks, amber-yellow (#F5B400) for lightning/speed/measured numbers or caution, green (#2E9E6B) for "
    "compatible/verified/pass, terracotta orange (#D97757) for risk, breaking change or failure, light grey-blue (#5B6684) for "
    "neutral items. "
    "Every box is a LARGE BLANK rounded rectangle (wide enough to hold a short two-line caption that will be added later "
    "as a real text box, so leave the lower or central part of each box EMPTY, with only a small pictogram icon in a "
    "corner of the box such as a lightning bolt, folder, file, gear, plug, browser window, server, cube, package, "
    "arrow-loop or magnifier) and absolutely NO letters, NO words, NO numbers, NO captions anywhere. "
    "Boxes are clearly separated, evenly sized and aligned on a simple grid, with a clear top-to-bottom flow and arrows. "
    "Keep a clear empty margin of about 10% on ALL four sides: no icon, box or arrow may touch or be cut by the canvas "
    "edge, every pictogram must be fully visible. "
    "No photographs, no people, no watermark, no logo. The diagram must literally depict this: "
)


def crop_panel(src: Path, dst: Path) -> None:
    img = Image.open(src).convert("RGB")
    w, h = img.size
    new_h = round(w / PANEL_RATIO)
    if new_h <= h:  # centre-crop height
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))
    else:  # panel is taller than the source ratio: crop width instead
        new_w = round(h * PANEL_RATIO)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    img = img.convert("RGBA")
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, img.width - 1, img.height - 1), radius=CORNER_PX, fill=255)
    img.putalpha(mask)
    # The artwork is flat vector-style colour, so a 256-colour palette (with the rounded-corner alpha kept) is
    # visually identical but ~15x smaller (~1.1 MB -> ~70 KB per panel). Without it 65 panels made a 70 MB deck,
    # above the 50 MB size at which GitHub starts warning about pushed files.
    img.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(dst, "PNG", optimize=True)


def main() -> int:
    force = "--force" in sys.argv
    recrop = "--recrop" in sys.argv
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")]
    prompts: dict = {}
    for pf in sorted((HERE / "prompts").glob("*.json")):
        prompts.update(json.loads(pf.read_text(encoding="utf-8")))
    RAW.mkdir(parents=True, exist_ok=True)
    client = MAIImageClient()
    failures = []
    for name, spec in prompts.items():
        if wanted and name not in wanted:
            continue
        raw = RAW / f"{name}.png"
        final = OUT / (f"{name}.jpg" if spec["kind"] == "cover" else f"{name}.png")
        if recrop and raw.exists():  # re-process existing raw images only (no API call)
            if spec["kind"] == "cover":
                Image.open(raw).convert("RGB").save(final, "JPEG", quality=88, optimize=True)
            else:
                crop_panel(raw, final)
            print(f"recrop {name}", flush=True)
            continue
        if raw.exists() and final.exists() and not force:
            print(f"skip  {name} (exists)", flush=True)
            continue
        if not raw.exists() or force:
            w, h = (2048, 1152) if spec["kind"] == "cover" else PANEL_GEN_SIZE
            prompt = spec["prompt"] if spec["kind"] == "cover" else STYLE + spec["prompt"]
            t0 = time.time()
            try:
                client.generate_to_file(prompt, raw, width=w, height=h)
            except Exception as exc:  # report, keep going: the run is resumable
                failures.append((name, type(exc).__name__))
                print(f"FAIL  {name}: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
                continue
            print(f"ok    {name} ({time.time() - t0:.0f}s)", flush=True)
        if spec["kind"] == "cover":
            Image.open(raw).convert("RGB").save(final, "JPEG", quality=88, optimize=True)
        else:
            crop_panel(raw, final)
    if failures:
        print("FAILED:", failures)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
