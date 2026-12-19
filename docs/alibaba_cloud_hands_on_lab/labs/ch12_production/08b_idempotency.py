"""Chapter 12 · 08b — idempotency: a retry must never repeat a side effect, even if the first attempt crashed AFTER the effect happened."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import uuid
from typing import Callable


def fingerprint(payload: dict) -> str:
    """Same key + different payload is a client bug, not a replay: the stored fingerprint tells them apart."""
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def request_key(user_id: str, payload: dict) -> str:
    """Same user + same logical request -> same key. Clients may also send their own Idempotency-Key."""
    return hashlib.sha256((user_id + json.dumps(payload, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()[:32]


class InFlight(RuntimeError):
    """Another request holds the key right now: answer 409 + Retry-After, do not run the effect a second time."""


class KeyReused(ValueError):
    """The same Idempotency-Key arrived with a different payload: a client bug, reject (HTTP 422)."""


class DefiniteFailure(Exception):
    """Raised by an effect that is sure it changed nothing (validation, connection refused before sending): the claim is released."""


class IdempotencyStore:
    """The claim-first protocol (SQLite here; Postgres: INSERT ... ON CONFLICT DO NOTHING; Redis: SET NX PX).
    1. claim the key BEFORE the effect (state=started, lease) -> a concurrent duplicate sees it and gets InFlight;
    2. run the effect, passing the key on to the provider, which must dedupe on it too;
    3. store the result -> every later request with that key replays it.
    Any other exception leaves the outcome unknown, so the lease is expired and the retry re-runs the effect with the SAME downstream key.
    Every claim gets a fresh owner token and every settlement (result, release, expire) must present it: once A's lease expired and B
    re-claimed the key, A's late settlement is a no-op, so it can neither delete B's claim (which would let C run beside B) nor expire it."""

    def __init__(self, path: str = ":memory:", lease: float = 30.0, clock: Callable[[], float] = time.time):
        self.lease, self.clock, self._lock = lease, clock, threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS idem (key TEXT PRIMARY KEY, fp TEXT NOT NULL, state TEXT NOT NULL, result TEXT, lease_until REAL NOT NULL, owner TEXT NOT NULL)")

    def _claim(self, key: str, fp: str) -> tuple[str, object]:
        """-> ("run", owner_token) | ("replay", stored_result) | ("inflight" | "reused", None)"""
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT fp, state, result, lease_until FROM idem WHERE key=?", (key,)).fetchone()
            now = self.clock()
            if row and row[0] != fp:
                verdict = ("reused", None)
            elif row and row[1] == "done":
                verdict = ("replay", json.loads(row[2]))
            elif row and row[3] > now:
                verdict = ("inflight", None)
            else:  # new key, or an earlier owner died or stalled past its lease: a new token fences that owner out
                owner = uuid.uuid4().hex
                self.db.execute("INSERT OR REPLACE INTO idem VALUES (?, ?, 'started', NULL, ?, ?)", (key, fp, now + self.lease, owner))
                verdict = ("run", owner)
            self.db.execute("COMMIT")
            return verdict

    def _settle(self, key: str, owner: str, result=None, *, state: str = "done") -> bool:
        """Applies only while `owner` still holds the claim; False means a newer claim took over and this settlement was ignored."""
        with self._lock:
            if state == "release":
                cur = self.db.execute("DELETE FROM idem WHERE key=? AND owner=? AND state='started'", (key, owner))
            elif state == "unknown":
                cur = self.db.execute("UPDATE idem SET lease_until=0 WHERE key=? AND owner=? AND state='started'", (key, owner))
            else:
                cur = self.db.execute("UPDATE idem SET state='done', result=? WHERE key=? AND owner=? AND state='started'",
                                      (json.dumps(result, ensure_ascii=False), key, owner))
            return cur.rowcount == 1

    def run_once(self, key: str, payload: dict, effect: Callable[[str], object]):
        action, stored = self._claim(key, fingerprint(payload))
        if action == "replay":
            return stored
        if action in ("inflight", "reused"):
            raise InFlight(key) if action == "inflight" else KeyReused(key)
        owner = stored
        try:
            result = effect(key)
        except DefiniteFailure:
            self._settle(key, owner, state="release")
            raise
        except BaseException:
            self._settle(key, owner, state="unknown")  # maybe applied: a retry may run again, so the provider must dedupe on `key`
            raise
        self._settle(key, owner, result)  # a stale owner's result is still returned to ITS caller; the newer claim settles on its own
        return result

    def run_atomic(self, key: str, payload: dict, effect: Callable[[sqlite3.Connection], object]):
        """The effect is a write in THIS database: claim, effect and result commit in one transaction. A crash before COMMIT undoes
        everything (so a retry is safe), a crash after it leaves the stored result (so a retry replays it); there is no unknown state."""
        fp = fingerprint(payload)
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                row = self.db.execute("SELECT fp, result FROM idem WHERE key=?", (key,)).fetchone()
                if row and row[0] != fp:
                    raise KeyReused(key)
                if row and row[1] is None:
                    raise InFlight(key)  # claimed by run_once: do not mix the two styles on one key
                if row:
                    result = json.loads(row[1])
                else:
                    result = effect(self.db)
                    self.db.execute("INSERT INTO idem VALUES (?, ?, 'done', ?, 0, ?)", (key, fp, json.dumps(result, ensure_ascii=False), uuid.uuid4().hex))
                self.db.execute("COMMIT")
                return result
            except BaseException:
                self.db.execute("ROLLBACK")
                raise


class FakePaymentProvider:
    """Stands in for a payment API that honours Idempotency-Key: the same key returns the first charge instead of charging again."""

    def __init__(self):
        self.charges: dict[str, dict] = {}

    def charge(self, key: str, amount: int) -> dict:
        return self.charges.setdefault(key, {"id": f"ch_{len(self.charges) + 1}", "amount": amount})


def demo_crash_after_payment() -> None:
    now, provider, crashes = [0.0], FakePaymentProvider(), [True]
    store = IdempotencyStore(clock=lambda: now[0])
    payload = {"order": 7, "amount": 12000}

    def effect(key: str):
        charge = provider.charge(key, payload["amount"])
        if crashes and crashes.pop():
            raise TimeoutError("the process died after the provider charged")
        return charge

    key = request_key("u1", payload)
    try:
        store.run_once(key, payload, effect)
    except TimeoutError as exc:
        print("1차 시도:", exc)
    print("재시도:", store.run_once(key, payload, effect), "| 청구 횟수:", len(provider.charges))
    print("재전송:", store.run_once(key, payload, effect), "| 청구 횟수:", len(provider.charges))


def main() -> None:
    demo_crash_after_payment()


if __name__ == "__main__":
    main()
