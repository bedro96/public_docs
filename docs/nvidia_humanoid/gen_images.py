"""Generate the slide images with MAI-Image-2.6-Flash (sequential, resumable).

Cover/ending: 2048x1152 landscape. Content slides: 768x1344 portrait, then
center-cropped with PIL to the exact right-panel ratio (pptxgenjs `cover`
sizing is unreliable). Existing files are skipped so a rerun resumes.
Labels are NOT drawn by the model; each infographic has blank boxes and the
real words are pptx text boxes (see build.js / labels.json).
"""

import sys
import time
from pathlib import Path

from PIL import Image

SKILL = Path.home() / ".agents/skills/mai-image-2-6-flash/examples"
sys.path.insert(0, str(SKILL))
from mai_image import MAIImageClient  # noqa: E402

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "images"
RAW = OUT / "raw"

# Right panel on the slide, in inches (w, h); portrait source is cropped to this ratio.
PANEL_W, PANEL_H = 4.9, 5.9
# Portrait source close to the panel ratio (a 768x1344 source put the diagram outside the
# center crop on the first try, cutting boxes off), so ask for the panel ratio directly.
SRC_W, SRC_H = 1024, 1232

STYLE = (
    "Flat vector infographic poster, dark charcoal background (#11161B), lime green (#76B900) "
    "and white thin line icons and arrows, clean modern minimal look, generous margins, "
    "The WHOLE diagram must fit completely inside the frame with at least 8 percent empty margin on every side (top and bottom too), nothing cut off. ABSOLUTELY NO text, no letters, "
    "no numbers, no logos, no watermarks. Where a label would go draw an EMPTY blank rounded "
    "rectangle with a thin lime outline (nothing written inside). "
)

CONTENT = {
    "s02": "Vertical flow chart: five equal-size empty blank rounded rectangles stacked top to bottom, "
    "joined by downward arrows. Each box has a small icon at its left edge: (1) VR headset and hand, "
    "(2) copy and multiply layers, (3) neural network chip, (4) robot inside a simulation cube grid, "
    "(5) a humanoid robot silhouette. The last box glows lime green.",
    "s03": "Equipment overview: four equal empty blank rounded cards arranged in a 2 by 2 grid, thin lines "
    "linking them to a small central hub dot. Card icons: top-left a desktop workstation with a graphics "
    "card, top-right a server rack with a cloud, bottom-left a small compact computer module chip next to "
    "a humanoid robot, bottom-right a VR headset with a glove.",
    "s04": "Data sources funnel: three empty blank rounded rectangles side by side at the top, each with an "
    "icon (a person wearing a VR headset teleoperating a robot arm, a video camera with a play button, "
    "a 3D cube grid simulation), three arrows converge downward into one large empty blank rounded "
    "rectangle at the bottom with a database cylinder icon.",
    "s05": "Data augmentation pipeline: four empty blank rounded rectangles stacked vertically joined by "
    "downward arrows. Icons left of each: (1) a single small trajectory curve, (2) one curve fanning out "
    "into many curves, (3) a photo with sparkles for visual enhancement, (4) a folder-database cylinder.",
    "s06": "Two training paths: at the top one wide empty blank rounded rectangle, from it two arrows branch "
    "left and right into two empty blank rounded rectangles side by side (left icon: robot in a parallel "
    "grid of many small simulation cubes; right icon: a camera eye plus a language speech bubble), then "
    "both arrows merge downward into one wide empty blank rounded rectangle at the bottom with a "
    "humanoid robot icon.",
    "s07": "Software platform stack: five empty blank wide rounded rectangular layers stacked vertically like "
    "a layered architecture diagram, each with a small icon at the left (simulation cube, physics "
    "atom, video clip, brain network, chip). The bottom layer is widest, a thin vertical arrow runs up "
    "along the right edge.",
    "s08": "Deployment chain: four empty blank rounded rectangles stacked vertically with downward arrows: "
    "(1) a trained model file icon, (2) an optimization gear icon, (3) a compact computer module chip "
    "icon, (4) a humanoid robot with camera sensors, plus a curved feedback arrow from the robot back "
    "up to the chip box on the right side.",
    "s09": "Getting started staircase: four empty blank rounded rectangles forming ascending steps from "
    "bottom-left to top-right, a small flag on the top step, each step with a small icon "
    "(download arrow, robot walking, brain with data, chip), thin lime glowing line behind.",
    # --- v2: Isaac Sim / Isaac Lab detail and sim-to-real slides ---
    "a1": "Vertical pipeline: four equal-size empty blank rounded rectangles stacked top to bottom joined by downward arrows. Icons at the left edge of each: (1) a robot model file with a small gear, (2) a 3D cube grid with an atom, (3) a camera and a lidar sensor, (4) a database cylinder with a small node graph. The last box glows lime green.",
    "a2": "Layered platform diagram: at the bottom one wide empty blank rounded rectangle with a 3D cube grid and a camera icon (base simulator); above it a slightly narrower empty blank rounded rectangle with a neural network brain icon (learning framework); an upward arrow from it to a small empty blank rounded rectangle at the top with a humanoid robot icon; a thin vertical arrow along the right edge pointing up.",
    "a3": "Reinforcement learning loop: at the top one empty blank rounded rectangle with a brain icon (policy); on the left an empty blank rounded rectangle with an eye and sensor icon (observation); on the right an empty blank rounded rectangle with a joint-arrow icon (action); in the centre-bottom a larger empty blank rounded rectangle with a humanoid robot icon (environment); at the very bottom a small empty blank rounded rectangle with a star icon (reward). Curved arrows connect them in a closed loop.",
    "a4": "Parallel training: at the top one wide empty blank rounded rectangle containing a 4 by 4 grid of tiny identical humanoid robot silhouettes; a downward arrow into an empty blank rounded rectangle with a stack of data cards icon; a downward arrow into an empty blank rounded rectangle with a neural network icon; a curved arrow from the last box back up along the right side to the top grid.",
    "a5": "Learning resources: four equal empty blank rounded rectangles in a 2 by 2 grid, each with a large icon: a video play button, a playlist stack with a play triangle, an open document page with code brackets, a graduation cap. Thin lime lines connect the four to a small central dot.",
    "a6": "Reality gap: at the top an empty blank rounded rectangle with a 3D cube grid and a robot (simulation); in the middle five small equal empty blank rounded rectangles stacked vertically joined by dashed lime arrows (the gap categories) with tiny icons (atom, eye, motor, box, code brackets); at the bottom an empty blank rounded rectangle with a real humanoid robot in a lab (reality). A wavy dashed line between top and bottom.",
    "a7": "Two-lane diagram: on the left a lane header empty blank rounded rectangle with a ruler icon, below it two empty blank rounded rectangles with a gear icon and a measurement chart icon; on the right a lane header empty blank rounded rectangle with a dice icon, below it two empty blank rounded rectangles with a shuffle icon and a shield icon; both lanes merge by arrows into one wide empty blank rounded rectangle at the bottom containing a humanoid robot and a check mark.",
}

