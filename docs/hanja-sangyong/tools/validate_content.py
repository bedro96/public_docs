#!/usr/bin/env python3
"""Validate data/content/*.json against CONTENT_SPEC.md (schema, length budgets, data facts, cross-file checks).

usage:
  python3 tools/validate_content.py data/content/pol-w01.json [more.json ...] [--bundles PATH]
  python3 tools/validate_content.py --all [--complete]

--all       validate every data/content/*.json (plus any listed files): global duplicate checks, bundles.json
            sanity and a coverage report (how many of the 3,000 chars / bundles are still missing, split core/ext).
--complete  with --all: missing chars/bundles become errors, and chars_base.json must hold all 3,000 chars
            (1,800 core mid/high + 1,200 ext) (final gate).
--bundles   bundles.json to check ids/char order against (default data/bundles.json). --batches / --base /
            --content-dir override the other inputs; --allow-latin adds abbreviations to the Latin allowlist.
Messages read `LEVEL file bundle/char path: text`. Exit 1 on any ERROR, 2 on unusable inputs. WARN lines are advisory.
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import defaultdict, namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bad_forms import BAD_FORMS, BAD_FORMS_EXT  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

BANNED_FORMS = BAD_FORMS | BAD_FORMS_EXT
LEVELS = {"mid", "high", "ext"}             # chars_base level: 중학교용 / 고등학교용 (core 1,800) / 확장 (ext 1,200)
CORE_LEVELS = {"mid", "high"}
TIERS = ("core", "ext")
BOOK_CHARS, CORE_CHARS, EXT_CHARS = 3000, 1800, 1200

DESKS = {"pol": "정치·행정", "eco": "경제·산업·금융", "soc": "사회·법·사건사고", "int": "국제·외교·안보",
         "cul": "문화·교육·종교·예술", "sci": "과학·기술·자연·환경", "med": "건강·인체·의료",
         "liv": "생활·가정·인물·관계", "num": "수·시간·방향·위치·정도", "act": "행위·상태(동사·형용사·감정·성품)"}
FORMATIONS = {"상형", "지사", "회의", "형성", "기타"}
ROLES = {"뜻", "음", "모양"}
LIM = {"name": 14, "theme": 40, "headline.text": 36, "headline.gloss": 50, "story": 110, "structure": 90,
       "note": 20, "origin": 60, "meaning": 22, "news": 36, "tip": 60, "diff": 50}
LATIN_ALLOW = frozenset("KTX GDP IT AI CCTV DNA FTA WHO NATO G20 LNG ETF IMF OECD UN EU SNS PC TV SUV IoT GMO CEO".split())

BUNDLE_KEYS = {"id", "desk", "name", "theme", "headline", "story", "chars"}
CHAR_KEYS = {"char", "hun_eum", "formation", "structure", "parts", "origin", "words", "tip", "confusable"}
CHAR_REQUIRED = CHAR_KEYS - {"origin", "confusable"}
WORD_KEYS = {"word", "reading", "meaning", "news"}

EMOJI_RANGES = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0xFE00, 0xFE0F), (0x200D, 0x200D),
                (0x20E3, 0x20E3), (0xE000, 0xF8FF))
PART_EXTRA = ((0x2E80, 0x2EFF), (0x2F00, 0x2FDF), (0x2FF0, 0x2FFF), (0x31C0, 0x31EF))
UNITS_OK = set("°℃℉㎡㎞㎏㎜㎝㎖㎘")

Issue = namedtuple("Issue", "level file bundle char path msg")


def is_ideograph(ch):
    o = ord(ch)
    return 0x3400 <= o <= 0x4DBF or 0x4E00 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF or 0x20000 <= o <= 0x323AF


def is_part_char(ch):
    o = ord(ch)
    return is_ideograph(ch) or any(a <= o <= b for a, b in PART_EXTRA)


def is_syllable(ch):
    return 0xAC00 <= ord(ch) <= 0xD7A3


def not_nfc(s):
    return unicodedata.normalize("NFC", s) != s


def classify(ch):
    """None if the char is allowed in free text, 'jamo' for a warning, else the reason it is forbidden."""
    o = ord(ch)
    cat = unicodedata.category(ch)
    if ch == " ":
        return None
    if o < 0x80:
        return "control character (newline/tab)" if o < 0x20 or o == 0x7F else None
    if is_syllable(ch) or is_ideograph(ch) or ch in UNITS_OK:
        return None
    if 0x3130 <= o <= 0x318F or 0x1100 <= o <= 0x11FF or 0xA960 <= o <= 0xA97F or 0xD7B0 <= o <= 0xD7FF:
        return "jamo"
    if 0x3040 <= o <= 0x30FF or 0x31F0 <= o <= 0x31FF or 0xFF61 <= o <= 0xFF9F:
        return "Japanese kana"
    if any(a <= o <= b for a, b in EMOJI_RANGES):
        return "emoji/pictograph"
    if 0xFF21 <= o <= 0xFF3A or 0xFF41 <= o <= 0xFF5A or unicodedata.name(ch, "").startswith("LATIN"):
        return "latin letter"
    if cat in ("Cc", "Cf", "Zs", "Zl", "Zp"):
        return "invisible/non-ASCII space or format character"
    if cat[0] == "P" or cat in ("Sm", "Sc", "Nd", "No") or 0x25A0 <= o <= 0x25FF:
        return None
    return "unexpected symbol"


def forms_problem(s, book=frozenset()):
    """Banned simplified/shinjitai forms in s; a char that belongs to the book (`book` = chars_base keys) is never banned."""
    bad = sorted(c for c in set(s) if c in BANNED_FORMS and c not in book)
    return f"simplified-Chinese/Japanese character forms {''.join(bad)!r} (use the traditional Korean form)" if bad else None


def hun_ref_heads(refs):
    """한국어문회 훈 candidates reduced to their hangul head: '의장(儀仗)' -> '의장', '고함지를[咆哮]' -> '고함지를'."""
    heads = []
    for r in refs if isinstance(refs, list) else []:
        m = re.match(r"[가-힣 ]+", r) if isinstance(r, str) else None
        if m and m.group().replace(" ", ""):
            heads.append(m.group().replace(" ", ""))
    return heads


def hun_matches(hun, heads):
    """Loose consistency of a writer's 훈 with the hun_ref heads: equal, one a prefix of the other, or 2+ leading syllables shared."""
    for h in heads:
        common = 0
        for a, b in zip(h, hun):
            if a != b:
                break
            common += 1
        if h == hun or h.startswith(hun) or hun.startswith(h) or common >= 2:
            return True
    return False


