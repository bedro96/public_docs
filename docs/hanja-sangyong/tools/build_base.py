#!/usr/bin/env python3
"""Build data/chars_base.json: one fact record per 교육용 기초한자 (1,800 chars). Writers only *reference* these facts.

Sources (all open data, kept in data/raw/, which is git-ignored; re-download if missing)
  edu1800.html            ko.wikipedia "대한민국 중고등학교 기초한자 목록" (교육부 1800자): 음 / 중학교용 / 고등학교용
  Unihan_*.txt            Unicode Unihan (unicode.org/Public/UCD/latest/ucd/Unihan.zip): kTotalStrokes, kRSUnicode, kDefinition
  mmh_dictionary.txt      makemeahanzi dictionary.txt (github.com/skishore/makemeahanzi): decomposition + etymology type/hint

Output record, keyed by char:
  eum        [음, ...]   every 음 listed in the table (polyphonic chars appear under several rows, e.g. 樂 악·락·요)
  level      mid | high | ext  중학교용 / 고등학교용 / 확장(1,800 밖, data/ext_selection.json; tools/select_ext.py)
  grade      (ext only) 한국어문회 급수;  hun_ref (ext only) 한국어문회 훈 후보
  strokes    int         Unihan kTotalStrokes (first value)
  radical    str         Kangxi radical character (from kRSUnicode)
  radical_no int
  en         str         Unihan kDefinition (English gloss, a hint for the 훈 only)
  mmh        {type, decomp, phonetic, semantic, hint}   only when makemeahanzi knows the char
               (40 Korean-form chars such as 槪 擧 鑛 敎 are missing; see mmh_alias)
  mmh_alias  str         for those 40: the makemeahanzi char that is the same character in another form (if any)
The long English `hint` strings stay in data/raw-derived output only when --with-hints is given (default: omitted from
the committed file, because the upstream license for the dictionary text is unclear).
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "chars_base.json"
HINTS_OUT = RAW / "mmh_hints.json"

# Korean (traditional) forms that makemeahanzi does not carry, mapped to the form it does carry (variant, same character)
ALIAS = {"槪": "概", "擧": "舉", "鑛": "礦", "敎": "教", "旣": "既", "郞": "郎", "隷": "隸", "晩": "晚",
         "倣": "仿", "飜": "翻", "屛": "屏", "竝": "並", "峯": "峰", "氷": "冰", "査": "查", "敍": "敘", "緖": "緒",
         "愼": "慎", "顔": "顏", "硏": "研", "汚": "污", "爲": "為", "僞": "偽", "飮": "飲", "玆": "茲", "奬": "獎",
         "粧": "妝", "卽": "即", "眞": "真", "鎭": "鎮", "慙": "慚", "窓": "窗", "淸": "清", "値": "值", "鬪": "鬥",
         "鄕": "鄉", "絃": "弦", "戱": "戲"}


def load_edu():
    soup = BeautifulSoup((RAW / "edu1800.html").read_text(encoding="utf8"), "html.parser")
    tb = [t for t in soup.find_all("table") if "중학교" in t.get_text()][0]
    eum, level = {}, {}
    for tr in tb.find_all("tr")[1:]:
        cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
        if len(cells) < 3 or not cells[0]:
            continue
        for col, lv in ((1, "mid"), (2, "high")):
            for ch in re.split(r"[·\s]", cells[col]):
                if ch:
                    eum.setdefault(ch, [])
                    if cells[0] not in eum[ch]:
                        eum[ch].append(cells[0])
                    level.setdefault(ch, lv)
    return eum, level


def unihan(field, fn):
    d = {}
    for name in ("Unihan_IRGSources.txt", "Unihan_Readings.txt", "Unihan_DictionaryLikeData.txt"):
        for ln in (RAW / name).read_text(encoding="utf8").splitlines():
            if ("\t" + field + "\t") in ln:
                cp, _, v = ln.split("\t", 2)
                d[chr(int(cp[2:], 16))] = fn(v)
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--with-hints", action="store_true", help="also write data/raw/mmh_hints.json (local only)")
    args = ap.parse_args()

    eum, level = load_edu()
    ext_sel = {}
    ext_f = ROOT / "data" / "ext_selection.json"
    if ext_f.exists():  # the 1,200 확장 chars chosen by tools/select_ext.py (level "ext")
        ext_sel = json.loads(ext_f.read_text(encoding="utf8"))
        for ch, v in ext_sel.items():
            assert ch not in eum, f"{ch} is in both the 1,800 and the extension"
            eum[ch], level[ch] = v["eum"], "ext"
    strokes = unihan("kTotalStrokes", lambda v: int(v.split()[0]))
    rs = unihan("kRSUnicode", lambda v: int(re.match(r"(\d+)", v.split()[0]).group(1)))
    en = unihan("kDefinition", lambda v: v.split(";")[0].strip())
    mmh = {}
    for ln in (RAW / "mmh_dictionary.txt").read_text(encoding="utf8").splitlines():
        j = json.loads(ln)
        mmh[j["character"]] = j

    out, hints = {}, {}
    for ch in sorted(eum, key=lambda c: ord(c)):
        r = {"eum": eum[ch], "level": level[ch], "strokes": strokes.get(ch)}
        if ch in ext_sel:
            r["grade"] = ext_sel[ch]["grade"]  # 한국어문회 급수 (3급II 이하 / 2급 / 1급)
            r["hun_ref"] = ext_sel[ch]["hun_ref"]  # 한국어문회 훈 candidates (writers pick one word)
        no = rs.get(ch)
        if no:
            r["radical_no"] = no
            r["radical"] = unicodedata.normalize("NFKC", chr(0x2F00 + no - 1))
        if ch in en:
            r["en"] = en[ch]
        src = ch if ch in mmh else None
        if src is None and ALIAS.get(ch) in mmh:
            src = ALIAS[ch]
            r["mmh_alias"] = src
        if src:
            m = mmh[src]
            et = m.get("etymology") or {}
            r["mmh"] = {"type": et.get("type"), "decomp": m.get("decomposition"),
                        "phonetic": et.get("phonetic"), "semantic": et.get("semantic")}
            if et.get("hint"):
                hints[ch] = et["hint"]
        out[ch] = r
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf8")
    if args.with_hints:
        HINTS_OUT.write_text(json.dumps(hints, ensure_ascii=False, indent=0), encoding="utf8")
    miss = [c for c, r in out.items() if "mmh" not in r]
    print(f"chars: {len(out)} (mid {sum(r['level'] == 'mid' for r in out.values())}, high {sum(r['level'] == 'high' for r in out.values())}, "
          f"ext {sum(r['level'] == 'ext' for r in out.values())})")
    print(f"polyphonic (several 음 rows): {sum(len(r['eum']) > 1 for r in out.values())}")
    print(f"no stroke count: {[c for c, r in out.items() if not r['strokes']]}")
    print(f"no radical: {[c for c, r in out.items() if 'radical' not in r]}")
    print(f"no makemeahanzi record (even via alias): {len(miss)} {''.join(miss)}")
    print(f"etymology hints: {len(hints)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
