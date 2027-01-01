#!/usr/bin/env python3
"""Select the 1,200 "확장" chars that lift the book from the 교육부 1,800 to 3,000 chars -> data/ext_selection.json.

Inputs (data/raw/, git-ignored, re-download if missing)
  grade.csv                   github.com/rycont/hanja-grade-dataset hanja.csv = 한국어문회 급수별 배정한자 (훈·음 포함)
  Unihan_OtherMappings.txt    kJoyoKanji (Japanese 常用漢字)
  Unihan_DictionaryLikeData.txt  kGradeLevel (Hong Kong school grade 1-6)
  Unihan_Readings.txt         kHanyuPinlu (spoken-Chinese frequency counts)

Rule (every step is deterministic; the file is committed so the choice can be audited, only facts are stored)
  1. Pool = 한국어문회 3급 이하 ∪ 2급 ∪ 1급 (3,500자 이내) minus the 1,800.
  2. Drop chars that appear only as names (every 훈 of the 한국어문회 table is a 이름/성(姓) gloss) and chars whose form is
     in tools/bad_forms.py (simplified/shinjitai lookalikes such as 弁 豊 庄) because the content validator bans them.
  3. Take every remaining char of 3급II 이하 (already part of the school grades), then fill up to 1,200 from 2급 and 1급 by a
     newspaper-proxy score = 3*[常用漢字] + 2*[HK kGradeLevel present] + 1*log-scaled kHanyuPinlu (2급 is NOT favoured: it is mostly
     인명용 name characters such as 昊 旼 燦). No Korean newspaper corpus was measured: the score is only a proxy for "common in modern
     printed Sino-Korean/East-Asian vocabulary".
"""
import csv
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from bad_forms import BAD_FORMS  # noqa: E402

RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "ext_selection.json"
TARGET = 1200
# Chars with no score signal (not 常用漢字, no HK grade, no kHanyuPinlu) that were kept by hand because a newspaper compound
# is well known (e.g. 胱 膀胱, 痲 痲藥, 烙 烙印, 猖 猖獗, 忖 忖度). Everything else with score 0 was judged name-like or bookish.
CURATED = set("柑瞰諫腱叩痼梏戈匡胱魁鳩灸柩窘穹眷闕窺饉妓捺膿訥撻疸垈沌桐遁螺烙瀾礪漣斂燎琉戮肋躪痲娩蔓酩歿巫靡謗胚擘餠烽賻腑弗泌誹裨翡憊殯瀕祠蔘揷碩煽銑貰逍蕭蒐髓夙醇瑟媤弑諡燼鞍庵扼縊櫻倻揶孃奄諺繹硯淵曳裔梧奧墺甕訛莞倭猥夭迂耘隕苑踰諛蹂宥痍弛孕疵炙灼棧齋沮詛顚銓篆碇穽靖悌漕猝鍾疇誅嗾竣稷疹桎叉蹉撰纂饌篡僭懺滄娼猖瘠籤諂諜牒忖酋錐黜贅膵萃惻峙嗤痔熾鍼蟄楕擢憚眈苔跆褪悖貶剽楓瑕翰悍緘涵肛偕赫眩彗濠扈宦鰥廻誨膾麾諱勳薰匈姬痙悸脛膈疳鉀恪汲綺琵砒緋槨卦羹芥漑袴袈彊鵠棘矜衾剋涅弩撚駑罹嘉呑")
NAME_GLOSS = re.compile(r"이름|\(姓\)|성\(")


def unihan(fn, field):
    d = {}
    for ln in (RAW / fn).read_text(encoding="utf8").splitlines():
        if ln.startswith("#"):
            continue
        p = ln.split("\t")
        if len(p) >= 3 and p[1] == field:
            d[chr(int(p[0][2:], 16))] = p[2]
    return d


def parse_meaning(s):
    """'[[['수레', '사람이름'], ['가']], [['장사'], ['고']]]' -> [([훈...], [음...]), ...]"""
    import ast
    try:
        return [(list(a), list(b)) for a, b in ast.literal_eval(s)]
    except (ValueError, SyntaxError):
        return []


def main():
    base = json.loads((ROOT / "data" / "chars_base.json").read_text(encoding="utf8"))
    core = {unicodedata.normalize("NFC", c) for c, r in base.items() if r.get("level") in ("mid", "high")}
    joyo = unihan("Unihan_OtherMappings.txt", "kJoyoKanji")
    hkg = unihan("Unihan_DictionaryLikeData.txt", "kGradeLevel")
    pinlu = unihan("Unihan_Readings.txt", "kHanyuPinlu")

    rows = {}
    for r in csv.DictReader((RAW / "grade.csv").open(encoding="utf8")):
        rows.setdefault(unicodedata.normalize("NFC", r["hanja"]), r)

    def freq(ch):
        return sum(int(n) for n in re.findall(r"\((\d+)\)", pinlu.get(ch, "")))

    pool, dropped = [], {"name_only": [], "bad_form": []}
    for ch, r in rows.items():
        if ch in core or r["level"] in ("특급", "특급Ⅱ"):
            continue
        groups = parse_meaning(r["meaning"])
        gl = [g for hun, _ in groups for g in hun]
        if gl and all(NAME_GLOSS.search(g) for g in gl):
            dropped["name_only"].append(ch)
            continue
        if ch in BAD_FORMS:
            dropped["bad_form"].append(ch)
            continue
        pool.append(ch)

    def score(ch):
        sc = 3 * (ch in joyo) + 2 * (ch in hkg) + min(1.0, math.log10(1 + freq(ch)) / 4)
        return sc if sc > 0 or ch not in CURATED else 0.3

    must = [c for c in pool if rows[c]["level"] not in ("1급", "2급")]
    rest = sorted((c for c in pool if rows[c]["level"] in ("1급", "2급") and score(c) > 0), key=lambda c: (-score(c), rows[c]["level"] != "2급", ord(c)))
    chosen = must + rest[: max(0, TARGET - len(must))]
    chosen = chosen[:TARGET]
    chosen.sort(key=ord)

    out = {}
    for ch in chosen:
        r = rows[ch]
        groups = parse_meaning(r["meaning"])
        eum, hun = [], []
        for h, e in groups:
            for x in e:
                if x not in eum:
                    eum.append(x)
            for x in h:
                if x not in hun:
                    hun.append(x)
        out[ch] = {"grade": r["level"], "eum": eum or [r["main_sound"]], "hun_ref": hun,
                   "score": round(score(ch), 2), "joyo": ch in joyo}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf8")
    by = {}
    for v in out.values():
        by[v["grade"]] = by.get(v["grade"], 0) + 1
    print(f"pool {len(pool)}, dropped name-only {len(dropped['name_only'])}, bad-form {len(dropped['bad_form'])} {''.join(dropped['bad_form'])}")
    print(f"must-take (3급II 이하): {len(must)}; from 2급/1급: {len(chosen) - len(must)} of {len(rest)} ")
    print(f"selected {len(out)}: {by}; 常用漢字 in selection {sum(v['joyo'] for v in out.values())}")
    print("left out of 2급/1급:", "".join(rest[TARGET - len(must):][:60]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
