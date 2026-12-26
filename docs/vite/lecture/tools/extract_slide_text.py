#!/usr/bin/env python3
"""Dump every slide of a pptx to content/slide_text/NN.md plus content/outline.json.

Usage: python3 tools/extract_slide_text.py <deck.pptx> [--skip 89-104]

Used so narration writers see exactly the text that is on each v2 slide
(title, subtitle, labels, tables, code and speaker notes) without opening PowerPoint.
"""
import argparse
import json
import re
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parent.parent


def shape_lines(shape):
    out = []
    if shape.has_text_frame and shape.text_frame.text.strip():
        out.append(("text", shape.text_frame.text.strip()))
    if getattr(shape, "has_table", False) and shape.has_table:
        rows = []
        for row in shape.table.rows:
            rows.append(" | ".join(c.text.replace("\n", " / ").strip() for c in row.cells))
        out.append(("table", "\n".join(rows)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--skip", default="", help="inclusive 1-based range to drop, e.g. 89-104")
    args = ap.parse_args()
    skip = set()
    if args.skip:
        a, b = (int(x) for x in args.skip.split("-"))
        skip = set(range(a, b + 1))
    prs = Presentation(args.pptx)
    out_dir = ROOT / "content" / "slide_text"
    out_dir.mkdir(parents=True, exist_ok=True)
    outline = []
    n = 0
    for idx, slide in enumerate(prs.slides, 1):
        if idx in skip:
            continue
        n += 1
        texts = []
        tables = []
        footer = ""
        for sh in slide.shapes:
            for kind, val in shape_lines(sh):
                if kind == "table":
                    tables.append(val)
                else:
                    texts.append(val)
        title = texts[0].split("\n")[0] if texts else ""
        subtitle = texts[1].split("\n")[0] if len(texts) > 1 else ""
        for t in texts:
            m = re.match(r"Microsoft Korea STU\s+·\s+(.+)", t)
            if m:
                footer = m.group(1).strip()
        notes = slide.notes_slide.notes_text_frame.text.strip() if slide.has_notes_slide else ""
        md = [f"# Slide {n:02d} (v1 slide {idx})", f"- title: {title}", f"- subtitle: {subtitle}", f"- section: {footer or '(cover/closing)'}", "", "## Visible text (in shape order)"]
        for t in texts[2:]:
            md.append("- " + t.replace("\n", " / "))
        for i, t in enumerate(tables, 1):
            md += ["", f"## Table {i}", t]
        md += ["", "## Speaker notes (author's original)", notes or "(none)"]
        (out_dir / f"{n:02d}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        outline.append({"n": n, "v1": idx, "title": title, "subtitle": subtitle, "section": footer})
    (ROOT / "content" / "outline.json").write_text(json.dumps(outline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {n} slide dumps")


if __name__ == "__main__":
    main()
