"""Chapter 12 · 12 — pre-send guard for cross-border calls: normalise, block or mask PII, write an audit log with keyed digests, never raw text.

Every Model Studio region is outside Korea, so personal data in a prompt is a PIPA Art. 28-8 question (챕터 02, 7절).
Masking is a risk reducer, not a legal basis: pseudonymised data is still personal data.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path

pii = import_module("11_pii_masking")
BLOCK = {"RRN", "CARD", "ACCOUNT"}  # never leaves the country in a prompt
MASK = {"MOBILE", "LANDLINE", "EMAIL", "ADDRESS"}  # replaced by placeholders and restored locally


class PiiBlocked(RuntimeError):
    def __init__(self, kinds: list[str]):
        super().__init__(f"request blocked before sending: contains {sorted(set(kinds))}")
        self.kinds = kinds


@dataclass
class Decision:
    action: str  # allow | mask | block
    text: str
    mapping: dict[str, str]
    kinds: dict[str, int]


class PreSendGuard:
    def __init__(self, block: set[str] = BLOCK, mask: set[str] = MASK):
        self.block, self.mask = block, mask

    def check(self, text: str) -> Decision:
        spans = pii.find_pii(text)
        kinds: dict[str, int] = {}
        for s in spans:
            kinds[s.kind] = kinds.get(s.kind, 0) + 1
        if any(k in self.block for k in kinds):
            return Decision("block", "", {}, kinds)
        masked = pii.mask(text, self.mask)
        return Decision("mask" if masked.mapping else "allow", masked.text, masked.mapping, kinds)


class AuditLog:
    """One JSON line per call, with keyed digests instead of text. What a digest buys, precisely:
    - correlation: the same user / same prompt gives the same 64-hex tag, so incidents can be traced without storing the text;
    - unlinkability for someone who gets the log but NOT the key (a plain SHA-256 of a phone number is brute-forced in seconds).
    What it does not buy: if the key leaks, low-entropy values (phone, user id) are recovered by trying every candidate, whatever the
    tag length; and it is no integrity check, since anyone holding the key or write access can append a valid-looking line.
    Tamper evidence needs append-only (WORM) storage or a signed hash chain. Each purpose has its own sub-key derived from the master secret."""

    def __init__(self, path: Path, secret: bytes):
        if len(secret) < 16:
            raise ValueError("audit secret must be at least 16 bytes (use a random 32-byte value from the secret store)")
        self.path, self.secret = path, secret

    def h(self, value: str, purpose: str = "user") -> str:
        subkey = hmac.new(self.secret, f"qwen-lab/audit/{purpose}/v1".encode(), hashlib.sha256).digest()  # key separation: a user tag cannot be replayed as a text tag
        return hmac.new(subkey, value.encode(), hashlib.sha256).hexdigest()

    def write(self, *, request_id: str, user_id: str, model: str, region: str, decision: Decision, original: str) -> None:
        entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "request_id": request_id, "user": self.h(user_id),
                 "model": model, "region": region, "cross_border": True, "action": decision.action, "pii_kinds": decision.kinds,
                 "original_hmac": self.h(original, "original"), "sent_hmac": self.h(decision.text, "sent") if decision.text else None}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def guarded_invoke(llm, text: str, guard: PreSendGuard, audit: AuditLog, *, user_id: str, request_id: str, model: str = "qwen3.7-plus",
                   region: str = "singapore"):
    decision = guard.check(text)
    audit.write(request_id=request_id, user_id=user_id, model=model, region=region, decision=decision, original=text)
    if decision.action == "block":
        raise PiiBlocked(list(decision.kinds))
    answer = llm.invoke(decision.text)
    answer.content = pii.restore(str(answer.content), decision.mapping)  # the user sees real values again; Alibaba never did
    return answer


def main() -> None:
    guard = PreSendGuard()
    for text in ("달빛상점 반품 기간을 알려 주세요.", "010-1234-5678 로 연락 주세요. 배송지는 서울 강남구 테헤란로 152 입니다.", "주민번호 900101-2345670 인 고객 조회"):
        d = guard.check(text)
        print(f"{d.action:<5} {d.kinds} → {d.text or '(전송 안 함)'}")


if __name__ == "__main__":
    main()
