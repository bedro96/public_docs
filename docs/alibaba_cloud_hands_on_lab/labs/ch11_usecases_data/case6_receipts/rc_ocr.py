"""Image preparation and the qwen-vl-ocr call: resize, strip EXIF, base64 data URL, rotation retry, card-number masking."""
from __future__ import annotations

import base64
import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from langchain_core.messages import HumanMessage
from PIL import Image, ImageOps

MAX_SIDE = 1600                      # a receipt needs legible glyphs, not megapixels
MIN_PIXELS, MAX_PIXELS = 32 * 32 * 3, 32 * 32 * 8192   # qwen-vl-ocr defaults (official API reference)
PRICE_IN, PRICE_OUT = 0.07, 0.16     # USD per 1M tokens, qwen-vl-ocr, Singapore (R2, 2026-12-19)
OCR_PROMPT = "영수증에 인쇄된 모든 글자를 위에서 아래로, 줄바꿈을 유지해 그대로 옮겨 적으세요. 설명이나 해석은 쓰지 마세요."


@dataclass(frozen=True)
class Prepared:
    data_url: str
    width: int
    height: int
    est_tokens: int
    nbytes: int


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def estimate_image_tokens(width: int, height: int) -> int:
    """Qwen3-style vision tokens: pixels rounded to 32 px blocks / 1024 + 2 (R2). An estimate; the response's usage is the truth."""
    h, w = max(32, round(height / 32) * 32), max(32, round(width / 32) * 32)
    return min(max(h * w, MIN_PIXELS), MAX_PIXELS) // 1024 + 2


def prepare_image(path: Path, rotate: int = 0) -> Prepared:
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")   # honour the camera's rotation flag first
    if rotate:
        img = img.rotate(rotate, expand=True, fillcolor=(255, 255, 255))
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)                               # re-encoding drops EXIF incl. GPS
    b64 = base64.b64encode(buf.getvalue()).decode()
    return Prepared(f"data:image/jpeg;base64,{b64}", img.width, img.height, estimate_image_tokens(img.width, img.height), len(b64))


def ocr_image(llm, prepared: Prepared) -> str:
    """min_pixels/max_pixels sit next to image_url in the content part (official API reference), not inside it."""
    part = {"type": "image_url", "image_url": {"url": prepared.data_url}, "min_pixels": MIN_PIXELS, "max_pixels": MAX_PIXELS}
    return llm.invoke([HumanMessage(content=[part, {"type": "text", "text": OCR_PROMPT}])]).content


def looks_like_receipt(text: str) -> bool:
    return bool(re.search(r"합\s*계|TOTAL", text, re.I) and re.search(r"\d{1,3}(?:,\d{3})+|\d{4,}", text))


def ocr_with_rotation(llm, path: Path) -> tuple[str, int, int]:
    """Try upright first; only if the text does not look like a receipt, try 90/270/180. Returns (text, rotation, calls)."""
    text = ""
    for calls, rot in enumerate((0, 90, 270, 180), start=1):
        text = ocr_image(llm, prepare_image(path, rot))
        if looks_like_receipt(text):
            return text, rot, calls
    return text, 0, calls


