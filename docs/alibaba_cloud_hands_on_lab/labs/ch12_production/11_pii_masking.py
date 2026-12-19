"""Chapter 12 · 11 — Korean PII detection and reversible masking: regex + validation (checksum, date, Luhn, context)."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

SEP = r"[-\s.]"
RRN = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})(\s*[-.]\s*|\s)?([1-8])(\d{6})(?!\d)")
GAP = r"[-\s.]{0,3}"
LEAD_0 = r"(?:\(0\)" + GAP + r"|0)?"  # the national trunk 0 is optional after a country code, even as +82 (0)10
PLUS_CC = r"(?:\(\s?\+\s?82\s?\)|\+\s?82)" + GAP  # +82  +82-  (+82)
BARE_CC = r"(?<!\d)(?<!\d[.-])82[-\s.]{1,3}"  # 82 10 ...: without the plus a separator is required, or "8210..." would be any 12-digit id
AREA = r"(?:2|[3-6]\d|70)"
MOBILE = re.compile(rf"(?:(?<!\d)(?:{PLUS_CC}|{BARE_CC}){LEAD_0}1[016789]|(?<!\d)01[016789])" + SEP + r"?\d{3,4}" + SEP + r"?\d{4}(?!\d)")
LANDLINE = re.compile(rf"(?<!\d)(?:{PLUS_CC}{LEAD_0}{AREA}|\(?0{AREA})(?:\)\s?|[\s.-])\d{{3,4}}[\s.-]\d{{4}}(?!\d)")
NUMBER = re.compile(r"\d+(?:[-\s.]\d+)*")  # a run of digit groups; the card and account detectors slice it
CARD_SHAPES = {(4, 6, 5), (4, 6, 4)}  # Amex, Diners; every other grouped card is 4-4-4-4(-3) or ends in a short group
CARD_CONTEXT = re.compile(r"카드|card|결제|visa|master|amex", re.I)
ACCOUNT_CONTEXT = re.compile(r"계좌|입금|송금|이체|예금주|무통장|account|은행|국민|신한|우리|하나|농협|기업|카카오뱅크|토스", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+(?:@|\s?[\[(]\s?at\s?[\])]\s?)[A-Za-z0-9가-힣-]+(?:(?:\.|\s?[\[(]\s?dot\s?[\])]\s?)[A-Za-z0-9가-힣-]+)+", re.I)
REGION = r"(?:서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충청북|충청남|전라북|전라남|경상북|경상남|충북|충남|전북|전남|경북|경남|제주)[가-힣]{0,6}\s+"
ADDRESS = re.compile(rf"(?:{REGION})?(?:[가-힣]{{1,5}}[시군구]\s+){{1,2}}[가-힣0-9]{{1,12}}(?:로|길)(?:\d+번길)?\s?\d{{1,4}}(?:-\d{{1,4}})?(?:\s?\d{{1,4}}동)?(?:\s?\d{{1,4}}호)?")
PRIORITY = ["RRN", "CARD", "MOBILE", "ACCOUNT", "EMAIL", "ADDRESS", "LANDLINE"]
DASHES = set("\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u2043\ufe58\ufe63\uff0d\u058a\u30fc\u3161")  # hyphen look-alikes, incl. Hangul ㅡ
DOTS = set("\u00b7\u2022\u2219\u30fb\u3002\u2024\uff0e")


@dataclass(frozen=True)
class Span:
    kind: str
    start: int
    end: int
    text: str
    basis: str  # what made us sure: checksum | luhn | date+format | context | format; start/end/text refer to the ORIGINAL text


def normalize(text: str) -> tuple[str, list[int], list[int]]:
    """Fold what an attacker (or a keyboard) can vary without changing what a human reads: NFKC (full-width digits, ＠), zero-width and other
    format characters dropped, every Unicode digit -> 0-9, dash / dot / space look-alikes -> - . and ' '.
    Returns the folded text plus, for each folded character, where it starts and ends in the ORIGINAL text, so spans map back."""
    out, starts, ends, i = [], [], [], 0
    while i < len(text):
        j = i + 1
        while j < len(text) and (unicodedata.category(text[j]) in ("Mn", "Mc", "Me") or "\u1160" <= text[j] <= "\u11ff"):
            j += 1  # combining marks and Hangul jamo belong to the character before them, so NFKC can compose them
        for ch in unicodedata.normalize("NFKC", text[i:j]):
            cat = unicodedata.category(ch)
            if cat in ("Cf", "Cc") and not ch.isspace():
                continue
            if cat in ("Mn", "Me") and out and out[-1].isdigit():
                continue  # a combining mark glued to a digit
            ch = "-" if ch in DASHES else "." if ch in DOTS else " " if cat == "Zs" or ch.isspace() else str(unicodedata.decimal(ch)) if cat == "Nd" else ch
            out.append(ch), starts.append(i), ends.append(j)
        i = j
    return "".join(out), starts, ends


def luhn_ok(digits: str) -> bool:
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d * 2 > 9 else d * 2) for i, d in enumerate(map(int, reversed(digits))))
    return total % 10 == 0


def rrn_basis(m: re.Match) -> str | None:
    yy, mm, dd, _, g, tail = m.groups()
    century = 1900 if g in "1256" else 2000
    try:
        date(century + int(yy), int(mm), int(dd))
    except ValueError:
        return None  # not a birth date, so probably not an RRN
    digits = f"{yy}{mm}{dd}{g}{tail}"
    check = (11 - sum(int(d) * w for d, w in zip(digits[:12], [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5])) % 11) % 10
    if g in "1234" and check == int(digits[12]):
        return "checksum"
    return "date+format"  # foreigner numbers (5-8) and numbers issued after Oct 2020 (random tail, no checksum) are still masked


def card_spans(text: str) -> list[tuple[int, int, str]]:
    """13-19 digits in groups: Luhn must hold unless a card word precedes it. A bare run of digits also needs a plausible first digit (3-6, 9)."""
    found = []
    for run in NUMBER.finditer(text):
        groups = [(run.start() + g.start(), run.start() + g.end(), g.group()) for g in re.finditer(r"\d+", run.group())]
        for i in range(len(groups)):
            digits, lens = "", []
            for start, end, g in groups[i:]:
                digits, lens = digits + g, lens + [len(g)]
                if len(digits) > 19:
                    break
                shaped = tuple(lens) in CARD_SHAPES or (len(lens) > 1 and set(lens[:-1]) == {4} and lens[-1] <= 4) or (len(lens) == 1 and digits[0] in "34569")
                if len(digits) >= 13 and shaped:
                    ctx = CARD_CONTEXT.search(text[max(0, groups[i][0] - 12): groups[i][0]])
                    if luhn_ok(digits) or ctx:
                        found.append((groups[i][0], end, "luhn" if luhn_ok(digits) else "context"))
    return found


def account_spans(text: str) -> list[tuple[int, int]]:
    """Bank accounts have no checksum and look like any other number, so the context word before them is the evidence."""
    return [(m.start(), m.end()) for m in NUMBER.finditer(text)
            if 10 <= len(re.sub(r"\D", "", m.group())) <= 14 and ACCOUNT_CONTEXT.search(text[max(0, m.start() - 20): m.start()])]


def find_pii(text: str) -> list[Span]:
    n, starts, ends = normalize(text)
    found: list[tuple[str, int, int, str]] = []
    for m in RRN.finditer(n):
        basis = rrn_basis(m)
        if basis and (m.group(4) or basis == "checksum" or re.search(r"주민|등록번호", n[max(0, m.start() - 12): m.start()])):
            found.append(("RRN", m.start(), m.end(), basis))
    found += [("CARD", s, e, basis) for s, e, basis in card_spans(n)]
    found += [("ACCOUNT", s, e, "context") for s, e in account_spans(n)]
    for kind, rx in (("MOBILE", MOBILE), ("LANDLINE", LANDLINE), ("EMAIL", EMAIL), ("ADDRESS", ADDRESS)):
        found += [(kind, m.start(), m.end(), "format") for m in rx.finditer(n)]
    found.sort(key=lambda f: (PRIORITY.index(f[0]), f[1], -f[2]))  # longest first: a 19-digit card must not stop at its Luhn-valid 16-digit prefix
    kept: list[tuple[str, int, int, str]] = []
    for f in found:  # a card number must not also be reported as an account number
        if not any(f[1] < k[2] and k[1] < f[2] for k in kept):
            kept.append(f)
    return sorted((Span(k, starts[s], ends[e - 1], text[starts[s]: ends[e - 1]], basis) for k, s, e, basis in kept), key=lambda sp: sp.start)


@dataclass
class Masked:
    text: str
    mapping: dict[str, str]
    spans: list[Span]


def mask(text: str, kinds: set[str] | None = None) -> Masked:
    """<KIND_n> placeholders; the same value always gets the same placeholder, so the model can still tell 'same person' apart."""
    spans = [s for s in find_pii(text) if kinds is None or s.kind in kinds]
    mapping: dict[str, str] = {}
    out, pos, counts = [], 0, {}
    for s in spans:
        placeholder = next((p for p, v in mapping.items() if v == s.text), None)
        if placeholder is None:
            counts[s.kind] = counts.get(s.kind, 0) + 1
            placeholder = f"<{s.kind}_{counts[s.kind]}>"
            mapping[placeholder] = s.text
        out += [text[pos:s.start], placeholder]
        pos = s.end
    return Masked("".join(out) + text[pos:], mapping, spans)


def restore(text: str, mapping: dict[str, str]) -> str:
    for placeholder, original in mapping.items():
        text = text.replace(placeholder, original)
    return text


def main() -> None:
    sample = ("김지우 고객(900101-2345678, jiwoo@example.com)이 010-1234-5678 로 연락 주세요. 카드 4111 1111 1111 1111, "
              "국민은행 계좌 123-45-678901 입금. 배송지: 서울특별시 강남구 테헤란로 152 3동 401호, 역삼동 123-45 도 있음.")
    m = mask(sample)
    print(m.text)
    print({s.kind: s.basis for s in m.spans})
    print("복원:", restore(m.text, m.mapping) == sample)


if __name__ == "__main__":
    main()
