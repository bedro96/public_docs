#!/usr/bin/env python3
"""Validate data/bundles.json and data/batches.json against data/chars_base.json.

Exit status is non-zero on any violation. Run from anywhere:
    python3 tools/check_bundles.py

Rules (see CONTENT_SPEC.md):
  * bundles: every char of chars_base.json exactly once, nothing else;
    `chars` is a plain string; 6-10 chars per bundle (5 or 11 tolerated for a
    few themes, never <5 or >11); ids `<desk>-NN` sequential per desk in file
    order; desks are exactly pol eco soc int cul sci med liv num act, grouped in
    that order; name <= 14 and theme <= 40 characters, non-empty, Korean.
  * batches: ids W01.. in desk order; each batch is consecutive bundles of ONE
    desk; every bundle in exactly one batch; `chars` equals the real sum;
    non-last batches of a desk have 80-110 chars, the last one 50-110 (a desk
    that fits in a single batch of <= 110 chars is always fine).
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
BUNDLE_KEYS = {"id", "desk", "name", "theme", "chars"}
BATCH_KEYS = {"id", "desk", "bundles", "chars"}
MIN_OK, MAX_OK = 6, 10          # normal bundle size
MIN_HARD, MAX_HARD = 5, 11      # tolerated only for a few themes
MAX_EXCEPTIONS = 4              # how many 5/11-char bundles count as "a few"
NAME_MAX, THEME_MAX = 14, 40
BATCH_MIN, BATCH_MAX, BATCH_LAST_MIN = 80, 110, 50
SOFT_TOTAL = (180, 240)         # advisory range for the number of bundles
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
        with open(path, encoding="utf8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        err(f"missing file: {path.relative_to(ROOT)}")
    except json.JSONDecodeError as exc:
        err(f"invalid JSON in {path.relative_to(ROOT)}: {exc}")
    return None


def check_bundles(bundles, base):
    ok_bundles = []
    if not isinstance(bundles, list) or not bundles:
        err("bundles.json must be a non-empty JSON array")
        return ok_bundles

    seen_ids = set()
    owner = {}                      # char -> bundle id
    per_desk_n = Counter()
    desk_order_pos = -1
    exceptions = []

    for idx, b in enumerate(bundles):
        where = f"bundles[{idx}]"
        if not isinstance(b, dict):
            err(f"{where}: not an object")
            continue
        bid = b.get("id", f"<{idx}>")
        where = f"bundle {bid}"
        keys = set(b)
        if keys != BUNDLE_KEYS:
            err(f"{where}: keys must be exactly {sorted(BUNDLE_KEYS)}, got {sorted(keys)}")
        if not all(isinstance(b.get(k), str) for k in BUNDLE_KEYS):
            err(f"{where}: id/desk/name/theme/chars must all be strings (chars is a plain string)")
            continue

        desk, name, theme, chars = b["desk"], b["name"], b["theme"], b["chars"]
        if desk not in DESKS:
            err(f"{where}: unknown desk {desk!r}")
        else:
            pos = DESKS.index(desk)
            if pos < desk_order_pos:
                err(f"{where}: desk {desk} appears after a later desk (desks must be grouped {' '.join(DESKS)})")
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
            exceptions.append((bid, name, n))
        if len(set(chars)) != n:
            dup = sorted(c for c, k in Counter(chars).items() if k > 1)
            err(f"{where}: repeated chars inside bundle: {''.join(dup)}")
        for c in chars:
            if c not in base:
                err(f"{where}: {c!r} (U+{ord(c):04X}) is not in chars_base.json")
            elif c in owner and owner[c] != bid:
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

    if len(exceptions) > MAX_EXCEPTIONS:
        err(f"{len(exceptions)} bundles are outside 6-10 chars (only a few 5/11 allowed): "
            + ", ".join(f"{i}({n})" for i, _, n in exceptions))
    elif exceptions:
        warn("tolerated 5/11-char bundles: " + ", ".join(f"{i} {nm}({n})" for i, nm, n in exceptions))
    if not SOFT_TOTAL[0] <= len(ok_bundles) <= SOFT_TOTAL[1]:
        warn(f"{len(ok_bundles)} bundles (advisory range {SOFT_TOTAL[0]}-{SOFT_TOTAL[1]})")
    return ok_bundles


def check_batches(batches, bundles):
    if not isinstance(batches, list) or not batches:
        err("batches.json must be a non-empty JSON array")
        return []
    size = {b["id"]: len(b["chars"]) for b in bundles}
    desk_of = {b["id"]: b["desk"] for b in bundles}
    order = [b["id"] for b in bundles]
    pos = {bid: i for i, bid in enumerate(order)}
    used = Counter()
    good = []
    desk_batches = OrderedDict((d, []) for d in DESKS)

    for idx, bt in enumerate(batches):
        want = f"W{idx + 1:02d}"
        if not isinstance(bt, dict):
            err(f"batches[{idx}]: not an object")
            continue
        bid = bt.get("id", f"<{idx}>")
        where = f"batch {bid}"
        if set(bt) != BATCH_KEYS:
            err(f"{where}: keys must be exactly {sorted(BATCH_KEYS)}, got {sorted(bt)}")
        if bid != want:
            err(f"{where}: expected id {want} (W01.. sequential in desk order)")
        desk, members, claimed = bt.get("desk"), bt.get("bundles"), bt.get("chars")
        if desk not in DESKS:
            err(f"{where}: unknown desk {desk!r}")
            continue
        if not isinstance(members, list) or not members or not all(isinstance(x, str) for x in members):
            err(f"{where}: bundles must be a non-empty list of bundle ids")
            continue
        unknown = [x for x in members if x not in size]
        if unknown:
            err(f"{where}: unknown bundle ids {unknown}")
            continue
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
        desk_batches[desk].append((bid, actual, members))
        good.append((bid, desk, actual, members))

    desk_seq = [d for _, d, _, _ in good]
    if desk_seq != sorted(desk_seq, key=DESKS.index):
        err("batches are not in desk order " + " ".join(DESKS))

    for x in order:
        if used[x] != 1:
            err(f"bundle {x} appears in {used[x]} batches (must be exactly 1)")

    for d, lst in desk_batches.items():
        if not lst:
            err(f"desk {d} has no batch")
            continue
        flat = [m for _, _, ms in lst for m in ms]
        expect = [b["id"] for b in bundles if b["desk"] == d]
        if flat != expect:
            err(f"desk {d}: batches do not cover the desk's bundles in order")
        total = sum(n for _, n, _ in lst)
        for i, (bid, n, _) in enumerate(lst):
            last = i == len(lst) - 1
            if len(lst) == 1:
                if n > BATCH_MAX:
                    err(f"batch {bid}: {n} chars exceeds {BATCH_MAX} (desk {d} needs more than one batch)")
            elif last:
                if not BATCH_LAST_MIN <= n <= BATCH_MAX:
                    err(f"batch {bid}: last batch of {d} has {n} chars (need {BATCH_LAST_MIN}-{BATCH_MAX})")
            elif not BATCH_MIN <= n <= BATCH_MAX:
                err(f"batch {bid}: {n} chars (need {BATCH_MIN}-{BATCH_MAX})")
        if len(lst) == 1 and total < BATCH_MIN:
            warn(f"desk {d} is small ({total} chars): single batch below {BATCH_MIN}")
    return good


def print_tables(bundles, batches):
    per = OrderedDict((d, [0, 0]) for d in DESKS)
    for b in bundles:
        if b["desk"] in per:
            per[b["desk"]][0] += 1
            per[b["desk"]][1] += len(b["chars"])
    print("desk  label      #bundles  #chars  avg")
    print("----  ---------  --------  ------  ----")
    tb = tc = 0
    for d, (nb, nc) in per.items():
        avg = f"{nc / nb:.1f}" if nb else "-"
        print(f"{d:<4}  {DESK_LABEL[d]:<7}  {nb:>8}  {nc:>6}  {avg:>4}")
        tb += nb
        tc += nc
    print("----  ---------  --------  ------  ----")
    print(f"ALL   {'':<7}  {tb:>8}  {tc:>6}")
    print()
    print("batch  desk  #bundles  #chars  first .. last")
    print("-----  ----  --------  ------  -------------")
    for bid, desk, n, members in batches:
        print(f"{bid:<5}  {desk:<4}  {len(members):>8}  {n:>6}  {members[0]} .. {members[-1]}")
    print(f"batches: {len(batches)}")


def main():
    base = load(ROOT / "data" / "chars_base.json")
    bundles = load(ROOT / "data" / "bundles.json")
    batches = load(ROOT / "data" / "batches.json")
    if base is None:
        print("FAIL: cannot read chars_base.json")
        return 1
    good_bundles, good_batches = [], []
    if bundles is not None:
        good_bundles = check_bundles(bundles, base)
    if batches is not None and good_bundles:
        good_batches = check_batches(batches, good_bundles)
    if good_bundles:
        print_tables(good_bundles, good_batches)
        print()
    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    if errors:
        print(f"\nFAILED: {len(errors)} violation(s)")
        return 1
    print(f"OK: {len(good_bundles)} bundles, {sum(len(b['chars']) for b in good_bundles)} chars, "
          f"{len(good_batches)} batches")
    return 0


if __name__ == "__main__":
    sys.exit(main())
