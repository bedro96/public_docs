"""PII detection after Unicode normalisation: what must be caught despite look-alike separators / digits, and what must NOT be masked."""
from __future__ import annotations

import json

import pytest

from ch12_helpers import load

pii = load("11_pii_masking")
guard_mod = load("12_presend_guard")

FULL = str.maketrans("0123456789-", "０１２３４５６７８９－")  # full-width digits and hyphen
ARABIC = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
ZW = "\u200b"


def luhn(prefix: str, length: int) -> str:
    body = prefix + "0" * (length - len(prefix) - 1)
    return next(body + str(c) for c in range(10) if pii.luhn_ok(body + str(c)))


def rrn(birth: str = "900101", gender: str = "1", serial: str = "23456") -> str:
    digits = birth + gender + serial
    check = (11 - sum(int(d) * w for d, w in zip(digits, [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5])) % 11) % 10
    return f"{birth}-{gender}{serial}{check}"


R = rrn()
C16, C15, C19, C13 = luhn("4111", 16), luhn("3782", 15), luhn("6250", 19), luhn("4222", 13)
groups = lambda d, *sizes: " ".join(d[sum(sizes[:i]):sum(sizes[:i + 1])] for i in range(len(sizes)))  # noqa: E731

MUST_CATCH = {
    "rrn plain": (f"주민번호 {R}", "RRN"),
    "rrn full-width digits and hyphen": (f"주민번호 {R.translate(FULL)}", "RRN"),
    "rrn zero-width inside": (f"번호 {R[:3]}{ZW}{R[3:]}", "RRN"),
    "rrn en dash": (f"번호 {R.replace('-', '–')}", "RRN"),
    "rrn minus sign": (f"번호 {R.replace('-', '−')}", "RRN"),
    "rrn dot": (f"번호 {R.replace('-', '.')}", "RRN"),
    "rrn space": (f"번호 {R.replace('-', ' ')}", "RRN"),
    "rrn no-break space": (f"번호 {R.replace('-', chr(0xa0))}", "RRN"),
    "rrn arabic-indic digits": (f"번호 {R.translate(ARABIC)}", "RRN"),
    "rrn unformatted with checksum": (f"{R.replace('-', '')}", "RRN"),
    "rrn unformatted with 주민 context": ("주민등록번호 9001012345678", "RRN"),
    "foreigner number": ("외국인등록번호 900101-5234567", "RRN"),
    "card 16": (f"카드 {C16}", "CARD"),
    "card 16 groups": (f"카드 {groups(C16, 4, 4, 4, 4)}", "CARD"),
    "card 16 dashes": (f"카드 {groups(C16, 4, 4, 4, 4).replace(' ', '-')}", "CARD"),
    "card 16 dots": (groups(C16, 4, 4, 4, 4).replace(" ", "."), "CARD"),
    "card 16 full-width": (f"카드 {groups(C16, 4, 4, 4, 4).translate(FULL)}", "CARD"),
    "card 16 zero-width between groups": (groups(C16, 4, 4, 4, 4).replace(" ", ZW), "CARD"),
    "card 15 amex": (f"카드 {C15}", "CARD"),
    "card 15 amex 4-6-5": (f"카드 {groups(C15, 4, 6, 5)}", "CARD"),
    "card 19": (f"카드 {C19}", "CARD"),
    "card 19 groups": (f"카드 {groups(C19, 4, 4, 4, 4, 3)}", "CARD"),
    "card 13": (f"card {C13}", "CARD"),
    "card with typo but a card word": ("카드 4111 1111 1111 1112", "CARD"),
    "mobile plain": ("연락처 010-1234-5678", "MOBILE"),
    "mobile unformatted": ("연락처 01012345678", "MOBILE"),
    "mobile dots": ("연락처 010.1234.5678", "MOBILE"),
    "mobile +82": ("연락처 +82 10-1234-5678", "MOBILE"),
    "mobile +82 (0)": ("연락처 +82 (0)10 1234 5678", "MOBILE"),
    "mobile +82 dotted": ("연락처 +82.10.1234.5678", "MOBILE"),
    "mobile +82 hyphens": ("연락처 +82-10-1234-5678", "MOBILE"),
    "mobile +82 spaces": ("연락처 +82 10 1234 5678", "MOBILE"),
    "mobile 82 without plus": ("연락처 82 10 1234 5678", "MOBILE"),
    "mobile (+82) with trunk zero": ("연락처 (+82) 010-1234-5678", "MOBILE"),
    "mobile (+82) no gap": ("연락처 (+82)10-1234-5678", "MOBILE"),
    "mobile +82 (0)10 dotted": ("연락처 +82.(0)10.1234.5678", "MOBILE"),
    "mobile +82 trunk zero in parentheses, no gap": ("연락처 +82(0)10-1234-5678", "MOBILE"),
    "mobile +82 010 (zero kept)": ("연락처 +82 010 1234 5678", "MOBILE"),
    "mobile +82 011 three-digit middle": ("연락처 +82 11 123 4567", "MOBILE"),
    "mobile full-width plus": ("연락처 ＋82 10 1234 5678", "MOBILE"),
    "landline +82": ("문의 +82 2 1234 5678", "LANDLINE"),
    "landline +82 (0)31 hyphens": ("문의 +82-(0)31-123-4567", "LANDLINE"),
    "mobile full-width": ("연락처 ０１０－１２３４－５６７８", "MOBILE"),
    "mobile zero-width": (f"연락처 010{ZW}-1234{ZW}-5678", "MOBILE"),
    "landline": ("문의 02-123-4567", "LANDLINE"),
    "landline with parentheses": ("문의 (031) 123-4567", "LANDLINE"),
    "email": ("메일 jiwoo.kim+shop@example.com", "EMAIL"),
    "email full-width at": ("메일 jiwoo＠example.com", "EMAIL"),
    "email zero-width in domain": (f"메일 jiwoo@exa{ZW}mple.com", "EMAIL"),
    "email [at] [dot]": ("메일 jiwoo [at] example [dot] com", "EMAIL"),
    "account with bank word": ("국민은행 123456-01-234567 로 입금", "ACCOUNT"),
    "account unformatted": ("계좌번호 12345678901234", "ACCOUNT"),
    "account dots": ("신한 110.123.456789", "ACCOUNT"),
}

