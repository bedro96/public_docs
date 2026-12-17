#!/usr/bin/env python3
"""Merge dayA_B/data/ocr/*.json (one file per photo, written by reading the photos with a vision LLM)
into dayA_B/data/words.json, the only list the quiz draws its options from.

    python3 tools/merge_ocr.py day3_4

Checks: duplicate headwords, empty fields, ids. Entries whose Korean meaning line was unreadable in the
photo (meanings == []) can be given a meaning taken from the book's own printed Korean example translation
through INFERRED below; those words get "meanings_inferred": true so a person can verify them against the book.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# word -> meanings read from the printed Korean translation of that word's own example sentence
# (the meaning line itself was hidden by show-through in the photo). Verify against the book.
INFERRED = {
    "formal": ["공식적인"],            # example_ko: "...공식적인 행사에는 적합하지 않다" + related: official / informal 비공식의
    "wander": ["돌아다니다"],          # example_ko: "밤에 여기저기 돌아다니는 것은 특히 위험하다"
    "label": ["표시", "라벨"],         # readable fragments of the meaning line: '표시, 라…' and '…표시'; example_ko: '…라벨을 붙이세요'
}


def main(day_dir):
    base = ROOT / day_dir
    words, seen = [], {}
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
