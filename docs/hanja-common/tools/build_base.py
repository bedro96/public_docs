#!/usr/bin/env python3
"""Write data/facts.json: the facts writers must not invent (radical, strokes, school level, Korean readings).

Sources are the open data already kept in ../hanja/data (Unihan, 교육부 기초한자 1800).
"""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "hanja" / "data"


def unihan(file, field):
    d = {}
    for ln in (SRC / "raw" / file).read_text(encoding="utf8").splitlines():
        if f"\t{field}\t" in ln:
            cp, _, v = ln.split("\t")
            d[chr(int(cp[2:], 16))] = v
    return d


def main():
    tax = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf8"))
    edu = json.loads((SRC / "edu1800.json").read_text(encoding="utf8"))
    rs = unihan("Unihan_IRGSources.txt", "kRSUnicode")
    strokes = unihan("Unihan_IRGSources.txt", "kTotalStrokes")
    hangul = unihan("Unihan_Readings.txt", "kHangul")
    facts = {}
    for g in tax["groups"]:
        for sub in g["children"]:
            for ch in sub["chars"]:
                m = re.match(r"(\d+)", rs[ch].split()[0])
                radical = unicodedata.normalize("NFKC", chr(0x2F00 + int(m.group(1)) - 1))
                facts[ch] = {
                    "radical": radical,
                    "strokes": int(strokes[ch].split()[0]),
                    "level": edu.get(ch, "none"),
                    "readings": [v.split(":")[0] for v in hangul.get(ch, "").split()],
                }
    (ROOT / "data/facts.json").write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"facts for {len(facts)} chars")


if __name__ == "__main__":
    main()
