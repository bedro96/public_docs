"""Graphviz -> inline SVG that follows the page theme.

`dot -Tsvg` writes literal colours (black strokes, white fills) and ids (node1, edge1 ...) that would collide between diagrams.
We strip all of that and keep only geometry; style.css paints `.diagram .node`, `.edge`, `.cluster` with CSS variables, so the
same SVG is correct in light and dark. No `style` attributes are produced (the page's CSP forbids them).
"""
from __future__ import annotations

import colorsys
import html
import math
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

DOT = shutil.which("dot") or "/usr/bin/dot"
MIN_LABEL_PX = 11  # no diagram label may be rendered smaller than this (CSS px); wider diagrams scroll sideways instead of shrinking
KEEP_ATTRS = {
    "class", "viewBox", "width", "height", "points", "d", "cx", "cy", "rx", "ry", "x", "y", "transform", "text-anchor",
    "font-size", "stroke-dasharray", "stroke-width", "role", "aria-label", "focusable", "preserveAspectRatio",
}
ACCENT_NAMES = {  # Graphviz colour names / hexes that mean "highlight this node" -> accent slot
    "orange": 1, "gold": 1, "yellow": 1, "lightyellow": 1, "khaki": 1, "wheat": 1, "peachpuff": 1, "bisque": 1, "moccasin": 1, "tan": 1,
    "blue": 2, "lightblue": 2, "skyblue": 2, "cyan": 2, "lightcyan": 2, "azure": 2, "aliceblue": 2, "steelblue": 2, "cornflowerblue": 2,
    "green": 3, "lightgreen": 3, "palegreen": 3, "honeydew": 3, "mintcream": 3, "springgreen": 3, "darkseagreen": 3,
    "pink": 4, "lightpink": 4, "red": 4, "salmon": 4, "lightcoral": 4, "mistyrose": 4, "lavender": 4, "plum": 4, "violet": 4, "orchid": 4,
}
NEUTRAL = {"none", "white", "transparent", "black", "gray", "grey", "lightgray", "lightgrey", "whitesmoke", "gainsboro", "#ffffff", "#000000"}


class DotError(Exception):
    def __init__(self, message: str, dot_line: int | None = None):
        super().__init__(message)
        self.dot_line = dot_line


def _fontname() -> str:
    if shutil.which("fc-list"):
        out = subprocess.run(["fc-list", ":lang=ko", "family"], capture_output=True, text=True).stdout
        for cand in ("Noto Sans CJK KR", "NanumBarunGothic", "Nanum Gothic", "NanumGothic"):
            if cand in out:
                return cand
    return "sans-serif"


