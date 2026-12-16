#!/usr/bin/env python3
"""Verify taxonomy.json assigns every Kangxi radical (1..214) exactly once."""
import json
import sys
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent.parent
tx = json.loads((root / "data" / "taxonomy.json").read_text(encoding="utf8"))
base = {r["no"]: r["char"] for r in json.loads((root / "data" / "radicals_base.json").read_text(encoding="utf8"))}
cnt = Counter(n for g in tx["groups"] for c in g["children"] for n in c["nos"])
dup = {n: base[n] for n, k in cnt.items() if k > 1}
miss = {n: base[n] for n in base if n not in cnt}
print("assigned:", len(cnt), "duplicates:", dup, "missing:", miss)
for g in tx["groups"]:
    print(g["id"], g["name"], sum(len(c["nos"]) for c in g["children"]), [(c["id"], len(c["nos"])) for c in g["children"]])
sys.exit(1 if dup or miss else 0)
