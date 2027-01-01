#!/usr/bin/env python3
"""Checks the internal slide links of a built deck (no dependencies beyond the stdlib).

  python3 check-links.py deck.pptx [--show N]

For every slide it reads ppt/slides/_rels/slideN.xml.rels and the <a:hlinkClick> elements of slideN.xml, and verifies:
  1. every hlinkClick with action ppaction://hlinksldjump has a relationship that points to an existing slide;
  2. a link whose tooltip starts with a hanja ("巽 손 손") lands on the slide that holds that char's CARD
     (the card's 44 pt glyph tile) - this covers the part chips, inline hanja in the text and the index entries;
  3. no card links to its own char, and no hyperlink relationship is left unused.
Exit code 1 when anything is wrong.
"""
import re
import sys
import zipfile
from collections import Counter

HAN = re.compile(r"[\u2e80-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]")
REL = re.compile(r'<Relationship\b[^>]*>')
ATTR = re.compile(r'([\w:]+)="([^"]*)"')
CLICK = re.compile(r'<a:hlinkClick\b([^>]*?)/?>')


def attrs(s):
    return dict(ATTR.findall(s))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show = int(sys.argv[sys.argv.index("--show") + 1]) if "--show" in sys.argv else 0
    if not args:
        sys.exit(__doc__)
    z = zipfile.ZipFile(args[0])
    names = set(z.namelist())
    nslides = len([n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)])

    # card slide of every char = the slide with a 44 pt glyph tile whose text is that char
    # (the how-to page shows a sample card too; it is a "사용법" page, not a card page, so it does not count)
    card_of, own = {}, {}
    xml = {}
    for i in range(1, nslides + 1):
        x = z.read(f"ppt/slides/slide{i}.xml").decode("utf8")
        xml[i] = x
        if "이 책의 사용법" in x:
            continue
        for m in re.finditer(r'<a:rPr[^>]*\bsz="4400"[^>]*>.*?<a:t>([^<])</a:t>', x, re.S):
            ch = m.group(1)
            card_of.setdefault(ch, i)
            own.setdefault(i, set()).add(ch)

    problems, kinds, unresolved = [], Counter(), Counter()
    samples = []
    for i in range(1, nslides + 1):
        rels = {}
        rp = f"ppt/slides/_rels/slide{i}.xml.rels"
        if rp in names:
            for m in REL.finditer(z.read(rp).decode("utf8")):
                a = attrs(m.group(0))
                rels[a["Id"]] = a
        used = set()
        for m in CLICK.finditer(xml[i]):
            a = attrs(m.group(1))
            rid = a.get("r:id", "")
            if a.get("action") != "ppaction://hlinksldjump":
                continue
            rel = rels.get(rid)
            used.add(rid)
            if rel is None:
                problems.append(f"slide {i}: hlinkClick {rid} has no relationship")
                continue
            t = re.fullmatch(r"slide(\d+)\.xml", rel.get("Target", ""))
            if not t or int(t.group(1)) < 1 or int(t.group(1)) > nslides:
                problems.append(f"slide {i}: link {rid} targets {rel.get('Target')} (no such slide)")
                continue
            tgt = int(t.group(1))
            tip = a.get("tooltip", "")
            ch = tip[:1]
            if HAN.match(ch) and tip[1:2] == " ":
                kinds["char link"] += 1
                if card_of.get(ch) != tgt:
                    problems.append(f"slide {i}: link '{tip}' goes to slide {tgt}, but {ch}'s card is slide {card_of.get(ch)}")
                # a page can hold the tail of one card and the start of the next, so only single-card pages can self-link
                if own.get(i, set()) == {ch}:
                    problems.append(f"slide {i}: card of {ch} links to itself")
                if len(samples) < show:
                    samples.append(f"slide {i}: '{tip}' -> slide {tgt}")
            else:
                kinds["other slide link"] += 1
        for rid, rel in rels.items():
            if rel.get("Type", "").endswith("/hyperlink") and rid not in used:
                problems.append(f"slide {i}: unused hyperlink relationship {rid}")
    print(f"{nslides} slides, {len(card_of)} cards, links: {dict(kinds)}")
    for s in samples:
        print("  " + s)
    if problems:
        print(f"{len(problems)} PROBLEM(S):")
        for p in problems[:40]:
            print("  " + p)
        sys.exit(1)
    print("OK: every char link lands on that char's card")


if __name__ == "__main__":
    main()
