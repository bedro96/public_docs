#!/usr/bin/env python3
"""Shared helpers for the lecture audio tools (narrate.py, stt_check.py, audio_stats.py).

Not a CLI. The {display|speak} grammar is NOT redefined here: MARK, SENT_SPLIT, OUTSIDE_OK,
display_text and speak_text all come from lint_script.py.
"""
import array
import json
import os
import re
import subprocess
import sys
import time
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
ROOT = TOOLS_DIR.parent
sys.path.insert(0, str(TOOLS_DIR))
import lint_script as lint  # noqa: E402

VOICE = "ko-KR-Haena:MAI-Voice-2"
RESOURCE_NAME = "mai-transcribe-westus-resource"
RESOURCE_GROUP = "public-ai-rg"
DEFAULT_COUNT = 89

SAMPLE_RATE = 24000
GAP_MS = 280    # silence between sentences
HEAD_MS = 150   # silence before the first sentence
TAIL_MS = 350   # silence after the last sentence
FORMAT_LABEL = "mp3 24kHz 48kbps mono"
CHARS_PER_SEC = 6.8
MIN_CLIP_BYTES = 2000
ASSEMBLY = {"gap_ms": GAP_MS, "head_ms": HEAD_MS, "tail_ms": TAIL_MS, "sample_rate": SAMPLE_RATE, "bitrate": "48k",
            "trim": {"thresh_db": -48, "lead_ms": 30, "trail_ms": 120}}

DEFAULT_PARTS_DIR = ROOT / "content" / "script"
DEFAULT_SLIDES_DIR = ROOT / "slides"
DEFAULT_AUDIO_DIR = ROOT / "audio"

_MASK = re.compile("\ue000(\\d+)\ue001")
_SECRET = re.compile(r"aad#[^\s'\"]+|eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*")


class ToolError(RuntimeError):
    pass


def log(msg=""):
    print(msg, flush=True)


def redact(text):
    """Strip anything that looks like an auth token from a string before it is printed or stored."""
    return _SECRET.sub("<redacted>", str(text))


def normalize(s):
    return re.sub(r"\s+", " ", s).strip()


def sha1_hex(*parts):
    return hashlib.sha1("".join(parts).encode("utf-8")).hexdigest()


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(part, path)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------- script model

@dataclass
class Sentence:
    i: int
    raw: str
    display: str
    speak: str
    hash: str


@dataclass
class Slide:
    n: int
    file: str
    sentences: list = field(default_factory=list)
    speak: str = ""
    hash: str = ""

    @property
    def chars(self):
        return len(self.speak)


def split_sentences(raw):
    """Split on . ? ! followed by whitespace, never inside a {display|speak} group.

    Uses lint_script's own SENT_SPLIT; the markup groups are masked first so a '. ' inside a
    display part cannot cut a sentence in half.
    """
    marks = []

    def mask(m):
        marks.append(m.group(0))
        return f"\ue000{len(marks) - 1}\ue001"

    masked = lint.MARK.sub(mask, raw.strip())
    parts = [p for p in lint.SENT_SPLIT.split(masked) if p.strip()]
    return [_MASK.sub(lambda m: marks[int(m.group(1))], p).strip() for p in parts]


def display_of(raw):
    return normalize(lint.display_text(raw))


def speak_of(raw):
    return normalize(lint.speak_text(raw))


def build_slide(n, text, voice=VOICE, file="?"):
    sentences = []
    for i, raw in enumerate(split_sentences(text)):
        sp = speak_of(raw)
        sentences.append(Sentence(i, raw, display_of(raw), sp, sha1_hex(voice, sp)))
    speak = speak_of(text)
    return Slide(n, file, sentences, speak, sha1_hex(voice, speak))


def parse_only(spec, count):
    """'5,12-20' -> {5, 12..20}; None -> None (= everything)."""
    if not spec:
        return None
    out = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise ToolError(f"--only: cannot parse '{part}' (use e.g. 5,12-20)")
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a > b:
            raise ToolError(f"--only: empty range '{part}'")
        out.update(range(a, b + 1))
    bad = sorted(x for x in out if not 1 <= x <= count)
    if bad:
        raise ToolError(f"--only: slide numbers outside 1..{count}: {bad}")
    return out


def expected_count(slides_dir, override=None):
    """Number of slides the lecture must have: --count, else slides/manifest.json count, else 89."""
    if override:
        return override
    man = read_json(Path(slides_dir) / "manifest.json", {})
    if isinstance(man, dict) and isinstance(man.get("count"), int) and man["count"] > 0:
        return man["count"]
    return DEFAULT_COUNT


