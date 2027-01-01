#!/usr/bin/env python3
"""Build hanja-sangyong.html: ONE offline file (data + CSS + JS + a woff2 font subset, all inline).

Run from anywhere with a Python that has fontTools and brotli (Pillow is not needed):
    ~/.venvs/hanja-app/bin/python build_app.py                 # reads ../data, writes ../hanja-sangyong.html
    ~/.venvs/hanja-app/bin/python build_app.py --check         # validate data only, write nothing
    ~/.venvs/hanja-app/bin/python build_app.py --strict        # require all 3,000 chars (1,800 core + 1,200 ext), every bundle written
    ~/.venvs/hanja-app/bin/python build_app.py --strict --allow-partial   # same, but ext chars/bundles may still lack content
    ~/.venvs/hanja-app/bin/python build_app.py --bundles B --content-dir C --base R --out O   # other inputs

Why one file: the other lessons in docs/ are single HTML files that open from disk or GitHub Pages without
a network, so this reader is too. The font is Noto Serif CJK KR cut to the glyphs the app can draw (every
hanja of the book plus every character that occurs in the data, CSS, JS and template), so the embedded
font stays small. A bold face is cut to Hangul, Latin and a few display hanja only; hanja that are asked
for in bold fall back to the regular face (faux bold), which keeps the file under budget.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # docs/hanja-sangyong
FONT_REG = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"
FONT_BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
KR_NAME = "Noto Serif CJK KR"
FONT_CACHE = Path(os.environ.get("HANJA_FONT_CACHE", Path.home() / ".cache" / "hanja-sangyong-fonts"))
BUDGET = 5_000_000
CORE_N, EXT_N = 1800, 1200  # 교육부 한문교육용 기초한자 (tier "core") + 확장 (tier "ext", chars_base level "ext")

# (id, name, emblem, blurb) in the order of CONTENT_SPEC.md; the emblem is drawn large on the desk card.
DESKS = [
    ("pol", "정치·행정", "政", "선거 · 국회 · 정부 · 행정"),
    ("eco", "경제·산업·금융", "經", "경기 · 기업 · 금융 · 무역"),
    ("soc", "사회·법·사건사고", "社", "법 · 재판 · 사건 · 사고"),
    ("int", "국제·외교·안보", "際", "외교 · 안보 · 전쟁 · 협상"),
    ("cul", "문화·교육·종교·예술", "文", "교육 · 예술 · 종교 · 학문"),
    ("sci", "과학·기술·자연·환경", "科", "과학 · 기술 · 자연 · 환경"),
    ("med", "건강·인체·의료", "醫", "몸 · 병 · 병원 · 약"),
    ("liv", "생활·가정·인물·관계", "生", "집 · 가족 · 사람 · 관계"),
    ("num", "수·시간·방향·위치·정도", "數", "수 · 때 · 방향 · 정도"),
    ("act", "행위·상태", "動", "행동 · 상태 · 감정 · 성품"),
]
DESK_IDS = [d[0] for d in DESKS]
FORMATIONS = {"상형", "지사", "회의", "형성", "기타"}
ROLES = {"뜻", "음", "모양"}
LIMITS = {"name": 14, "theme": 40, "headline.text": 36, "headline.gloss": 50, "story": 110, "structure": 90,
          "parts.note": 20, "origin": 60, "meaning": 22, "news": 36, "tip": 60, "confusable.diff": 50}
# characters the UI draws itself (title, emblems, punctuation, symbols) besides the data
EXTRA_GLYPHS = "常用漢字박살내기·…—–→←↑↓●★◀▶「」『』“”‘’①②③④⑤⑥⑦⑧⑨✓×÷±※▲▼◆■□○◎ 년월일요화수목금토"  # the last run is the date line, built at run time
BOLD_HANJA = "常用漢字" + "".join(d[2] for d in DESKS)


def default_paths():
    return dict(bundles=ROOT / "data/bundles.json", content_dir=ROOT / "data/content",
                base=ROOT / "data/chars_base.json", out=ROOT / "hanja-sangyong.html")


class Problems:
    def __init__(self):
        self.errors, self.warnings = [], []

    def err(self, msg):
        self.errors.append(msg)

    def warn(self, msg):
        self.warnings.append(msg)


def load_inputs(paths, P):
    for k in ("bundles", "base"):
        if not Path(paths[k]).exists():
            sys.exit(f"missing input: {paths[k]}")
    base = json.loads(Path(paths["base"]).read_text(encoding="utf-8"))
    bundles = json.loads(Path(paths["bundles"]).read_text(encoding="utf-8"))
    content = {}
    cdir = Path(paths["content_dir"])
    for f in sorted(cdir.glob("*.json")) if cdir.exists() else []:
        try:
            recs = json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            P.err(f"{f.name}: invalid JSON ({e})")
            continue
        for rec in recs:
            bid = rec.get("id")
            if bid in content:
                P.err(f"{f.name}: duplicate content for bundle {bid}")
            content[bid] = rec
    return base, bundles, content


def s(v):
    return v.strip() if isinstance(v, str) else ""


def char_rec(r, bid, alias_to_char):
    """Compact per-char record. lv: m (중학) / h (고교) / e (확장, with its 한국어문회 급수 in g)."""
    ph = (r.get("mmh") or {}).get("phonetic")
    lv = "e" if r.get("level") == "ext" else "m" if r.get("level") == "mid" else "h"
    out = {"e": list(r["eum"]), "lv": lv, "s": r.get("strokes"), "r": r.get("radical") or "",
           "ph": alias_to_char.get(ph, ph) if ph else None, "b": bid}
    if lv == "e" and s(r.get("grade")):
        out["g"] = s(r["grade"])
    return out


def check_len(P, where, key, text):
    lim = LIMITS.get(key)
    if lim and len(text) > lim:
        P.warn(f"{where}: {key} is {len(text)} chars (limit {lim})")


def compact_char(P, bid, c, eum, rec):
    """Validate one content char record and return its compact form; None if unusable."""
    where = f"{bid}/{c}"
    need = ["hun_eum", "formation", "structure", "tip"]
    for k in need:
        if not s(rec.get(k)):
            P.err(f"{where}: empty {k}")
    hun = s(rec.get("hun_eum"))
    if hun and hun.split()[-1] not in eum:
        P.err(f"{where}: hun_eum '{hun}' does not end with the eum {'/'.join(eum)}")
    if rec.get("formation") not in FORMATIONS:
        P.err(f"{where}: formation '{rec.get('formation')}' not in {sorted(FORMATIONS)}")
    parts = rec.get("parts") or []
    if not 1 <= len(parts) <= 3:
        P.err(f"{where}: parts must have 1-3 entries")
    for p in parts:
        if p.get("role") not in ROLES or not s(p.get("part")) or not s(p.get("note")):
            P.err(f"{where}: bad part {p}")
        check_len(P, where, "parts.note", s(p.get("note")))
    words = rec.get("words") or []
    if not 1 <= len(words) <= 3:
        P.err(f"{where}: words must have 2-3 entries (got {len(words)})")
    for w in words:
        for k in ("word", "reading", "meaning", "news"):
            if not s(w.get(k)):
                P.err(f"{where}: word entry missing {k}: {w}")
        check_len(P, where, "meaning", s(w.get("meaning")))
        check_len(P, where, "news", s(w.get("news")))
    for k in ("structure", "origin", "tip"):
        check_len(P, where, k, s(rec.get(k)))
    out = {"h": hun, "f": s(rec.get("formation")), "st": s(rec.get("structure")),
           "p": [[s(p.get("part")), s(p.get("role")), s(p.get("note"))] for p in parts],
           "w": [[s(w.get("word")), s(w.get("reading")), s(w.get("meaning")), s(w.get("news"))] for w in words],
           "t": s(rec.get("tip"))}
    if s(rec.get("origin")):
        out["o"] = s(rec["origin"])
    cf = rec.get("confusable")
    if cf:
        if not s(cf.get("char")) or not s(cf.get("diff")):
            P.err(f"{where}: confusable needs char and diff")
        else:
            out["cf"] = [s(cf["char"]), s(cf["diff"])]
            check_len(P, where, "confusable.diff", s(cf["diff"]))
    return out


def compose(base, bundles, content, P, strict, partial=False):
    alias_to_char = {v["mmh_alias"]: k for k, v in base.items() if v.get("mmh_alias")}
    seen = {}
    out_bundles, chars, order = [], {}, []
    ids = set()
    for b in bundles:
        bid = b.get("id")
        if bid in ids:
            P.err(f"duplicate bundle id {bid}")
        ids.add(bid)
        if b.get("desk") not in DESK_IDS:
            P.err(f"bundle {bid}: unknown desk {b.get('desk')}")
        text = b.get("chars", "")
        tier = b.get("tier") or ("ext" if text and all(base.get(c, {}).get("level") == "ext" for c in text) else "core")
        if tier not in ("core", "ext"):
            P.err(f"bundle {bid}: unknown tier {tier}")
        rec = content.get(bid)
        if rec is not None:
            if rec.get("desk") != b.get("desk"):
                P.err(f"{bid}: content desk {rec.get('desk')} != bundles desk {b.get('desk')}")
            got = "".join(x.get("char", "") for x in rec.get("chars", []))
            if got != text:
                P.err(f"{bid}: content chars '{got}' differ from bundles chars '{text}'")
                rec = None
        for c in text:
            if c not in base:
                P.err(f"bundle {bid}: {c} (U+{ord(c):04X}) is not in chars_base")
            if c in seen:
                P.err(f"{c} is in both {seen[c]} and {bid}")
            seen[c] = bid
        by_char = {x["char"]: x for x in rec["chars"]} if rec else {}
        for c in text:
            if c in base and (base[c].get("level") == "ext") != (tier == "ext"):
                P.err(f"bundle {bid}: {c} is a {'ext' if base[c].get('level') == 'ext' else 'core'} char but the bundle tier is {tier}")
            if c in base and c not in chars:
                r = base[c]
                chars[c] = char_rec(r, bid, alias_to_char)
                if c in by_char:
                    chars[c]["x"] = compact_char(P, bid, c, r["eum"], by_char[c])
                order.append(c)
        ob = {"id": bid, "desk": b.get("desk"), "name": s(rec.get("name")) if rec and s(rec.get("name")) else s(b.get("name")),
              "theme": s(rec.get("theme")) if rec and s(rec.get("theme")) else s(b.get("theme")), "c": text, "w": rec is not None}
        if tier == "ext":
            ob["ext"] = 1
        if rec is not None:
            hl = rec.get("headline") or {}
            if not s(hl.get("text")) or not s(hl.get("gloss")) or not s(rec.get("story")):
                P.err(f"{bid}: headline.text, headline.gloss and story are required")
            ob["hl"] = [s(hl.get("text")), s(hl.get("gloss"))]
            ob["story"] = s(rec.get("story"))
            for k, v in (("name", ob["name"]), ("theme", ob["theme"]), ("headline.text", ob["hl"][0]),
                         ("headline.gloss", ob["hl"][1]), ("story", ob["story"])):
                check_len(P, bid, k, v)
        out_bundles.append(ob)
    for bid in content:
        if bid not in ids:
            P.err(f"content for unknown bundle {bid}")
    loose = [c for c in base if c not in seen]
    for c in loose:
        chars[c] = char_rec(base[c], None, alias_to_char)
        order.append(c)
    loose_core = [c for c in loose if chars[c]["lv"] != "e"]
    loose_ext = [c for c in loose if chars[c]["lv"] == "e"]
    if loose:
        # --allow-partial only forgives ext chars that have no bundle yet; core chars must always be bundled under --strict
        fatal = strict and bool(loose_core if partial else loose)
        (P.err if fatal else P.warn)(f"{len(loose)} chars of chars_base are in no bundle ({len(loose_ext)} ext, {len(loose_core)} core; e.g. {''.join(loose[:12])})")
    written = sum(1 for c in chars.values() if "x" in c)
    core_all = [c for c in chars.values() if c["lv"] != "e"]
    ext_all = [c for c in chars.values() if c["lv"] == "e"]
    core_w = sum(1 for c in core_all if "x" in c)
    ext_w = sum(1 for c in ext_all if "x" in c)
    if strict:
        if len(core_all) != CORE_N or len(ext_all) != EXT_N:
            P.err(f"strict: chars_base has {len(core_all)} core + {len(ext_all)} ext chars, expected {CORE_N} + {EXT_N}")
        if core_w != len(core_all):
            P.err(f"strict: {len(core_all) - core_w} core chars have no content")
        if ext_w != len(ext_all):
            (P.warn if partial else P.err)(f"strict: {len(ext_all) - ext_w} ext chars have no content "
                                           f"({sum(1 for b in out_bundles if b.get('ext') and not b['w'])} ext bundles unwritten)")
        for d in DESK_IDS:
            if not any(b["desk"] == d for b in out_bundles):
                P.err(f"strict: desk {d} has no bundle")
    desks = [{"id": i, "name": n, "em": e, "blurb": bl} for i, n, e, bl in DESKS]
    return {"desks": desks, "bundles": out_bundles, "chars": chars, "order": order}, (written, core_w, len(core_all), ext_w, len(ext_all))


def glyph_text(*texts):
    chars = set(EXTRA_GLYPHS)
    for t in texts:
        chars.update(t)
    chars.update(chr(c) for c in range(0x20, 0x7F))
    return sorted(c for c in chars if ord(c) >= 0x20 and c not in "\u00a0\u200b")


_CMAPS = {}


def source_font(ttc):
    from fontTools.ttLib import TTCollection
    if ttc not in _CMAPS:
        _CMAPS[ttc] = next(f for f in TTCollection(ttc).fonts if f["name"].getDebugName(4).startswith(KR_NAME))
    return _CMAPS[ttc]


def font_b64(ttc, glyphs, fast):
    """Return (base64 woff2, glyphs the source font lacks). Subsets are cached by glyph set because brotli -q11 is slow."""
    from fontTools import subset
    cmap = source_font(ttc).getBestCmap()
    keep = [c for c in glyphs if ord(c) in cmap]
    missing = [c for c in glyphs if ord(c) not in cmap]
    key = hashlib.sha256((ttc + "".join(glyphs) + ("f" if fast else "q")).encode("utf-8")).hexdigest()[:24]
    cached = FONT_CACHE / f"{key}.b64"
    if cached.exists() and not fast:
        return cached.read_text(), missing
    from fontTools.ttLib import TTCollection
    tt = next(f for f in TTCollection(ttc).fonts if f["name"].getDebugName(4).startswith(KR_NAME))
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "locl", "vert", "vrt2", "ccmp"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    opts.notdef_outline = True
    opts.hinting = False
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(keep))
    sub.subset(tt)
    if fast:  # dev builds: much quicker brotli, slightly larger font
        import brotli
        from fontTools.ttLib import woff2
        real = brotli.compress
        woff2.brotli = type("B", (), {"compress": staticmethod(lambda d, mode=0, quality=5, **k: real(d, mode=mode, quality=5)),
                                      "decompress": staticmethod(brotli.decompress), "MODE_FONT": brotli.MODE_FONT})
    buf = io.BytesIO()
    tt.flavor = "woff2"
    tt.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    if not fast:
        FONT_CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_text(b64)
    return b64, missing


def main():
    d = default_paths()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundles", default=str(d["bundles"]))
    ap.add_argument("--content-dir", default=str(d["content_dir"]))
    ap.add_argument("--base", default=str(d["base"]))
    ap.add_argument("--out", default=str(d["out"]))
    ap.add_argument("--check", action="store_true", help="validate the data only")
    ap.add_argument("--strict", action="store_true", help="require all 3,000 chars (1,800 core + 1,200 ext) bundled and written, every desk filled")
    ap.add_argument("--allow-partial", action="store_true", help="with --strict: ext chars may still lack content or a bundle (core must be complete)")
    ap.add_argument("--gzip", choices=("auto", "on", "off"), default="auto", help="embed the data gzip-compressed (auto: only if the plain build is over budget)")
    ap.add_argument("--fast", action="store_true", help="dev build: quicker, larger font compression, no font cache")
    args = ap.parse_args()

    P = Problems()
    paths = dict(bundles=args.bundles, content_dir=args.content_dir, base=args.base)
    base, bundles, content = load_inputs(paths, P)
    data, (written, core_w, core_n, ext_w, ext_n) = compose(base, bundles, content, P, args.strict, args.allow_partial)
    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    nb_ext = sum(1 for b in data["bundles"] if b.get("ext"))
    print(f"chars {len(data['chars'])} ({written} written: core {core_w}/{core_n}, ext {ext_w}/{ext_n}), bundles {len(data['bundles'])} "
          f"({sum(1 for b in data['bundles'] if b['w'])} written, {nb_ext} ext), data {len(data_json.encode('utf-8')) / 1e6:.2f} MB")
    for w in P.warnings[:20]:
        print("WARN ", w)
    if len(P.warnings) > 20:
        print(f"WARN  … and {len(P.warnings) - 20} more")
    if P.errors:
        for e in P.errors[:40]:
            print("ERROR", e)
        sys.exit(f"{len(P.errors)} data errors")
    if args.check:
        return

    css = (HERE / "app.css").read_text(encoding="utf-8")
    js = (HERE / "app.js").read_text(encoding="utf-8")
    template = (HERE / "template.html").read_text(encoding="utf-8")
    glyphs = glyph_text(data_json, css, js, template)
    bold_glyphs = sorted(set(c for c in glyphs if ord(c) < 0x2E80 or 0x3130 <= ord(c) <= 0x318F or 0xAC00 <= ord(c) <= 0xD7A3 or c in BOLD_HANJA))
    reg, miss = font_b64(FONT_REG, glyphs, args.fast)
    bold, _ = font_b64(FONT_BOLD, bold_glyphs, args.fast)
    hanja_missing = [c for c in miss if ord(c) > 0x2FF]
    print(f"font glyphs {len(glyphs)} (bold {len(bold_glyphs)}); regular {len(reg) * 3 // 4 / 1e3:.0f} KB, bold {len(bold) * 3 // 4 / 1e3:.0f} KB; "
          f"missing in the source font: {''.join(hanja_missing) or 'none'}")
    if hanja_missing:
        sys.exit("glyphs missing in Noto Serif CJK KR would show as tofu: " + "".join(hanja_missing))
    fonts = (
        "/* Noto Serif CJK KR (SIL Open Font License 1.1), subset to the glyphs this app can draw */\n"
        f"@font-face{{font-family:HanjaSerif;font-weight:400;font-display:swap;src:url(data:font/woff2;base64,{reg}) format('woff2')}}\n"
        f"@font-face{{font-family:HanjaSerifB;font-weight:700;font-display:swap;src:url(data:font/woff2;base64,{bold}) format('woff2')}}"
    )
    script_hash = base64.b64encode(hashlib.sha256(js.encode("utf-8")).digest()).decode("ascii")
    csp = ("default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; "
           f"script-src 'sha256-{script_hash}'; base-uri 'none'; form-action 'none'")

    def safe(t):  # keep JSON inside <script> from ending the element
        return t.replace("</", "<\\/")

    total = f"{len(data['chars']):,}"

    def assemble(enc, payload):
        return (template.replace("__TOTAL__", total).replace("__CSP__", csp).replace("/*__FONTS__*/", fonts).replace("/*__CSS__*/", css)
                .replace("__ENC__", enc).replace("__DATA__", payload).replace("/*__SCRIPT__*/", js))

    html = assemble("json", safe(data_json))
    body = html.replace("http://www.w3.org/2000/svg", "")
    for bad in ("http://", "https://", "innerHTML", "eval(", "fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket"):
        if bad in body:
            sys.exit(f"forbidden token in output: {bad}")
    # Plain JSON is the most robust form; gzip (+ DecompressionStream in the browser) is only the way out when the budget is exceeded.
    if args.gzip == "on" or (args.gzip == "auto" and len(html.encode("utf-8")) > BUDGET):
        packed = base64.b64encode(gzip.compress(data_json.encode("utf-8"), 9, mtime=0)).decode("ascii")
        print(f"data compressed with gzip: {len(data_json.encode('utf-8')) / 1e6:.2f} MB -> {len(packed) / 1e6:.2f} MB (base64)")
        html = assemble("gzip", packed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    size = out.stat().st_size
    print(f"wrote {out} ({size / 1e6:.2f} MB)")
    if size > BUDGET:
        sys.exit(f"over the {BUDGET / 1e6:.0f} MB budget")


if __name__ == "__main__":
    main()
