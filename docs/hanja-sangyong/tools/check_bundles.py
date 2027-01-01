#!/usr/bin/env python3
"""Validate data/bundles.json and data/batches.json against data/chars_base.json.

Exit status is non-zero on any violation. Run from anywhere:
    python3 tools/check_bundles.py

Rules (see CONTENT_SPEC.md):
  * chars_base.json: exactly 3,000 chars = 1,800 core (level mid/high) + 1,200 ext (level ext).
  * bundles: every char of chars_base.json exactly once, nothing else;
    `chars` is a plain string; 6-10 chars per bundle (5 or 11 tolerated for a
    few themes per tier, never <5 or >11); name <= 14 and theme <= 40 characters, non-empty, Korean.
    Optional `tier` "core" | "ext" (absent = core). The file holds the core section first, then the ext section;
    inside each section the desks are exactly pol eco soc int cul sci med liv num act, grouped in that order (a desk may be
    missing from the ext section, with a warning). A core bundle holds only level mid/high chars, an ext bundle only ext chars.
    ids `<desk>-NN` sequential per desk across both sections in file order (core pol-01..pol-26, ext pol-27..).
  * batches: ids W01.. consecutive in file order; optional `tier` (absent = core), never mixing tiers; each batch is
    consecutive bundles of ONE desk and ONE tier; every bundle in exactly one batch; `chars` equals the real sum;
    per (desk, tier) group the non-last batches have 80-110 chars, the last one 50-110 (a group that fits in a single
    batch of <= 110 chars is always fine).
"""
import json
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DESKS = ["pol", "eco", "soc", "int", "cul", "sci", "med", "liv", "num", "act"]
DESK_LABEL = {
    "pol": "정치", "eco": "경제", "soc": "사회", "int": "국제", "cul": "문화",
    "sci": "과학", "med": "의료", "liv": "생활", "num": "수·시간", "act": "행위",
}
TIERS = ("core", "ext")
LEVELS_OF = {"core": {"mid", "high"}, "ext": {"ext"}}
ALL_LEVELS = {"mid", "high", "ext"}
CORE_TOTAL, EXT_TOTAL = 1800, 1200
BOOK_TOTAL = CORE_TOTAL + EXT_TOTAL
BUNDLE_KEYS = {"id", "desk", "name", "theme", "chars", "tier"}
BUNDLE_REQUIRED = BUNDLE_KEYS - {"tier"}
BATCH_KEYS = {"id", "desk", "bundles", "chars", "tier"}
BATCH_REQUIRED = BATCH_KEYS - {"tier"}
MIN_OK, MAX_OK = 6, 10          # normal bundle size
MIN_HARD, MAX_HARD = 5, 11      # tolerated only for a few themes
MAX_EXCEPTIONS = 4              # how many 5/11-char bundles count as "a few" (per tier)
NAME_MAX, THEME_MAX = 14, 40
BATCH_MIN, BATCH_MAX, BATCH_LAST_MIN = 80, 110, 50
SOFT_TOTAL = (350, 420)         # advisory range for the number of bundles (core + ext)
HANGUL = re.compile(r"[\uac00-\ud7a3]")
ID_RE = re.compile(r"^(pol|eco|soc|int|cul|sci|med|liv|num|act)-(\d{2})$")
BATCH_ID_RE = re.compile(r"^W(\d{2,})$")

