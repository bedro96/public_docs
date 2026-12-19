"""Chapter 12 · 09 — API-key hygiene: shape checks, log redaction, rotation without downtime, and an egress allow-list."""
from __future__ import annotations

import fnmatch
import logging
import os
import re
from typing import Callable, Mapping
from urllib.parse import urlparse

import httpx
import openai

KEY_RE = re.compile(r"sk-(?:sp-)?[A-Za-z0-9_\-]{8,}")
BEARER_RE = re.compile(r"(?i)(authorization['\"]?\s*[:=]\s*['\"]?bearer\s+)[^\s'\"]+")
ALLOWED_HOSTS = ("*.maas.aliyuncs.com", "dashscope-intl.aliyuncs.com")  # workspace host (recommended) + legacy host


def mask_key(key: str) -> str:
    return f"{key[:3]}…{key[-4:]} (len={len(key)})" if len(key) > 12 else "***"


def load_api_key(env: Mapping[str, str] = os.environ, base_url: str = "") -> str:
    """Read the key from the environment and fail early with a message that never contains the key."""
    key = env.get("DASHSCOPE_API_KEY", "")
    if not key.strip():
        raise RuntimeError("DASHSCOPE_API_KEY is empty or missing")
    if key != key.strip() or key[0] in "'\"":
        raise RuntimeError("DASHSCOPE_API_KEY has stray whitespace or quotes (common .env / secret-store mistake)")
    if not key.startswith("sk-") or key in ("sk-xxx", "sk-xxxxxxxx"):
        raise RuntimeError("DASHSCOPE_API_KEY does not look like a Model Studio key (sk-...)")
    if key.startswith("sk-sp-") and "coding" not in base_url and "token-plan" not in base_url:
        raise RuntimeError("sk-sp- plan keys are for the plan endpoints, not the pay-as-you-go base URL (401 otherwise)")
    return key


class RedactingFilter(logging.Filter):
    """Attach to every handler. Rewrites the formatted message, so keys in f-strings, args and exceptions are all caught."""

    def __init__(self, secrets: tuple[str, ...] = ()):
        super().__init__()
        self.secrets = [s for s in secrets if s]

    def _clean(self, text: str) -> str:
        for s in self.secrets:
            text = text.replace(s, "[REDACTED]")
        return BEARER_RE.sub(r"\1[REDACTED]", KEY_RE.sub("[REDACTED]", text))

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = self._clean(record.getMessage()), None
        if record.exc_info:  # tracebacks are formatted later by the handler, so redact them now
            record.exc_text, record.exc_info = self._clean(logging.Formatter().formatException(record.exc_info)), None
        return True


class KeyRing:
    """Rotation with no downtime: add the new key (NEXT) beside the old one, deploy, switch on the first 401, delete the old key later."""

    def __init__(self, *keys: str):
        self.keys, self.index = list(keys), 0

    @property
    def current(self) -> str:
        return self.keys[self.index]

    def call(self, fn: Callable[[str], object]):
        try:
            return fn(self.current)
        except openai.AuthenticationError:
            if self.index + 1 >= len(self.keys):
                raise
            self.index += 1  # the old key was revoked or rotated: move on once and keep going
            return fn(self.current)


class EgressBlocked(RuntimeError):
    pass


class EgressPolicy:
    def __init__(self, allowed: tuple[str, ...] = ALLOWED_HOSTS):
        self.allowed = allowed

    def check(self, url: str) -> None:
        parts = urlparse(url)
        if parts.scheme != "https" or not any(fnmatch.fnmatch(parts.hostname or "", pat) for pat in self.allowed):
            raise EgressBlocked(f"blocked outbound call to {parts.scheme}://{parts.hostname}")

    def client(self, **kwargs) -> httpx.Client:
        """httpx client whose every request, including redirects, passes the allow-list. Hand it to get_chat_model(http_client=...)."""
        return httpx.Client(event_hooks={"request": [lambda req: self.check(str(req.url))]}, **kwargs)


def main() -> None:
    log = logging.getLogger("demo")
    handler = logging.StreamHandler()
    handler.addFilter(RedactingFilter(secrets=(os.getenv("DASHSCOPE_API_KEY", ""),)))
    logging.basicConfig(level=logging.INFO, handlers=[handler], format="%(message)s")
    log.info("헤더: Authorization: Bearer sk-demo1234567890abcd, 키=sk-abcdefgh12345678")
    try:
        print("키 확인:", mask_key(load_api_key()))
    except RuntimeError as exc:
        print("키 문제:", exc)


if __name__ == "__main__":
    main()
