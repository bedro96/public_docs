"""Builds data/ch07/08_복리후생_안내.pdf (a 2-page Korean text PDF) with fpdf2. Run once; the PDF is committed.

    uv pip install fpdf2
    python labs/data/ch07/make_welfare_pdf.py [--font /path/to/NanumGothic.ttf]
"""
import argparse
from pathlib import Path

from fpdf import FPDF

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/Library/Fonts/NanumGothic.ttf",
    "C:/Windows/Fonts/malgun.ttf",
]
PAGES = [
    [
        ("1. 복지포인트", [
            "전 직원에게 연 120만원 상당의 복지포인트를 매년 1월에 일괄 지급합니다.",
            "입사 첫 해에는 입사 월을 기준으로 월 10만원씩 월할 계산해 지급합니다.",
            "사용 기한은 해당 연도 12월 15일까지이며, 남은 포인트는 이월되지 않고 소멸합니다.",
            "도서, 헬스장, 공연, 여행 상품과 휴양시설 이용료에 쓸 수 있습니다.",
        ]),
        ("2. 건강검진", [
            "만 35세 이상 직원은 매년, 만 35세 미만 직원은 2년에 한 번 종합 건강검진을 받습니다.",
            "검진 비용은 회사가 전액 부담하며 검진일은 근무일로 인정합니다.",
        ]),
    ],
    [
        ("3. 통근버스", [
            "강남역 노선은 07:20, 판교역 노선은 07:40에 출발하며, 퇴근 버스는 두 노선 모두 18:10에 본사 앞에서 출발합니다.",
        ]),
        ("4. 식사와 카페테리아", [
            "구내식당 점심은 11:30~13:30에 운영합니다. 본사 1층 카페테리아는 07:30~19:00에 운영합니다.",
        ]),
        ("5. 육아 지원", [
            "만 6세 이하 자녀가 있는 직원에게 보육수당을 월 20만원 지급합니다.",
            "휴양시설은 연 2회까지 신청할 수 있으며 복지포인트로 결제할 수 있습니다.",
        ]),
    ],
]


def build(font: str, out: Path) -> None:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(False)
    pdf.add_font("kr", fname=font)
    total = len(PAGES)
    for n, sections in enumerate(PAGES, 1):
        pdf.add_page()
        pdf.set_font("kr", size=9)
        pdf.cell(0, 6, "한빛전자 복리후생 안내 | 사내 배포용", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
        pdf.set_font("kr", size=16)
        pdf.cell(0, 10, "복리후생 안내 (2026년)", new_x="LMARGIN", new_y="NEXT")
        for heading, lines in sections:
            pdf.ln(3)
            pdf.set_font("kr", size=12)
            pdf.cell(0, 8, heading, new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("kr", size=10.5)
            for line in lines:
                pdf.multi_cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
        pdf.set_y(-15)
        pdf.set_font("kr", size=9)
        pdf.cell(0, 6, f"- {n} / {total} -", align="C")
    pdf.output(str(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--font", default=next((f for f in FONT_CANDIDATES if Path(f).exists()), None))
    args = ap.parse_args()
    if not args.font:
        raise SystemExit("Korean TTF font not found; pass --font /path/to/font.ttf")
    build(args.font, Path(__file__).with_name("08_복리후생_안내.pdf"))
