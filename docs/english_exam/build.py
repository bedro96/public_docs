#!/usr/bin/env python3
"""Build english-quiz.html: one offline file (data, CSS, JS and a subset font all inside).

Run from anywhere with a Python that has fontTools + brotli (the hanja venv works):
    ~/.venvs/hanja-app/bin/python docs/english_exam/build.py
    ~/.venvs/hanja-app/bin/python docs/english_exam/build.py --check          # scan data only, write nothing
    ~/.venvs/hanja-app/bin/python docs/english_exam/build.py --root tests/fixtures --out /tmp/eq/english-quiz.fixtures.html

What it picks up: every `dayA_B/data/words.json` + `dayA_B/data/cloze.json` pair under --root (default: this folder).
A folder missing either file, or with unreadable JSON, is skipped with a warning. The drop-down label comes from the
folder name (day3_4 -> "Day3 and 4"), sorted numerically, so adding a folder and rebuilding adds an option.

Why Python and not Node: the font is cut down to the glyphs the page can show (fontTools); Node has no equivalent.
The quiz logic itself (logic.js) is plain JavaScript shared with `node --test`.
"""
import argparse
import base64
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
FONT_REG = "/usr/share/fonts/truetype/nanum/NanumSquareRoundR.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf"
FOLDER_RE = re.compile(r"^day(\d+)_(\d+)$")  # keep in sync with parseSetFolder in logic.js
SCRIPT_PARTS = ("logic.js", "sprites.js", "app.js")  # order matters: app.js reads EQLogic / EQSprites
WORD_FIELDS = ("id", "en", "pos", "meanings", "example_en", "example_ko")
CLOZE_FIELDS = ("word", "text", "ko", "exclude")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")  # the HTML parser would do this too; the CSP hash must match


def discover(root: Path):
    """Return (sets, warnings). sets are sorted numerically by (A, B)."""
    sets, warnings = [], []
    if not root.is_dir():
        sys.exit(f"--root is not a folder: {root}")
    for d in sorted(root.iterdir()):
        m = FOLDER_RE.match(d.name)
        if not m or not d.is_dir():
            continue
        a, b = int(m.group(1)), int(m.group(2))
        words_p, cloze_p = d / "data" / "words.json", d / "data" / "cloze.json"
        missing = [p.name for p in (words_p, cloze_p) if not p.is_file()]
        if missing:
            warnings.append(f"skip {d.name}: {', '.join(missing)} missing")
            continue
        try:
            words = json.loads(words_p.read_text(encoding="utf-8"))
            cloze = json.loads(cloze_p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            warnings.append(f"skip {d.name}: unreadable JSON ({e})")
            continue
        if not isinstance(words, list) or not isinstance(cloze, list):
            warnings.append(f"skip {d.name}: words.json and cloze.json must both be arrays")
            continue
        sets.append({
            "key": d.name, "a": a, "b": b, "label": f"Day{a} and {b}",
            "words": [{k: w[k] for k in WORD_FIELDS if k in w} for w in words if isinstance(w, dict)],
            "cloze": [{k: c[k] for k in CLOZE_FIELDS if k in c} for c in cloze if isinstance(c, dict)],
        })
    sets.sort(key=lambda s: (s["a"], s["b"], s["key"]))
    for s in sets:
        del s["a"], s["b"]
    return sets, warnings


def ksx1001_hangul():
    """The 2,350 Hangul syllables of KS X 1001 (everyday names fit; a kid can type any of them as a nickname)."""
    out = []
    for hi in range(0xB0, 0xC9):
        for lo in range(0xA1, 0xFF):
            try:
                out.append(bytes([hi, lo]).decode("euc-kr"))
            except UnicodeDecodeError:
                pass
    return out


def used_chars(*texts):
    chars = set()
    for t in texts:
        chars.update(t)
    chars.update(chr(c) for c in range(0x20, 0x7F))
    chars.update(ksx1001_hangul())
    chars.update("·…—–→←↑↓●★♥▶◀「」『』“”‘’～ㆍ")
    return sorted(c for c in chars if c not in "\n\r\t\u00a0" and ord(c) >= 0x20)


def make_font(path, chars):
    tt = TTFont(path, recalcTimestamp=False)  # keep head.modified fixed: same input -> byte-identical HTML (clean git diffs)
    cmap = tt.getBestCmap()
    keep = [c for c in chars if ord(c) in cmap]
    missing = [c for c in chars if ord(c) not in cmap and ord(c) > 0x7F]
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "locl", "ccmp"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # keep the license / copyright strings
    opts.notdef_outline = True
    opts.hinting = False
    opts.recalc_timestamp = False
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(keep))
    sub.subset(tt)
    buf = io.BytesIO()
    tt.flavor = "woff2"
    tt.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii"), missing, len(buf.getvalue())


