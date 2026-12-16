#!/usr/bin/env python3
"""Generate every picture of the book with MAI-Image-2.6-Flash (resumable, strictly sequential).

Images
  cover / ending            768x1344 portrait, full bleed (centre-cropped to 9:16)
  div_A .. div_F            768x1344 portrait, one per level-1 group (divider pages)
  scene_r<no>               1536x768 (2:1) literal illustration of a pictographic radical, from the `scene`
                            field of data/content/*.json

Rules (see the repo rule "labels belong in native text boxes"):
  * NO text/letters/hanja may appear inside a picture - the style prefix forbids them.
  * Existing raw files are skipped, so an interrupted/429-throttled run can simply be restarted.
  * The client honours the 429 `retry-after-ms` header (skill: mai-image-2-6-flash).

usage: python3 tools/gen_images.py [--only fixed|scenes] [--force] [--limit N]
"""
from __future__ import annotations

import json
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
PORTRAIT = (768, 1344)
SCENE = (1536, 768)

NO_TEXT = ("Absolutely no text, no letters, no numbers, no calligraphy, no seals, no watermark, no logo anywhere in the picture. ")

SCENE_STYLE = (
    "Refined East Asian picture-book illustration, soft watercolor with delicate dark-ink outlines on warm cream paper "
    "(#FBF6EA), muted natural palette with a single vermilion (#C8372D) accent, one clear literal subject in the centre, "
    "generous calm empty margin on all four sides so nothing touches the edge. " + NO_TEXT + "The picture must literally show: ")

COVER_STYLE = (
    "Cinematic vertical poster, dark indigo night sky and layered misty mountains in sumi-e ink-wash style, "
    "a huge soft vermilion sun/moon disc, subtle gold highlights, calm dark area in the upper third and lower third "
    "kept low-detail so white title text will be readable. " + NO_TEXT)

DIVIDER_STYLE = (
    "Elegant vertical poster in sumi-e ink-wash with a single strong colour accent ({color}), large simple central motif, "
    "very calm dark background in the upper and lower thirds for white text overlay. " + NO_TEXT + "Motif: ")

COLOR_WORD = {"rose": "crimson rose", "teal": "deep teal", "amber": "warm amber", "green": "fresh leaf green",
              "blue": "indigo blue", "violet": "plum violet", "slate": "slate grey-blue"}

FIXED = {
    "cover": ("A lone climber ascending stone steps toward a giant glowing vermilion sun above a sea of clouds, "
              "with abstract brush strokes of ink swirling like water and mountains.", "cover"),
    "ending": ("Vertical poster: a peaceful sunrise over layered ink-wash mountains and a calm river with a small wooden "
               "boat, a bridge in the distance, warm gold and vermilion light, sense of arrival and accomplishment.", "cover"),
}

DIV_MOTIF = {
    "A": "a human figure standing in a graceful pose with open hands, surrounded by soft flowing brush strokes",
    "B": "mountains, flowing river, clouds and rain under a sun, in layered ink wash",
    "C": "a tiger, a crane, a fish and a butterfly arranged in a harmonious circle",
    "D": "a bamboo grove, a pine branch, a rice plant and a wine jar with steam rising",
    "E": "a traditional house gate, a bow and arrow, a woven cloth and a bronze ritual vessel",
    "F": "five coloured paint swirls and a set of abstract brush dots, lines and counting rods",
}


def cover_crop(src: Path, dst: Path, ratio: float) -> None:
    img = Image.open(src).convert("RGB")
    w, h = img.size
    if w / h > ratio:
        nw = round(h * ratio)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = round(w / ratio)
        img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    img.save(dst, "JPEG", quality=86, optimize=True)


def jobs(only: str | None):
    tax = json.loads((ROOT / "data" / "taxonomy.json").read_text(encoding="utf8"))
    colors = {g["id"]: COLOR_WORD.get(g["color"], g["color"]) for g in tax["groups"]}
    if only in (None, "fixed"):
        for name, (prompt, _) in FIXED.items():
            yield name, (COVER_STYLE + prompt), PORTRAIT, 9 / 16
        for gid, motif in DIV_MOTIF.items():
            yield f"div_{gid}", DIVIDER_STYLE.format(color=colors.get(gid, "vermilion")) + motif, PORTRAIT, 9 / 16
    if only in (None, "scenes"):
        for p in sorted((ROOT / "data" / "content").glob("*.json")):
            for rec in json.loads(p.read_text(encoding="utf8")):
                if rec.get("scene"):
                    yield f"scene_r{rec['no']:03d}", SCENE_STYLE + rec["scene"], SCENE, 2.0


def main() -> int:
    args = sys.argv[1:]
    force = "--force" in args
    only = args[args.index("--only") + 1] if "--only" in args else None
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else 10 ** 9
    RAW.mkdir(parents=True, exist_ok=True)
    client = MAIImageClient()
    done = fails = 0
    for name, prompt, size, ratio in jobs(only):
        raw, final = RAW / f"{name}.png", OUT / f"{name}.jpg"
        if raw.exists() and not force:
            if not final.exists():
                cover_crop(raw, final, ratio)
            print(f"skip {name}", flush=True)
            continue
        if done >= limit:
            break
        t0 = time.time()
        try:
            client.generate_to_file(prompt, raw, width=size[0], height=size[1])
            cover_crop(raw, final, ratio)
            done += 1
            print(f"ok   {name} ({time.time() - t0:.0f}s)", flush=True)
        except Exception as exc:  # keep going; the run is resumable
            fails += 1
            print(f"FAIL {name}: {type(exc).__name__}: {str(exc)[:160]}", flush=True)
    print(f"generated={done} failed={fails}", flush=True)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
