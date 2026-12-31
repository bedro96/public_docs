#!/usr/bin/env python3
"""Validate data/content/*.json against CONTENT_SPEC.md (schema, length budgets, readings).

usage: python3 tools/validate_content.py [file.json ...]    (default: every theme file; also checks coverage)
exit 1 on any ERROR.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAX = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf-8"))
FACTS = json.loads((ROOT / "data/facts.json").read_text(encoding="utf-8"))
BUNDLES = {b["id"]: b for t in TAX["themes"] for b in t["bundles"]}
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
HANGUL = re.compile(r"^[가-힣 ,·()]+$")
FORMATION = {"상형", "지사", "회의", "형성", "가차"}
ROLES = {"뜻", "소리", "모양"}
# 속음: customary readings that Unihan does not list
SOKUM = {"不": ["부"], "十": ["시"], "六": ["유", "뉴"], "諾": ["낙"], "疋": ["소"], "露": ["러"]}
# simplified-Chinese / Japanese shinjitai shapes that must not appear in Korean text
BAD_FORMS = set("国学体気会当対発変来楽万参実芸点悪区声処駅礼号乱経済労対応与独売読検険権総帰脳戦証鉄広図関开产业动对时过还这个们为见长门马鱼鸟车贝页风飞韦讠钅")


def dueum(s):
    """두음법칙 forms of one syllable (녀→여, 리→이, 로→노, 렬→열)."""
    code = ord(s) - 0xAC00
    initial, rest = divmod(code, 588)
    vowel = rest // 28
    y_vowel = vowel in (2, 3, 6, 7, 12, 17, 20)
    if initial == 5:
        initial = 11 if y_vowel else 2
    elif initial == 2 and y_vowel:
        initial = 11
    else:
        return s
    return chr(0xAC00 + initial * 588 + rest)


def readings(c):
    base = FACTS["readings"].get(c, []) + SOKUM.get(c, [])
    return {r for s in base for r in (s, dueum(s))}


def aligned(text, reading, where, errs):
    """Every hanja maps to one hangul syllable with a known reading; the rest is identical."""
    if len(text) != len(reading):
        errs.append(f"{where}: reading length {len(reading)} != text length {len(text)}: {text} / {reading}")
        return
    for c, r in zip(text, reading):
        if HAN.match(c):
            if r not in readings(c):
                errs.append(f"{where}: {c} is not read {r!r} ({sorted(readings(c))}) in {text}")
        elif c != r:
            errs.append(f"{where}: non-hanja text differs {c!r}/{r!r}: {text} / {reading}")


def length(value, lo, hi, where, errs):
    if not lo <= len(value) <= hi:
        errs.append(f"{where}: length {len(value)} not in {lo}..{hi}")


def check_char(rec, where, errs):
    for k in ("char", "hun_eum", "formation", "parts", "principle", "words", "tip"):
        if k not in rec:
            errs.append(f"{where}: missing {k}")
            return
    c = rec["char"]
    words = rec["hun_eum"].split()
    if not HANGUL.match(rec["hun_eum"]) or len(words) < 2:
        errs.append(f"{where}: hun_eum must be '훈 음' in hangul: {rec['hun_eum']!r}")
    elif words[-1] not in readings(c):
        errs.append(f"{where}: 음 {words[-1]!r} not a reading of {c} {sorted(readings(c))}")
    if rec["formation"] not in FORMATION:
        errs.append(f"{where}: formation {rec['formation']}")
    if len(rec["parts"]) > 3:
        errs.append(f"{where}: more than 3 parts")
    for p in rec["parts"]:
        if len(p.get("form", "")) != 1 or p.get("role") not in ROLES or not 1 <= len(p.get("gloss", "")) <= 16:
            errs.append(f"{where}: bad part {p}")
            continue
        # the last word of a gloss is the part's 음; "거/차" lists alternatives
        said = p["gloss"].split()[-1].split("/")
        known = readings(p["form"])
        if known and not set(said) <= known:
            errs.append(f"{where}: part {p['form']} is not read {p['gloss']!r} ({sorted(known)})")
        if p["form"] == c and rec["formation"] in ("형성", "회의"):
            errs.append(f"{where}: {rec['formation']} cannot list the character as its own part")
    if rec["formation"] == "형성" and not {"뜻", "소리"} <= {p.get("role") for p in rec["parts"]}:
        errs.append(f"{where}: 형성 needs a 뜻 part and a 소리 part")
    length(rec["principle"], 40, 110, f"{where} principle", errs)
    if len(rec["words"]) != 3:
        errs.append(f"{where}: needs exactly 3 words")
    for w in rec["words"]:
        word, reading = w.get("word", ""), w.get("reading", "")
        if c not in word or not 2 <= len(word) <= 4 or not all(HAN.match(x) for x in word):
            errs.append(f"{where}: word must be 2-4 hanja containing {c}: {word}")
        else:
            aligned(word, reading, where, errs)
            # 두음법칙: a word cannot start with 녀/려/료/률 and the like
            if reading and "가" <= reading[0] <= "힣" and dueum(reading[0]) != reading[0]:
                errs.append(f"{where}: 두음법칙 not applied: {word} {reading}")
        length(w.get("meaning", ""), 2, 24, f"{where} {word} meaning", errs)
    length(rec["tip"], 15, 60, f"{where} tip", errs)
    if not rec["tip"].startswith(("연상:", "주의:")):
        errs.append(f"{where}: tip must start with 연상: or 주의:")


def check_bundle(b, errs):
    bid = b.get("id")
    if bid not in BUNDLES:
        errs.append(f"unknown bundle id {bid}")
        return
    want = BUNDLES[bid]["chars"]
    got = [r.get("char") for r in b.get("chars", [])]
    if got != want:
        errs.append(f"{bid}: chars {got} != taxonomy {want}")
    length(b.get("intro", ""), 80, 170, f"{bid} intro", errs)
    h = b.get("headline", {})
    text = h.get("hanja", "")
    length(text, 8, 34, f"{bid} headline", errs)
    aligned(text, h.get("reading", ""), f"{bid} headline", errs)
    if len(set(text) & set(want)) < 3:
        errs.append(f"{bid}: headline must use at least 3 characters of the bundle")
    length(h.get("meaning", ""), 20, 70, f"{bid} headline meaning", errs)
    for r in b.get("chars", []):
        check_char(r, f"{bid} {r.get('char')}", errs)
    bad = sorted(set(json.dumps(b, ensure_ascii=False)) & BAD_FORMS)
    if bad:
        errs.append(f"{bid}: simplified/shinjitai forms {bad}")


def main(paths):
    everything = not paths
    paths = paths or sorted(str(p) for p in (ROOT / "data/content").glob("*.json"))
    errs, seen = [], []
    for p in paths:
        for b in json.loads(Path(p).read_text(encoding="utf-8")):
            seen.append(b.get("id"))
            check_bundle(b, errs)
    if everything and sorted(seen, key=str) != sorted(BUNDLES):
        errs.append(f"bundles missing or duplicated: {sorted(set(BUNDLES) ^ set(seen), key=str)}")
    print(f"{len(seen)} bundles checked, {len(errs)} errors")
    for e in errs:
        print("ERROR", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
