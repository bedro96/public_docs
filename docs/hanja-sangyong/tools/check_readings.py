#!/usr/bin/env python3
"""Sanity-lint the Korean readings of the hanja words in content JSON (WARNING-only, always exits 0).

usage:
  python3 tools/check_readings.py [data/content/pol-w01.json ...]   (default: every data/content/*.json)
  python3 tools/check_readings.py --word 不當=불당 --word 女子=녀자   (ad-hoc check, no files)

For every word, each syllable of `reading` must be a known Korean reading of the matching hanja in Unihan
(kHangul, plus kKorean converted from Yale romanisation), allowing:
  두음법칙       녀→여 뇨→요 뉴→유 니→이 랴려례료류리→야여예요유이 라래로뢰루르→나내노뇌누느 (+받침 그대로: 락→낙 림→임)
                 at word start (required there), after 렬/률 after a vowel or ㄴ (분열, 비율), and at the 2+2 / prefix
                 compound boundary (수학여행, 신여성)
  불/부          不 reads 부 before ㄷ·ㅈ (부당, 부정), 불 otherwise; before ㅅ either is accepted
  irregular words 六月 유월, 十月 시월, 數字 숫자 ... (SPECIAL_WORDS below)
  경음화         is not written: 사건 not 사껀 (reported as such)
Anything else is printed as a WARN with the syllable and the readings Unihan knows, for a human to check.
Unihan has no data for some rare hanja; those syllables are skipped silently. False positives are possible.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
IEUNG, NIEUN, RIEUL = 11, 2, 5
YA_VOWELS = {2, 3, 6, 7, 12, 17, 20}  # ㅑ ㅒ ㅕ ㅖ ㅛ ㅠ ㅣ
TENSE = {1: 0, 4: 3, 8: 7, 10: 9, 13: 12}  # ㄲㄸㅃㅆㅉ -> ㄱㄷㅂㅅㅈ
FINAL_NIEUN = 4

# whole words whose reading cannot be derived from the syllable readings
SPECIAL_WORDS = {
    "六月": "유월", "十月": "시월", "五六月": "오뉴월", "初八日": "초파일", "木瓜": "모과", "十方": "시방", "十王": "시왕",
    "庫間": "곳간", "貰房": "셋방", "數字": "숫자", "車間": "찻간", "退間": "툇간", "回數": "횟수",
    "水刺": "수라", "忖度": "촌탁", "謁見": "알현", "斟量": "침량",
}
# non-initial 두음법칙 forms that are correct because of a compound boundary
COMPOUND_DUEUM = {"男尊女卑", "空念佛", "新女性", "逆利用", "年利率", "熱力學", "實樂園", "重勞動"}
PREFIX_CHARS = set("新舊反再未非無副總大小重逆空假前後現元最多諸半純全各過")

YALE_INITIAL = {"": 11, "k": 0, "kk": 1, "n": 2, "t": 3, "tt": 4, "l": 5, "m": 6, "p": 7, "pp": 8, "s": 9, "ss": 10,
                "c": 12, "cc": 13, "ch": 14, "kh": 15, "th": 16, "ph": 17, "h": 18}
YALE_VOWEL = {"a": 0, "ay": 1, "ya": 2, "yay": 3, "e": 4, "ey": 5, "ye": 6, "yey": 7, "o": 8, "wa": 9, "way": 10,
              "oy": 11, "yo": 12, "wu": 13, "we": 14, "wey": 15, "wi": 16, "yu": 17, "u": 18, "uy": 19, "i": 20}
YALE_FINAL = {"": 0, "k": 1, "kk": 2, "ks": 3, "n": 4, "nc": 5, "nh": 6, "t": 7, "l": 8, "lk": 9, "lm": 10, "lp": 11,
              "ls": 12, "lth": 13, "lph": 14, "lh": 15, "m": 16, "p": 17, "ps": 18, "s": 19, "ss": 20, "ng": 21,
              "c": 22, "ch": 23, "kh": 24, "th": 25, "ph": 26, "h": 27}
YALE_RE = re.compile(r"^(kk|kh|k|n|tt|th|t|l|m|pp|ph|p|ss|s|cc|ch|c|h)?"
                     r"(yay|yey|way|wey|ya|ye|yo|yu|wa|we|wi|wu|oy|ay|ey|uy|a|e|i|o|u)"
                     r"(kk|ks|kh|k|nc|nh|n|th|t|lk|lm|lph|lp|ls|lth|lh|l|m|ps|ph|p|ss|s|ng|ch|c|h)?$")


def split(s):
    o = ord(s) - 0xAC00
    return o // 588, (o % 588) // 28, o % 28


def join(i, m, f):
    return chr(0xAC00 + i * 588 + m * 28 + f)


def is_syllable(ch):
    return 0xAC00 <= ord(ch) <= 0xD7A3


def dueum(s):
    """Word-initial form of a syllable, or None when 두음법칙 does not change it."""
    i, m, f = split(s)
    if i == RIEUL:
        return join(IEUNG if m in YA_VOWELS else NIEUN, m, f)
    if i == NIEUN and m in YA_VOWELS:
        return join(IEUNG, m, f)
    return None


def yale_to_hangul(tok):
    m = YALE_RE.match(tok.lower())
    if not m:
        return None
    ini, med, fin = m.group(1) or "", m.group(2), m.group(3) or ""
    return join(YALE_INITIAL[ini], YALE_VOWEL[med], YALE_FINAL[fin])


def load_unihan(path):
    """char -> {hangul syllable: source flag}; kHangul wins, kKorean (Yale) fills the gaps with flag 'Y'."""
    readings = defaultdict(dict)
    yale = defaultdict(list)
    for line in Path(path).read_text(encoding="utf8").splitlines():
        if not line.startswith("U+"):
            continue
        cp, field, val = line.split("\t", 2)
        if field == "kHangul":
            for tok in val.split():
                syl, _, flag = tok.partition(":")
                readings[chr(int(cp[2:], 16))][syl] = flag
        elif field == "kKorean":
            yale[chr(int(cp[2:], 16))].extend(val.split())
    for ch, toks in yale.items():
        for t in toks:
            syl = yale_to_hangul(t)
            if syl and syl not in readings[ch]:
                readings[ch][syl] = "Y"
    return readings


class ReadingChecker:
    def __init__(self, unihan_path=DATA / "raw" / "Unihan_Readings.txt"):
        self.readings = load_unihan(unihan_path)

    def forms(self, ch):
        """(base readings, 두음 variants) for a hanja; None if Unihan has no data."""
        r = set(self.readings.get(ch, ()))
        if not r:
            return None
        variants = {dueum(s) for s in r} - {None}
        return {s for s in r if s not in variants}, variants | {s for s in r if s in variants}

    def check(self, word, reading):
        """List of human-readable problems for one word/reading pair (empty = looks fine)."""
        if len(word) != len(reading) or not all(is_syllable(c) for c in reading):
            return [f"reading {reading!r} does not match {len(word)} hanja syllable-for-syllable"]
        if word in SPECIAL_WORDS:
            want = SPECIAL_WORDS[word]
            return [] if reading == want else [f"irregular word: {word} is read {want}, not {reading}"]
        out = []
        n = len(word)
        for i, (ch, syl) in enumerate(zip(word, reading)):
            if ch == "不" and i < n - 1:
                msg = self.check_bul(syl, reading[i + 1])
                if msg:
                    out.append(f"syllable {i + 1} {syl!r} for 不: {msg}")
                if syl in ("불", "부"):
                    continue
            f = self.forms(ch)
            if f is None:
                continue
            base, variants = f
            if i == 0 and dueum(syl):
                out.append(f"syllable 1 {syl!r} for {ch}: 두음법칙 not applied at word start (→ {dueum(syl)!r})")
                continue
            if syl in base:
                if i > 0 and syl in ("렬", "률") and split(reading[i - 1])[2] in (0, FINAL_NIEUN) \
                        and not self.compound_boundary(word, i):
                    out.append(f"syllable {i + 1} {syl!r} for {ch}: after a vowel or ㄴ, 렬·률 is written "
                               f"{dueum(syl)!r} (분열, 비율)")
                continue
            known = "/".join(sorted(self.readings[ch]))
            if syl in variants:
                if i > 0 and not self.dueum_ok(word, reading, i, syl, base):
                    out.append(f"syllable {i + 1} {syl!r} for {ch}: 두음법칙 form in a non-initial position "
                               f"(readings {known}); only right for 렬·률 after a vowel/ㄴ or at a compound "
                               f"boundary (수학여행, 신여성)")
                continue
            ini, med, fin = split(syl)
            if ini in TENSE and join(TENSE[ini], med, fin) in base | variants:
                out.append(f"syllable {i + 1} {syl!r} for {ch}: 경음화 is not written; use "
                           f"{join(TENSE[ini], med, fin)!r}")
            else:
                out.append(f"syllable {i + 1} {syl!r} for {ch}: not a known reading (Unihan: {known})")
        return out

    @staticmethod
    def check_bul(syl, nxt):
        nxt_ini = split(nxt)[0]
        if nxt_ini in (3, 4, 12, 13):  # ㄷ ㄸ ㅈ ㅉ
            if syl == "불":
                return "不 before ㄷ·ㅈ is read 부 (부당, 부정)"
        elif nxt_ini != 9 and syl == "부":  # not ㅅ (ㅅ accepts both, e.g. 부실/불신)
            return "不 is read 불 except before ㄷ·ㅈ (and a few ㅅ words)"
        return None

    @staticmethod
    def dueum_ok(word, reading, i, syl, base):
        prev_final = split(reading[i - 1])[2]
        if any(r in ("렬", "률") and dueum(r) == syl for r in base) and prev_final in (0, FINAL_NIEUN):
            return True
        return ReadingChecker.compound_boundary(word, i)

    @staticmethod
    def compound_boundary(word, i):
        n = len(word)
        return word in COMPOUND_DUEUM or (n == 4 and i == 2) or (n >= 3 and i == 1 and word[0] in PREFIX_CHARS)


def iter_words(files):
    """Yield (file, bundle, char, index, word, reading) from content JSON files."""
    for p in files:
        try:
            data = json.loads(Path(p).read_text(encoding="utf8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"SKIP  {Path(p).name}: cannot read ({e})")
            continue
        for b in data if isinstance(data, list) else []:
            for c in b.get("chars", []) if isinstance(b, dict) else []:
                for k, w in enumerate(c.get("words", []) if isinstance(c, dict) else []):
                    if isinstance(w, dict) and isinstance(w.get("word"), str) and isinstance(w.get("reading"), str):
                        yield Path(p).name, b.get("id", "?"), c.get("char", "?"), k, w["word"], w["reading"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Warn about suspicious hanja-word readings (never fails)")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--word", action="append", default=[], metavar="WORD=READING", help="check one pair, e.g. 不當=불당")
    ap.add_argument("--unihan", default=str(DATA / "raw" / "Unihan_Readings.txt"))
    ap.add_argument("--content-dir", default=str(DATA / "content"))
    ap.add_argument("--strict", action="store_true", help="exit 1 when there are warnings (default: always 0)")
    args = ap.parse_args(argv)
    if not Path(args.unihan).exists():
        print(f"cannot read {args.unihan}; nothing checked", file=sys.stderr)
        return 0
    chk = ReadingChecker(args.unihan)
    items = []
    for spec in args.word:
        w, _, r = spec.partition("=")
        items.append(("--word", "", "", 0, w, r))
    if not args.word or args.files:
        files = args.files or sorted(str(p) for p in Path(args.content_dir).glob("*.json"))
        items += list(iter_words(files))
    seen, warns, checked = set(), 0, 0
    for fname, bid, ch, k, word, reading in items:
        if (word, reading) in seen:
            continue
        seen.add((word, reading))
        checked += 1
        for msg in chk.check(word, reading):
            warns += 1
            where = " ".join(x for x in (fname, f"{bid}/{ch}" if bid else "", f"words[{k}]" if bid else "") if x)
            print(f"WARN  {where} {word} {reading}: {msg}")
    print(f"{checked} distinct words checked, {warns} suspicious syllables (warnings only)")
    return 1 if (args.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
