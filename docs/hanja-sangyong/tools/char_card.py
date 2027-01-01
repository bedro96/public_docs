#!/usr/bin/env python3
"""Print fact cards for writers: python tools/char_card.py 選擧政 | --bundle pol-01 | --batch W03

Facts come from data/chars_base.json (Unihan + makemeahanzi). The English `hint` (local only, data/raw/mmh_hints.json)
is a *lead*, not a source to quote: restate in your own Korean words and verify against what you know of 설문해자.
Same-phonetic chars ("음부 가족") are listed so a writer can cross-reference 형성자 siblings within the 1,800.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = json.loads((ROOT / "data" / "chars_base.json").read_text(encoding="utf8"))
HINTS_F = ROOT / "data" / "raw" / "mmh_hints.json"
HINTS = json.loads(HINTS_F.read_text(encoding="utf8")) if HINTS_F.exists() else {}

PHON = defaultdict(list)
for c, r in BASE.items():
    ph = (r.get("mmh") or {}).get("phonetic")
    if ph:
        PHON[ph].append(c)


def card(ch):
    r = BASE[ch]
    m = r.get("mmh") or {}
    lines = [f"■ {ch}  음={'/'.join(r['eum'])}  {'중학' if r['level'] == 'mid' else '고교'}  {r['strokes']}획  "
             f"부수={r.get('radical', '?')}({r.get('radical_no', '?')})  en={r.get('en', '')}"]
    if m:
        lines.append(f"   mmh: type={m.get('type')} decomp={m.get('decomp')} phonetic={m.get('phonetic')} "
                     f"semantic={m.get('semantic')}" + (f"  (alias form {r['mmh_alias']})" if r.get("mmh_alias") else ""))
        if ch in HINTS:
            lines.append(f"   hint: {HINTS[ch]}")
        ph = m.get("phonetic")
        sib = [c for c in PHON.get(ph, []) if c != ch] if ph else []
        if sib:
            lines.append(f"   same-phonetic({ph}) in 1800: {''.join(sib)}")
    else:
        lines.append("   mmh: (no record - rely on your own 설문해자 knowledge; say '~설' if unsure)")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("chars", nargs="?", default="")
    ap.add_argument("--bundle")
    ap.add_argument("--batch")
    a = ap.parse_args()
    chars = a.chars
    if a.bundle or a.batch:
        bundles = json.loads((ROOT / "data" / "bundles.json").read_text(encoding="utf8"))
        ids = [a.bundle] if a.bundle else None
        if a.batch:
            batches = json.loads((ROOT / "data" / "batches.json").read_text(encoding="utf8"))
            ids = next(b["bundles"] for b in batches if b["id"] == a.batch)
        for b in bundles:
            if b["id"] in ids:
                print(f"=== {b['id']} [{b['desk']}] {b['name']} — {b['theme']}")
                for ch in b["chars"]:
                    print(card(ch))
        return 0
    for ch in chars:
        if ch in BASE:
            print(card(ch))
        else:
            print(f"■ {ch}  NOT in the 1800 list", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