def run_dot(src: str) -> tuple[str, str]:
    font = _fontname()
    cmd = [
        DOT, "-Tsvg", "-Gbgcolor=transparent", f"-Gfontname={font}", f"-Nfontname={font}", f"-Efontname={font}",
        "-Gfontsize=13", "-Nfontsize=13", "-Efontsize=11", "-Nshape=box", "-Nstyle=rounded", "-Nmargin=0.22,0.12",
        "-Gpad=0.2", "-Gnodesep=0.4", "-Granksep=0.55", "-Earrowsize=0.8",
    ]
    try:
        r = subprocess.run(cmd, input=src, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise DotError("Graphviz `dot` 실행 파일을 찾지 못했습니다 (apt install graphviz)")
    except subprocess.TimeoutExpired:
        raise DotError("dot 가 60초 안에 끝나지 않았습니다")
    if r.returncode != 0 or "<svg" not in r.stdout:
        msg = r.stderr.strip().splitlines()
        m = re.search(r"line (\d+)", r.stderr)
        raise DotError("dot 실패: " + (msg[0] if msg else f"exit {r.returncode}"), int(m.group(1)) if m else None)
    return r.stdout, r.stderr.strip()


def _hue_slot(color: str) -> int:
    m = re.fullmatch(r"#([0-9a-fA-F]{6})", color)
    if not m:
        return 0
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.12:
        return 0
    deg = h * 360
    if deg < 70 or deg >= 345:
        return 1 if deg < 70 and deg >= 10 else 4
    if deg < 165:
        return 3
    if deg < 255:
        return 2
    return 4


def _accent_slot(fill: str | None) -> int:
    if not fill:
        return 0
    f = fill.strip().lower()
    if f in NEUTRAL:
        return 0
    if f in ACCENT_NAMES:
        return ACCENT_NAMES[f]
    return _hue_slot(f)


def to_inline_svg(raw: str, alt: str | None) -> tuple[str, int, int]:
    """Return (svg markup, natural width in px, minimum readable width in px).

    The minimum width is the narrowest the diagram may be drawn before its smallest label drops below MIN_LABEL_PX. It becomes the
    class `dw-<px>` (style.css gets a generated `min-width` rule for it), so on a narrow screen the diagram keeps its text size and the
    surrounding `.diagram-scroll` box scrolls sideways instead of the whole picture being shrunk to illegibility.
    """
    svg = raw[raw.index("<svg"):]
    svg = re.sub(r'\sxmlns(?::\w+)?="[^"]*"', "", svg)
    svg = re.sub(r'\sxlink:\w+="[^"]*"', "", svg)
    root = ET.fromstring(svg)
    pt = lambda v: float(re.sub(r"[^0-9.]", "", v)) * (4 / 3) if v.endswith("pt") else float(re.sub(r"[^0-9.]", "", v))
    width_px = max(1, round(pt(root.get("width", "300pt"))))
    height_px = max(1, round(pt(root.get("height", "100pt"))))
    # label sizes are in viewBox units (Graphviz points); a diagram drawn `vb_w` px wide shows them 1:1
    vb = [float(v) for v in re.findall(r"-?[0-9.]+", root.get("viewBox", ""))]
    vb_w = vb[2] if len(vb) == 4 and vb[2] > 0 else width_px * 0.75
    fonts = [float(f) for el in root.iter("text") for f in re.findall(r"[0-9.]+", el.get("font-size", "")) if float(f) > 0]
    min_font = min(fonts) if fonts else 14.0
    floor_px = max(1, math.ceil(vb_w * MIN_LABEL_PX / min_font))

    labels: list[str] = []
    for parent in list(root.iter()):
        for child in list(parent):
            if child.tag == "title":
                parent.remove(child)
    graph_bg_removed = False
    for el in root.iter():
        if el.tag == "g" and el.get("class") == "node":
            shape = next((c for c in el if c.tag in ("polygon", "ellipse", "path")), None)
            slot = _accent_slot(shape.get("fill") if shape is not None else None)
            if slot:
                el.set("class", f"node a{slot}")
        if el.tag == "text":
            labels.append("".join(el.itertext()).strip())
    # drop the full-page background rectangle Graphviz draws as the first child of g.graph
    for g in root.iter("g"):
        if g.get("class") == "graph":
            first = next(iter(g), None)
            if first is not None and first.tag == "polygon" and not graph_bg_removed:
                g.remove(first)
                graph_bg_removed = True
    for el in root.iter():
        for a in list(el.attrib):
            if a not in KEEP_ATTRS:
                del el.attrib[a]
    label = alt or ("다이어그램: " + ", ".join([t for t in labels if t][:6]) + (" …" if len([t for t in labels if t]) > 6 else ""))
    root.set("role", "img")
    root.set("aria-label", label)
    root.set("focusable", "false")
    root.set("width", str(width_px))
    root.set("height", str(height_px))
    root.set("class", f"dg dw-{floor_px}")
    out = ET.tostring(root, encoding="unicode", short_empty_elements=True)
    out = out.replace("\n", "")
    return out, width_px, floor_px


def figure_html(svg: str, caption: str | None) -> str:
    """The scroll box is focusable and labelled; app.js shows the `scroll-hint` line only while the diagram really overflows."""
    cap = f"<figcaption>{html.escape(caption)}</figcaption>" if caption else ""
    return (
        '<figure class="diagram"><div class="diagram-scroll" role="group" aria-label="다이어그램 (가로 스크롤 가능)" tabindex="0">'
        f'{svg}</div><p class="scroll-hint" aria-hidden="true">↔ 옆으로 스크롤해서 전체 보기</p>{cap}</figure>\n'
    )
