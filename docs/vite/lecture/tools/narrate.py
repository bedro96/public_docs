#!/usr/bin/env python3
"""Synthesize the lecture narration with MAI-Voice-2: one clip per sentence, one mp3 per slide.

Usage (from docs/vite/lecture):
  ~/.venvs/mai-tts/bin/python tools/narrate.py --dry-run
  ~/.venvs/mai-tts/bin/python tools/narrate.py --only 5,12-20
  ~/.venvs/mai-tts/bin/python tools/narrate.py            # everything; re-runs only synthesize changed sentences

Pipeline: content/script/part*.json -> sentences ({display|speak} markup resolved to the speak form)
-> audio/_cache/<sha1(voice+speak)>.mp3 (git-ignored, one per sentence) -> audio/NN.mp3
(150 ms head + clips separated by 280 ms + 350 ms tail, 24 kHz mono 48 kbps; dead air MAI adds around
short clips is trimmed to ~30 ms before / ~120 ms after the speech, see --no-trim) -> audio/manifest.json.
Failures are written to audio/_failures.json. Synthesis is strictly sequential (--workers is fixed at 1).
"""
import argparse
import hashlib
import random
import sys
import time
from pathlib import Path

import lecture_common as lc
from lecture_common import log

DEFAULT_THROTTLE = 2.0
MIN_THROTTLE = 2.0
BACKOFF_CAP = 180.0


class SynthError(Exception):
    def __init__(self, message, code="", throttled=False, auth=False):
        super().__init__(message)
        self.code, self.throttled, self.auth = code, throttled, auth


def classify(code, details):
    text = f"{code} {details}".lower()
    throttled = "toomanyrequests" in text or "429" in text or "too many requests" in text or "throttl" in text
    auth = "authenticationfailure" in text or "401" in text or "unauthorized" in text or "forbidden" in text
    return throttled, auth


def synthesize(auth, voice, text, out_path):
    """One Azure call: fresh SpeechConfig, synthesizer bound to a variable (never inline-chained)."""
    import azure.cognitiveservices.speech as speechsdk

    try:
        endpoint, authorization = auth.authorization()
    except Exception as e:
        raise SynthError(f"auth: {lc.redact(e)}", "AuthenticationFailure", auth=True)
    cfg = speechsdk.SpeechConfig(endpoint=endpoint)
    cfg.authorization_token = authorization
    cfg.speech_synthesis_voice_name = voice
    cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3)
    out_path.unlink(missing_ok=True)
    syn = speechsdk.SpeechSynthesizer(speech_config=cfg,
                                      audio_config=speechsdk.audio.AudioOutputConfig(filename=str(out_path)))
    result = syn.speak_text_async(text).get()
    reason = result.reason
    failure = None
    if reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        det = result.cancellation_details
        code = getattr(det.error_code, "name", str(det.error_code))
        details = lc.redact(det.error_details or "")
        throttled, is_auth = classify(code, details)
        failure = SynthError(f"{code}: {details[:200]}", code, throttled, is_auth)
    del syn  # closes the output file
    if failure:
        raise failure
    size = out_path.stat().st_size if out_path.exists() else 0
    if size < lc.MIN_CLIP_BYTES:
        raise SynthError(f"empty or truncated clip ({size} bytes)", "EmptyClip")


def check_clip(path, speak):
    """Decode a clip and reject ones that are empty or implausibly short for their text."""
    pcm = lc.decode_pcm(path)
    dur = lc.pcm_seconds(pcm)
    if dur < 0.25:
        raise SynthError(f"clip is only {dur:.2f}s long", "ShortClip")
    if len(speak) >= 10 and len(speak) / dur > 20:
        raise SynthError(f"clip too short for its text ({len(speak)} chars in {dur:.1f}s): truncated?", "ShortClip")
    return pcm


def backoff_delay(attempt, throttled):
    base = 10.0 if throttled else 4.0
    return min(BACKOFF_CAP, base * 2 ** (attempt - 1)) * random.uniform(0.8, 1.2)