def sha_b64(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def run_data_check(root: Path, strict: bool) -> int:
    """Print the same report as `node check_data.js` (same rules as the page). Skipped quietly when node is missing."""
    node = shutil.which("node")
    if not node:
        print("note: node not found, data check skipped (run `node check_data.js` later)")
        return 0
    cmd = [node, str(HERE / "check_data.js"), "--root", str(root)] + (["--strict"] if strict else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.rstrip())
    if r.stderr.strip():
        print(r.stderr.rstrip(), file=sys.stderr)
    if r.returncode not in (0, 1):
        print(f"warning: check_data.js crashed (exit {r.returncode}); the data was NOT checked", file=sys.stderr)
        return 1 if strict else 0
    return r.returncode


# Things the page must never contain. The SVG namespace URI (createElementNS, never fetched) is the one allowed http://.
FORBIDDEN = ("http://", "https://", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function",
             "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "importScripts", "setAttribute(\"style\"", "setAttribute('style'")


def forbidden_in(code: str):
    body = code.replace("http://www.w3.org/2000/svg", "")
    found = [t for t in FORBIDDEN if t in body]
    if re.search(r"url\((?!\s*['\"]?data:)", body):
        found.append("url(non-data)")
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(HERE), help="folder holding the dayA_B/ folders (default: this folder)")
    ap.add_argument("--out", default=str(HERE / "english-quiz.html"), help="output HTML (default: english-quiz.html next to this script)")
    ap.add_argument("--check", action="store_true", help="scan and report the data only; write nothing")
    ap.add_argument("--strict", action="store_true", help="exit 1 when the data check has any warning")
    args = ap.parse_args()
    root, out = Path(args.root).resolve(), Path(args.out).resolve()

    sets, warnings = discover(root)
    for w in warnings:
        print("warning:", w)
    if not sets:
        sys.exit(f"no usable day*_*/data/{{words,cloze}}.json pair under {root}")
    print("sets:", ", ".join(f"{s['key']} -> {s['label']} ({len(s['words'])} words, {len(s['cloze'])} cloze)" for s in sets))
    code = run_data_check(root, args.strict)
    if args.check:
        sys.exit(code if args.strict else 0)
    if code and args.strict:
        sys.exit(code)

    css = read_text(HERE / "app.css")
    template = read_text(HERE / "template.html")
    js_parts = {n: read_text(HERE / n) for n in SCRIPT_PARTS}
    js = "\n".join(js_parts[n] for n in SCRIPT_PARTS)
    data_json = json.dumps({"v": 1, "sets": sets}, ensure_ascii=False, separators=(",", ":"))

    for part in (css, template, js):
        bad = forbidden_in(part)
        if bad:
            sys.exit(f"forbidden token in source: {bad}")
    for needle in ("</script", "<!--"):
        if needle in js:
            sys.exit(f"{needle!r} inside the script would break the inline <script>")

    chars = used_chars(data_json, css, js, template)
    reg, miss, n1 = make_font(FONT_REG, chars)
    bold, _, n2 = make_font(FONT_BOLD, chars)
    print(f"font: {len(chars)} glyphs -> regular {n1 / 1e3:.0f} KB, bold {n2 / 1e3:.0f} KB; not in font (falls back): {''.join(miss) or 'none'}")
    fonts = (
        "/* NanumSquareRound (c) NAVER Corp., SIL Open Font License 1.1, subset to the glyphs this page can show */\n"
        f"@font-face{{font-family:\"EQ Round\";font-weight:400;font-display:swap;src:url(data:font/woff2;base64,{reg}) format('woff2')}}\n"
        f"@font-face{{font-family:\"EQ Round\";font-weight:700 900;font-display:swap;src:url(data:font/woff2;base64,{bold}) format('woff2')}}\n"
    )
    style = fonts + css

    def safe(s):  # keep JSON inside <script> from ending the element
        return s.replace("</", "<\\/")

    csp = ("default-src 'none'; img-src data:; font-src data:; "
           f"style-src 'sha256-{sha_b64(style)}'; script-src 'sha256-{sha_b64(js)}'; base-uri 'none'; form-action 'none'")
    values = {"__CSP__": csp, "/*__STYLE__*/": style, "__DATA__": safe(data_json), "/*__SCRIPT__*/": js}
    for token in values:
        if template.count(token) != 1:
            sys.exit(f"template.html must contain {token} exactly once")
    html = re.sub("|".join(re.escape(t) for t in values), lambda m: values[m.group(0)], template)  # one pass: no re-substitution

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
