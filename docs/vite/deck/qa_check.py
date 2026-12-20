#!/usr/bin/env python3
"""Static QA for the deck (python-pptx). Usage: python qa_check.py out/a.pptx [more.pptx]

Errors (exit 1):
  * body text < 12pt   (footer / source / page-number boxes at y > 6.55in may be 10pt)
  * code line > 78 chars in a Consolas run
  * content slide without Microsoft logo (4 squares top-right), without notes, or without a picture
  * a title (24pt) that is estimated to need two lines
Warnings (exit 0):
  * estimated text overflow of a text box (heuristic: Korean glyph = 1.0 em, latin = 0.55 em, line spacing 1.2)
  * more than 2 consecutive slides without any code/table/chart (monotony hint)
"""
import math
import sys

from pptx import Presentation
from pptx.util import Emu

IN = 914400


def est_lines(par_text: str, size_pt: float, width_pt: float, mono: bool) -> int:
    w = 0.0
    lines = 1
    for ch in par_text:
        cw = size_pt * (0.55 if (mono or ord(ch) < 0x2E80) else 1.0)
        if w + cw > width_pt:
            lines += 1
            w = 0.0
        w += cw
    return lines


def check(path: str) -> tuple[int, int]:
    prs = Presentation(path)
    errs = warns = 0
    plain = 0
    for idx, slide in enumerate(prs.slides, 1):
        is_full = any(sh.shape_type == 13 and sh.width >= prs.slide_width * 0.95 for sh in slide.shapes)
        has_structure = False
        has_logo = False
        has_pic = False
        labels = []
        for sh in slide.shapes:
            if sh.shape_type == 13 and sh.width < prs.slide_width * 0.95:
                has_pic = True
            if sh.shape_type == 19 or getattr(sh, "has_chart", False) and sh.has_chart:
                has_structure = True
            if sh.shape_type == 1 and abs(sh.left / IN - 11.5) < 0.05 and sh.top / IN < 0.5:
                has_logo = True
            if sh.name.startswith("ImgLabel"):
                labels.append(sh)
            if not sh.has_text_frame or not sh.text_frame.text.strip():
                continue
            y_in = sh.top / IN
            footer = y_in > 6.55
            tf = sh.text_frame
            width_pt = max(sh.width / IN * 72 - 20, 10)
            total_lines_h = 0.0
            mono_box = False
            for p in tf.paragraphs:
                runs = [r for r in p.runs if r.text.strip()]
                if not runs:
                    continue
                size = max((r.font.size.pt if r.font.size else 18) for r in runs)
                fonts = {r.font.name for r in runs}
                mono = "Consolas" in fonts
                mono_box = mono_box or mono
                text = "".join(r.text for r in p.runs)
                if mono:
                    has_structure = True
                    if len(text) > 78:
                        print(f"  ERR  slide {idx}: code line {len(text)} chars: {text[:60]}...")
                        errs += 1
                is_label = sh.name.startswith("ImgLabel")
                if is_label:
                    if size < 10:
                        print(f"  ERR  slide {idx}: label {size}pt < 10pt: {text[:30]}")
                        errs += 1
                elif size < 12 and not footer and not (sh.top / IN < 0.5 and "Microsoft" in text):
                    print(f"  ERR  slide {idx}: {size}pt text: {text[:50]}")
                    errs += 1
                n = est_lines(text, size, width_pt, mono)
                if size >= 24 and n > 1 and y_in < 0.9:
                    print(f"  ERR  slide {idx}: title likely wraps ({n} lines): {text}")
                    errs += 1
                ls = 1.0 if mono else 1.2
                total_lines_h += n * size * 1.2 * ls / 72
            if total_lines_h > sh.height / IN * 1.08 and total_lines_h > 0.5 and not footer:
                print(f"  warn slide {idx}: text may overflow ({total_lines_h:.2f}in > {sh.height / IN:.2f}in): {tf.text[:40]!r}")
                warns += 1
        if not is_full:
            if not has_logo:
                print(f"  ERR  slide {idx}: Microsoft logo missing at top-right")
                errs += 1
            if not has_pic:
                print(f"  ERR  slide {idx}: no infographic panel")
                errs += 1
        if not is_full:
            pics = [sh for sh in slide.shapes if sh.shape_type == 13 and sh.width < prs.slide_width * 0.95]
            if pics and not labels:
                print(f"  ERR  slide {idx}: panel has no ImgLabel text boxes")
                errs += 1
            for a in range(len(labels)):
                la = labels[a]
                if pics:
                    pn = pics[0]
                    if la.left < pn.left - 9525 or la.top < pn.top - 9525 or la.left + la.width > pn.left + pn.width + 9525 or la.top + la.height > pn.top + pn.height + 9525:
                        print(f"  ERR  slide {idx}: label outside panel: {la.text_frame.text[:20]!r}")
                        errs += 1
                for b in range(a + 1, len(labels)):
                    lb = labels[b]
                    if la.left < lb.left + lb.width and lb.left < la.left + la.width and la.top < lb.top + lb.height and lb.top < la.top + la.height:
                        print(f"  ERR  slide {idx}: labels overlap: {la.text_frame.text[:15]!r} / {lb.text_frame.text[:15]!r}")
                        errs += 1
        if not (slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip()):
            print(f"  ERR  slide {idx}: no speaker notes")
            errs += 1
        plain = 0 if has_structure else plain + 1
        if plain > 2:
            print(f"  warn slide {idx}: {plain} consecutive slides without code/table/chart")
            warns += 1
    print(f"{path}: slides={len(prs.slides)} errors={errs} warnings={warns}")
    return errs, warns


if __name__ == "__main__":
    total = 0
    for f in sys.argv[1:]:
        e, _ = check(f)
        total += e
    sys.exit(1 if total else 0)
