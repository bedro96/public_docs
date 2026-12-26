#!/usr/bin/env python3
"""Media / artifact verification for the Vite lecture (no browser needed).

  python3 verify/verify_media.py [--out DIR] [--no-signal] [--no-rebuild]

Checks audio clips (ffprobe + decode), sentence offsets, slide/thumb images, the built
vite-lecture.html (size, embedded data vs manifests, no absolute paths or secrets) and
that `node build.mjs --check` passes and a rebuild is byte-identical to the shipped page.
"""
import argparse
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

ROOT = common.LECTURE_DIR
DUR_TOL = 0.15
EXPECTED = 89


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(mp3: Path):
    import json

    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration,bit_rate,format_name:stream=codec_name,sample_rate,channels:format_tags",
             "-of", "json", str(mp3)])
    if r.returncode != 0:
        return {"error": r.stderr.strip()[:200]}
    j = json.loads(r.stdout)
    st = (j.get("streams") or [{}])[0]
    fmt = j.get("format", {})
    return {
        "duration": float(fmt.get("duration", "nan")),
        "bit_rate": int(fmt.get("bit_rate", 0) or 0),
        "codec": st.get("codec_name"),
        "rate": int(st.get("sample_rate", 0) or 0),
        "channels": st.get("channels"),
        "tags": fmt.get("tags") or {},
    }