BACKGROUND = {
    "cover": "Cinematic wide 16:9 landscape: a sleek futuristic humanoid robot standing on the right side "
    "of a dark high-tech robotics lab, glowing lime green holographic grid floor, faint neural "
    "network lines in the air, dramatic rim lighting. The left half is very dark, calm and empty "
    "for title text. No text, no logos, no letters.",
    "ending": "Cinematic wide 16:9 landscape: a futuristic humanoid robot hand gently reaching toward a "
    "glowing lime green light orb, dark moody lab, soft particles, very dark calm empty area "
    "in the center and left for a closing message. No text, no logos, no letters.",
}


def crop_to_panel(src: Path, dst: Path) -> None:
    img = Image.open(src).convert("RGB")
    w, h = img.size
    target = PANEL_W / PANEL_H
    new_h = round(w / target)
    if new_h <= h:  # crop top/bottom around the center
        top = (h - new_h) // 2
        img = img.crop((0, top, w, top + new_h))
    else:
        new_w = round(h * target)
        left = (w - new_w) // 2
        img = img.crop((left, 0, left + new_w, h))
    img.save(dst, optimize=True)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    RAW.mkdir(exist_ok=True)
    client = MAIImageClient()
    jobs = [(k, v, 2048, 1152, OUT / f"{k}.png") for k, v in BACKGROUND.items()]
    jobs += [(k, STYLE + v, SRC_W, SRC_H, RAW / f"{k}.png") for k, v in CONTENT.items()]
    for key, prompt, w, h, path in jobs:
        if path.exists() and path.stat().st_size > 20_000:
            print("skip", key)
        else:
            print("generate", key, flush=True)
            client.generate_to_file(prompt, str(path), width=w, height=h)
            time.sleep(2)
        if key in CONTENT:
            crop_to_panel(path, OUT / f"{key}.png")
    print("done")


if __name__ == "__main__":
    main()
