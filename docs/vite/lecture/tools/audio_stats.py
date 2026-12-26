#!/usr/bin/env python3
"""Signal-level checks on the narration audio (ffprobe/ffmpeg only, no Azure).

Usage (from docs/vite/lecture):
  ~/.venvs/mai-tts/bin/python tools/audio_stats.py                  # every audio/NN.mp3
  ~/.venvs/mai-tts/bin/python tools/audio_stats.py --only 5,12-20
  ~/.venvs/mai-tts/bin/python tools/audio_stats.py --sentences      # also the per-sentence clips in audio/_cache

Per file: duration, silence ratio, peak / RMS (ffmpeg astats), loudness (loudnorm measure: LUFS, true peak, LRA).
Flags (written to audio/audio_stats.json, printed per file):
  too_short / too_long   speech time outside chars/6.8 s +-45 % (padding and gaps are subtracted for slide files)
  digital_silence        no signal at all (RMS < -80 dB)
  truncated              the final 300 ms are not silent (slide files end in 350 ms of padding)
  silence_gap            a >= 1.2 s silent stretch inside the speech (dropout)
  mostly_silent          more than half of the file is silent
  clipping               peak at or above -0.3 dBFS
  loudness_outlier       more than 5 LU from the median loudness of the batch
Exit code is 0 unless --strict is given and something was flagged.
"""
import argparse
import json
import math
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

import lecture_common as lc
from lecture_common import log

TOLERANCE = 0.45
SILENCE_DB = -50
TAIL_CHECK_S = 0.3
TAIL_SILENT_MAX_DB = -45
DROPOUT_S = 1.2
LOUDNESS_OUTLIER_LU = 5.0
SHORT_TEXT = 10  # per-sentence clips shorter than this many chars are not length-checked (fixed TTS latency)