def text_problems(s, allow_latin, book=frozenset()):
    """(errors, warnings) for a free-text field."""
    errs, warns, seen = [], [], set()
    for m in re.finditer(r"[A-Za-z0-9]+", s):
        tok = m.group()
        if re.search(r"[A-Za-z]", tok) and tok not in allow_latin and tok not in seen:
            seen.add(tok)
            errs.append(f"latin text {tok!r} not allowed (allowlist: {'|'.join(sorted(allow_latin))})")
    if not_nfc(s):
        errs.append("not NFC-normalised (compatibility ideograph or decomposed hangul)")
    fp = forms_problem(s, book)
    if fp:
        errs.append(fp)
    bad, jamo = {}, set()
    for ch in s:
        why = classify(ch)
        if why == "jamo":
            jamo.add(ch)
        elif why:
            bad[ch] = why
    for ch, why in sorted(bad.items()):
        errs.append(f"{why}: {ch!r} U+{ord(ch):04X}" if ch.isprintable() else f"{why}: U+{ord(ch):04X}")
    if jamo:
        warns.append(f"stand-alone hangul jamo {''.join(sorted(jamo))!r} (fine when naming a consonant, else a typo)")
    return errs, warns


class Context:
    def __init__(self, base, bundles, batches=None, allow_latin=LATIN_ALLOW):
        self.base = base              # char -> chars_base record (level mid|high|ext; ext also grade, hun_ref)
        self.book = frozenset(base)   # the book's own chars are never "simplified forms", whatever BAD_FORMS says
        self.bundles = bundles        # bundle id -> bundles.json record (tier core|ext, absent = core)
        self.batches = batches or {}  # batch id -> {id, desk, bundles}
        self.allow_latin = set(allow_latin)


