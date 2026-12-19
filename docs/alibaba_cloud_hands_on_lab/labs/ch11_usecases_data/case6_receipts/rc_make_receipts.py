"""Synthetic Korean receipts (fictional merchants, fictional card numbers). Run: python rc_make_receipts.py [out_dir]"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"   # index 1 = Noto Sans CJK KR; any installed Korean font works
FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"       # has no Hangul: boxes appear, OCR would fail, so never ship this by accident

SPECS = [
    dict(id="r1", file="r1_lunch.png", merchant="해든국밥 강남점", biz="214-86-12345", addr="서울 강남구 테헤란로 123",
         at=datetime(2026, 12, 8, 12, 41), items=[("한우국밥", 3, 9500), ("수육 (소)", 1, 21000), ("음료수", 3, 1100)],
         payment="신용카드", card="4579-1234-5678-3456", vat=True, effect="clean"),
    dict(id="r2", file="r2_dinner.png", merchant="청담한우마을", biz="120-81-54321", addr="서울 강남구 선릉로 45",
         at=datetime(2026, 12, 10, 19, 22), items=[("한우 모듬", 2, 48000), ("된장찌개", 4, 6000), ("음료", 5, 1300)],
         payment="신용카드", card="4579-1234-5678-3456", vat=True, effect="clean"),
    dict(id="r3", file="r3_taxi.png", merchant="서울개인택시 12가3456", biz="105-91-33445", addr="서울 서초구",
         at=datetime(2026, 12, 5, 23, 10), items=[("승차요금", 1, 24300)],
         payment="신용카드", card="5412-7890-1234-5678", vat=False, effect="clean"),
    dict(id="r4", file="r4_stationery_rotated.png", merchant="오피스마트 역삼점", biz="220-87-77123", addr="서울 강남구 역삼로 77",
         at=datetime(2026, 12, 7, 15, 5), items=[("A4용지", 2, 9900), ("볼펜 12입", 1, 6600), ("포스트잇", 2, 4000), ("스테이플러", 1, 4100)],
         payment="법인카드", card="9400-1111-2222-3333", vat=True, effect="rotate90"),
    dict(id="r5", file="r5_cafe_blurry.png", merchant="카페온도 서초점", biz="301-12-98765", addr="서울 서초구 서초대로 10",
         at=datetime(2026, 11, 30, 10, 15), items=[("아메리카노", 3, 4500), ("샌드위치", 1, 6900)],
         payment="신용카드", card="4579-1234-5678-3456", vat=True, effect="blur"),
]

CLAIMS = [
    dict(claim_id="C-001", employee="김민수", file="r1_lunch.png", category="식대", headcount=3),
    dict(claim_id="C-002", employee="박지훈", file="r2_dinner.png", category="식대", headcount=4),
    dict(claim_id="C-003", employee="최유진", file="r3_taxi.png", category="교통비", headcount=1),
    dict(claim_id="C-004", employee="정하늘", file="r4_stationery_rotated.png", category="사무용품", headcount=1),
    dict(claim_id="C-005", employee="한도윤", file="r5_cafe_blurry.png", category="식대", headcount=3),
    dict(claim_id="C-006", employee="이서연", file="r1_lunch.png", category="식대", headcount=3),   # the same file again
]


def total(spec: dict) -> int:
    return sum(q * u for _, q, u in spec["items"])


def receipt_lines(spec: dict) -> list[str]:
    t = total(spec)
    rows = [f"{n}  {q}  {q * u:,}" for n, q, u in spec["items"]]
    vat = f"부가세 {round(t / 11):,}" if spec["vat"] else "부가세 면세"
    return [spec["merchant"], f"사업자등록번호 {spec['biz']}", spec["addr"], f"일시 {spec['at']:%Y-%m-%d %H:%M}", "-" * 24,
            "상품명  수량  금액", *rows, "-" * 24, f"합계 {t:,}", vat, f"결제수단 {spec['payment']}", f"카드번호 {spec['card']}"]


def ocr_text(spec: dict) -> str:
    return "\n".join(receipt_lines(spec))


def render(spec: dict) -> Image.Image:
    try:
        body, title = ImageFont.truetype(FONT, 24, index=1), ImageFont.truetype(FONT, 30, index=1)
    except OSError:
        print("한글 폰트를 찾지 못해 DejaVu 로 대체합니다: 한글이 네모로 나옵니다 (OCR 실습용으로는 부적합).", file=sys.stderr)
        body = title = ImageFont.truetype(FALLBACK, 24)
    lines = receipt_lines(spec)
    img = Image.new("RGB", (520, 90 + 38 * len(lines)), (251, 250, 245))
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, img.width - 5, img.height - 5], outline=(190, 190, 185), width=2)
    y = 30
    for i, text in enumerate(lines):
        d.text((32, y), text, font=title if i == 0 else body, fill=(25, 25, 25))
        y += 46 if i == 0 else 38
    if spec["effect"] == "rotate90":
        img = img.rotate(90, expand=True, fillcolor=(251, 250, 245))
    elif spec["effect"] == "blur":
        img = img.filter(ImageFilter.GaussianBlur(2.6))
    return img


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for spec in SPECS:
        render(spec).save(out / spec["file"], optimize=True)
    (out / "claims.json").write_text(json.dumps(CLAIMS, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(SPECS)}개 영수증 이미지와 claims.json 을 {out} 에 만들었습니다.")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "data" / "ch11" / "receipts")
