#!/usr/bin/env python3
"""Build data/facts.json from the open data already collected for the radicals book (../hanja/data).

Facts (reading, radical, stroke count, school level) are generated here so writers never type them by hand.
  - Unihan kHangul / kRSUnicode / kTotalStrokes  (../hanja/data/raw/*.txt)
  - 교육부 기초한자 1800                          (../hanja/data/edu1800.json)
  - 부수 이름                                     (../hanja/data/content/*.json)
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT.parent / "hanja" / "data"


def unihan(name, keys):
    out = {k: {} for k in keys}
    for line in (SRC / "raw" / name).read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) == 3 and parts[1] in out:
            out[parts[1]][chr(int(parts[0][2:], 16))] = parts[2]
    return out


def main():
    hangul = unihan("Unihan_Readings.txt", ["kHangul"])["kHangul"]
    irg = unihan("Unihan_IRGSources.txt", ["kRSUnicode", "kTotalStrokes"])
    edu = json.loads((SRC / "edu1800.json").read_text(encoding="utf-8"))
    radicals = {}
    for f in sorted((SRC / "content").glob("*.json")):
        for r in json.loads(f.read_text(encoding="utf-8")):
            radicals[r["no"]] = {"char": r["char"], "hun_eum": r["hun_eum"], "variants": [v["form"] for v in r["variants"]]}
    tax = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf-8"))
    # every character with a Korean reading is kept so example words can be checked syllable by syllable
    readings = {c: [x.split(":")[0] for x in v.split()] for c, v in hangul.items()}
    chars = {}
    for t in tax["themes"]:
        for b in t["bundles"]:
            for c in b["chars"]:
                no = int(re.match(r"(\d+)", irg["kRSUnicode"][c]).group(1))
                chars[c] = {
                    "eum": readings[c],
                    "strokes": int(irg["kTotalStrokes"][c].split()[0]),
                    "level": edu.get(c, "none"),
                    "radical": {"no": no, "char": radicals[no]["char"], "hun_eum": radicals[no]["hun_eum"]},
                }
    data = {"chars": chars, "readings": readings}
    (ROOT / "data/facts.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(chars)} chars, {sum(v['level'] != 'none' for v in chars.values())} in the 1800 list")


if __name__ == "__main__":
    main()
