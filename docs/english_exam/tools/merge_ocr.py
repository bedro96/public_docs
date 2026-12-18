#!/usr/bin/env python3
"""Merge dayA_B/data/ocr/*.json (one file per photo, written by reading the photos with a vision LLM)
into dayA_B/data/words.json, the only list the quiz draws its options from.

    python3 tools/merge_ocr.py day3_4

Checks: duplicate headwords, empty fields, ids. Entries whose Korean meaning line was unreadable in the
photo (meanings == []) can be given a meaning taken from the book's own printed Korean example translation
through data/inferred.json; those words get "meanings_inferred": true so a person can verify them against the book.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_inferred(base):
    """Optional dayA_B/data/inferred.json: {"word": ["뜻", ...]} for words whose Korean meaning line was hidden in the photo
    and was taken from the book's own printed Korean example translation. Those words get meanings_inferred=true so a
    person can verify them against the book."""
    f = base / "data" / "inferred.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def main(day_dir):
    base = ROOT / day_dir
    words, seen = [], {}
    INFERRED = load_inferred(base)
    for f in sorted((base / "data" / "ocr").glob("*.json")):
        for e in json.loads(f.read_text(encoding="utf-8")):
            en = e["en"].strip().lower()
            if not re.fullmatch(r"[a-z]+", en):
                sys.exit(f"{f.name}: bad headword {e['en']!r}")
            if en in seen:
                sys.exit(f"duplicate headword {en} in {f.name} and {seen[en]}")
            seen[en] = f.name
            meanings = [m.strip() for m in e.get("meanings", []) if m.strip()]
            inferred = False
            if not meanings and en in INFERRED:
                meanings, inferred = INFERRED[en], True
            w = {
                "id": f"d{e['day']}-{en}",
                "en": en,
                "ipa": e.get("ipa", ""),
                "pos": e.get("pos", ""),
                "meanings": meanings,
                "example_en": e.get("example_en", ""),
                "example_ko": e.get("example_ko", ""),
                "day": e["day"],
                "no": e["no"],
                "image": e["image"],
                "confidence": e.get("confidence", "high"),
            }
            if inferred:
                w["meanings_inferred"] = True
            words.append(w)
    out = base / "data" / "words.json"
    out.write_text(json.dumps(words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    empty = [w["en"] for w in words if not w["meanings"]]
    print(f"{len(words)} words -> {out.relative_to(ROOT)}; without meanings: {empty or 'none'}; "
          f"inferred meanings: {[w['en'] for w in words if w.get('meanings_inferred')]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "day3_4")
