#!/usr/bin/env python3
"""Speech-to-text round trip for the narration clips: does the TTS say what the script says?

Usage (from docs/vite/lecture):
  ~/.venvs/mai-tts/bin/python tools/stt_check.py                  # every audio/NN.mp3
  ~/.venvs/mai-tts/bin/python tools/stt_check.py --only 5,12-20 --force

For each slide mp3: ffmpeg -> 16 kHz mono wav (audio/_cache/stt/, deleted afterwards) -> SpeechRecognizer
(ko-KR, continuous recognition, same Entra auth as narrate.py) -> character error rate against the speak text
of the slide. Writes audio/stt_report.json and prints the 10 worst slides. CER > 0.25 is marked SUSPECT.
Slides whose script text or mp3 did not change since the last report are not re-recognized (use --force).
"""
import argparse
import hashlib
import json
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path

import lecture_common as lc
from lecture_common import log

THRESHOLD = 0.25
MIN_THROTTLE = 1.0


def cer_text(s):
    """Hangul/alphanumerics only: spaces, punctuation and case are not recognition errors."""
    return re.sub(r"[^0-9a-z가-힣]", "", unicodedata.normalize("NFC", s).lower())


def edit_distance(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(reference, hypothesis):
    ref, hyp = cer_text(reference), cer_text(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    return edit_distance(ref, hyp) / len(ref)


class RecognitionError(Exception):
    pass


def recognize(auth, wav, timeout):
    """One continuous recognition over a wav file -> (display_text, lexical_text)."""
    import azure.cognitiveservices.speech as speechsdk

    try:
        endpoint, authorization = auth.authorization()
    except Exception as e:
        auth.invalidate()
        raise RecognitionError(f"auth: {lc.redact(e)}")
    cfg = speechsdk.SpeechConfig(endpoint=endpoint)
    cfg.authorization_token = authorization
    cfg.speech_recognition_language = "ko-KR"
    cfg.output_format = speechsdk.OutputFormat.Detailed
    rec = speechsdk.SpeechRecognizer(speech_config=cfg, audio_config=speechsdk.audio.AudioConfig(filename=str(wav)))
    display, lexical, errors = [], [], []
    done = threading.Event()

    def on_recognized(evt):
        res = evt.result
        if res.reason != speechsdk.ResultReason.RecognizedSpeech:
            return
        display.append(res.text)
        try:
            lexical.append(json.loads(res.json)["NBest"][0]["Lexical"])
        except (ValueError, KeyError, IndexError, TypeError):
            lexical.append(res.text)

    def on_canceled(evt):
        det = evt.cancellation_details
        if det.reason == speechsdk.CancellationReason.Error:
            errors.append(f"{getattr(det.error_code, 'name', det.error_code)}: {lc.redact(det.error_details)[:200]}")
        done.set()

    rec.recognized.connect(on_recognized)
    rec.canceled.connect(on_canceled)
    rec.session_stopped.connect(lambda evt: done.set())
    rec.start_continuous_recognition()
    finished = done.wait(timeout)
    rec.stop_continuous_recognition()
    if errors:
        if "authentication" in errors[0].lower():
            auth.invalidate()
        raise RecognitionError(errors[0])
    if not finished:
        raise RecognitionError(f"no result within {timeout:.0f}s")
    return " ".join(display).strip(), " ".join(lexical).strip()


def file_sha1(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()


def run(args):
    audio_dir = Path(args.audio_dir)
    count = lc.expected_count(args.slides_dir, args.count)
    only, selected = lc.select_slides(args, count)
    present = [n for n in selected if (audio_dir / f"{n:02d}.mp3").exists()]
    absent = [n for n in selected if n not in present]
    if only is not None and absent:
        log(f"ERROR: no audio for requested slides: {lc.ranges(absent)}")
        return 2
    if not present:
        log(f"ERROR: no NN.mp3 found in {audio_dir}")
        return 2
    slides, errors = lc.load_script(args.parts_dir, count, set(present), args.voice, lax=True)
    if errors:
        for e in errors:
            log(f"ERROR: {e}")
        return 2
    if absent:
        log(f"note: no audio yet for {len(absent)} slides ({lc.ranges(absent)}); skipped")

    report_path = audio_dir / "stt_report.json"
    old = lc.read_json(report_path, {}) or {}
    results = {k: v for k, v in (old.get("slides") or {}).items() if k.isdigit() and 1 <= int(k) <= count}
    auth = lc.Auth(args.resource, args.resource_group)
    throttle = lc.Throttle(max(MIN_THROTTLE, args.throttle))
    wav_dir = audio_dir / "_cache" / "stt"
    wav_dir.mkdir(parents=True, exist_ok=True)
    calls = skipped = failed = 0
    t_start = time.monotonic()

    for k, n in enumerate(present, 1):
        slide = slides[n]
        mp3 = audio_dir / f"{n:02d}.mp3"
        sha = file_sha1(mp3)
        prev = results.get(str(n))
        if not args.force and prev and prev.get("audio_sha1") == sha and prev.get("hash") == slide.hash and "error" not in prev:
            skipped += 1
            log(f"[{k}/{len(present)}] slide {n} unchanged since last report, CER {prev['cer']:.3f}")
            continue
        wav = wav_dir / f"{n:02d}.wav"
        last_error = None
        try:
            lc.convert_wav16k(mp3, wav)
            duration = lc.ffprobe_duration(mp3)
            timeout = max(120.0, duration * 2 + 30)
            for attempt in range(1, args.max_retries + 2):
                throttle.wait()
                calls += 1
                try:
                    display, lexical = recognize(auth, wav, timeout)
                    throttle.mark()
                    last_error = None
                    break
                except RecognitionError as e:
                    throttle.mark()
                    last_error = e
                    if attempt <= args.max_retries:
                        delay = min(120.0, 5.0 * 2 ** (attempt - 1))
                        log(f"[{k}/{len(present)}] slide {n} retry {attempt}/{args.max_retries} in {delay:.0f}s ({e})")
                        time.sleep(delay)
        except lc.ToolError as e:
            last_error = e
        finally:
            wav.unlink(missing_ok=True)
        if last_error is not None:
            failed += 1
            results[str(n)] = {"error": lc.redact(last_error), "hash": slide.hash, "audio_sha1": sha}
            log(f"[{k}/{len(present)}] slide {n} FAIL {lc.redact(last_error)}")
            continue
        score = cer(slide.speak, lexical or display)
        results[str(n)] = {
            "cer": round(score, 4), "cer_display": round(cer(slide.speak, display), 4), "suspect": score > args.threshold,
            "reference": slide.speak, "recognized": display, "lexical": lexical,
            "duration": round(duration, 3), "hash": slide.hash, "audio_sha1": sha,
        }
        log(f"[{k}/{len(present)}] slide {n} CER {score:.3f}{' SUSPECT' if score > args.threshold else ''}")

    scored = {k: v for k, v in results.items() if "cer" in v}
    for v in scored.values():
        v["suspect"] = v["cer"] > args.threshold
    ordered = {k: results[k] for k in sorted(results, key=int)}
    summary = {
        "checked": len(scored), "errors": len(results) - len(scored),
        "suspect": sorted(int(k) for k, v in scored.items() if v["suspect"]),
        "mean_cer": round(sum(v["cer"] for v in scored.values()) / len(scored), 4) if scored else None,
        "max_cer": max((v["cer"] for v in scored.values()), default=None),
    }
    lc.write_json(report_path, {"version": 1, "language": "ko-KR", "threshold": args.threshold,
                                "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "summary": summary,
                                "slides": ordered})

    log("")
    log("worst slides by CER:")
    for k, v in sorted(scored.items(), key=lambda kv: -kv[1]["cer"])[:10]:
        flag = "SUSPECT" if v["suspect"] else "       "
        log(f"  slide {int(k):>2}  CER {v['cer']:.3f}  {flag}")
        if v["suspect"] or v["cer"] > args.threshold / 2:
            log(f"      script: {v['reference'][:90]}")
            log(f"      heard : {(v['lexical'] or v['recognized'])[:90]}")
    log(f"stt calls {calls}, unchanged {skipped}, failed {failed} | checked {summary['checked']} | "
        f"mean CER {summary['mean_cer']} | suspect (> {args.threshold}): {len(summary['suspect'])}"
        + (f" ({lc.ranges(summary['suspect'])})" if summary["suspect"] else "")
        + f" | {(time.monotonic() - t_start) / 60:.1f} min -> {report_path}")
    return 1 if (args.strict and (summary["suspect"] or failed)) else 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", help="slides to check, e.g. 5,12-20 (default: every slide with an mp3)")
    p.add_argument("--force", action="store_true", help="recognize again even if the slide is unchanged")
    p.add_argument("--parts-dir", default=str(lc.DEFAULT_PARTS_DIR))
    p.add_argument("--slides-dir", default=str(lc.DEFAULT_SLIDES_DIR))
    p.add_argument("--audio-dir", default=str(lc.DEFAULT_AUDIO_DIR))
    p.add_argument("--count", type=int)
    p.add_argument("--voice", default=lc.VOICE)
    p.add_argument("--resource", default=lc.RESOURCE_NAME)
    p.add_argument("--resource-group", default=lc.RESOURCE_GROUP)
    p.add_argument("--threshold", type=float, default=THRESHOLD, help="CER above this is suspect (default 0.25)")
    p.add_argument("--throttle", type=float, default=1.5, help=f"seconds between recognitions (minimum {MIN_THROTTLE:g})")
    p.add_argument("--max-retries", type=int, default=3)
    p.add_argument("--strict", action="store_true", help="exit 1 if any slide is suspect or failed")
    return p.parse_args(argv)


def main(argv=None):
    try:
        return run(parse_args(argv))
    except lc.ToolError as e:
        log(f"ERROR: {lc.redact(e)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