_INVISIBLE = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad\u180e"))   # zero-width and soft hyphen
_SEP = r"[\s\-\u2010-\u2015\u2212.·_]{0,3}"       # spaces, every dash lookalike, dots: how people and OCR break up a number
# `\d`-only lookarounds: Hangul right before or after a number ('카드번호1234-…입니다') must not hide it.
RRN_RE = re.compile(rf"(?<!\d)\d{{2}}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]){_SEP}[1-8]\d{{6}}(?!\d)")
CARD_RE = re.compile(rf"(?<!\d)(?:\d{{4}}{_SEP}){{3}}\d{{1,7}}(?!\d)|(?<!\d)\d(?:[\s\-]?\d){{12,18}}(?!\d)")
GROUPED_CARD = re.compile(r"(?:\d{4}[\s\-\u2010-\u2015\u2212.·_]{1,3}){3}\d{4}")   # printed 4-4-4-4: masked even if Luhn fails
PHONE_RE = re.compile(rf"(?<!\d)(?:(?:\+?82{_SEP})0?|0)(?:1[016789]|70){_SEP}\d{{3,4}}{_SEP}\d{{4}}(?!\d)")
_GAP = r"[\s:：=]*(?:(?:은|는|이|가|입니다|이에요|예요|is|are|was)[\s:：=]*)?[(\[\"'“‘「]*\s*"
_CARD_LABEL = r"(?:신용\s*카드|체크\s*카드|카드(?:\s*번호)?|card(?:\s*(?:no\.?|number|#))?|visa|master\s*card|amex)"
LABELLED_CARD_RE = re.compile(rf"({_CARD_LABEL}{_GAP})((?<!\d)(?:\d{{4}}{_SEP}){{3}}\d{{1,7}}(?!\d)|(?<!\d)\d(?:[\s\-]?\d){{12,18}}(?!\d))", re.I)
# an explicit order/tracking/invoice label right before a number says what it is, even when its digits happen to pass Luhn
ORDER_LABEL_RE = re.compile(rf"(?:(?:주문|접수|승인|예약|배송)\s*번호|(?:운송장|송장)(?:\s*번호)?|order\s*(?:no\.?|number|id|#)|tracking\s*(?:no\.?|number|id|#)?|invoice\s*(?:no\.?|number|id|#)?){_GAP}$", re.I)
_ACCOUNT_LABEL = r"(?:계좌(?:\s*번호)?|입금(?:\s*계좌)?(?:\s*번호)?|송금(?:\s*계좌)?|이체(?:\s*계좌)?|환불\s*계좌|account(?:\s*(?:no\.?|number|#))?|iban|은행|뱅크|농협|신협|우체국)"
ACCOUNT_RE = re.compile(rf"({_ACCOUNT_LABEL}{_GAP})(\d[\d\-.·_/ ]{{6,22}}\d)(?![\d,]|\.\d)", re.I)
_DATE_SHAPED = re.compile(r"\d{4}[-./]\d{1,2}[-./]\d{1,2}")


def _luhn(digits: str) -> bool:
    return sum(sum(divmod(int(c) * (1 + i % 2), 10)) for i, c in enumerate(reversed(digits))) % 10 == 0


def _mask_card(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group())
    grouped = GROUPED_CARD.fullmatch(m.group())
    if not (13 <= len(digits) <= 19 and (grouped or _luhn(digits))):
        return m.group()
    if not grouped and ORDER_LABEL_RE.search(m.string[max(0, m.start() - 30):m.start()]):
        return m.group()      # '주문번호: 4111…' is an order number that happens to pass Luhn
    return "****-****-****-" + digits[-4:]


def _mask_labelled_card(m: re.Match) -> str:
    digits = re.sub(r"\D", "", m.group(2))
    return m.group(1) + "****-****-****-" + digits[-4:] if 13 <= len(digits) <= 19 else m.group()


def _mask_account(m: re.Match) -> str:
    value = m.group(2)
    if not 8 <= len(re.sub(r"\D", "", value)) <= 20 or _DATE_SHAPED.fullmatch(value):
        return m.group()
    return m.group(1) + "[계좌번호]"


def mask_sensitive(text: str) -> str:
    """Mask before extraction, logging or storage. NFKC first (full-width digits, dash lookalikes) and invisible characters
    dropped, then RRN, cards (after a card label whatever the check digit, grouped 4-4-4-4, or Luhn-valid 13-19 digits unless an
    order/tracking label stands right before them), mobile phones and labelled account numbers (any common separator).
    Dates, amounts, order and business registration numbers stay. The image itself still contained the digits when it was sent."""
    text = unicodedata.normalize("NFKC", text).translate(_INVISIBLE)
    text = RRN_RE.sub("******-*******", text)
    text = LABELLED_CARD_RE.sub(_mask_labelled_card, text)
    text = CARD_RE.sub(_mask_card, text)
    text = PHONE_RE.sub("[전화번호]", text)
    return ACCOUNT_RE.sub(_mask_account, text)


def ocr_cost_usd(est_input_tokens: int, output_tokens: int = 250) -> float:
    return (est_input_tokens * PRICE_IN + output_tokens * PRICE_OUT) / 1e6
