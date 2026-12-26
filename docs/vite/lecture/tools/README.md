# Lecture audio tools

Narration for the Vite lecture: `content/script/part*.json` → one MAI-Voice-2 clip per sentence → one
`audio/NN.mp3` per slide → `audio/manifest.json` (contract: `SPEC.md`). Run everything from
`docs/vite/lecture` with the venv that has the Speech SDK:

```bash
cd docs/vite/lecture
PY=~/.venvs/mai-tts/bin/python          # or: python -m venv v && v/bin/pip install -r requirements-audio.txt
az login                                 # AzureCliCredential; needs access to mai-transcribe-westus-resource (public-ai-rg, westus)
```

ffmpeg and ffprobe must be on PATH. Nothing here prints tokens; every log line is redacted.

## Workflow

```bash
$PY tools/lint_script.py                       # script grammar ({display|speak}, sentence/length rules)
$PY tools/narrate.py --dry-run                 # validation + sentence/char counts + estimated minutes, no Azure call
$PY tools/narrate.py --only 1,5,12-20          # synthesize a subset (sequential, 2 s throttle)
$PY tools/narrate.py                           # everything; re-runs synthesize only changed sentences
$PY tools/stt_check.py                         # speech-to-text round trip -> audio/stt_report.json
$PY tools/audio_stats.py                       # signal checks -> audio/audio_stats.json
```

### narrate.py

| flag | meaning |
|---|---|
| `--only 5,12-20` | build only these slides (only these must exist in the script) |
| `--dry-run` | validate, print counts/chars/estimated minutes, never touch Azure |
| `--force` | re-synthesize the selected sentences even if cached |
| `--parts-dir`, `--slides-dir`, `--audio-dir` | override `content/script`, `slides` (its `manifest.json` gives the slide count, default 89), `audio` — tests use these |
| `--count N` | expected slide count |
| `--throttle S` | seconds between calls (default 2.0, minimum 2.0) |
| `--max-retries N`, `--abort-after N` | retries per sentence (default 5, exponential backoff, longer for 429); stop after N sentences failed in a row (default 8) |
| `--lax` | allow Latin letters/digits outside `{display|speak}` (the lint rule is on by default) |
| `--no-trim` | keep the dead air MAI adds around clips (see below); changes the assembly, so every slide rebuilds |
| `--workers` | fixed at 1 — parallel calls cause 429/1007 |

Every run logs `[37/452] slide 12 s3 ok 5.2s (took 3.1s)`, `cached`, `retry` or `FAIL` per sentence (`sN` is
1-based; manifest `sentences[].i` is 0-based). Failed sentences go to `audio/_failures.json`; their slides are not
assembled and the run continues (exit 1 at the end). Ctrl-C is safe: finished clips are cached.

Exit codes: 0 ok, 1 some sentences failed, 2 script/validation or setup error.

### Resumability and hashes

* `audio/_cache/<sha1(voice + speak text)>.mp3` holds the raw clip of each sentence (git-ignored, safe to delete).
  Only sentences whose speak text changed are synthesized again; a fully cached run makes 0 Azure calls.
* Manifest `hash` (slide) = sha1(voice + whitespace-collapsed speak text of the whole slide); each sentence has its own
  `hash` (the cache key). A slide mp3 is skipped when the file exists and both match; otherwise it is rebuilt.
  `build.mjs` can detect stale audio by recomputing the slide hash from the script.
* A manifest built with another voice or assembly (gap/head/tail/trim) counts as empty → everything is rebuilt from cache.

### Assembly and timing

`150 ms head + clip + 280 ms gap + clip … + clip + 350 ms tail`, 24 kHz mono 48 kbps. MAI pads short clips with up to
~0.9 s of silence (a 1.9 s minimum length), which would add odd pauses; `narrate.py` trims leading/trailing silence
below −48 dBFS to ~30 ms / ~120 ms of margin (10 ms windows, never cuts speech). Sentence `start`/`end` in the manifest are
the trimmed clip's offsets in the slide mp3, computed from real sample counts, so the gaps are exactly 0.28 s.

`duration` and `total` are the `ffprobe` values (what a browser reports). They read about 60 ms more than the
decoded timeline because of the mp3 encoder delay/padding; decoders trim it, so the last sentence ends ≈0.4 s before
the reported end. Offsets are exact against the decoded audio.

## stt_check.py

Converts each slide mp3 to a 16 kHz wav, recognizes it with `ko-KR` continuous recognition (lexical form, so numbers
stay spelled out) and computes the character error rate against the speak text (Hangul/alphanumerics only,
spaces and punctuation ignored). Writes `audio/stt_report.json` (CER + recognized text per slide), prints the worst 10,
marks CER > 0.25 as SUSPECT (`--threshold`). Unchanged slides (same script and mp3) are not recognized again unless
`--force`; `--strict` exits 1 on suspects. STT quirks exist (e.g. “비트” heard as “기트”), so read suspects before
re-recording them.

## audio_stats.py

`ffprobe`/`ffmpeg` only (no Azure): duration, silence ratio, peak/RMS, loudness (LUFS, true peak, LRA) per
slide mp3, `--sentences` adds the cached clips. Flags: `too_short`/`too_long` (speech time outside chars/6.8 s ±45 %),
`digital_silence`, `truncated` (final 300 ms not silent), `silence_gap` (≥ 1.2 s dropout inside), `mostly_silent`,
`clipping` (peak ≥ −0.3 dBFS), `loudness_outlier` (> 5 LU from the median). Writes `audio/audio_stats.json`;
`--strict` exits 1 when anything is flagged.

## Tests

```bash
$PY -m unittest tools/test_lecture_tools.py    # offline: sentence splitting, hashes, --only parsing, CER, trim/assemble offsets
```

## Notes

* The first Azure call after an idle period can take ~20 s (cold start); later clips take ~3–4 s. Budget roughly
  `sentences × (2 s throttle + ~3 s)`; `--dry-run` prints the estimate.
* Azure auth is looked up with `az cognitiveservices account show` (override with `MAI_RESOURCE_ID` / `MAI_ENDPOINT`);
  the token is refreshed every ~30 minutes and never logged.
* `lecture_common.py` is the shared module; the `{display|speak}` grammar is imported from `lint_script.py`, not redefined.
