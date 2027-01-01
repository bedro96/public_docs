#!/usr/bin/env python3
"""Print fact cards for writers: python tools/char_card.py 選擧政 | --bundle pol-01 | --batch W03

Facts come from data/chars_base.json (Unihan + makemeahanzi). The English `hint` (local only, data/raw/mmh_hints.json)
is a *lead*, not a source to quote: restate in your own Korean words and verify against what you know of 설문해자.
Same-phonetic chars ("음부 가족") are listed so a writer can cross-reference 형성자 siblings within the 3,000.
Cards of 확장(ext) chars also show the 한국어문회 급수 (grade) and the 훈 candidates (hun_ref); --bundle/--batch work for both tiers.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BASE = json.loads((DATA / "chars_base.json").read_text(encoding="utf8"))
HINTS_F = DATA / "raw" / "mmh_hints.json"
HINTS = json.loads(HINTS_F.read_text(encoding="utf8")) if HINTS_F.exists() else {}
LEVEL_LABEL = {"mid": "중학", "high": "고교", "ext": "확장"}

PHON = defaultdict(list)
for c, r in BASE.items():
    ph = (r.get("mmh") or {}).get("phonetic")
    if ph:
        PHON[ph].append(c)


def card(ch):
    r = BASE[ch]
    m = r.get("mmh") or {}
    head = (f"■ {ch}  음={'/'.join(r['eum'])}  {LEVEL_LABEL.get(r['level'], r['level'])}"
            + (f" {r['grade']}" if r.get("grade") else "")
            + f"  {r['strokes']}획  부수={r.get('radical', '?')}({r.get('radical_no', '?')})  en={r.get('en', '')}")
    lines = [head]
    if r.get("hun_ref"):
        lines.append(f"   hun_ref(한국어문회 훈 후보): {' / '.join(r['hun_ref'])}  "
                     "(한 단어 훈을 고른다; 목록의 말이나 가까운 동의어)")
    if m:
        lines.append(f"   mmh: type={m.get('type')} decomp={m.get('decomp')} phonetic={m.get('phonetic')} "
                     f"semantic={m.get('semantic')}" + (f"  (alias form {r['mmh_alias']})" if r.get("mmh_alias") else ""))
        if ch in HINTS:
            lines.append(f"   hint: {HINTS[ch]}")
        ph = m.get("phonetic")
        sib = [c for c in PHON.get(ph, []) if c != ch] if ph else []
        if sib:
            lines.append(f"   same-phonetic({ph}) in 3000: {''.join(sib)}")
    else:
        lines.append("   mmh: (no record - rely on your own 설문해자 knowledge; say '~설' if unsure)")
    return "\n".join(lines)


def bundle_cards(b):
    tier = b.get("tier", "core")
    out = [f"=== {b['id']} [{b['desk']}/{tier}] {b['name']} — {b['theme']}"]
    out += [card(ch) for ch in b["chars"]]
    return "\n".join(out)


def main(argv=None, data_dir=DATA):
    ap = argparse.ArgumentParser()
    ap.add_argument("chars", nargs="?", default="")
    ap.add_argument("--bundle")
    ap.add_argument("--batch")
    a = ap.parse_args(argv)
    chars = a.chars
    if a.bundle or a.batch:
        bundles = json.loads((data_dir / "bundles.json").read_text(encoding="utf8"))
        if a.batch:
            batches = json.loads((data_dir / "batches.json").read_text(encoding="utf8"))
            batch = next((b for b in batches if b["id"] == a.batch), None)
            if batch is None:
                print(f"no such batch: {a.batch}", file=sys.stderr)
                return 1
            ids = batch["bundles"]
        else:
            ids = [a.bundle]
        by_id = {b["id"]: b for b in bundles}
        missing = [i for i in ids if i not in by_id]
        if missing:
            print(f"no such bundle: {' '.join(missing)}", file=sys.stderr)
            return 1
        for i in ids:
            print(bundle_cards(by_id[i]))
        return 0
    for ch in chars:
        if ch in BASE:
            print(card(ch))
        else:
            print(f"■ {ch}  NOT in the 3000 list", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