def decode(mp3: Path, signal: bool):
    """Decode the whole clip: exact decoded duration and (optionally) volumedetect levels."""
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-stats", "-i", str(mp3)]
    if signal:
        cmd += ["-af", "volumedetect"]
    cmd += ["-f", "null", "-"]
    r = run(cmd)
    out = r.stderr
    times = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", out)
    dur = None
    if times:
        h, m, s = times[-1]
        dur = int(h) * 3600 + int(m) * 60 + float(s)
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", out)
    peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", out)
    h0 = re.search(r"histogram_0db:\s*(\d+)", out)
    return {"rc": r.returncode, "decoded": dur, "mean": float(mean.group(1)) if mean else None, "max": float(peak.group(1)) if peak else None,
            "full_scale": int(h0.group(1)) if h0 else 0,
            "errors": [l for l in out.splitlines() if re.search(r"error|invalid|corrupt|Header missing", l, re.I)][:3]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=common.default_out())
    ap.add_argument("--no-signal", action="store_true", help="skip the volumedetect pass")
    ap.add_argument("--no-rebuild", action="store_true", help="skip `node build.mjs --check` and the byte-identical rebuild")
    args = ap.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    R = common.Results("media")

    # ---------------------------------------------------------------- audio manifest
    am = common.load_json(ROOT / "audio" / "manifest.json")
    slides = am["slides"]
    keys = [str(i) for i in range(1, EXPECTED + 1)]
    R.check("audio manifest has slides 1..89 exactly", sorted(slides, key=int) == keys, f"{len(slides)} entries")
    R.check("manifest voice is MAI-Voice-2", "MAI-Voice-2" in am.get("voice", ""), am.get("voice"))
    files_on_disk = sorted(p.name for p in (ROOT / "audio").glob("*.mp3"))
    want_files = [f"{i:02d}.mp3" for i in range(1, EXPECTED + 1)]
    R.check("audio/ holds NN.mp3 for 1..89 and nothing else", files_on_disk == want_files,
            f"missing={sorted(set(want_files) - set(files_on_disk))} extra={sorted(set(files_on_disk) - set(want_files))}")
    R.check("manifest file names are NN.mp3", all(slides[k]["file"] == f"{int(k):02d}.mp3" for k in keys if k in slides))

    # ---------------------------------------------------------------- per clip: ffprobe + decode
    signal = not args.no_signal

    def one(k):
        mp3 = ROOT / "audio" / slides[k]["file"]
        return k, probe(mp3), decode(mp3, signal)

    with ThreadPoolExecutor(max_workers=2) as ex:
        per = {k: (p, d) for k, p, d in ex.map(one, keys)}

    probe_err = [k for k in keys if "error" in per[k][0]]
    R.check("ffprobe reads every clip", not probe_err, probe_err[:5])
    bad_dur, bad_dec, bad_fmt, drift = [], [], [], []
    for k in keys:
        p, d = per[k]
        if "error" in p:
            continue
        md = slides[k]["duration"]
        if abs(p["duration"] - md) > DUR_TOL:
            bad_dur.append((k, round(p["duration"], 3), md))
        if d["decoded"] is None or abs(d["decoded"] - md) > DUR_TOL or d["errors"]:
            bad_dec.append((k, d["decoded"], md, d["errors"]))
        if not (p["codec"] == "mp3" and p["rate"] == 24000 and p["channels"] == 1 and 40000 <= p["bit_rate"] <= 56000):
            bad_fmt.append((k, p["codec"], p["rate"], p["channels"], p["bit_rate"]))
        drift.append(abs(p["duration"] - md))
    R.check(f"ffprobe duration == manifest duration (±{DUR_TOL}s) for all 89", not bad_dur, bad_dur[:5] or f"max |Δ| {max(drift):.3f}s")
    R.check(f"fully decoded duration == manifest duration (±{DUR_TOL}s), no decode errors", not bad_dec, bad_dec[:5])
    R.check("every clip is mp3 24 kHz mono ~48 kbps", not bad_fmt, bad_fmt[:5])
    tag_junk = [(k, per[k][0]["tags"]) for k in keys if "error" not in per[k][0] and any(re.search(r"/home/|/tmp/|azureuser|key|token", str(v), re.I) for v in per[k][0]["tags"].values())]
    R.check("mp3 tags carry no paths/keys", not tag_junk, tag_junk[:3])

    # ---------------------------------------------------------------- sentences
    bad_order, bad_text, bad_idx, bad_range, tails = [], [], [], [], []
    n_sent = 0
    for k in keys:
        s = slides[k]
        sents = s.get("sentences") or []
        n_sent += len(sents)
        if not sents:
            bad_order.append((k, "no sentences"))
            continue
        prev_end = 0.0
        for j, x in enumerate(sents):
            if x.get("i") != j:
                bad_idx.append((k, j, x.get("i")))
            if not isinstance(x.get("text"), str) or not x["text"].strip():
                bad_text.append((k, j))
            if not (0 <= x["start"] < x["end"]):
                bad_order.append((k, j, "start>=end", x["start"], x["end"]))
            if x["start"] < prev_end - 1e-6:
                bad_order.append((k, j, "overlaps previous", x["start"], prev_end))
            if x["end"] > s["duration"] + DUR_TOL:
                bad_range.append((k, j, x["end"], s["duration"]))
            prev_end = x["end"]
        tails.append((s["duration"] - sents[-1]["end"], k))
    R.check("sentence offsets monotonic, start<end, non-overlapping", not bad_order, bad_order[:5] or f"{n_sent} sentences")
    R.check("sentence index i is 0..n-1 in order", not bad_idx, bad_idx[:5])
    R.check("every sentence text is non-empty", not bad_text, bad_text[:5])
    R.check(f"sentence offsets lie within [0, clip duration+{DUR_TOL}]", not bad_range, bad_range[:5])
    worst_tail = max(tails)
    tail_msg = f"largest tail {worst_tail[0]:.2f}s on slide {worst_tail[1]}"
    if worst_tail[0] < 3.0:
        R.check("last sentence ends close to clip end (<3 s tail)", True, tail_msg)
    else:
        R.warn("last sentence ends more than 3 s before clip end", tail_msg)
    lead = max(slides[k]["sentences"][0]["start"] for k in keys)
    R.check("first sentence starts within 1.5 s of clip start", lead < 1.5, f"max {lead:.2f}s")

    # ---------------------------------------------------------------- totals
    total_sum = sum(slides[k]["duration"] for k in keys)
    R.check("manifest total == sum of slide durations (±0.01 s)", abs(am["total"] - total_sum) < 0.01, f"total={am['total']} sum={total_sum:.3f}")
    probe_sum = sum(per[k][0].get("duration", 0) for k in keys)
    R.check("ffprobe durations sum to manifest total (±1 s)", abs(probe_sum - am["total"]) < 1.0, f"{probe_sum:.2f} vs {am['total']}")
    R.info("lecture length", f"{am['total']:.1f}s = {am['total'] / 60:.1f} min; {n_sent} sentences; shortest {min(slides[k]['duration'] for k in keys):.1f}s longest {max(slides[k]['duration'] for k in keys):.1f}s")

    # ---------------------------------------------------------------- signal level
    if signal:
        means = {k: per[k][1]["mean"] for k in keys if per[k][1]["mean"] is not None}
        peaks = {k: per[k][1]["max"] for k in keys if per[k][1]["max"] is not None}
        silent = [k for k, v in means.items() if v < -45 or peaks.get(k, 0) < -20]
        R.check("no silent clip (mean > -45 dB, peak > -20 dB)", len(means) == EXPECTED and not silent, silent[:8] or f"mean range {min(means.values()):.1f}..{max(means.values()):.1f} dB")
        # a few decoder-overshoot samples at full scale are inaudible; many mean audible clipping
        clipped = [(k, per[k][1]["full_scale"]) for k in keys if per[k][1]["full_scale"] > 100]
        R.check("no audible clipping (<=100 full-scale samples per clip)", not clipped, clipped[:8] or f"max {max(per[k][1]['full_scale'] for k in keys)} full-scale samples in one clip")
        med = statistics.median(means.values())
        spread = [(k, round(v - med, 1)) for k, v in means.items() if abs(v - med) > 6]
        if spread:
            R.warn("clips more than 6 dB from the median loudness", f"median {med:.1f} dB; {spread[:8]}")
        else:
            R.check("loudness is consistent (all clips within 6 dB of median)", True, f"median {med:.1f} dB")

    # ---------------------------------------------------------------- slides and thumbs
    from PIL import Image

    sm = common.load_json(ROOT / "slides" / "manifest.json")
    want_slides = [f"{i:02d}.webp" for i in range(1, EXPECTED + 1)]
    R.check("slides/manifest.json lists 01..89.webp, 1920x1080", sm["files"] == want_slides and sm["count"] == EXPECTED and (sm["width"], sm["height"]) == (1920, 1080), f"count={sm['count']} {sm['width']}x{sm['height']}")
    on_disk = sorted(p.name for p in (ROOT / "slides").glob("*.webp"))
    R.check("slides/ holds exactly NN.webp for 1..89", on_disk == want_slides, f"{len(on_disk)} files")
    bad_slide, bad_thumb, total_bytes = [], [], 0
    for name in want_slides:
        p = ROOT / "slides" / name
        try:
            with Image.open(p) as im:
                im.load()
                if im.format != "WEBP" or im.size != (1920, 1080):
                    bad_slide.append((name, im.format, im.size))
        except Exception as e:  # noqa: BLE001
            bad_slide.append((name, str(e)[:80]))
        total_bytes += p.stat().st_size
        t = ROOT / "slides" / "thumbs" / name
        try:
            with Image.open(t) as im:
                im.load()
                if im.format != "WEBP" or im.size != (320, 180):
                    bad_thumb.append((name, im.format, im.size))
        except Exception as e:  # noqa: BLE001
            bad_thumb.append((name, str(e)[:80]))
    R.check("all 89 slides decode as WEBP and are exactly 1920x1080", not bad_slide, bad_slide[:5])
    R.check("all 89 thumbs decode as WEBP and are exactly 320x180", not bad_thumb, bad_thumb[:5])
    R.info("slide bytes", f"{total_bytes / 1e6:.1f} MB total, avg {total_bytes / EXPECTED / 1024:.0f} KB")

    # ---------------------------------------------------------------- built page
    html_path = common.HTML
    raw = html_path.read_bytes()
    html = raw.decode("utf-8")
    R.check("vite-lecture.html is small (< 1 MB; media is lazy-loaded)", len(raw) < 1_000_000, f"{len(raw) / 1024:.0f} KB")
    leaks = [pat for pat in (r"/home/", r"/Users/", r"[A-Za-z]:\\\\", r"azureuser", r"/tmp/", r"\.copilot") if re.search(pat, html)]
    R.check("no absolute local paths in vite-lecture.html", not leaks, leaks)
    secret_pats = {
        "sk- key": r"sk-[A-Za-z0-9]{20,}", "JWT": r"eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}", "AWS key": r"AKIA[0-9A-Z]{16}",
        "Bearer": r"Bearer\s+[A-Za-z0-9._-]{16,}", "Azure endpoint": r"[a-z0-9-]+\.(cognitiveservices|openai|services\.ai)\.azure\.com",
        "SAS/sig": r"[?&]sig=[A-Za-z0-9%]{10,}", "subscription key": r"(Ocp-Apim-Subscription-Key|subscription-key|api[-_]?key)\s*[:=]",
        "ghp token": r"gh[pousr]_[A-Za-z0-9]{20,}", "private key": r"BEGIN (RSA |EC )?PRIVATE KEY",
    }
    # the embedded font is a base64 data: URI; random base64 can spell "AKIA..." case-insensitively, so scan the page without it
    prose = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "data:<base64>", html)
    found = [n for n, pat in secret_pats.items() if re.search(pat, prose, re.I)]
    R.check("no tokens/keys/endpoints embedded in vite-lecture.html", not found, found)
    urls = sorted(set(re.findall(r"https?://[^\s\"'<>)\\]+", html)))
    R.check("no external URLs (only the SVG/XML namespace)", all(u.startswith("http://www.w3.org/") for u in urls), urls[:5])
    R.check("no <script src>/<link href> pointing off-page", not re.search(r"<script[^>]+src=|<link[^>]+href=[\"'](?!data:)", html), "")
    R.check("html lang=ko", re.search(r"<html[^>]+lang=\"ko\"", html) is not None)

    data = common.embedded_data(html)
    ds = data["slides"]
    R.check("embedded data: 89 slides, numbered 1..89 in order", [s["n"] for s in ds] == list(range(1, EXPECTED + 1)))
    R.check("embedded data is not estimated (real audio for every slide)", data["meta"].get("estimated") is False and data["meta"].get("estimatedCount") == 0 and all(not s["estimated"] for s in ds), f"estimatedCount={data['meta'].get('estimatedCount')}")
    mism = []
    for s in ds:
        a = slides[str(s["n"])]
        if abs(s["duration"] - a["duration"]) > 1e-6 or [x["text"] for x in s["sentences"]] != [x["text"] for x in a["sentences"]] \
           or any(abs(x["start"] - y["start"]) > 1e-6 or abs(x["end"] - y["end"]) > 1e-6 for x, y in zip(s["sentences"], a["sentences"])):
            mism.append(s["n"])
    R.check("embedded durations, sentence texts and offsets == audio/manifest.json", not mism, mism[:8])
    starts_ok = all(abs(ds[i]["start"] - sum(ds[j]["duration"] for j in range(i))) < 0.01 for i in range(EXPECTED))
    R.check("embedded slide start offsets are cumulative durations", starts_ok)
    R.check("embedded total == manifest total == sum(durations)", abs(data["meta"]["total"] - am["total"]) < 0.01 and abs(data["meta"]["total"] - total_sum) < 0.01, f"{data['meta']['total']}")
    rel_bad = [s["n"] for s in ds for key in ("img", "thumb", "audio") if not re.fullmatch(r"(slides|slides/thumbs|audio)/\d{2}\.(webp|mp3)", s.get(key) or "")]
    R.check("embedded media URLs are relative (slides/NN.webp, slides/thumbs/NN.webp, audio/NN.mp3)", not rel_bad, rel_bad[:5])
    missing = [s["n"] for s in ds for key in ("img", "thumb", "audio") if not (ROOT / s[key]).is_file()]
    R.check("every embedded media URL exists on disk", not missing, missing[:5])
    ch = data["chapters"]
    R.check("chapters partition 1..89 with contiguous time ranges", ch[0]["from"] == 1 and ch[-1]["to"] == EXPECTED and all(ch[i]["to"] + 1 == ch[i + 1]["from"] for i in range(len(ch) - 1)) and abs(ch[-1]["end"] - am["total"]) < 0.01, f"{len(ch)} chapters")
    dl_missing = [d["href"] for d in data["meta"]["downloads"] if not (ROOT / d["href"]).resolve().is_file()]
    R.check("download links (v2 deck, references deck) exist", not dl_missing, dl_missing or [d["href"] for d in data["meta"]["downloads"]])
    R.check("credit 'Microsoft Korea STU' present", data["meta"].get("credit") == "Microsoft Korea STU")
    R.info("vite-lecture.html", f"{len(raw)} bytes ({len(raw) / 1024:.0f} KB)")

    # ---------------------------------------------------------------- published files scan (manifests + binaries)
    scan_hits = []
    for p in [ROOT / "audio" / "manifest.json", ROOT / "slides" / "manifest.json", ROOT / "content" / "outline.json"]:
        t = p.read_text(encoding="utf-8")
        if re.search(r"/home/|/Users/|azureuser|/tmp/|\.copilot", t):
            scan_hits.append(p.name)
    for p in list((ROOT / "audio").glob("*.mp3")) + list((ROOT / "slides").glob("*.webp")) + list((ROOT / "slides" / "thumbs").glob("*.webp")):
        b = p.read_bytes()
        if b"/home/" in b or b"azureuser" in b or b"/tmp/" in b:
            scan_hits.append(p.name)
    R.check("manifests, mp3 and webp files carry no absolute local paths", not scan_hits, scan_hits[:8])

    # ---------------------------------------------------------------- repo hygiene
    top = sorted(p.name for p in ROOT.iterdir())
    junk = [n for n in top if re.search(r"fixture|\.cli-|\.log$|\.tmp$|^tmp|\.bak$|~$|^verify_out", n)]
    junk += [p.name for p in (ROOT / "tests").iterdir() if p.name.startswith(".cli-")] if (ROOT / "tests").is_dir() else []
    R.check("no test fixtures/leftovers inside docs/vite/lecture", not junk, junk)

    # ---------------------------------------------------------------- build freshness
    if not args.no_rebuild:
        r = run(["node", "build.mjs", "--check", "--quiet"], cwd=ROOT)
        R.check("node build.mjs --check (strict: images, scripts, clips, hashes)", r.returncode == 0, (r.stdout + r.stderr).strip()[-250:])
        rebuilt = out / "rebuilt-vite-lecture.html"
        r = run(["node", "build.mjs", "--quiet", "--no-font-rebuild", "--out", str(rebuilt)], cwd=ROOT)
        if r.returncode == 0 and rebuilt.is_file():
            same = rebuilt.read_bytes() == raw
            R.check("a fresh build is byte-identical to the shipped vite-lecture.html", same, "" if same else f"shipped {len(raw)} B vs rebuilt {rebuilt.stat().st_size} B (rebuild left in {rebuilt})")
            if same:
                rebuilt.unlink()
        else:
            R.check("rebuild for freshness comparison", False, (r.stdout + r.stderr).strip()[-250:])

    R.save(out / "report-media.json")
    c = R.summary()
    print(f"\nMEDIA: {c['PASS']} passed, {c['FAIL']} failed, {c['WARN']} warnings  (report: {out / 'report-media.json'})")
    return 1 if R.failures else 0


if __name__ == "__main__":
    sys.exit(main())
