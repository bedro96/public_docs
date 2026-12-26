"""Shared helpers for the lecture verification scripts (no third-party imports here).

Artifacts (screenshots, JSON reports) are written to --out / $VERIFY_OUT, never into the repository.
"""
import http.server
import json
import os
import re
import socketserver
import sys
import threading
from pathlib import Path

sys.dont_write_bytecode = True

LECTURE_DIR = Path(__file__).resolve().parent.parent  # docs/vite/lecture
DOCS_DIR = LECTURE_DIR.parent.parent  # docs/ (what GitHub Pages serves)
HTML = LECTURE_DIR / "vite-lecture.html"
HTTP_PATH = "/" + "/".join(LECTURE_DIR.relative_to(DOCS_DIR).parts) + "/vite-lecture.html"  # /vite/lecture/vite-lecture.html


def default_out() -> Path:
    env = os.environ.get("VERIFY_OUT")
    return Path(env) if env else Path.home() / ".cache" / "vite-lecture-verify"


def load_json(path: Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def embedded_data(html_text: str) -> dict:
    """The LECTURE_DATA object that build.mjs embeds in vite-lecture.html."""
    m = re.search(r"window\.LECTURE_DATA\s*=\s*(\{.*?\});?\s*</script>", html_text, re.S)
    if not m:
        raise RuntimeError("LECTURE_DATA not found in vite-lecture.html")
    return json.loads(m.group(1))


class Results:
    """Prints PASS/FAIL/WARN lines as it goes and keeps them for the JSON report."""

    def __init__(self, label: str):
        self.label = label
        self.rows = []

    def _add(self, kind, name, detail):
        detail = "" if detail is None else str(detail)
        if len(detail) > 360:
            detail = detail[:357] + "..."
        self.rows.append({"kind": kind, "name": name, "detail": detail})
        print(f"{kind:4} [{self.label}] {name}" + (f" :: {detail}" if detail else ""), flush=True)

    def check(self, name, ok, detail=""):
        self._add("PASS" if ok else "FAIL", name, detail)
        return bool(ok)

    def warn(self, name, detail=""):
        self._add("WARN", name, detail)

    def info(self, name, detail=""):
        self._add("INFO", name, detail)

    @property
    def failures(self):
        return [r for r in self.rows if r["kind"] == "FAIL"]

    def summary(self):
        counts = {k: sum(1 for r in self.rows if r["kind"] == k) for k in ("PASS", "FAIL", "WARN", "INFO")}
        return counts

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"label": self.label, "summary": self.summary(), "rows": self.rows}, f, ensure_ascii=False, indent=1)


MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".mp3": "audio/mpeg",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}


class PagesHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler that behaves like GitHub Pages for media: Accept-Ranges + 206 partial content."""

    server_version = "GitHubPagesLike/1.0"

    def log_message(self, fmt, *args):  # keep the console for PASS/FAIL lines
        pass

    def guess_type(self, path):
        return MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream")

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "max-age=600")
        super().end_headers()

    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
        size = os.path.getsize(path)
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return super().send_head()
        if m.group(1) == "":
            start, end = max(0, size - int(m.group(2))), size - 1
        else:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_remaining", None)
        self._remaining = None
        try:
            if remaining is None:
                return super().copyfile(source, outputfile)
            while remaining > 0:
                chunk = source.read(min(64 * 1024, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser aborts media requests when it seeks


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server(directory: Path = DOCS_DIR):
    """Serve `directory` (docs/) on 127.0.0.1 and an ephemeral port. Returns (server, base_url)."""
    handler = lambda *a, **kw: PagesHandler(*a, directory=str(directory), **kw)  # noqa: E731
    srv = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True, kwargs={"poll_interval": 0.2}).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"
