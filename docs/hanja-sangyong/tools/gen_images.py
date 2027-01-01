#!/usr/bin/env python3
"""Generate the 12 pictures of "상용 한자 박살내기" with MAI-Image-2.6-Flash (resumable, strictly sequential).

  cover / ending     full-bleed portrait background (title / closing overlay)
  div_*              ten desk dividers, one strong theme colour per desk

Raw 768x1344 PNGs go to images/raw/ (git-ignored); final 720x1280 JPEGs (<=250 KB) go to images/.
Existing raw files are skipped, so an interrupted or 429-throttled run can simply be restarted.
The client honours the 429 `retry-after-ms` header (skill: mai-image-2-6-flash).

usage: ~/.venvs/hanja-app/bin/python tools/gen_images.py [--only name[,name]] [--force] [--limit N] [--retries N]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from PIL import Image

for cand in (Path.home() / ".agents/skills/mai-image-2-6-flash/examples",
             Path.home() / ".copilot/skills/mai-image-2-6-flash/examples"):
    if cand.exists():
        sys.path.insert(0, str(cand))
        break
from mai_image import MAIImageClient  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "images" / "raw"
OUT = ROOT / "images"
GEN_SIZE = (768, 1344)
FINAL_SIZE = (720, 1280)
MAX_BYTES = 250 * 1024

STYLE = ("modern editorial illustration, soft gouache and ink wash, flat shapes, rich but harmonious colour, "
         "no text, no letters, no logos. ")
NO_TEXT = ("Absolutely no text, no letters, no numbers, no characters, no calligraphy, no signs, no seals, "
           "no watermark, no logo anywhere in the picture. ")

COVER_STYLE = (STYLE + "Cinematic vertical poster, dark-toned, calm and quiet mood. " + NO_TEXT +
               "The top third is calm, dark and nearly empty (low detail) so a white title can be overlaid. Scene: ")

DIVIDER_STYLE = (STYLE + "Clean modern editorial infographic-style vertical illustration, one large clear central motif, "
                 "one strong theme colour ({color}) with neutral cream and deep-navy support, "
                 "a calm, low-detail dark area in the lower third for a title overlay. " + NO_TEXT + "Motif: ")

# name -> (prompt, theme colour or None)
JOBS: dict[str, tuple[str, str | None]] = {
    "cover": (COVER_STYLE +
              "a morning newspaper spread open on a wooden desk, its columns shown only as abstract grey blocks and "
              "bold abstract ink brush strokes (no readable print), warm window light from the side, a steaming cup of "
              "tea, deep indigo and vermilion accents.", None),
    "ending": (COVER_STYLE.replace("The top third is calm, dark and nearly empty (low detail) so a white title can be overlaid.",
                                   "The upper third and the lower third are calm, dark and low-detail so white text can be overlaid.") +
               "a quiet evening reading nook, a folded newspaper (abstract grey blocks, no readable print) and a warm "
               "lamp on a small table, a window showing distant ink-wash mountains at dusk, deep indigo and vermilion accents.", None),
    "div_pol": ("a grand assembly hall and government building with columns and a wide staircase at dawn, "
                "small silhouetted officials walking up the steps, a gentle sunrise glow behind it.", "deep navy blue"),
    "div_eco": ("a bustling harbor with tall container cranes and stacked containers, a rising bar-chart shaped city "
                "skyline, a few large gold coins in the foreground.", "emerald green and gold"),
    "div_soc": ("a pair of balance scales of justice in the foreground, a stone courthouse with columns behind it, "
                "a city street at dusk with street lamps.", "deep crimson red"),
    "div_int": ("a large globe with small silhouettes of two people shaking hands, rows of plain solid-colour flags "
                "(simple colour blocks, no emblems, no symbols) on poles, a harbor with ships.", "teal and sky blue"),
    "div_cul": ("a traditional Korean hanok school building with a tiled roof, a stack of books, a calligraphy brush "
                "and an ink stone, a glowing paper lantern.", "plum violet"),
    "div_sci": ("a telescope pointing at the sky, leaves whose veins look like circuit-board lines, "
                "a white wind turbine on green rolling hills.", "fresh leaf green"),
    "div_med": ("a calm bright clinic scene with a stethoscope, bundles of medicinal herbs, "
                "and a large heart-shaped leaf.", "soft turquoise"),
    "div_liv": ("a warm Korean family dining table with bowls of rice and soup, a family in colourful hanbok standing "
                "in a traditional courtyard, warm lamp light.", "warm amber orange"),
    "div_num": ("a brass compass, a classic hourglass and a wooden ruler arranged among abstract geometric shapes "
                "(circles, triangles, arcs) with absolutely no numerals and no markings that look like writing.", "golden yellow"),
    "div_act": ("a stylised human figure walking, another running, another sitting reading a book, "
                "with emotions shown as soft drifting colour clouds around them.", "vermilion coral"),
}


def finalize(src: Path, dst: Path) -> int:
    """Center-crop to 9:16, resize to 720x1280, save JPEG <=250 KB. Returns byte size."""
    img = Image.open(src).convert("RGB")
    w, h = img.size
    ratio = FINAL_SIZE[0] / FINAL_SIZE[1]
    if w / h > ratio:
        nw = round(h * ratio)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = round(w / ratio)
        img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    img = img.resize(FINAL_SIZE, Image.LANCZOS)
    for q in (82, 78, 74, 70, 65, 60):
        img.save(dst, "JPEG", quality=q, optimize=True, progressive=True)
        if dst.stat().st_size <= MAX_BYTES:
            break
    return dst.stat().st_size


def main() -> int:
    args = sys.argv[1:]
    force = "--force" in args
    only = set(args[args.index("--only") + 1].split(",")) if "--only" in args else None
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else 10 ** 9
    retries = int(args[args.index("--retries") + 1]) if "--retries" in args else 3
    RAW.mkdir(parents=True, exist_ok=True)
    client = MAIImageClient()
    done = fails = 0
    for name, (prompt, color) in JOBS.items():
        if only and name not in only:
            continue
        if color:
            prompt = DIVIDER_STYLE.format(color=color) + prompt
        raw, final = RAW / f"{name}.png", OUT / f"{name}.jpg"
        if raw.exists() and not force:
            if not final.exists():
                finalize(raw, final)
            print(f"skip {name}", flush=True)
            continue
        if done >= limit:
            break
        t0 = time.time()
        for attempt in range(1, retries + 1):
            try:
                client.generate_to_file(prompt, raw, width=GEN_SIZE[0], height=GEN_SIZE[1])
                size = finalize(raw, final)
                done += 1
                print(f"ok   {name} ({time.time() - t0:.0f}s, {size / 1024:.0f} KB, attempt {attempt})", flush=True)
                break
            except Exception as exc:  # keep going; the run is resumable
                print(f"RETRY {name} attempt {attempt}/{retries}: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
                if attempt == retries:
                    fails += 1
                    print(f"FAIL {name}", flush=True)
                else:
                    time.sleep(15 * attempt)
    print(f"generated={done} failed={fails}", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