class Runner:
    def __init__(self, args, audio_dir):
        self.args = args
        self.audio_dir = audio_dir
        self.cache = audio_dir / "_cache"
        self.auth = lc.Auth(args.resource, args.resource_group)
        self.throttle = lc.Throttle(max(MIN_THROTTLE, args.throttle))
        self.stats = dict(calls=0, synthesized=0, cached=0, retries=0, failed_sentences=0,
                          assembled=0, skipped_slides=0, failed_slides=0)
        self.consecutive_failures = 0
        self.fresh = set()
        self.failures = []

    def cache_path(self, h):
        return self.cache / f"{h}.mp3"

    def cached_ok(self, h):
        p = self.cache_path(h)
        return p.exists() and p.stat().st_size >= lc.MIN_CLIP_BYTES

    def synth_sentence(self, slide, s, tag):
        """Synthesize into the cache with throttle + exponential backoff. Returns decoded PCM."""
        final = self.cache_path(s.hash)
        part = final.with_name(final.name + ".part")
        self.cache.mkdir(parents=True, exist_ok=True)
        last = None
        for attempt in range(1, self.args.max_retries + 2):
            self.throttle.wait()
            self.stats["calls"] += 1
            t0 = time.monotonic()
            try:
                synthesize(self.auth, self.args.voice, s.speak, part)
                pcm = check_clip(part, s.speak)
                part.replace(final)
                self.throttle.mark()
                self.stats["synthesized"] += 1
                self.fresh.add(s.hash)
                self.consecutive_failures = 0
                return pcm, time.monotonic() - t0
            except SynthError as e:
                last = e
            except lc.ToolError as e:
                last = SynthError(str(e), "DecodeError")
            except Exception as e:  # SDK/network surprises must not kill a long batch
                last = SynthError(f"{type(e).__name__}: {lc.redact(e)[:200]}", type(e).__name__)
            self.throttle.mark()
            part.unlink(missing_ok=True)
            if last.auth:
                self.auth.invalidate()
            if attempt > self.args.max_retries:
                break
            delay = backoff_delay(attempt, last.throttled)
            self.stats["retries"] += 1
            log(f"{tag} slide {slide.n} s{s.i + 1} retry {attempt}/{self.args.max_retries} "
                f"in {delay:.0f}s ({last})")
            time.sleep(delay)
        self.stats["failed_sentences"] += 1
        self.consecutive_failures += 1
        self.failures.append({"slide": slide.n, "i": s.i, "hash": s.hash, "speak": s.speak,
                              "error": lc.redact(last), "code": last.code, "attempts": self.args.max_retries + 1,
                              "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        raise last


def load_manifest(audio_dir, voice):
    """Existing manifest, or an empty one if it was built with another voice/assembly (all entries stale)."""
    man = lc.read_json(audio_dir / "manifest.json", {})
    if not isinstance(man, dict) or man.get("assembly") != lc.ASSEMBLY or man.get("voice") != voice:
        return {}
    return man


def entry_current(slide, manifest, audio_dir):
    """True if audio/NN.mp3 exists and the manifest entry was built from exactly this text and assembly."""
    ent = (manifest.get("slides") or {}).get(str(slide.n))
    if not ent:
        return False
    if not (audio_dir / ent.get("file", "")).exists() or ent.get("hash") != slide.hash:
        return False
    return [x.get("hash") for x in ent.get("sentences", [])] == [s.hash for s in slide.sentences]


def file_sha256(path):
    """Checksum of the shipped mp3 bytes; build.mjs compares it so a swapped or corrupted clip cannot pass the build."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def backfill_checksums(audio_dir):
    """Add sha256 to manifest entries written before checksums existed, without touching the audio."""
    man = lc.read_json(audio_dir / "manifest.json", {})
    changed = 0
    for ent in (man.get("slides") or {}).values():
        digest = file_sha256(audio_dir / ent["file"])
        if ent.get("sha256") != digest:
            ent["sha256"] = digest
            changed += 1
    lc.write_json(audio_dir / "manifest.json", man)
    log(f"checksums: {changed} entries updated, {len(man.get('slides') or {})} total")
    return 0


def build_entry(slide, spans, mp3_path):
    return {
        "file": mp3_path.name,
        "duration": round(lc.ffprobe_duration(mp3_path), 3),
        "sha256": file_sha256(mp3_path),
        "hash": slide.hash,
        "sentences": [{"i": s.i, "start": round(a, 3), "end": round(b, 3), "text": s.display, "hash": s.hash}
                      for s, (a, b) in zip(slide.sentences, spans)],
    }


def write_manifest(audio_dir, manifest, count, voice):
    slides = {k: v for k, v in (manifest.get("slides") or {}).items() if k.isdigit() and 1 <= int(k) <= count}
    ordered = {k: slides[k] for k in sorted(slides, key=int)}
    out = {"version": 1, "voice": voice, "format": lc.FORMAT_LABEL,
           "total": round(sum(v["duration"] for v in ordered.values()), 3),
           "assembly": lc.ASSEMBLY, "slides": ordered}
    lc.write_json(audio_dir / "manifest.json", out)
    return out


def dry_run(args, slides, selected, manifest, audio_dir, count):
    cache = audio_dir / "_cache"
    sents = [(slides[n], s) for n in selected for s in slides[n].sentences]
    chars = sum(len(s.speak) for _, s in sents)
    uniq = {}
    for _, s in sents:
        uniq.setdefault(s.hash, s)
    todo = {h: s for h, s in uniq.items()
            if args.force or not (cache / f"{h}.mp3").exists() or (cache / f"{h}.mp3").stat().st_size < lc.MIN_CLIP_BYTES}
    todo_chars = sum(len(s.speak) for s in todo.values())
    speech = chars / lc.CHARS_PER_SEC
    overhead = sum((lc.HEAD_MS + lc.TAIL_MS + lc.GAP_MS * (len(slides[n].sentences) - 1)) / 1000 for n in selected)
    per_call = max(MIN_THROTTLE, args.throttle)
    wall = (20 + len(todo) * (per_call + 2.0) + 0.5 * todo_chars / lc.CHARS_PER_SEC) if todo else 0  # 20 s = first-call warm-up seen in tests
    stale = [n for n in selected if not entry_current(slides[n], manifest, audio_dir)]
    if args.verbose:
        for n in selected:
            sl = slides[n]
            new = sum(1 for s in sl.sentences if s.hash in todo)
            log(f"  slide {n:>2}: {len(sl.sentences)} sentences, {sl.chars} chars, "
                f"{new} to synthesize, ~{sl.chars / lc.CHARS_PER_SEC:.0f}s")
    log(f"[dry-run] voice {args.voice} | no Azure calls were made")
    log(f"slides selected     : {len(selected)} of {count}")
    log(f"sentences           : {len(sents)} ({len(uniq)} distinct)")
    log(f"spoken characters   : {chars}")
    log(f"estimated audio     : {(speech + overhead) / 60:.1f} min  (chars/{lc.CHARS_PER_SEC} s + gaps/padding)")
    log(f"to synthesize       : {len(todo)} sentences, {todo_chars} chars ({len(uniq) - len(todo)} already cached)")
    log(f"estimated synthesis : ~{wall / 60:.1f} min wall clock (rough: throttle {per_call:.0f}s + ~2s + half the audio length per call)")
    log(f"slides needing a build: {len(stale)}" + (f" ({lc.ranges(stale)})" if stale else ""))
    return 0


def run(args):
    audio_dir = Path(args.audio_dir)
    count = lc.expected_count(args.slides_dir, args.count)
    only, required = lc.select_slides(args, count)
    slides, errors = lc.load_script(args.parts_dir, count, set(required), args.voice, args.lax)
    if errors:
        for e in errors:
            log(f"ERROR: {e}")
        log(f"{len(errors)} script errors; nothing synthesized")
        return 2
    selected = required
    manifest = load_manifest(audio_dir, args.voice)
    if args.dry_run:
        return dry_run(args, slides, selected, manifest, audio_dir, count)

    audio_dir.mkdir(parents=True, exist_ok=True)
    r = Runner(args, audio_dir)
    total = sum(len(slides[n].sentences) for n in selected)
    done = 0
    t_start = time.monotonic()
    failures_path = audio_dir / "_failures.json"
    prior_failures = [f for f in (lc.read_json(failures_path, []) or []) if f.get("slide") not in set(selected)]
    manifest.setdefault("slides", {})
    aborted = False

    try:
        for n in selected:
            slide = slides[n]
            k = len(slide.sentences)
            if not args.force and entry_current(slide, manifest, audio_dir):
                log(f"[{done + 1}-{done + k}/{total}] slide {n} up to date (skipped)")
                done += k
                r.stats["skipped_slides"] += 1
                continue
            clips, slide_ok = [], True
            for s in slide.sentences:
                done += 1
                tag = f"[{done}/{total}]"
                use_cache = r.cached_ok(s.hash) and (not args.force or s.hash in r.fresh)
                try:
                    pcm = None
                    if use_cache:
                        try:
                            pcm = lc.decode_pcm(r.cache_path(s.hash))
                        except lc.ToolError:
                            r.cache_path(s.hash).unlink(missing_ok=True)  # corrupt cache entry: synthesize again
                    if pcm is not None:
                        r.stats["cached"] += 1
                        log(f"{tag} slide {n} s{s.i + 1} cached {lc.pcm_seconds(pcm):.1f}s")
                    else:
                        pcm, took = r.synth_sentence(slide, s, tag)
                        log(f"{tag} slide {n} s{s.i + 1} ok {lc.pcm_seconds(pcm):.1f}s (took {took:.1f}s)")
                    clips.append(pcm)
                except (SynthError, lc.ToolError) as e:
                    slide_ok = False
                    log(f"{tag} slide {n} s{s.i + 1} FAIL {lc.redact(e)}")
                    if r.consecutive_failures >= args.abort_after:
                        aborted = True
                        break
            if aborted:
                r.stats["failed_slides"] += 1
                break
            if not slide_ok:
                r.stats["failed_slides"] += 1
                continue
            pcm, spans, _ = lc.assemble(clips)
            out = audio_dir / f"{n:02d}.mp3"
            part = out.with_name(out.name + ".part")
            lc.encode_mp3(pcm, part)
            part.replace(out)
            ent = build_entry(slide, spans, out)
            expected = len(pcm) / 2 / lc.SAMPLE_RATE
            if abs(ent["duration"] - expected) > 0.12:
                log(f"warning: slide {n} file is {ent['duration']:.3f}s but the timeline is {expected:.3f}s")
            manifest["slides"][str(n)] = ent
            write_manifest(audio_dir, manifest, count, args.voice)
            r.stats["assembled"] += 1
            log(f"slide {n} -> {out.name} {ent['duration']:.1f}s, {k} sentences")
    except KeyboardInterrupt:
        log("interrupted; finished clips are cached, re-run to resume")
        aborted = True
    finally:
        all_failures = prior_failures + r.failures
        if all_failures:
            lc.write_json(failures_path, all_failures)
        else:
            failures_path.unlink(missing_ok=True)

    final = write_manifest(audio_dir, manifest, count, args.voice) if manifest["slides"] else None
    stale = [n for n in range(1, count + 1) if not entry_current(slides[n], manifest, audio_dir)] \
        if len(slides) == count else []
    st = r.stats
    log("")
    log(f"azure calls {st['calls']} (ok {st['synthesized']}, retries {st['retries']}) | cached clips {st['cached']} | "
        f"slides built {st['assembled']}, skipped {st['skipped_slides']}, failed {st['failed_slides']} | "
        f"elapsed {(time.monotonic() - t_start) / 60:.1f} min")
    if final:
        log(f"manifest: {len(final['slides'])}/{count} slides, total {final['total']:.1f}s ({final['total'] / 60:.1f} min)")
    if stale:
        log(f"slides still missing or stale vs. the script: {lc.ranges(stale)}")
    if r.failures:
        log(f"{len(r.failures)} failed sentences -> {failures_path}")
    if aborted and r.consecutive_failures >= args.abort_after:
        log(f"aborted after {args.abort_after} consecutive failures (auth or service problem?)")
    return 1 if (r.failures or aborted) else 0


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", help="slides to build, e.g. 5,12-20 (default: all)")
    p.add_argument("--dry-run", action="store_true", help="validate and print counts/chars/estimated minutes; no Azure calls")
    p.add_argument("--backfill-checksums", action="store_true", help="only add sha256 of each existing mp3 to audio/manifest.json")
    p.add_argument("--force", action="store_true", help="re-synthesize the selected sentences even if cached")
    p.add_argument("--parts-dir", default=str(lc.DEFAULT_PARTS_DIR), help="folder with part*.json")
    p.add_argument("--slides-dir", default=str(lc.DEFAULT_SLIDES_DIR), help="folder with manifest.json (count) of the slide images")
    p.add_argument("--audio-dir", default=str(lc.DEFAULT_AUDIO_DIR), help="output folder (NN.mp3, manifest.json, _cache/)")
    p.add_argument("--count", type=int, help="expected slide count (default: slides/manifest.json, else 89)")
    p.add_argument("--workers", type=int, default=1, help="fixed at 1: parallel calls cause 1007/429 errors")
    p.add_argument("--voice", default=lc.VOICE)
    p.add_argument("--resource", default=lc.RESOURCE_NAME)
    p.add_argument("--resource-group", default=lc.RESOURCE_GROUP)
    p.add_argument("--throttle", type=float, default=DEFAULT_THROTTLE, help=f"seconds between Azure calls (minimum {MIN_THROTTLE:g})")
    p.add_argument("--max-retries", type=int, default=5, help="retries per sentence after the first attempt")
    p.add_argument("--abort-after", type=int, default=8, help="stop after this many sentences failed in a row")
    p.add_argument("--lax", action="store_true", help="do not reject Latin/digits outside {display|speak} markup")
    p.add_argument("--no-trim", action="store_true", help="keep the dead air MAI adds around clips (changes the assembly -> all slides rebuild)")
    p.add_argument("-v", "--verbose", action="store_true", help="per-slide lines in --dry-run")
    args = p.parse_args(argv)
    if args.no_trim:
        lc.ASSEMBLY["trim"] = None
    if args.workers != 1:
        p.error("--workers is fixed at 1")
    if args.max_retries < 0 or args.abort_after < 1:
        p.error("--max-retries must be >= 0 and --abort-after >= 1")
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.backfill_checksums:
            return backfill_checksums(Path(args.audio_dir))
        return run(args)
    except lc.ToolError as e:
        log(f"ERROR: {lc.redact(e)}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
