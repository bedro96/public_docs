#!/usr/bin/env python3
"""Validate data/content/*.json against CONTENT_SPEC.md, data/taxonomy.json and data/facts.json.

usage: python3 tools/validate_content.py [file.json ...]    (default: all six files, full coverage required)
exit 1 on any ERROR.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAX = json.loads((ROOT / "data/taxonomy.json").read_text(encoding="utf8"))
FACTS = json.loads((ROOT / "data/facts.json").read_text(encoding="utf8"))
SUBS = {s["id"]: s for g in TAX["groups"] for s in g["children"]}
FORMATION = {"상형", "지사", "회의", "형성", "가차"}
ROLES = {"뜻", "소리", "뜻·소리", "모양"}
HANGUL = re.compile(r"^[가-힣]+( [가-힣]+)*$")
ALLHAN = re.compile(r"^[\u3400-\u9fff\uf900-\ufaff]+$")
# 속음: readings that real words use but Unihan does not list
EXTRA = {"易": {"이"}, "不": {"부"}, "六": {"유"}, "十": {"시"}, "樂": {"요"}, "北": {"배"}, "畫": {"획"}, "車": {"거", "차"}, "率": {"율"}}


def dueum(s):
    """두음법칙 variants of one syllable (녀→여, 리→이, 로→노 ...)."""
    code = ord(s) - 0xAC00
    ini, med, fin = code // 588, (code % 588) // 28, code % 28
    ymed = {2, 6, 7, 12, 17, 20}  # ㅑㅕㅖㅛㅠㅣ
    out = {s}
    if ini == 2 and med in ymed:                 # ㄴ -> ㅇ
        out.add(chr(0xAC00 + 11 * 588 + med * 28 + fin))
    if ini == 5:                                 # ㄹ -> ㅇ / ㄴ
        out.add(chr(0xAC00 + (11 if med in ymed else 2) * 588 + med * 28 + fin))
    return out


def readings(ch):
    f = FACTS.get(ch)
    base = set(f["readings"]) if f else set()
    base |= EXTRA.get(ch, set())
    return set().union(*(dueum(r) for r in base)) if base else set()


def check_char(sid, rec, errs):
    ch = rec.get("char", "")
    tag = f"{sid} {ch}"
    missing = [k for k in ("char", "hun", "eum", "formation", "parts", "origin", "words", "tip") if k not in rec]
    if missing:
        errs.append(f"{tag}: missing {missing}")
        return
    if not HANGUL.match(rec["hun"]) or len(rec["hun"]) > 10:
        errs.append(f"{tag}: hun {rec['hun']!r}")
    if len(rec["eum"]) != 1 or rec["eum"] not in readings(ch):
        errs.append(f"{tag}: eum {rec['eum']!r} not a known reading {sorted(readings(ch))}")
    if rec["formation"] not in FORMATION:
        errs.append(f"{tag}: formation {rec['formation']}")
    parts = rec["parts"]
    if not (1 <= len(parts) <= 3):
        errs.append(f"{tag}: parts count {len(parts)}")
    for p in parts:
        if not (p.get("c") and p.get("m") and p.get("role") in ROLES):
            errs.append(f"{tag}: part {p}")
        elif len(p["c"]) > 2 or len(p["m"]) > 14:
            errs.append(f"{tag}: part too long {p}")
    if rec["formation"] == "형성" and not any("소리" in p.get("role", "") for p in parts):
        errs.append(f"{tag}: 형성 needs a 소리 part")
    if not (50 <= len(rec["origin"]) <= 140):
        errs.append(f"{tag}: origin length {len(rec['origin'])} not in 50..140")
    if len(rec["words"]) != 3:
        errs.append(f"{tag}: needs exactly 3 words")
    for w in rec["words"]:
        word, rd = w.get("word", ""), w.get("reading", "")
        if not ALLHAN.match(word) or ch not in word or not (2 <= len(word) <= 4):
            errs.append(f"{tag}: word {word!r} must be 2-4 hanja containing {ch}")
            continue
        if len(rd) != len(word) or not HANGUL.match(rd):
            errs.append(f"{tag}: reading {word} {rd!r}")
            continue
        for i, c in enumerate(word):
            known = readings(c)
            if c == ch and rd[i] not in known:
                errs.append(f"{tag}: {word} reads {c} as {rd[i]}, expected {sorted(known)}")
            elif known and rd[i] not in known:
                errs.append(f"{tag}: {word} {rd}: {c} is not read {rd[i]} {sorted(known)}")
        if not (6 <= len(w.get("literal", "")) <= 40):
            errs.append(f"{tag}: literal length {word}")
        if not (6 <= len(w.get("meaning", "")) <= 34):
            errs.append(f"{tag}: meaning length {word} {len(w.get('meaning', ''))}")
    if len({w.get("word") for w in rec["words"]}) != len(rec["words"]):
        errs.append(f"{tag}: duplicate word")
    if not (15 <= len(rec["tip"]) <= 75):
        errs.append(f"{tag}: tip length {len(rec['tip'])}")


def main(paths):
    errs, seen = [], []
    full = not paths
    paths = paths or [str(ROOT / "data/content" / f"{g['id']}.json") for g in TAX["groups"]]
    for p in paths:
        if not Path(p).exists():
            errs.append(f"missing file {p}")
            continue
        for b in json.loads(Path(p).read_text(encoding="utf8")):
            sid = b.get("id")
            if sid not in SUBS:
                errs.append(f"unknown bundle {sid}")
                continue
            seen.append(sid)
            want = list(SUBS[sid]["chars"])
            got = [r.get("char") for r in b.get("chars", [])]
            if got != want:
                errs.append(f"{sid}: chars {''.join(map(str, got))} != taxonomy {''.join(want)}")
            if not (30 <= len(b.get("hook", "")) <= 110):
                errs.append(f"{sid}: hook length {len(b.get('hook', ''))} not in 30..110")
            news = b.get("news", "")
            plain = re.sub(r"\([^)]*\)", "", news)
            if not (60 <= len(plain) <= 170):
                errs.append(f"{sid}: news length {len(plain)} not in 60..170")
            marked = re.findall(r"([\u3400-\u9fff\uf900-\ufaff]+)\(([가-힣]+)\)", news)
            if len(marked) < 4 or any(len(a) != len(b_) for a, b_ in marked):
                errs.append(f"{sid}: news needs >=4 漢字(한글) pairs of equal length {marked}")
            for w, rd in marked:
                for c, s in zip(w, rd):
                    if readings(c) and s not in readings(c):
                        errs.append(f"{sid}: news {w}({rd}): {c} is not read {s}")
            used = {c for w, _ in marked for c in w} & set(want)
            if len(used) < 4:
                errs.append(f"{sid}: news uses only {len(used)} of the bundle's chars")
            for r in b.get("chars", []):
                check_char(sid, r, errs)
    if len(seen) != len(set(seen)):
        errs.append("duplicate bundle")
    if full and set(seen) != set(SUBS):
        errs.append(f"missing bundles {sorted(set(SUBS) - set(seen))}")
    print(f"{len(seen)} bundles checked, {len(errs)} errors")
    for e in errs:
        print("ERROR", e)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