class Validator:
    def __init__(self, ctx):
        self.ctx = ctx
        self.issues = []
        self.stats = {"files": 0, "bundles": 0, "chars": 0}
        self.seen_chars = {}            # char -> (file, bundle id)
        self.seen_bundles = {}          # bundle id -> file
        self.words = defaultdict(list)  # word -> [(file, bundle, char)]
        self.texts = defaultdict(list)  # (field, text) -> [(file, bundle, char)]
        self.f = self.b = self.c = ""
        self._seen_issues = set()

    # -- reporting -----------------------------------------------------------------------------------------
    def add(self, level, path, msg):
        issue = Issue(level, self.f, self.b, self.c, path, msg)
        if issue not in self._seen_issues:  # keys() and string() may both report the same missing field
            self._seen_issues.add(issue)
            self.issues.append(issue)

    def err(self, path, msg):
        self.add("ERROR", path, msg)

    def warn(self, path, msg):
        self.add("WARN", path, msg)

    # -- generic field helpers -----------------------------------------------------------------------------
    def keys(self, obj, required, allowed, prefix=""):
        for k in sorted(required - set(obj)):
            self.err(f"{prefix}{k}", "missing required field")
        for k in sorted(set(obj) - allowed):
            self.err(f"{prefix}{k}", "unknown field (typo? the schema is fixed)")

    def text(self, path, s):
        errs, warns = text_problems(s, self.ctx.allow_latin, self.ctx.book)
        for e in errs:
            self.err(path, e)
        for w in warns:
            self.warn(path, w)
        if s != s.strip():
            self.warn(path, "leading/trailing whitespace")
        elif "  " in s:
            self.warn(path, "double space")

    def string(self, obj, key, path, limit=None, optional=False, free_text=True):
        """Fetch obj[key] as a non-empty string, enforcing the length limit and (for free text) the charset rules."""
        if key not in obj:
            if not optional:
                self.err(path, "missing required field")
            return None
        v = obj[key]
        if not isinstance(v, str):
            self.err(path, f"must be a string, got {type(v).__name__}")
            return None
        if not v.strip():
            self.err(path, "must not be empty (omit optional fields instead)")
            return None
        if limit is not None and len(v) > limit:
            self.err(path, f"length {len(v)} > {limit}")
        if free_text:
            self.text(path, v)
        else:
            if not_nfc(v):
                self.err(path, "not NFC-normalised (compatibility ideograph?); use the unified form")
            fp = forms_problem(v, self.ctx.book)
            if fp:
                self.err(path, fp)
        return v

    # -- bundle / char checks ------------------------------------------------------------------------------
    def check_bundle(self, fname, rec):
        self.f, self.c = fname, ""
        if not isinstance(rec, dict):
            self.b = "?"
            self.err("", f"bundle must be an object, got {type(rec).__name__}")
            return
        bid = rec["id"] if isinstance(rec.get("id"), str) else "?"
        self.b = bid
        self.stats["bundles"] += 1
        self.keys(rec, BUNDLE_KEYS, BUNDLE_KEYS)
        ref = None
        if bid == "?":
            self.err("id", "missing or not a string")
        else:
            if bid in self.seen_bundles:
                self.err("id", f"duplicate bundle id (also in {self.seen_bundles[bid]})")
            else:
                self.seen_bundles[bid] = fname
            ref = self.ctx.bundles.get(bid)
            if ref is None:
                self.err("id", "bundle id not found in bundles.json")
        if "desk" in rec:
            desk = rec["desk"]
            if not isinstance(desk, str) or desk not in DESKS:
                self.err("desk", f"{desk!r} not in {'|'.join(DESKS)}")
            else:
                if ref and ref.get("desk") != desk:
                    self.err("desk", f"{desk!r} != bundles.json desk {ref.get('desk')!r}")
                if bid != "?" and not bid.startswith(desk + "-"):
                    self.warn("id", f"bundle id does not start with its desk '{desk}-'")
        for k in ("name", "theme", "story"):
            self.string(rec, k, k, LIM[k])
        self.check_headline(rec.get("headline"), "headline" in rec, ref)
        chars = rec.get("chars")
        if isinstance(chars, list):
            if not chars:
                self.err("chars", "empty")
            self.check_chars_order(chars, ref)
            for i, c in enumerate(chars):
                self.check_char(fname, bid, i, c)
            self.f, self.b, self.c = fname, bid, ""
            self.check_bundle_dupes(chars)
        elif "chars" in rec:
            self.err("chars", f"must be an array of char objects, got {type(chars).__name__}")

    def check_headline(self, hl, present, ref):
        if not present:
            return
        if not isinstance(hl, dict):
            self.err("headline", "must be an object {text, gloss}")
            return
        self.keys(hl, {"text", "gloss"}, {"text", "gloss"}, "headline.")
        t = self.string(hl, "text", "headline.text", LIM["headline.text"])
        g = self.string(hl, "gloss", "headline.gloss", LIM["headline.gloss"])
        if t and not any(is_ideograph(ch) for ch in t):
            self.err("headline.text", "headline must contain hanja (한자 병기)")
        if g and not any(is_syllable(ch) for ch in g):
            self.err("headline.gloss", "gloss must be Korean")
        if t and ref and isinstance(ref.get("chars"), str):
            hit = [ch for ch in ref["chars"] if ch in t]
            if len(hit) < 2:
                self.warn("headline.text", f"contains only {len(hit)} of the bundle's chars ({ref['chars']}); "
                          "spec: include as many as possible")

    def check_chars_order(self, chars, ref):
        if ref is None or not isinstance(ref.get("chars"), str):
            return
        got = [c.get("char") if isinstance(c, dict) else None for c in chars]
        want = list(ref["chars"])
        if got == want:
            return
        gs = "".join(g if isinstance(g, str) else "?" for g in got)
        msg = f"chars differ from bundles.json: expected {ref['chars']!r}, got {gs!r}"
        missing = [w for w in want if w not in got]
        extra = [g for g in got if g not in want]
        if missing:
            msg += f"; missing {''.join(missing)}"
        if extra:
            msg += f"; unexpected {''.join(str(x) for x in extra)}"
        if not missing and not extra and len(got) == len(want):
            i = next(i for i, (a, b) in enumerate(zip(got, want)) if a != b)
            msg += f"; order differs from position {i + 1} (expected {want[i]}, got {got[i]})"
        self.err("chars", msg)

    def check_bundle_dupes(self, chars):
        cs = [c["char"] for c in chars if isinstance(c, dict) and isinstance(c.get("char"), str)]
        for ch in sorted({c for c in cs if cs.count(c) > 1}):
            self.err("chars", f"char {ch} appears {cs.count(ch)} times in this bundle")

    def check_char(self, fname, bid, idx, c):
        self.c = f"#{idx + 1}"
        if not isinstance(c, dict):
            self.err(f"chars[{idx}]", f"must be an object, got {type(c).__name__}")
            return
        ch = c.get("char")
        self.c = ch if isinstance(ch, str) and ch else f"#{idx + 1}"
        self.stats["chars"] += 1
        self.keys(c, CHAR_REQUIRED, CHAR_KEYS)
        info = None
        if "char" in c:
            if not isinstance(ch, str) or len(ch) != 1 or not is_ideograph(ch):
                self.err("char", f"must be exactly one hanja, got {ch!r}")
            else:
                info = self.ctx.base.get(ch)
                if info is None:
                    self.err("char", f"not in chars_base.json (outside the {BOOK_CHARS:,})")
                elif info.get("level") not in LEVELS:
                    self.err("char", f"chars_base level {info.get('level')!r} not in {'|'.join(sorted(LEVELS))}")
                if not_nfc(ch):
                    self.err("char", "compatibility ideograph code point; use the unified form")
                if ch in self.seen_chars:
                    pf, pb = self.seen_chars[ch]
                    self.err("char", f"duplicate char (already in {pf} {pb})")
                else:
                    self.seen_chars[ch] = (fname, bid)
        he = self.string(c, "hun_eum", "hun_eum")
        if he is not None:
            if not re.fullmatch(r"[가-힣]+ [가-힣]", he):
                self.err("hun_eum", f"must be '<훈> <음>' (hangul, exactly one space, one-syllable 음): {he!r}")
            elif info and he[-1] != info["eum"][0]:
                self.err("hun_eum", f"음 {he[-1]!r} != chars_base eum {info['eum'][0]!r}")
            elif info and info.get("level") == "ext":
                heads = hun_ref_heads(info.get("hun_ref"))
                if heads and not hun_matches(he.split(" ")[0], heads):
                    self.warn("hun_eum", f"훈 {he.split(' ')[0]!r} matches none of hun_ref {info['hun_ref']} "
                              f"(한국어문회 {info.get('grade', '?')}); fine for a close synonym, else use one of them")
        form = c.get("formation")
        if "formation" in c and (not isinstance(form, str) or form not in FORMATIONS):
            self.err("formation", f"{form!r} not in {'|'.join(sorted(FORMATIONS))}")
        structure = self.string(c, "structure", "structure", LIM["structure"])
        self.check_parts(c, form, structure)
        self.string(c, "origin", "origin", LIM["origin"], optional=True)
        self.string(c, "tip", "tip", LIM["tip"])
        if "confusable" in c:
            self.check_confusable(c["confusable"], ch)
        if "words" in c:
            self.check_words(c["words"], ch, fname, bid)
        for fld in ("tip", "structure"):
            if isinstance(c.get(fld), str) and c[fld].strip():
                self.texts[(fld, c[fld].strip())].append((fname, bid, self.c))

    def check_parts(self, c, form, structure):
        if "parts" not in c:
            return
        parts = c["parts"]
        if not isinstance(parts, list):
            self.err("parts", f"must be an array, got {type(parts).__name__}")
            return
        if not 1 <= len(parts) <= 3:
            self.err("parts", f"{len(parts)} parts; need 1..3")
        roles = []
        for i, p in enumerate(parts):
            path = f"parts[{i}]"
            if not isinstance(p, dict):
                self.err(path, "must be an object {part, role, note}")
                continue
            self.keys(p, {"part", "role", "note"}, {"part", "role", "note"}, f"{path}.")
            pt = self.string(p, "part", f"{path}.part", free_text=False)
            if pt is not None:
                if not all(is_part_char(x) for x in pt):
                    self.err(f"{path}.part", f"must be a hanja component only, got {pt!r}")
                elif len(pt) != 1:
                    self.warn(f"{path}.part", f"{pt!r} is more than one component; list each as its own part")
                if isinstance(structure, str) and pt not in structure and pt != c.get("char"):
                    self.warn(f"{path}.part", f"component {pt} is not mentioned in structure")
            if "role" in p:
                if not isinstance(p["role"], str) or p["role"] not in ROLES:
                    self.err(f"{path}.role", f"{p['role']!r} not in {'|'.join(sorted(ROLES))}")
                else:
                    roles.append(p["role"])
            self.string(p, "note", f"{path}.note", LIM["note"])
        if form == "형성" and not ("음" in roles and "뜻" in roles):
            self.err("formation", "형성 needs at least one 음 part and one 뜻 part")
        elif form in ("상형", "지사") and "음" in roles:
            self.err("formation", f"{form} must not have a 음 part (that would be 형성)")
        elif form == "회의" and roles.count("뜻") < 2:
            self.err("formation", "회의 needs at least two parts with role 뜻")

    def check_confusable(self, conf, ch):
        if not isinstance(conf, dict):
            self.err("confusable", "must be an object {char, diff} (omit the key if none)")
            return
        self.keys(conf, {"char", "diff"}, {"char", "diff"}, "confusable.")
        cc = self.string(conf, "char", "confusable.char", free_text=False)
        if cc is not None:
            if len(cc) != 1 or not is_ideograph(cc):
                self.err("confusable.char", f"must be exactly one hanja, got {cc!r}")
            elif cc == ch:
                self.err("confusable.char", "confusable char is the char itself")
        self.string(conf, "diff", "confusable.diff", LIM["diff"])

    def check_words(self, words, ch, fname, bid):
        if not isinstance(words, list):
            self.err("words", f"must be an array, got {type(words).__name__}")
            return
        if not 2 <= len(words) <= 3:
            self.err("words", f"{len(words)} words; need 2..3")
        local = []
        for i, w in enumerate(words):
            path = f"words[{i}]"
            if not isinstance(w, dict):
                self.err(path, "must be an object {word, reading, meaning, news}")
                continue
            self.keys(w, WORD_KEYS, WORD_KEYS, f"{path}.")
            word = self.string(w, "word", f"{path}.word", free_text=False)
            reading = self.string(w, "reading", f"{path}.reading", free_text=False)
            self.string(w, "meaning", f"{path}.meaning", LIM["meaning"])
            news = self.string(w, "news", f"{path}.news", LIM["news"])
            if word is not None:
                if not all(is_ideograph(x) for x in word):
                    self.err(f"{path}.word", f"must be hanja only, got {word!r}")
                if len(word) < 2:
                    self.err(f"{path}.word", f"{word!r}: a word needs at least 2 hanja")
                if isinstance(ch, str) and len(ch) == 1 and ch not in word:
                    self.err(f"{path}.word", f"{word!r} does not contain {ch}")
                if word in local:
                    self.err(f"{path}.word", f"{word!r} listed twice under this char")
                local.append(word)
                self.words[word].append((fname, bid, self.c))
            if reading is not None:
                if not all(is_syllable(x) for x in reading):
                    self.err(f"{path}.reading", f"must be hangul syllables only (no spaces/hanja), got {reading!r}")
                elif word is not None and len(reading) != len(word):
                    self.err(f"{path}.reading", f"{reading!r} has {len(reading)} syllables but {word!r} has "
                             f"{len(word)} hanja")
            if news:
                self.texts[("news", news.strip())].append((fname, bid, self.c))

    # -- file / run level ----------------------------------------------------------------------------------
    def check_file(self, fname, data):
        self.f, self.b, self.c = fname, "", ""
        self.stats["files"] += 1
        if not isinstance(data, list):
            self.err("", f"top level must be an array of bundle objects, got {type(data).__name__}")
            return
        if not data:
            self.err("", "empty array")
        for rec in data:
            self.check_bundle(fname, rec)
        self.f, self.b, self.c = fname, "", ""
        self.check_batch(fname, data)

    def check_batch(self, fname, data):
        batch = self.ctx.batches.get(Path(fname).stem)
        if not batch:
            return
        ids = [r.get("id") for r in data if isinstance(r, dict)]
        for i in ids:
            if i not in batch["bundles"]:
                self.err("", f"bundle {i} is not part of batch {batch['id']} (batches.json: {' '.join(batch['bundles'])})")
        for i in batch["bundles"]:
            if i not in ids:
                self.warn("", f"batch {batch['id']} still lacks bundle {i}")

    def finish(self):
        """Cross-file warnings that need every file loaded."""
        for word, locs in sorted(self.words.items()):
            if len(locs) > 1:
                where = ", ".join(f"{b}/{c}" for _, b, c in locs[:4]) + (" ..." if len(locs) > 4 else "")
                self.issues.append(Issue("WARN", locs[0][0], locs[0][1], locs[0][2], "words",
                                         f"word {word} is used {len(locs)} times ({where}); spec: avoid repeating"))
        for (fld, text), locs in sorted(self.texts.items()):
            if len(locs) > 1:
                where = ", ".join(f"{b}/{c}" for _, b, c in locs[:4])
                self.issues.append(Issue("WARN", locs[1][0], locs[1][1], locs[1][2], fld,
                                         f"identical {fld} text also at {where}: {text[:30]!r}"))


