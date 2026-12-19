"""Case 2 · Korean-specific validators. Pure functions, no model involved: the model reads, code decides what is valid."""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from fractions import Fraction

BRN_WEIGHTS = (1, 3, 7, 1, 3, 7, 1, 3, 5)

_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad\u180e"))   # zero-width and soft hyphen
_SEP = r"[\s\-\u2010-\u2015\u2212.·_]{0,3}"       # spaces, every dash lookalike, dots: how people and OCR break up a number
# 6 digits (a real YYMMDD) + separators + gender digit 1-8 (8 = foreigner registration) + 6 digits. The lookarounds are
# `\d`-only on purpose: Hangul right before or after the number must not hide it.
RRN_RE = re.compile(rf"(?<!\d)(\d{{2}}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])){_SEP}([1-8])\d{{6}}(?!\d)")
CARD_RE = re.compile(rf"(?<!\d)(?:\d{{4}}{_SEP}){{3}}\d{{1,7}}(?!\d)|(?<!\d)\d(?:[\s\-]?\d){{12,18}}(?!\d)")
PHONE_RE = re.compile(rf"(?<!\d)(?:(?:\+?82{_SEP})0?|0)(?:1[016789]|70){_SEP}\d{{3,4}}{_SEP}\d{{4}}(?!\d)")
_GROUPED_CARD = re.compile(r"(?:\d{4}[\s\-\u2010-\u2015\u2212.·_]{1,3}){3}\d{4}")   # printed 4-4-4-4: masked even if Luhn fails (typos, samples)
_GAP = r"[\s:：=]*(?:(?:은|는|이|가|입니다|이에요|예요|is|are|was)[\s:：=]*)?[(\[\"'“‘「]*\s*"
_CARD_LABEL = r"(?:신용\s*카드|체크\s*카드|카드(?:\s*번호)?|card(?:\s*(?:no\.?|number|#))?|visa|master\s*card|amex)"
LABELLED_CARD_RE = re.compile(rf"({_CARD_LABEL}{_GAP})((?<!\d)(?:\d{{4}}{_SEP}){{3}}\d{{1,7}}(?!\d)|(?<!\d)\d(?:[\s\-]?\d){{12,18}}(?!\d))", re.I)
# an explicit order/tracking/invoice label right before a number says what it is, even when its digits happen to pass Luhn
ORDER_LABEL_RE = re.compile(rf"(?:(?:주문|접수|승인|예약|배송)\s*번호|(?:운송장|송장)(?:\s*번호)?|order\s*(?:no\.?|number|id|#)|tracking\s*(?:no\.?|number|id|#)?|invoice\s*(?:no\.?|number|id|#)?){_GAP}$", re.I)
_ACCOUNT_LABEL = r"(?:계좌(?:\s*번호)?|입금(?:\s*계좌)?(?:\s*번호)?|송금(?:\s*계좌)?|이체(?:\s*계좌)?|환불\s*계좌|account(?:\s*(?:no\.?|number|#))?|iban|은행|뱅크|농협|신협|우체국)"
ACCOUNT_RE = re.compile(rf"({_ACCOUNT_LABEL}{_GAP})(\d[\d\-.·_/ ]{{6,22}}\d)(?![\d,]|\.\d)", re.I)
_DATE_SHAPED = re.compile(r"\d{4}[-./]\d{1,2}[-./]\d{1,2}")


def normalize_text(text: str) -> str:
    """NFKC (full-width digits and dashes become ASCII) + invisible characters removed, so patterns see what a reader sees."""
    return unicodedata.normalize("NFKC", text).translate(_INVISIBLE)


def _luhn(digits: str) -> bool:
    total = sum(sum(divmod(int(c) * (1 + i % 2), 10)) for i, c in enumerate(reversed(digits)))
    return total % 10 == 0


def _card(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group())
    grouped = _GROUPED_CARD.fullmatch(m.group())
    if not (13 <= len(digits) <= 19 and (grouped or _luhn(digits))):
        return m.group()
    if not grouped and ORDER_LABEL_RE.search(m.string[max(0, m.start() - 30):m.start()]):
        return m.group()      # '주문번호: 4111…' is an order number that happens to pass Luhn
    return "[카드번호]"


def mask_rrn(text: str) -> tuple[str, int]:
    """Replace every RRN-shaped string with `YYMMDD-N******` BEFORE the text goes to a model. Returns (masked, count)."""
    return RRN_RE.subn(lambda m: f"{m.group(1)}-{m.group(2)}******", normalize_text(text))


