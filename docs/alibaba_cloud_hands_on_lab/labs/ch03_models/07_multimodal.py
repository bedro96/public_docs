"""Multimodal: image blocks for a vision model, and OCR with qwen-vl-ocr. The test image is drawn with Pillow."""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path

from langchain_core.messages import HumanMessage
from PIL import Image, ImageDraw, ImageFont

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

DATA = Path(__file__).resolve().parents[1] / "data" / "ch03"
FONTS = [
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
RECEIPT_LINES = [  # fictional shop and prices
    "한강마트 합정점", "2026-03-14 18:42", "",
    "사과 3개        6,000원", "우유 1L         2,800원", "식빵 1봉         3,500원", "",
    "합계           12,300원", "카드결제 (승인 48213907)",
]
OCR_PROMPT = "이미지의 모든 글자를 줄 단위로 그대로 옮겨 적으세요. 설명은 쓰지 마세요."


def render_receipt(path: Path, lines: list[str] = RECEIPT_LINES) -> Path:
    font_path = next((f for f in FONTS if Path(f).exists()), None)
    if font_path is None:
        raise FileNotFoundError("한글 글꼴을 찾지 못했습니다. FONTS 목록에 설치된 글꼴 경로를 추가하세요.")
    font = ImageFont.truetype(font_path, 30)
    img = Image.new("L", (640, 80 + 52 * len(lines)), 255)
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((40, 40 + 52 * i), line, font=font, fill=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)  # grayscale keeps the file far below the 10 MB OCR limit
    return path


def image_block(path: Path) -> dict:
    """OpenAI-style content block. Inline base64 needs no public URL; a https URL works in the same field."""
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}


def ask_about_image(llm, path: Path, question: str) -> str:
    """Put the image before the question; several images may be several blocks in the same content list."""
    msg = HumanMessage(content=[image_block(path), {"type": "text", "text": question}])
    return llm.invoke([msg]).content


def parse_total(ocr_text: str) -> int | None:
    """OCR output is free text: never trust it without checking. Here we pull the 합계 amount out of it."""
    m = re.search(r"합계\s*([\d,]+)\s*원", ocr_text)
    return int(m.group(1).replace(",", "")) if m else None


def ocr_receipt(ocr_llm, path: Path) -> dict:
    text = ask_about_image(ocr_llm, path, OCR_PROMPT)
    return {"text": text, "total": parse_total(text)}


def main() -> None:
    path = render_receipt(DATA / "receipt.png")
    try:
        vision = get_chat_model("vision", thinking=False)
        ocr = get_chat_model("ocr", thinking=False, temperature=0.0)
    except MissingApiKeyError as e:
        print(e)
        return
    print("[비전]", ask_about_image(vision, path, "이 영수증에서 가장 비싼 품목은 무엇인가요?"))
    print("[OCR]", json.dumps(ocr_receipt(ocr, path), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