def ranges(nums):
    nums = sorted(nums)
    out, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        out.append(str(nums[i]) if i == j else f"{nums[i]}-{nums[j]}")
        i = j + 1
    return ",".join(out)


def load_script(parts_dir, count, required, voice=VOICE, lax=False):
    """Merge part*.json. Returns ({n: Slide}, [errors]).

    Always an error: bad JSON/shape, n outside 1..count, duplicate n, empty text, unbalanced markup.
    For slides in `required`: missing, or characters the TTS will misread (unless lax).
    """
    errors, slides, origin = [], {}, {}
    parts_dir = Path(parts_dir)
    files = sorted(parts_dir.glob("part*.json"))
    if not files:
        return {}, [f"no part*.json in {parts_dir}"]
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            errors.append(f"{f.name}: cannot read JSON: {e}")
            continue
        items = data.get("slides") if isinstance(data, dict) else None
        if not isinstance(items, list):
            errors.append(f'{f.name}: expected {{"slides": [...]}}')
            continue
        for k, item in enumerate(items):
            n = item.get("n") if isinstance(item, dict) else None
            text = item.get("text") if isinstance(item, dict) else None
            tag = f"{f.name}[{k}]" + (f"#{n}" if isinstance(n, int) else "")
            if type(n) is not int or not isinstance(text, str):
                errors.append(f'{tag}: need {{"n": int, "text": str}}')
                continue
            if not 1 <= n <= count:
                errors.append(f"{tag}: slide number outside 1..{count}")
                continue
            if n in slides:
                errors.append(f"{tag}: duplicate slide {n} (also in {origin[n]})")
                continue
            origin[n] = f.name
            if "\ue000" in text or "\ue001" in text:
                errors.append(f"{tag}: private-use characters are not allowed")
                continue
            if not text.strip():
                errors.append(f"{tag}: empty text")
                continue
            if re.search(r"[{}|]", lint.MARK.sub("", text)):
                errors.append(f"{tag}: unbalanced {{display|speak}} markup")
                continue
            slides[n] = build_slide(n, text, voice, f.name)
            if n in required and not lax:
                for s in slides[n].sentences:
                    if not lint.OUTSIDE_OK.match(s.speak):
                        bad = "".join(sorted(set(re.sub(r"[가-힣\s,.?!'\"‘’“”…~]", "", s.speak))))
                        errors.append(f"{tag} s{s.i + 1}: speak text has characters the TTS misreads: {bad!r} "
                                      f"(write them as {{display|한글}}; --lax to override)")
    missing = sorted(set(required) - set(slides))
    if missing:
        errors.append(f"slides missing from the script: {ranges(missing)} ({len(missing)})")
    return slides, errors


def select_slides(args, count):
    only = parse_only(getattr(args, "only", None), count)
    required = set(range(1, count + 1)) if only is None else only
    return only, sorted(required)


# ---------------------------------------------------------------- ffmpeg

def _run(cmd, **kw):
    if "input" not in kw:
        kw["stdin"] = subprocess.DEVNULL
    try:
        return subprocess.run(cmd, capture_output=True, check=True, **kw)
    except FileNotFoundError:
        raise ToolError(f"{cmd[0]} not found on PATH")
    except subprocess.CalledProcessError as e:
        raise ToolError(f"{cmd[0]} failed: {e.stderr.decode('utf-8', 'replace').strip()[-400:]}")


def ffprobe_duration(path):
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(path)]).stdout
    try:
        return float(out.decode().strip())
    except ValueError:
        raise ToolError(f"ffprobe returned no duration for {path}")


def decode_pcm(path):
    """Decode any audio file to 24 kHz mono s16le bytes (exact sample count -> exact duration)."""
    return _run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1",
                 "-ar", str(SAMPLE_RATE), "pipe:1"]).stdout


def pcm_seconds(pcm):
    return len(pcm) / 2 / SAMPLE_RATE


