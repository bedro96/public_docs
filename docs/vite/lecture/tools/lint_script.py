#!/usr/bin/env python3
"""Lint lecture narration scripts in content/script/*.json.

Usage: python3 tools/lint_script.py [files...]      (default: every content/script/*.json)

Script file format:
  {"slides": [{"n": 5, "text": "Korean narration with {Vite|비트} markup."}, ...]}

Markup  {표시|발음}  = subtitle shows 표시, the TTS reads 발음.
Rules (errors fail the run, warnings are advisory):
  * Every Latin letter, digit and symbol that is not plain Korean punctuation must be inside
    {display|speak}; the speak part may contain only Hangul, spaces and , . ? !
  * The same display text must always use the same speak text (across all files).
  * 3-9 sentences; each sentence 8-130 display chars; spoken length 120-480 chars
    (cover/closing 80-300). Target is 220-380.
  * No URLs, no file paths, no markdown, no "슬라이드 N" numbering talk.
"""
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = re.compile(r"\{([^{}|]+)\|([^{}|]+)\}")
OUTSIDE_OK = re.compile(r"^[가-힣\s,.?!'\"‘’“”…~]*$")
SPEAK_OK = re.compile(r"^[가-힣\s,.?!]*$")
SENT_SPLIT = re.compile(r"(?<=[.?!])\s+")


def display_text(t):
    return MARK.sub(lambda m: m.group(1), t)


def speak_text(t):
    return MARK.sub(lambda m: m.group(2), t)


def lint(files):
    errs, warns, mapping, seen = [], [], {}, {}
    for f in files:
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        for s in data["slides"]:
            n, t = s["n"], s["text"]
            tag = f"{Path(f).name}#{n}"
            if n in seen:
                errs.append(f"{tag}: duplicate slide number (also in {seen[n]})")
            seen[n] = Path(f).name
            for m in MARK.finditer(t):
                d, sp = m.group(1).strip(), m.group(2).strip()
                if not SPEAK_OK.match(sp):
                    errs.append(f"{tag}: speak part must be Hangul only: {{{d}|{sp}}}")
                if mapping.setdefault(d, (sp, tag))[0] != sp:
                    errs.append(f"{tag}: '{d}' read as '{sp}' but '{mapping[d][0]}' in {mapping[d][1]}")
            outside = MARK.sub("", t)
            if "{" in outside or "}" in outside or "|" in outside:
                errs.append(f"{tag}: unbalanced {{display|speak}} markup")
            if not OUTSIDE_OK.match(outside):
                bad = sorted(set(re.sub(r"[가-힣\s,.?!'\"‘’“”…~]", "", outside)))
                errs.append(f"{tag}: characters outside markup that TTS will misread: {''.join(bad)!r}")
            disp, spk = display_text(t), speak_text(t)
            if re.search(r"https?://|\.(js|ts|json|md|mjs)\b|슬라이드\s*\d|\*\*|`", re.sub(r"\b(Next|Node|Vue|Nuxt|Express)\.js\b", r"\1", disp)):
                errs.append(f"{tag}: URL/path/markdown/slide-number talk is not allowed")
            sents = [x for x in SENT_SPLIT.split(disp.strip()) if x]
            edge = n in (1, 89)
            lo, hi = (80, 300) if edge else (120, 480)
            L = len(re.sub(r"\s", "", spk)) + spk.count(" ")
            if not (lo <= len(spk) <= hi):
                errs.append(f"{tag}: spoken length {len(spk)} outside {lo}-{hi}")
            elif not (220 <= len(spk) <= 380) and not edge:
                warns.append(f"{tag}: spoken length {len(spk)} (target 220-380)")
            if not (2 if edge else 3) <= len(sents) <= 9:
                errs.append(f"{tag}: {len(sents)} sentences (need 3-9)")
            for x in sents:
                if not (8 <= len(x) <= 130):
                    errs.append(f"{tag}: sentence length {len(x)}: {x[:40]}…")
                if not re.search(r"[.?!]$", x):
                    errs.append(f"{tag}: sentence must end with . ? or ! : {x[-20:]}")
    return errs, warns, seen


def main():
    files = sys.argv[1:] or sorted(glob.glob(str(ROOT / "content" / "script" / "*.json")))
    if not files:
        print("no script files")
        return 1
    errs, warns, seen = lint(files)
    for w in warns:
        print("warn:", w)
    for e in errs:
        print("ERROR:", e)
    total = sum(len(speak_text(s["text"])) for f in files for s in json.loads(Path(f).read_text(encoding="utf-8"))["slides"])
    print(f"{len(seen)} slides, {total} spoken chars (~{total / 6.8 / 60:.1f} min), {len(errs)} errors, {len(warns)} warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
