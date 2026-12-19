"""Expense policy as plain code: the same input always gives the same verdict, and every rule is unit-testable."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from rc_extract import Receipt


@dataclass(frozen=True)
class Rules:
    meal_limit_per_person: int = 20_000
    period: tuple[date, date] = (date(2026, 12, 1), date(2026, 12, 15))
    block_weekends: bool = True            # public holidays need a calendar source; not modelled here


@dataclass(frozen=True)
class Violation:
    code: str
    message: str
    action: Literal["review", "block"]     # block = auto-reject (a human cannot "approve" a duplicate)


@dataclass
class Ledger:
    hashes: set[str] = field(default_factory=set)       # exact duplicates: identical image bytes or identical OCR text
    keys: set[tuple] = field(default_factory=set)       # merchant + date + total: only a SUSPECTED duplicate (two coffees, same price)


def check_receipt(r: Receipt, claim: dict, sha: str, ledger: Ledger, rules: Rules = Rules(), ungrounded: list[str] | tuple = (), text_sha: str | None = None) -> list[Violation]:
    v: list[Violation] = []
    key = (r.merchant, r.date, r.total)
    if sha in ledger.hashes or (text_sha and text_sha in ledger.hashes):
        v.append(Violation("DUPLICATE_FILE", "이미 제출된 영수증입니다(이미지 또는 OCR 원문 해시 동일).", "block"))
    elif key in ledger.keys:
        v.append(Violation("SUSPECTED_DUPLICATE", "같은 상호·날짜·금액의 영수증이 이미 있습니다. 같은 건인지 사람이 확인하세요(다른 영수증일 수 있습니다).", "review"))
    if r.total <= 0:
        v.append(Violation("NON_POSITIVE_TOTAL", f"합계가 0원 이하입니다({r.total:,}원). 환불·취소 영수증이면 사람이 확인하세요.", "review"))
    try:
        d = date.fromisoformat(r.date)
    except ValueError:
        d = None
        v.append(Violation("BAD_DATE", f"날짜를 읽지 못했습니다: {r.date!r}", "review"))
    if d and not rules.period[0] <= d <= rules.period[1]:
        v.append(Violation("OUT_OF_PERIOD", f"정산 기간({rules.period[0]}~{rules.period[1]}) 밖입니다: {d}", "review"))
    if d and rules.block_weekends and d.weekday() >= 5:
        v.append(Violation("WEEKEND", f"주말({'월화수목금토일'[d.weekday()]}요일) 사용분입니다: {d}", "review"))
    per_head = r.total / max(1, claim.get("headcount", 1))
    if r.total > 0 and claim["category"] == "식대" and per_head > rules.meal_limit_per_person:
        v.append(Violation("MEAL_LIMIT", f"1인당 {per_head:,.0f}원으로 한도 {rules.meal_limit_per_person:,}원을 넘습니다.", "review"))
    if r.items and sum(i.amount for i in r.items) != r.total:
        v.append(Violation("TOTAL_MISMATCH", f"품목 합계 {sum(i.amount for i in r.items):,}원 ≠ 합계 {r.total:,}원 (OCR 오독 가능)", "review"))
    if r.vat is not None and r.total > 0 and abs(r.vat - round(r.total / 11)) > 1:
        v.append(Violation("VAT_MISMATCH", f"부가세 {r.vat:,}원이 합계의 1/11({round(r.total / 11):,}원)과 다릅니다.", "review"))
    if ungrounded:
        v.append(Violation("UNGROUNDED", f"OCR 원문에서 확인되지 않은 필드: {', '.join(ungrounded)}", "review"))
    return v


def verdict(violations: list[Violation]) -> Literal["auto_approved", "needs_review", "rejected"]:
    if any(x.action == "block" for x in violations):
        return "rejected"
    return "needs_review" if violations else "auto_approved"
