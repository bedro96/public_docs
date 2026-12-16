#!/usr/bin/env python3
"""Build hanja/data/radicals_base.json from open data (data/raw/*, git-ignored).

Sources
  - Unicode Unihan (kTotalStrokes)          -> stroke count of each radical glyph
  - makemeahanzi graphics.txt               -> stroke paths (used later for stroke-order images)
  - ko.wikipedia 대한민국 중고등학교 기초한자 목록 -> 중학교/고등학교 level of every char (교육부 1800자)

Output: one record per Kangxi radical (214). Authors only *reference* these facts, never invent them.
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data"


def load_strokes_count():
    """Unihan kTotalStrokes: 'U+4E00<TAB>kTotalStrokes<TAB>1' (first value if several)."""
    d = {}
    for ln in (RAW / "Unihan_IRGSources.txt").read_text(encoding="utf8").splitlines():
        if "\tkTotalStrokes\t" in ln:
            cp, _, v = ln.split("\t")
            d[chr(int(cp[2:], 16))] = int(v.split()[0])
    return d


def load_edu_levels():
    """{char: 'mid'|'high'} from the 1800-char table (columns: 음 | 중학교용 | 고등학교용)."""
    soup = BeautifulSoup((RAW / "edu1800.html").read_text(encoding="utf8"), "html.parser")
    tb = [t for t in soup.find_all("table") if "중학교" in t.get_text()][0]
    lv = {}
    for tr in tb.find_all("tr")[1:]:
        cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
        if len(cells) < 3:
            continue
        for ch in re.split(r"[·\s]", cells[1]):
            if ch:
                lv[ch] = "mid"
        for ch in re.split(r"[·\s]", cells[2]):
            if ch:
                lv[ch] = "high"
    return lv


def load_rs():
    """{char: (radical_no, residual_strokes)} from Unihan kRSUnicode (e.g. '9.5' or "9'.3")."""
    d = {}
    for ln in (RAW / "Unihan_IRGSources.txt").read_text(encoding="utf8").splitlines():
        if "\tkRSUnicode\t" in ln:
            cp, _, v = ln.split("\t")
            m = re.match(r"(\d+)'*\.(-?\d+)", v.split()[0])
            if m:
                d[chr(int(cp[2:], 16))] = (int(m.group(1)), int(m.group(2)))
    return d


def load_hangul():
    """{char: first Korean reading} from Unihan kHangul ('온:N 은:N' -> '온')."""
    d = {}
    for ln in (RAW / "Unihan_Readings.txt").read_text(encoding="utf8").splitlines():
        if "\tkHangul\t" in ln:
            cp, _, v = ln.split("\t")
            d[chr(int(cp[2:], 16))] = v.split()[0].split(":")[0]
    return d


def main():
    graphics = {}
    for ln in (RAW / "graphics.txt").read_text(encoding="utf8").splitlines():
        d = json.loads(ln)
        graphics[d["character"]] = len(d["strokes"])
    strokes = load_strokes_count()
    levels = load_edu_levels()
    rs = load_rs()
    hangul = load_hangul()
    print("edu1800 chars:", len(levels), Counter(levels.values()))

    members = {}
    for ch, lv in levels.items():
        if ch in rs:
            members.setdefault(rs[ch][0], []).append((rs[ch][1], ch, hangul.get(ch, "?"), lv))

    recs = []
    for i in range(214):
        kx = chr(0x2F00 + i)                       # Kangxi-radical codepoint
        uni = unicodedata.normalize("NFKC", kx)    # normal unified ideograph
        mem = [[c, h, lv] for _, c, h, lv in sorted(members.get(i + 1, []))]
        recs.append({
            "no": i + 1,
            "char": uni,
            # Unihan counts 禸 as 5 (glyph); Kangxi radical itself is 4 strokes.
            "strokes": 4 if uni == "禸" else strokes.get(uni),
            "stroke_count_drawn": graphics.get(uni),
            "level": levels.get(uni, "none"),       # none = 교육용 1800자 밖(대학·한검 상위 급수)
            "edu_members": mem,                      # 1800자 중 이 부수에 속하는 글자 [char, 음, mid|high]
            "edu_member_count": len(mem),
        })
    bad = [(b["no"], b["char"]) for a, b in zip(recs, recs[1:])
           if b["strokes"] and a["strokes"] and b["strokes"] < a["strokes"]]
    print("non-monotonic stroke order at:", bad)
    (OUT / "radicals_base.json").write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf8")
    (OUT / "edu1800.json").write_text(json.dumps(levels, ensure_ascii=False), encoding="utf8")
    print(Counter(r["level"] for r in recs))
    print("missing stroke count:", [r["char"] for r in recs if not r["strokes"]])
    print("count mismatch (Unihan vs drawn):", [(r["no"], r["char"], r["strokes"], r["stroke_count_drawn"])
                                                for r in recs if r["strokes"] != r["stroke_count_drawn"]])


if __name__ == "__main__":
    main()