def check_bundles_file(ctx, path):
    """Sanity of bundles.json itself (--all): every char of the book in exactly one bundle, valid desks, tier/level match."""
    issues, owner = [], {}
    name = Path(path).name
    for bid, b in ctx.bundles.items():
        if not isinstance(b.get("desk"), str) or b["desk"] not in DESKS:
            issues.append(Issue("ERROR", name, bid, "", "desk", f"unknown desk {b.get('desk')!r}"))
        tier = b.get("tier", "core")
        if tier not in TIERS:
            issues.append(Issue("ERROR", name, bid, "", "tier", f"{tier!r} not in {'|'.join(TIERS)}"))
        for ch in b.get("chars", ""):
            if ch not in ctx.base:
                issues.append(Issue("ERROR", name, bid, ch, "chars", "not in chars_base.json"))
            else:
                level = ctx.base[ch].get("level")
                if level not in LEVELS:
                    issues.append(Issue("ERROR", name, bid, ch, "chars",
                                        f"chars_base level {level!r} not in {'|'.join(sorted(LEVELS))}"))
                elif tier in TIERS and (level in CORE_LEVELS) != (tier == "core"):
                    issues.append(Issue("ERROR", name, bid, ch, "tier",
                                        f"level {level!r} char in a {tier} bundle (core: mid/high, ext: ext)"))
            if ch in owner:
                issues.append(Issue("ERROR", name, bid, ch, "chars", f"also in bundle {owner[ch]}"))
            owner[ch] = bid
    missing = [c for c in ctx.base if c not in owner]
    if missing:
        issues.append(Issue("ERROR", name, "", "", "chars",
                            f"{len(missing)} of the {len(ctx.base):,} chars are in no bundle: {''.join(missing[:60])}"))
    return issues


