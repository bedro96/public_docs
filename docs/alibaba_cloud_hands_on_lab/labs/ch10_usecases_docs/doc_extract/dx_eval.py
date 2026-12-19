"""Case 2 · evaluation: per-field precision / recall against a hand-labelled sample (labels.json, 8 documents)."""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "ch10"


def load_labels(path: Path = DATA / "labels.json") -> dict:
    return {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def load_text(doc: dict) -> str:
    return (DATA / "docs" / doc["file"]).read_text(encoding="utf-8")


def _canon(v):
    return "".join(v.split()) if isinstance(v, str) else v


def _counts() -> dict:
    return {"gold": 0, "tp": 0, "fp": 0, "fn": 0}


def score(labels: dict, predictions: dict[str, dict]) -> dict[str, dict]:
    """predictions = {doc_id: {field: normalised value}} (missing / None = the system returned nothing).
    Right value = TP. Wrong value = FP *and* FN (it is both a false claim and a miss). Nothing returned = FN.
    A value for a field that has no gold = FP."""
    report: dict[str, dict] = {}
    for doc_id, doc in labels.items():
        pred = predictions.get(doc_id, {})
        for name in set(doc["fields"]) | set(pred):
            c = report.setdefault(f"{doc['doc_type']}.{name}", _counts())
            gold = doc["fields"].get(name, {}).get("value")
            got = pred.get(name)
            c["gold"] += gold is not None
            if got is None:
                c["fn"] += gold is not None
            elif gold is not None and _canon(got) == _canon(gold):
                c["tp"] += 1
            else:
                c["fp"] += 1
                c["fn"] += gold is not None
    total = _counts()
    for c in report.values():
        for k in total:
            total[k] += c[k]
    report["TOTAL (micro)"] = total
    for c in report.values():
        c["precision"] = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0.0
        c["recall"] = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 0.0
        c["f1"] = 2 * c["precision"] * c["recall"] / (c["precision"] + c["recall"]) if c["tp"] else 0.0
    return report


def format_table(report: dict[str, dict], verified_report: dict[str, dict] | None = None) -> str:
    header = f"{'field':<24}{'gold':>5}{'TP':>4}{'FP':>4}{'FN':>4}{'prec':>7}{'recall':>8}{'F1':>7}"
    if verified_report:
        header += f"{'prec(verified)':>16}{'recall(verified)':>18}"
    lines = [header, "-" * len(header)]
    for key in sorted(k for k in report if not k.startswith("TOTAL")) + ["TOTAL (micro)"]:
        c = report[key]
        line = f"{key:<24}{c['gold']:>5}{c['tp']:>4}{c['fp']:>4}{c['fn']:>4}{c['precision']:>7.2f}{c['recall']:>8.2f}{c['f1']:>7.2f}"
        if verified_report:
            v = verified_report.get(key, _counts() | {"precision": 0.0, "recall": 0.0})
            line += f"{v['precision']:>16.2f}{v['recall']:>18.2f}"
        lines.append(line)
    return "\n".join(lines)
