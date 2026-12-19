"""One table of personal-data formats shared by the three maskers of chapters 10 and 11 (not a test module).

SECRET: (text, digits that must be gone from the masked output). The digits are chosen so they are not part of the 4 digits a masker
may legitimately keep ('****-****-****-3456').  KEEP: text that must come back byte for byte: dates, amounts, order and business numbers."""
from __future__ import annotations

import re

SECRET = {
    "rrn plain": ("주민번호 900101-1234567", "1234567"),
    "rrn spaced around dash": ("주민번호 900101 - 1234567", "1234567"),
    "rrn space only": ("주민번호 900101 1234567", "1234567"),
    "rrn no separator": ("주민번호 9001011234567", "1234567"),
    "rrn full-width": ("주민번호 ９００１０１－１２３４５６７", "1234567"),
    "rrn zero-width separators": ("주민번호 900101\u200b-\u200b1234567", "1234567"),
    "rrn en dash": ("주민번호 900101–1234567", "1234567"),
    "rrn dot": ("주민번호 900101.1234567", "1234567"),
    "rrn glued to Hangul": ("주민번호9001011234567입니다", "1234567"),
    "rrn foreigner (ARN)": ("외국인등록번호 900101-5234567", "5234567"),
    "rrn born 2001": ("010203-3123456", "3123456"),
    "card dashes": ("카드 1234-5678-9012-3456", "56789012"),
    "card spaces": ("카드 1234 5678 9012 3456", "56789012"),
    "card glued to Hangul": ("카드번호1234-5678-9012-3456입니다", "56789012"),
    "card full-width": ("카드 １２３４－５６７８－９０１２－３４５６", "56789012"),
    "card zero-width": ("카드 1234\u200b-5678-9012-3456", "56789012"),
    "card contiguous (Luhn ok)": ("카드 4111111111111111", "41111111"),
    "card amex 15 digits": ("카드 378282246310005", "37828224"),
    "card 19 digits": ("카드 4111111111111111110", "41111111"),
    "phone dashes": ("연락처 010-1234-5678", "12345678"),
    "phone spaces": ("연락처 010 1234 5678", "12345678"),
    "phone contiguous": ("연락처 01012345678", "12345678"),
    "phone dots": ("연락처 010.1234.5678", "12345678"),
    "phone +82": ("연락처 +82 10-1234-5678", "12345678"),
    "phone full-width": ("연락처 ０１０－１２３４－５６７８", "12345678"),
    "phone glued to Hangul": ("연락처01012345678입니다", "12345678"),
    "account after label": ("계좌번호 110-123-456789", "123456789"),
    "account with colon": ("계좌: 1002-123-456789", "123456789"),
    "account after bank name": ("국민은행 110-123-456789", "123456789"),
    "account in English": ("Account No. 110-123-456789", "123456789"),
    "card label, Luhn fails": ("카드: 4111111111111112", "41111111"),
    "card label without colon": ("카드번호 1234567890123456", "12345678"),
    "card label with particle": ("카드번호는 1234567890123456입니다", "12345678"),
    "card label in English": ("Card No. 1234567890123456", "12345678"),
    "card label, spaced digits": ("신용카드 1234 5678 9012 3456", "56789012"),
    "account with dots": ("계좌: 123.456.789012", "123456789"),
    "account with slashes": ("계좌 110/123/456789", "123456789"),
    "account with underscores": ("계좌번호 110_123_456789", "123456789"),
    "account with spaces": ("account 110 123 456789", "123456789"),
    "account after deposit": ("입금 110-123-456789", "123456789"),
    "account after deposit account": ("입금계좌 110.123.456789", "123456789"),
    "account after transfer": ("이체 1002.123.456789", "123456789"),
    "account with particle": ("계좌번호는 110-123-456789 입니다", "123456789"),
    "account in English with dots": ("Account: 123.456.789012", "123456789"),
}

KEEP = {
    "date": "결제일 2026-12-15",
    "date and time": "일시 2026-12-08 12:30:45",
    "amount": "합계 52,800원",
    "big amount": "총액 1,234,567원",
    "amount without comma": "총액 1234567원",
    "order number": "주문번호 DB-20261215-0001",
    "business registration number": "사업자등록번호 999-81-00015",
    "16 digits that fail Luhn": "승인 1234567890123456",
    "13 digits that are not a date": "일련 1234567890123",
    "timestamp": "생성 20261215123045",
    "quantity and price": "수량 2 9,000원",
    "short approval number": "승인번호 12345678",
    "order number that passes Luhn": "주문번호: 4111111111111111",
    "tracking number that passes Luhn": "운송장 4111111111111111",
    "waybill number that passes Luhn": "송장번호 4111111111111111",
    "receipt number that passes Luhn": "접수번호 4111111111111111",
    "approval number that passes Luhn": "승인번호: 4111111111111111",
    "order number in English": "Order No. 4111111111111111",
    "invoice number in English": "Invoice #4111111111111111",
    "deposit date with dots": "입금 2026.12.15",
    "deposit amount": "입금 50,000원",
    "account fee": "계좌 이체 수수료 1,200원",
    "decimal amount": "합계 1.5만원",
}

# A card number that is NOT right behind an order label must be masked even when the same text has a labelled order number.
# name: (text, how many 16-digit strings may survive: only the one behind the order/tracking label)
MIXED = {
    "unlabelled card after order number": ("주문번호: 4111111111111111 결제 4111111111111111", 1),
    "card label after order number": ("주문번호: 4111111111111111 카드: 4111111111111112", 1),
    "unlabelled card before tracking": ("결제 4111111111111111 운송장 4111111111111111", 1),
    "order label is not adjacent": ("주문번호 DB-20261215-0001 결제 4111111111111111", 0),
}


def survivors(masked: str) -> int:
    return len(re.findall(r"41111111111111(?:11|12)", masked))


def leaked(masked: str, secret: str) -> bool:
    return secret in re.sub(r"\D", "", masked)