def coverage(ctx, v):
    covered = set(v.seen_chars) & set(ctx.base)
    total = len(ctx.base)
    miss = [c for c in ctx.base if c not in covered]
    todo = [b for b in ctx.bundles if b not in v.seen_bundles]
    lines = [f"coverage: {total - len(miss)}/{total} chars written ({(total - len(miss)) * 100 / total:.1f}%), "
             f"{len(ctx.bundles) - len(todo)}/{len(ctx.bundles)} bundles; {len(miss)} chars still missing"]
    tiers = {t: [0, 0, 0, 0] for t in TIERS}  # chars done, chars total, bundles done, bundles total
    for ch, rec in ctx.base.items():
        row = tiers["core" if rec.get("level") in CORE_LEVELS else "ext"]
        row[1] += 1
        row[0] += ch in covered
    for bid, b in ctx.bundles.items():
        t = b.get("tier", "core")
        row = tiers.get(t) if isinstance(t, str) else None
        if row:
            row[3] += 1
            row[2] += bid in v.seen_bundles
    lines.append("  " + "; ".join(f"{t} chars {r[0]}/{r[1]} bundles {r[2]}/{r[3]}" for t, r in tiers.items()))
    per = defaultdict(lambda: [0, 0, 0, 0])
    for bid, b in ctx.bundles.items():
        row = per[str(b.get("desk", "?"))]
        row[1] += len(b.get("chars", ""))
        row[3] += 1
        if bid in v.seen_bundles:
            row[2] += 1
        row[0] += sum(1 for ch in b.get("chars", "") if ch in covered)
    for d in list(DESKS) + [k for k in per if k not in DESKS]:
        if d in per:
            r = per[d]
            lines.append(f"  {d} {DESKS.get(d, '?'):<12} chars {r[0]:>4}/{r[1]:<4} bundles {r[2]:>3}/{r[3]:<3}")
    if todo:
        lines.append(f"  bundles not yet written ({len(todo)}): " + " ".join(todo[:40]) + (" ..." if len(todo) > 40 else ""))
    return lines, miss, todo


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf8")), None
    except FileNotFoundError:
        return None, "file not found"
    except json.JSONDecodeError as e:
        return None, f"invalid JSON at line {e.lineno} col {e.colno}: {e.msg}"


