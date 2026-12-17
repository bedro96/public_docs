#!/usr/bin/env python3
"""Validate hanja/data/content/*.json against CONTENT_SPEC.md (schema + length budgets + data facts).

usage: python3 tools/validate_content.py [file.json ...]    (default: every file in data/content)
exit 1 on any ERROR. WARN lines are advisory.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = {r["no"]: r for r in json.loads((ROOT / "data" / "radicals_base.json").read_text(encoding="utf8"))}
EDU = json.loads((ROOT / "data" / "edu1800.json").read_text(encoding="utf8"))
HANGUL = re.compile(r"^[가-힣\s·,()/~]+$")
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")
USAGE = {"modern", "limited", "archaic", "dead"}
FORMATION = {"상형", "지사", "회의", "형성", "기타"}
SIMPLIFIED_OR_JP = set("爲愛國學體氣會當對發變來樂萬無參實藝點惡區聲處驛禮號")  # not simplified: these are *traditional* -> fine
# characters that would reveal Japanese shinjitai / PRC simplified forms inside Korean text
BAD_FORMS = set("国学体气会当对发变来乐万无参实艺点恶区声处驿礼号爱为门马鸟鱼车贝见长页风飞韦")  # simplified only (言·食 are valid traditional forms)


def check(rec, errs, warns):
    no = rec.get("no")
    tag = f"#{no} {rec.get('char')}"
    base = BASE.get(no)
    if not base:
        errs.append(f"{tag}: unknown radical no"); return
    if rec.get("char") != base["char"]:
        errs.append(f"{tag}: char != base {base['char']}")
    for k in ("hun_eum", "names", "usage", "usage_note", "formation", "origin", "variants", "family", "words", "tips",
              "confusable", "expand", "scene"):
        if k not in rec:
            errs.append(f"{tag}: missing {k}")
    if errs and any(e.startswith(tag) and "missing" in e for e in errs):
        return
    rare = rec["usage"] in ("archaic", "dead") or base["edu_member_count"] == 0
    if rec["usage"] not in USAGE:
        errs.append(f"{tag}: usage {rec['usage']}")
    if rec["usage"] != "modern" and not rec["usage_note"].strip():
        errs.append(f"{tag}: usage_note required when usage != modern")
    if rec["formation"] not in FORMATION:
        errs.append(f"{tag}: formation {rec['formation']}")
    if not HANGUL.match(rec["hun_eum"]):
        errs.append(f"{tag}: hun_eum must be hangul only: {rec['hun_eum']!r}")
    lim_origin = 90 if rare else 150
    if len(rec["origin"]) > lim_origin:
        errs.append(f"{tag}: origin {len(rec['origin'])} > {lim_origin}")
    if len(rec["origin"]) < 25:
        errs.append(f"{tag}: origin too short")
    if len(rec["variants"]) > 3:
        errs.append(f"{tag}: >3 variants")
    for v in rec["variants"]:
        if not (v.get("form") and v.get("name") and v.get("where")):
            errs.append(f"{tag}: variant incomplete {v}")
        elif len(v["name"]) + len(v["where"]) > 24:
            errs.append(f"{tag}: variant name+where > 24 {v}")
    lo, hi = (2, 3) if rare else (4, 5)
    if not (lo <= len(rec["family"]) <= hi):
        errs.append(f"{tag}: family count {len(rec['family'])} not in {lo}..{hi}")
    in_edu = 0
    for f in rec["family"]:
        if not HAN.match(f.get("char", "")) or len(f["char"]) != 1:
            errs.append(f"{tag}: family char invalid {f}"); continue
        if not HANGUL.match(f.get("hun_eum", "")):
            errs.append(f"{tag}: family hun_eum not hangul {f}")
        if len(f.get("why", "")) > 38 or len(f.get("why", "")) < 4:
            errs.append(f"{tag}: family why length {len(f.get('why',''))} {f['char']}")
        if f["char"] in EDU:
            in_edu += 1
    if base["edu_member_count"] >= 3 and in_edu < min(3, len(rec["family"])):
        warns.append(f"{tag}: only {in_edu} family chars from the 1800 list (members={base['edu_member_count']})")
    lo, hi = (2, 2) if rare else (3, 4)
    if not (lo <= len(rec["words"]) <= hi):
        errs.append(f"{tag}: words count {len(rec['words'])} not in {lo}..{hi}")
    for w in rec["words"]:
        if not HAN.search(w.get("word", "")):
            errs.append(f"{tag}: word has no hanja {w}")
        if not HANGUL.match(w.get("reading", "")):
            errs.append(f"{tag}: word reading {w}")
        if len(w.get("meaning", "")) > 24 or not w.get("meaning"):
            errs.append(f"{tag}: word meaning length {w}")
    lo, hi = (1, 1) if rare else (2, 2)
    if not (lo <= len(rec["tips"]) <= hi):
        errs.append(f"{tag}: tips count {len(rec['tips'])} not in {lo}..{hi}")
    for t in rec["tips"]:
        if len(t) > 70 or len(t) < 10:
            errs.append(f"{tag}: tip length {len(t)}")
    if len(rec["confusable"]) > 1:
        errs.append(f"{tag}: >1 confusable")
    for c in rec["confusable"]:
        if len(c.get("diff", "")) > 60 or not HAN.match(c.get("char", "")):
            errs.append(f"{tag}: confusable invalid {c}")
    if len(rec["expand"]) > 70 or len(rec["expand"]) < 10:
        errs.append(f"{tag}: expand length {len(rec['expand'])}")
    if len(rec["usage_note"]) > 40:
        errs.append(f"{tag}: usage_note > 40")
    blob = json.dumps(rec, ensure_ascii=False)
    sc = rec["scene"]
    if sc and (len(sc) > 160 or HAN.search(sc) or re.search(r"[가-힣]", sc)
               or re.search(r"\b(text|letter|character|calligraphy|kanji|hanja|sign|word)s?\b", sc, re.I)):
        errs.append(f"{tag}: scene must be English <=160 chars with no text/letter/character words: {sc!r}")
    if not sc and rec["formation"] in ("상형", "회의") and base["strokes"] > 1 and rec["usage"] != "dead":
        warns.append(f"{tag}: concrete radical without scene")
    # a radical's own character (e.g. 气, which is also a simplified form) is legitimate
    bad = sorted((set(blob) & BAD_FORMS) - set(rec.get("char", "")))
    if bad:
        errs.append(f"{tag}: simplified-Chinese forms present {bad}")
    if base["edu_member_count"] >= 20 and str(base["edu_member_count"]) not in rec["expand"]:
        warns.append(f"{tag}: expand should cite edu_member_count={base['edu_member_count']}")


def main(paths):
    errs, warns, seen = [], [], []
    for p in paths:
        data = json.loads(Path(p).read_text(encoding="utf8"))
        for rec in data:
            seen.append(rec.get("no"))
            check(rec, errs, warns)
    dup = {n for n in seen if seen.count(n) > 1}
    if dup:
        errs.append(f"duplicate radical numbers: {sorted(dup)}")
    print(f"{len(seen)} radicals checked, {len(errs)} errors, {len(warns)} warnings")
    for w in warns:
        print("WARN ", w)
    for e in errs:
        print("ERROR", e)
    return 1 if errs else 0


if __name__ == "__main__":
    args = sys.argv[1:] or sorted(str(p) for p in (ROOT / "data" / "content").glob("*.json"))
    sys.exit(main(args))
