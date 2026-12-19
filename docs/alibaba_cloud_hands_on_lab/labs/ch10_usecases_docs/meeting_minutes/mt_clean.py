"""Case 3 · parse and clean the transcript, then cut it into segments for the map step."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "ch10"
LINE_RE = re.compile(r"^\[(\d\d:\d\d:\d\d)\]\s*([^:]+?):\s*(.*)$")
# Whole tokens only: '아' inside '아니' or '음' inside '음성' must survive. English terms and numbers are never touched.
FILLERS = {"음", "어", "으음", "어어", "아", "에", "저기", "그니까", "그러니까요", "뭐"}


@dataclass
class Utterance:
    time: str
    speaker: str
    text: str


def parse_transcript(raw: str) -> list[Utterance]:
    """Lines that do not match `[HH:MM:SS] 이름 직함: 발언` are folded into the previous utterance (wrapped lines)."""
    out: list[Utterance] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        if m := LINE_RE.match(line.strip()):
            out.append(Utterance(m[1], m[2].strip(), m[3].strip()))
        elif out:
            out[-1].text += " " + line.strip()
    return out


def clean_text(text: str) -> str:
    tokens = []
    for tok in text.split():
        core = tok.strip(".,!?…")
        if core in FILLERS or re.fullmatch(r"\.{2,}", tok):
            continue
        if tokens and tokens[-1] == tok:        # stutter: '그 그 그' -> '그'
            continue
        tokens.append(tok)
    return re.sub(r"\s+([.,!?])", r"\1", " ".join(tokens))


def segment(utterances: list[Utterance], max_chars: int = 700) -> list[str]:
    """Greedy packing of whole utterances; keeps `[time] speaker: text` so the model can quote and attribute."""
    segments: list[str] = []
    for u in utterances:
        line = f"[{u.time}] {u.speaker}: {clean_text(u.text)}"
        if segments and len(segments[-1]) + len(line) + 1 <= max_chars:
            segments[-1] += "\n" + line
        else:
            segments.append(line)
    return segments


def load_meeting(stem: str = "meeting_2026-12-16") -> tuple[dict, str]:
    meta = json.loads((DATA / f"{stem}.meta.json").read_text(encoding="utf-8"))
    return meta, (DATA / f"{stem}.txt").read_text(encoding="utf-8")