def load_context(args):
    base, e = read_json(args.base)
    if e:
        sys.exit(f"cannot read chars_base {args.base}: {e}")
    bundles, e = read_json(args.bundles)
    if e:
        sys.exit(f"cannot read bundles {args.bundles}: {e} (pass --bundles PATH)")
    if not isinstance(bundles, list):
        sys.exit(f"{args.bundles}: top level must be an array of bundles")
    seen = set()
    for b in bundles:
        if not (isinstance(b, dict) and isinstance(b.get("id"), str) and isinstance(b.get("chars"), str)):
            sys.exit(f"{args.bundles}: every bundle needs a string id and a string chars, got {b!r:.80}")
        if b["id"] in seen:
            sys.exit(f"{args.bundles}: duplicate bundle id {b['id']}")
        seen.add(b["id"])
    batches = {}
    if args.batches and Path(args.batches).exists():
        raw, e = read_json(args.batches)
        if e:
            sys.exit(f"cannot read batches {args.batches}: {e}")
        batches = {b["id"]: b for b in raw}
    allow = set(LATIN_ALLOW) | {x for x in (args.allow_latin or "").split(",") if x}
    return Context(base, {b["id"]: b for b in bundles}, batches, allow)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Validate hanja-sangyong content JSON against CONTENT_SPEC.md")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--all", action="store_true", help="every data/content/*.json + global checks + coverage report")
    ap.add_argument("--complete", action="store_true", help="with --all: missing chars/bundles are errors")
    ap.add_argument("--bundles", default=str(DATA / "bundles.json"))
    ap.add_argument("--batches", default=str(DATA / "batches.json"))
    ap.add_argument("--base", default=str(DATA / "chars_base.json"))
    ap.add_argument("--content-dir", default=str(DATA / "content"))
    ap.add_argument("--allow-latin", default="", help="extra comma-separated Latin abbreviations to allow")
    ap.add_argument("--no-warnings", action="store_true")
    args = ap.parse_args(argv)
    run_all = args.all or not args.files
    ctx = load_context(args)
    paths = list(args.files)
    if run_all:
        paths += [str(p) for p in sorted(Path(args.content_dir).glob("*.json")) if str(p) not in paths]
    v = Validator(ctx)
    for p in paths:
        data, e = read_json(p)
        if e:
            v.issues.append(Issue("ERROR", Path(p).name, "", "", "", e))
            v.stats["files"] += 1
            continue
        v.check_file(Path(p).name, data)
    v.finish()
    issues = list(v.issues)
    lines = []
    if run_all:
        issues += check_bundles_file(ctx, args.bundles)
        lines, miss, todo = coverage(ctx, v)
        if args.complete:
            if len(ctx.base) != BOOK_CHARS:
                issues.append(Issue("ERROR", "", "", "", "coverage",
                                    f"chars_base.json has {len(ctx.base)} chars; the complete book has {BOOK_CHARS:,} "
                                    f"({CORE_CHARS:,} core + {EXT_CHARS:,} ext)"))
            if miss or todo:
                issues.append(Issue("ERROR", "", "", "", "coverage",
                                    f"{len(miss)} chars / {len(todo)} bundles still missing (of {BOOK_CHARS:,} chars)"))
    errs = [i for i in issues if i.level == "ERROR"]
    warns = [i for i in issues if i.level == "WARN"]
    for i in issues:
        if i.level == "WARN" and args.no_warnings:
            continue
        where = "/".join(x for x in (i.bundle, i.char) if x)
        head = " ".join(x for x in (i.level.ljust(5), i.file, where) if x)
        print(f"{head} {i.path}: {i.msg}" if i.path else f"{head}: {i.msg}")
    s = v.stats
    print(f"{s['files']} files, {s['bundles']} bundles, {s['chars']} chars checked: "
          f"{len(errs)} errors, {len(warns)} warnings")
    for ln in lines:
        print(ln)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