def mask_pii(text: str) -> tuple[str, dict[str, int]]:
    """RRN first (13 digits), then cards (any number after a card label, grouped 4-4-4-x, or 13-19 digits that pass Luhn unless an order/
    tracking label stands right before them), mobile phones and accounts after a label (any common separator). Business registration
    numbers, dates, amounts and labelled order numbers are left alone. Returns (masked, counts)."""
    text, rrn = mask_rrn(text)
    counts = {"rrn": rrn, "card": 0, "phone": 0, "account": 0}

    def card(m: re.Match) -> str:
        out = _card(m)
        counts["card"] += out != m.group()
        return out

    def labelled_card(m: re.Match) -> str:
        ok = 13 <= len(re.sub(r"\D", "", m.group(2))) <= 19
        counts["card"] += ok
        return m.group(1) + "[카드번호]" if ok else m.group()

    def account(m: re.Match) -> str:
        value = m.group(2)
        if not 8 <= len(re.sub(r"\D", "", value)) <= 20 or _DATE_SHAPED.fullmatch(value):
            return m.group()
        counts["account"] += 1
        return m.group(1) + "[계좌번호]"

    text = LABELLED_CARD_RE.sub(labelled_card, text)
    text = CARD_RE.sub(card, text)
    text, counts["phone"] = PHONE_RE.subn("[전화번호]", text)
    text = ACCOUNT_RE.sub(account, text)
    return text, counts


def brn_is_valid(number: str) -> bool:
    digits = re.sub(r"\D", "", number)
    if len(digits) != 10:
        return False
    d = [int(c) for c in digits]
    total = sum(x * w for x, w in zip(d[:9], BRN_WEIGHTS)) + d[8] * 5 // 10
    return (10 - total % 10) % 10 == d[9]


def normalize_brn(value: str) -> str:
    """'999 81 00015' -> '999-81-00015'. Raises ValueError when the shape or the check digit is wrong."""
    digits = re.sub(r"\D", "", str(value))
    if len(digits) != 10:
        raise ValueError(f"사업자등록번호는 숫자 10자리여야 합니다: {value!r}")
    if not brn_is_valid(digits):
        raise ValueError(f"사업자등록번호 검증 숫자(체크섬)가 맞지 않습니다: {value!r}")
    return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"


_DATE_PATTERNS = (
    re.compile(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일?"),
    re.compile(r"(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})\.?"),
)


def normalize_date(value: str) -> str:
    """'2026년 3월 4일' / '2026. 3. 4.' / '2026-03-04' -> '2026-03-04'. Impossible dates (2월 30일) raise."""
    text = str(value).strip()
    for pattern in _DATE_PATTERNS:
        if m := pattern.fullmatch(text):
            try:
                return date(*map(int, m.groups())).isoformat()      # date() rejects month 13 and Feb 30
            except ValueError:
                raise ValueError(f"존재하지 않는 날짜입니다: {value!r}") from None
    raise ValueError(f"날짜 형식을 인식할 수 없습니다: {value!r}")


_HANGUL_DIGIT = {"영": 0, "일": 1, "이": 2, "삼": 3, "사": 4, "오": 5, "육": 6, "칠": 7, "팔": 8, "구": 9}
_SMALL_UNIT = {"십": 10, "백": 100, "천": 1000}
_BIG_UNIT = {"만": 10**4, "억": 10**8, "조": 10**12}


def parse_krw(value: str | int) -> int:
    """'3억 5천만 원' -> 350000000, '4,500만원' -> 45000000, '일금 일억 이천팔백만 원정' -> 128000000, '₩ 8,250,000' -> 8250000,
    '1.5만원' -> 15000, '1.2억' -> 120000000. A decimal needs a unit that makes it whole ('1.5원' and '1.23456만원' are errors)."""
    if isinstance(value, int):
        return value
    s = re.sub(r"[\s,₩]", "", str(value))
    s = re.sub(r"^(일금|금)", "", s)
    s = re.sub(r"(원정|원)$", "", s)
    if not s:
        raise ValueError(f"금액을 읽을 수 없습니다: {value!r}")
    total = small = num = Fraction(0)
    for token in re.findall(r"\d+(?:\.\d+)?|.", s):
        if token[0].isdigit():
            num = Fraction(token)
        elif token in _HANGUL_DIGIT:
            num = Fraction(_HANGUL_DIGIT[token])
        elif token in _SMALL_UNIT:
            small += (num or 1) * _SMALL_UNIT[token]
            num = Fraction(0)
        elif token in _BIG_UNIT:
            total += ((small + num) or 1) * _BIG_UNIT[token]
            small = num = Fraction(0)
        else:
            raise ValueError(f"금액을 읽을 수 없습니다: {value!r}")
    amount = total + small + num
    if amount.denominator != 1:
        raise ValueError(f"금액이 원 단위 정수로 떨어지지 않습니다: {value!r}")
    if amount <= 0:
        raise ValueError(f"금액은 0보다 커야 합니다: {value!r}")
    return int(amount)