def silence_samples(ms):
    return b"\x00\x00" * (SAMPLE_RATE * ms // 1000)


def trim_pcm(pcm):
    """Cut the dead air MAI adds before/after short utterances (up to ~0.9 s), keeping a natural margin.

    Works on 10 ms windows against a fixed threshold, so it never cuts into speech or its fade-out.
    Disabled when ASSEMBLY["trim"] is falsy (narrate.py --no-trim).
    """
    cfg = ASSEMBLY.get("trim")
    if not cfg:
        return pcm
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) // 2 * 2])
    win = SAMPLE_RATE // 100
    thresh = int(32768 * 10 ** (cfg["thresh_db"] / 20))
    n = len(samples)
    first = 0
    while first < n and max(map(abs, samples[first:first + win])) <= thresh:
        first += win
    if first >= n:
        return pcm  # digital silence: leave it for audio_stats/STT to flag
    last = n
    while last > first and max(map(abs, samples[max(first, last - win):last])) <= thresh:
        last -= win
    start = max(0, first - SAMPLE_RATE * cfg["lead_ms"] // 1000)
    end = min(n, last + SAMPLE_RATE * cfg["trail_ms"] // 1000)
    return samples[start:end].tobytes()


def assemble(clips):
    """clips: list of PCM bytes -> (pcm, [(start_s, end_s)], total_s).

    head + clip + gap + clip + ... + clip + tail (clips trimmed by trim_pcm); offsets come from the real sample counts.
    """
    head, gap, tail = (SAMPLE_RATE * ms // 1000 for ms in (HEAD_MS, GAP_MS, TAIL_MS))
    out, spans, pos = [silence_samples(HEAD_MS)], [], head
    for k, pcm in enumerate(clips):
        pcm = trim_pcm(pcm)
        n = len(pcm) // 2
        spans.append((pos / SAMPLE_RATE, (pos + n) / SAMPLE_RATE))
        out.append(pcm)
        pos += n
        if k < len(clips) - 1:
            out.append(silence_samples(GAP_MS))
            pos += gap
    out.append(silence_samples(TAIL_MS))
    pos += tail
    return b"".join(out), spans, pos / SAMPLE_RATE


def convert_wav16k(src, dst):
    """mp3 -> 16 kHz mono 16-bit wav (what the speech recognizer wants)."""
    _run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(dst)])


def encode_mp3(pcm, out_path):
    _run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0",
          "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact", "-id3v2_version", "0",
          "-c:a", "libmp3lame", "-b:a", ASSEMBLY["bitrate"], "-ar", str(SAMPLE_RATE), "-ac", "1",
          "-f", "mp3", str(out_path)], input=pcm)


# ---------------------------------------------------------------- Azure auth

class Auth:
    """Resource lookup + AzureCliCredential token, refreshed every ~30 minutes. Never prints the token."""

    SCOPE = "https://cognitiveservices.azure.com/.default"

    def __init__(self, resource=RESOURCE_NAME, group=RESOURCE_GROUP, refresh_after=1800):
        self.resource, self.group, self.refresh_after = resource, group, refresh_after
        self._info = None
        self._cred = None
        self._token = None
        self._fetched = 0.0
        self.token_fetches = 0

    def info(self):
        if self._info is None:
            rid, ep = os.environ.get("MAI_RESOURCE_ID"), os.environ.get("MAI_ENDPOINT")
            if not (rid and ep):
                os.environ.setdefault("AZURE_CONFIG_DIR", str(Path.home() / ".azure"))
                out = _run(["az", "cognitiveservices", "account", "show", "--name", self.resource,
                            "--resource-group", self.group, "--query", "{id:id,endpoint:properties.endpoint}",
                            "-o", "json"]).stdout
                data = json.loads(out)
                rid, ep = data["id"], data["endpoint"]
            self._info = {"id": rid, "endpoint": ep}
        return self._info

    def invalidate(self):
        self._token = None

    def authorization(self):
        """-> (endpoint, 'aad#<resourceId>#<token>')"""
        now = time.time()
        if (self._token is None or now - self._fetched > self.refresh_after
                or self._token.expires_on - now < 300):
            if self._cred is None:
                os.environ.setdefault("AZURE_CONFIG_DIR", str(Path.home() / ".azure"))
                from azure.identity import AzureCliCredential
                self._cred = AzureCliCredential()
            self._token = self._cred.get_token(self.SCOPE)
            self._fetched = now
            self.token_fetches += 1
        info = self.info()
        return info["endpoint"], f"aad#{info['id']}#{self._token.token}"


class Throttle:
    """Keeps at least `interval` seconds between the end of one Azure call and the start of the next."""

    def __init__(self, interval):
        self.interval = interval
        self._last = 0.0

    def wait(self):
        delay = self._last + self.interval - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def mark(self):
        self._last = time.monotonic()