errors, warnings = [], []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def load(path):
    try:
        shown = path.relative_to(ROOT)
    except ValueError:
        shown = path
    try:
        with open(path, encoding="utf8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        err(f"missing file: {shown}")
    except json.JSONDecodeError as exc:
        err(f"invalid JSON in {shown}: {exc}")
    return None


def check_base(base):
    """The book is exactly 1,800 core + 1,200 ext chars; every record carries a known level."""
    if not isinstance(base, dict) or not base:
        err("chars_base.json must be a non-empty JSON object")
        return
    unknown = [c for c, r in base.items() if not isinstance(r, dict) or r.get("level") not in ALL_LEVELS]
    if unknown:
        err(f"chars_base.json: {len(unknown)} chars without level mid|high|ext: {''.join(unknown[:30])}")
    core = sum(1 for r in base.values() if isinstance(r, dict) and r.get("level") in LEVELS_OF["core"])
    ext = sum(1 for r in base.values() if isinstance(r, dict) and r.get("level") == "ext")
    if len(base) != BOOK_TOTAL or core != CORE_TOTAL or ext != EXT_TOTAL:
        err(f"chars_base.json has {len(base)} chars (core {core}, ext {ext}); expected {BOOK_TOTAL:,} "
            f"(core {CORE_TOTAL:,}, ext {EXT_TOTAL:,})")


def tier_of(rec):
    return rec.get("tier", "core") if isinstance(rec, dict) else "core"


def check_bundles(bundles, base):
    ok_bundles = []
    if not isinstance(bundles, list) or not bundles:
        err("bundles.json must be a non-empty JSON array")
        return ok_bundles

    seen_ids = set()
    owner = {}                      # char -> bundle id
    per_desk_n = Counter()          # continues across the core and the ext section
    desk_order_pos = -1             # reset when the ext section starts
    in_ext = False
    exceptions = {t: [] for t in TIERS}
    desks_in = {t: set() for t in TIERS}

    for idx, b in enumerate(bundles):
        where = f"bundles[{idx}]"
        if not isinstance(b, dict):
            err(f"{where}: not an object")
            continue
        bid = b.get("id", f"<{idx}>")
        where = f"bundle {bid}"
        keys = set(b)
        if not BUNDLE_REQUIRED <= keys or not keys <= BUNDLE_KEYS:
            err(f"{where}: keys must be {sorted(BUNDLE_REQUIRED)} plus optional 'tier', got {sorted(keys)}")
        if not BUNDLE_REQUIRED <= keys:
            continue
        if not all(isinstance(b[k], str) for k in keys & BUNDLE_KEYS):
            err(f"{where}: id/desk/name/theme/chars/tier must all be strings (chars is a plain string)")
            continue

        desk, name, theme, chars = b["desk"], b["name"], b["theme"], b["chars"]
        tier = tier_of(b)
        stray = False               # a core bundle after the ext section started
        if tier not in TIERS:
            err(f"{where}: tier must be 'core' or 'ext', got {tier!r}")
            tier = "core"
        elif tier == "ext":
            if not in_ext:
                desk_order_pos = -1     # the desk order restarts in the ext section
            in_ext = True
        elif in_ext:
            stray = True
            err(f"{where}: core bundle after the ext section started (core bundles come first, then ext)")
        if desk not in DESKS:
            err(f"{where}: unknown desk {desk!r}")
        else:
            desks_in[tier].add(desk)
            pos = DESKS.index(desk)
            if pos < desk_order_pos and not stray:
                err(f"{where}: desk {desk} appears after a later desk "
                    f"(desks must be grouped {' '.join(DESKS)} within the {tier} section)")
            if not stray:
                desk_order_pos = max(desk_order_pos, pos)

        m = ID_RE.match(bid)
        if not m:
            err(f"{where}: id must match <desk>-NN (two digits)")
        else:
            if m.group(1) != desk:
                err(f"{where}: id prefix does not match desk {desk!r}")
            per_desk_n[desk] += 1
            if int(m.group(2)) != per_desk_n[desk]:
                err(f"{where}: id not sequential in desk {desk} (expected {desk}-{per_desk_n[desk]:02d})")
        if bid in seen_ids:
            err(f"{where}: duplicate bundle id")
        seen_ids.add(bid)

        if not name.strip() or len(name) > NAME_MAX:
            err(f"{where}: name must be 1-{NAME_MAX} chars (got {len(name)}: {name!r})")
        if not theme.strip() or len(theme) > THEME_MAX:
            err(f"{where}: theme must be 1-{THEME_MAX} chars (got {len(theme)}: {theme!r})")
        if name != name.strip() or theme != theme.strip():
            err(f"{where}: name/theme has leading or trailing whitespace")
        if not HANGUL.search(name):
            err(f"{where}: name is not Korean: {name!r}")
        if not HANGUL.search(theme):
            err(f"{where}: theme is not Korean: {theme!r}")

        n = len(chars)
        if re.search(r"\s", chars):
            err(f"{where}: chars contains whitespace")
        if n < MIN_HARD or n > MAX_HARD:
            err(f"{where}: {n} chars (hard limit {MIN_HARD}-{MAX_HARD})")
        elif n < MIN_OK or n > MAX_OK:
            exceptions[tier].append((bid, name, n))
        if len(set(chars)) != n:
            dup = sorted(c for c, k in Counter(chars).items() if k > 1)
            err(f"{where}: repeated chars inside bundle: {''.join(dup)}")
        for c in chars:
            if c not in base:
                err(f"{where}: {c!r} (U+{ord(c):04X}) is not in chars_base.json")
                continue
            level = base[c].get("level") if isinstance(base[c], dict) else None
            if level not in LEVELS_OF[tier]:
                err(f"{where}: {c} has level {level!r}, not allowed in a {tier} bundle "
                    f"(core: mid/high, ext: ext)")
            if c in owner and owner[c] != bid:
                err(f"{where}: {c} already in bundle {owner[c]}")
            else:
                owner[c] = bid
        ok_bundles.append(b)

    missing = [c for c in base if c not in owner]
    if missing:
        err(f"{len(missing)} chars of chars_base.json are in no bundle: {''.join(missing)}")
    total_chars = sum(len(b["chars"]) for b in ok_bundles)
    if total_chars != len(base):
        err(f"bundles hold {total_chars} chars, chars_base.json has {len(base)}")

    for d in DESKS:
        if per_desk_n[d] == 0:
            err(f"desk {d} has no bundles")
        elif d not in desks_in["core"]:
            err(f"desk {d} has no core bundles")
    if in_ext:
        for d in DESKS:
            if d not in desks_in["ext"]:
                warn(f"desk {d} has no ext bundles")

    for t in TIERS:
        ex = exceptions[t]
        if len(ex) > MAX_EXCEPTIONS:
            err(f"{len(ex)} {t} bundles are outside 6-10 chars (only a few 5/11 allowed): "
                + ", ".join(f"{i}({n})" for i, _, n in ex))
        elif ex:
            warn(f"tolerated 5/11-char {t} bundles: " + ", ".join(f"{i} {nm}({n})" for i, nm, n in ex))
    if not SOFT_TOTAL[0] <= len(ok_bundles) <= SOFT_TOTAL[1]:
        warn(f"{len(ok_bundles)} bundles (advisory range {SOFT_TOTAL[0]}-{SOFT_TOTAL[1]})")
    return ok_bundles


def check_batches(batches, bundles):
    if not isinstance(batches, list) or not batches:
        err("batches.json must be a non-empty JSON array")
        return []
    size = {b["id"]: len(b["chars"]) for b in bundles}
    desk_of = {b["id"]: b["desk"] for b in bundles}
    tier_map = {b["id"]: tier_of(b) for b in bundles}
    order = [b["id"] for b in bundles]
    pos = {bid: i for i, bid in enumerate(order)}
    used = Counter()
    good = []
    groups = OrderedDict(((t, d), []) for t in TIERS for d in DESKS)   # (tier, desk) -> [(batch id, chars, members)]

    for idx, bt in enumerate(batches):
        want = f"W{idx + 1:02d}"
        if not isinstance(bt, dict):
            err(f"batches[{idx}]: not an object")
            continue
        bid = bt.get("id", f"<{idx}>")
        where = f"batch {bid}"
        keys = set(bt)
        if not BATCH_REQUIRED <= keys or not keys <= BATCH_KEYS:
            err(f"{where}: keys must be {sorted(BATCH_REQUIRED)} plus optional 'tier', got {sorted(keys)}")
        if bid != want:
            err(f"{where}: expected id {want} (W01.. consecutive in file order)")
        desk, members, claimed = bt.get("desk"), bt.get("bundles"), bt.get("chars")
        tier = tier_of(bt)
        if desk not in DESKS:
            err(f"{where}: unknown desk {desk!r}")
            continue
        if tier not in TIERS:
            err(f"{where}: tier must be 'core' or 'ext', got {tier!r}")
            continue
        if not isinstance(members, list) or not members or not all(isinstance(x, str) for x in members):
            err(f"{where}: bundles must be a non-empty list of bundle ids")
            continue
        unknown = [x for x in members if x not in size]
        if unknown:
            err(f"{where}: unknown bundle ids {unknown}")
            continue
        member_tiers = {tier_map[x] for x in members}
        if len(member_tiers) > 1:
            err(f"{where}: mixes tiers {sorted(member_tiers)} (a batch is all core or all ext)")
        elif member_tiers != {tier}:
            err(f"{where}: tier {tier!r} but its bundles are {next(iter(member_tiers))!r}")
        for x in members:
            used[x] += 1
            if desk_of[x] != desk:
                err(f"{where}: bundle {x} belongs to desk {desk_of[x]}, not {desk}")
        idxs = [pos[x] for x in members]
        if idxs != list(range(idxs[0], idxs[0] + len(idxs))):
            err(f"{where}: bundles are not consecutive in bundles.json order")
        actual = sum(size[x] for x in members)
        if claimed != actual:
            err(f"{where}: chars={claimed!r} but its bundles hold {actual}")
        groups[(tier, desk)].append((bid, actual, members))
        good.append((bid, tier, desk, actual, members))

    seq = [(TIERS.index(t), DESKS.index(d)) for _, t, d, _, _ in good]
    if seq != sorted(seq):
        err("batches are not in order: core " + " ".join(DESKS) + ", then ext " + " ".join(DESKS))

    for x in order:
        if used[x] != 1:
            err(f"bundle {x} appears in {used[x]} batches (must be exactly 1)")

    for (t, d), lst in groups.items():
        expect = [b["id"] for b in bundles if tier_map[b["id"]] == t and b["desk"] == d]
        if not lst:
            if expect:
                err(f"desk {d} ({t}) has no batch")
            continue
        flat = [m for _, _, ms in lst for m in ms]
        if flat != expect:
            err(f"desk {d} ({t}): batches do not cover the group's bundles in order")
        total = sum(n for _, n, _ in lst)
        for i, (bid, n, _) in enumerate(lst):
            last = i == len(lst) - 1
            if len(lst) == 1:
                if n > BATCH_MAX:
                    err(f"batch {bid}: {n} chars exceeds {BATCH_MAX} (desk {d} {t} needs more than one batch)")
            elif last:
                if not BATCH_LAST_MIN <= n <= BATCH_MAX:
                    err(f"batch {bid}: last batch of {d} {t} has {n} chars (need {BATCH_LAST_MIN}-{BATCH_MAX})")
            elif not BATCH_MIN <= n <= BATCH_MAX:
                err(f"batch {bid}: {n} chars (need {BATCH_MIN}-{BATCH_MAX})")
        if len(lst) == 1 and total < BATCH_MIN:
            warn(f"desk {d} ({t}) is small ({total} chars): single batch below {BATCH_MIN}")
    return good


def print_tables(bundles, batches):
    per = OrderedDict(((t, d), [0, 0]) for t in TIERS for d in DESKS)
    for b in bundles:
        key = (tier_of(b), b["desk"])
        if key in per:
            per[key][0] += 1
            per[key][1] += len(b["chars"])
    print("tier  desk  label      #bundles  #chars  avg")
    print("----  ----  ---------  --------  ------  ----")
    tb = tc = 0
    for t in TIERS:
        sb = sc = 0
        for d in DESKS:
            nb, nc = per[(t, d)]
            if not nb:
                continue
            avg = f"{nc / nb:.1f}" if nb else "-"
            print(f"{t:<4}  {d:<4}  {DESK_LABEL[d]:<7}  {nb:>8}  {nc:>6}  {avg:>4}")
            sb += nb
            sc += nc
        if sb:
            print(f"{t:<4}  {'sum':<4}  {'':<7}  {sb:>8}  {sc:>6}  {sc / sb:>4.1f}")
        tb += sb
        tc += sc
    print("----  ----  ---------  --------  ------  ----")
    print(f"ALL         {'':<7}  {tb:>8}  {tc:>6}")
    print()
    print("batch  tier  desk  #bundles  #chars  first .. last")
    print("-----  ----  ----  --------  ------  -------------")
    for bid, tier, desk, n, members in batches:
        print(f"{bid:<5}  {tier:<4}  {desk:<4}  {len(members):>8}  {n:>6}  {members[0]} .. {members[-1]}")
    print(f"batches: {len(batches)}")


def run(base, bundles, batches, whole_book=True):
    """Check loaded data; returns (errors, warnings, good_bundles, good_batches). whole_book=False skips the 3,000-char size check."""
    del errors[:], warnings[:]
    if whole_book:
        check_base(base)
    good_bundles, good_batches = [], []
    if bundles is not None:
        good_bundles = check_bundles(bundles, base)
    if batches is not None and good_bundles:
        good_batches = check_batches(batches, good_bundles)
    return list(errors), list(warnings), good_bundles, good_batches


def main(data_dir=ROOT / "data"):
    del errors[:], warnings[:]
    base = load(data_dir / "chars_base.json")
    bundles = load(data_dir / "bundles.json")
    batches = load(data_dir / "batches.json")
    if base is None:
        print("FAIL: cannot read chars_base.json")
        return 1
    load_errors = list(errors)
    errs, warns, good_bundles, good_batches = run(base, bundles, batches)
    errs = load_errors + errs
    if good_bundles:
        print_tables(good_bundles, good_batches)
        print()
    for w in warns:
        print(f"WARN  {w}")
    for e in errs:
        print(f"ERROR {e}")
    if errs:
        print(f"\nFAILED: {len(errs)} violation(s)")
        return 1
    print(f"OK: {len(good_bundles)} bundles, {sum(len(b['chars']) for b in good_bundles)} chars, "
          f"{len(good_batches)} batches")
    return 0


if __name__ == "__main__":
    sys.exit(main())