MUST_NOT_CATCH = {
    "iso timestamp": "2026-12-19 14:30:00",
    "dotted date": "2026.12.19 에 출고",
    "order number with date": "주문번호 20261219-0001234",
    "order number 16 digits, no Luhn": "주문 2026121912345679",
    "amount with commas": "금액 1,234,567,890원",
    "amount without commas": "결제금액 1000000원",
    "invoice 13 digits": "송장 1234567890123",
    "unix ms timestamp": "타임스탬프 1734567890123",
    "version": "버전 3.12.4",
    "ip address": "IP 192.168.100.200",
    "customer centre number": "전화 1588-1234",
    "coordinates": "좌표 37.5665, 126.9780",
    "sku": "SKU-4111-1111",
    "13 digits without hyphen, no context": "주문번호 9001012345678 입니다",
    "impossible birth date": "번호 901301-2345678",
    "14 digits": "0101234567800",
    "long digit-only id with a bank-less context": "관리번호 123-45-678901",
    "+82 with too few digits": "연락처 +82 10 1234 567",
    "+82 with a non-mobile prefix": "연락처 +82 12 3456 7890",
    "82 glued to a longer number": "번호 1982 10 1234 5678",
    "82 without separator is an id": "주문 821012345678",
    "plain prose": "배송은 보통 2~3일 걸리고 환불은 7일 안에 가능합니다.",
}


@pytest.mark.parametrize("name", MUST_CATCH)
def test_must_catch(name):
    text, kind = MUST_CATCH[name]
    spans = pii.find_pii(text)
    assert [s.kind for s in spans] == [kind], f"{name}: {[(s.kind, s.text) for s in spans]}"
    assert spans[0].text == text[spans[0].start:spans[0].end], "spans index the ORIGINAL text"
    masked = pii.mask(text)
    assert f"<{kind}_1>" in masked.text and spans[0].text not in masked.text and pii.restore(masked.text, masked.mapping) == text


@pytest.mark.parametrize("name", MUST_NOT_CATCH)
def test_must_not_catch(name):
    assert pii.find_pii(MUST_NOT_CATCH[name]) == []


def test_table_is_big_enough():
    assert len(MUST_CATCH) + len(MUST_NOT_CATCH) >= 30


def test_card_is_not_also_reported_as_an_account_and_19_digits_are_not_cut_at_16():
    spans = pii.find_pii(f"계좌 {C19} 입금")
    assert [(s.kind, s.text) for s in spans] == [("CARD", C19)]


def test_masking_removes_a_card_hidden_with_zero_width_characters_before_sending():
    sneaky = f"내 카드 {ZW.join(C16)} 결제해줘"
    decision = guard_mod.PreSendGuard().check(sneaky)
    assert decision.action in ("mask", "block")
    assert ZW not in decision.text and not any(ch.isdigit() for ch in decision.text), "nothing of the card survives, not even a fragment"


def test_guard_blocks_a_fullwidth_rrn():
    decision = guard_mod.PreSendGuard().check(f"제 주민번호는 {R.translate(FULL)} 입니다")
    assert decision.action == "block" and decision.kinds == {"RRN": 1}


# ---------------------------------------------------------------- audit digests
SECRET = b"audit-secret-0123456789-abcdef"


def test_audit_tags_are_full_length_keyed_and_separated_by_purpose(tmp_path):
    audit = guard_mod.AuditLog(tmp_path / "a.jsonl", SECRET)
    tag = audit.h("010-1234-5678")
    assert len(tag) == 64 and tag == audit.h("010-1234-5678")
    assert audit.h("010-1234-5678", "original") != tag, "a user tag cannot be replayed as a text tag"
    assert guard_mod.AuditLog(tmp_path / "b.jsonl", b"another-secret-0123456789-abcd").h("010-1234-5678") != tag
    decision = guard_mod.PreSendGuard().check("안녕하세요")
    audit.write(request_id="r1", user_id="u1", model="m", region="sg", decision=decision, original="안녕하세요")
    entry = json.loads((tmp_path / "a.jsonl").read_text("utf-8"))
    assert len(entry["original_hmac"]) == 64 and len(entry["sent_hmac"]) == 64 and "안녕" not in json.dumps(entry, ensure_ascii=False)


@pytest.mark.parametrize("secret", [b"", b"short", b"x" * 15])
def test_audit_log_refuses_a_missing_or_short_key(tmp_path, secret):
    with pytest.raises(ValueError, match="16 bytes"):
        guard_mod.AuditLog(tmp_path / "a.jsonl", secret)