def ffmpeg_log(path, filters, seek_end=None):
    """Run ffmpeg to the null muxer and return its log (where astats/silencedetect/loudnorm print)."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-nostdin"]
    if seek_end:
        cmd += ["-sseof", f"-{seek_end}"]
    cmd += ["-i", str(path), "-af", filters, "-f", "null", "-"]
    p = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise lc.ToolError(f"ffmpeg failed on {path}: {p.stderr.strip()[-300:]}")
    return p.stderr


def num(text):
    text = text.strip().lower()
    if text in ("-inf", "-infinity"):
        return -math.inf
    if text in ("inf", "infinity"):
        return math.inf
    try:
        return float(text)
    except ValueError:
        return None


def analyze_file(path):
    duration = lc.ffprobe_duration(path)
    err = ffmpeg_log(path, f"silencedetect=noise={SILENCE_DB}dB:d=0.1,astats=metadata=0:reset=0,"
                           "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json")
    overall = err.split("Overall", 1)[-1]
    peak = rms = None
    for line in overall.splitlines():
        m = re.search(r"Peak level dB:\s*(\S+)", line)
        if m and peak is None:
            peak = num(m.group(1))
        m = re.search(r"RMS level dB:\s*(\S+)", line)
        if m and rms is None:
            rms = num(m.group(1))
    loud = {}
    jm = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if jm:
        try:
            raw = json.loads(jm.group(0))
            loud = {"lufs": num(raw["input_i"]), "true_peak": num(raw["input_tp"]), "lra": num(raw["input_lra"])}
        except (ValueError, KeyError):
            pass
    silences, start = [], None
    for line in err.splitlines():
        m = re.search(r"silence_start:\s*(-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end:\s*([\d.]+)", line)
        if m and start is not None:
            silences.append((start, min(duration, float(m.group(1)))))
            start = None
    if start is not None:
        silences.append((start, duration))
    silent_total = sum(b - a for a, b in silences)
    return {
        "duration": round(duration, 3),
        "silence_ratio": round(silent_total / duration, 3) if duration else 1.0,
        "longest_silence": round(max(((b - a) for a, b in silences if a > 0.05 and b < duration - 0.05), default=0.0), 3),
        "peak_db": peak, "rms_db": rms, **loud,
        "tail_max_db": tail_max_volume(path),
    }


def tail_max_volume(path):
    m = re.search(r"max_volume:\s*(\S+) dB", ffmpeg_log(path, "volumedetect", seek_end=TAIL_CHECK_S))
    return num(m.group(1)) if m else None


def flags_for(stat, chars, speech_seconds):
    flags = []
    if chars and speech_seconds is not None:
        expected = chars / lc.CHARS_PER_SEC
        if speech_seconds < expected * (1 - TOLERANCE):
            flags.append("too_short")
        elif speech_seconds > expected * (1 + TOLERANCE):
            flags.append("too_long")
    rms, peak = stat["rms_db"], stat["peak_db"]
    if rms is None or rms < -80 or (peak is not None and peak < -70):
        flags.append("digital_silence")
    tail = stat["tail_max_db"]
    if tail is not None and tail > TAIL_SILENT_MAX_DB:
        flags.append("truncated")
    if stat["longest_silence"] >= DROPOUT_S:
        flags.append("silence_gap")
    if stat["silence_ratio"] > 0.5:
        flags.append("mostly_silent")
    if peak is not None and peak >= -0.3:
        flags.append("clipping")
    return flags


def fmt(v, spec=".1f"):
    if v is None:
        return "  n/a"
    if v == -math.inf:
        return " -inf"
    return format(v, spec)


def run(args):
    audio_dir = Path(args.audio_dir)
    count = lc.expected_count(args.slides_dir, args.count)
    only, selected = lc.select_slides(args, count)
    manifest = lc.read_json(audio_dir / "manifest.json", {}) or {}
    present = [n for n in selected if (audio_dir / f"{n:02d}.mp3").exists()]
    if not present:
        log(f"ERROR: no NN.mp3 found in {audio_dir}")
        return 2
    slides, errors = lc.load_script(args.parts_dir, count, set(), args.voice, lax=True)
    if errors and slides:
        log(f"note: script problems ignored by audio_stats ({len(errors)}); length checks use what loads")
    if not slides:
        log("note: no readable script; the too_short/too_long check is skipped")

    jobs = []  # (label, path, chars, speech seconds | None, non-speech overhead | None)
    for n in present:
        slide = slides.get(n)
        ent = (manifest.get("slides") or {}).get(str(n))
        chars = slide.chars if slide else 0
        speech = overhead = None
        if ent and ent.get("sentences") and slide and ent.get("hash") == slide.hash:
            speech = sum(s["end"] - s["start"] for s in ent["sentences"])
        elif slide:
            overhead = (lc.HEAD_MS + lc.TAIL_MS + lc.GAP_MS * (len(slide.sentences) - 1)) / 1000
        jobs.append((f"slide {n}", audio_dir / f"{n:02d}.mp3", chars, speech, overhead))
        if args.sentences and slide:
            for s in slide.sentences:
                clip = audio_dir / "_cache" / f"{s.hash}.mp3"
                if clip.exists():
                    jobs.append((f"slide {n} s{s.i + 1}", clip, len(s.speak) if len(s.speak) >= SHORT_TEXT else 0, None, 0.0))

    results = {}
    t0 = time.monotonic()
    for k, (label, path, chars, speech, overhead) in enumerate(jobs, 1):
        try:
            stat = analyze_file(path)
        except lc.ToolError as e:
            results[label] = {"file": path.name, "error": str(e), "flags": ["unreadable"]}
            log(f"[{k}/{len(jobs)}] {label}: ERROR {e}")
            continue
        if speech is None and overhead is not None:
            speech = max(0.0, stat["duration"] - overhead)
        stat["speech_seconds"] = round(speech, 3) if speech is not None else None
        stat["expected_seconds"] = round(chars / lc.CHARS_PER_SEC, 2) if chars else None
        stat["file"] = path.name
        stat["flags"] = flags_for(stat, chars, speech)
        results[label] = stat

    lufs = [v["lufs"] for v in results.values() if v.get("lufs") not in (None, -math.inf)]
    median = statistics.median(lufs) if lufs else None
    for v in results.values():
        if median is not None and v.get("lufs") not in (None, -math.inf) and abs(v["lufs"] - median) > LOUDNESS_OUTLIER_LU:
            v["flags"].append("loudness_outlier")

    log(f"{'file':<16}{'dur s':>7}{'exp s':>7}{'sil %':>6}{'peak':>7}{'rms':>7}{'LUFS':>7}{'TP':>6}  flags")
    for label, v in results.items():
        if "error" in v:
            continue
        log(f"{label:<16}{v['duration']:>7.1f}{fmt(v['speech_seconds'] if v['expected_seconds'] else None):>7}"
            f"{v['silence_ratio'] * 100:>6.0f}{fmt(v['peak_db']):>7}{fmt(v['rms_db']):>7}{fmt(v.get('lufs')):>7}"
            f"{fmt(v.get('true_peak')):>6}  {','.join(v['flags']) or '-'}")
    flagged = {k: v["flags"] for k, v in results.items() if v["flags"]}
    out = {"version": 1, "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "median_lufs": round(median, 2) if median is not None else None,
           "rule": f"speech seconds within chars/{lc.CHARS_PER_SEC} +-{int(TOLERANCE * 100)}%",
           "flagged": flagged, "files": results}
    lc.write_json(audio_dir / "audio_stats.json", out)
    log(f"{len(results)} files checked in {time.monotonic() - t0:.0f}s, {len(flagged)} flagged"
        + (": " + "; ".join(f"{k} [{', '.join(f)}]" for k, f in flagged.items()) if flagged else "")
        + f" -> {audio_dir / 'audio_stats.json'}")
    return 1 if (args.strict and flagged) else 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", help="slides to check, e.g. 5,12-20")
    p.add_argument("--sentences", action="store_true", help="also check the per-sentence clips in audio/_cache")
    p.add_argument("--parts-dir", default=str(lc.DEFAULT_PARTS_DIR))
    p.add_argument("--slides-dir", default=str(lc.DEFAULT_SLIDES_DIR))
    p.add_argument("--audio-dir", default=str(lc.DEFAULT_AUDIO_DIR))
    p.add_argument("--count", type=int)
    p.add_argument("--voice", default=lc.VOICE)
    p.add_argument("--strict", action="store_true", help="exit 1 if any file is flagged")
    return p.parse_args(argv)


def main(argv=None):
    try:
        return run(parse_args(argv))
    except lc.ToolError as e:
        log(f"ERROR: {lc.redact(e)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
