"""Step 11 - ingest a scanned page: render a notice as an image, send it to qwen-vl-ocr, clean + chunk + index the text.

Needs Pillow and a Korean TTF font (NanumGothic / Malgun Gothic / AppleGothic). Live: real qwen-vl-ocr. `--mock`: the
fake server "reads" the page (it returns the text we drew, so this checks the request/ingest wiring, not OCR accuracy).
"""
import base64
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from chunking import split_documents  # noqa: E402
from common import chat_kwargs, run_main, wants_mock  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_core.messages import HumanMessage  # noqa: E402
from loaders import clean_text  # noqa: E402
from qwenlab.models import get_chat_model  # noqa: E402

FONTS = ["/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/Library/Fonts/NanumGothic.ttf", "C:/Windows/Fonts/malgun.ttf",
         "/System/Library/Fonts/AppleSDGothicNeo.ttc"]
PAGE_TEXT = ["한빛전자 방문 차량 주차 안내", "", "방문 차량은 본관 지하 2층 방문자 구역에 주차합니다.",
             "방문 등록은 방문 하루 전까지 담당자가 사내 포털에서 합니다.", "무료 주차는 최대 3시간이며 초과 시 30분당 1,000원입니다."]
OCR_PROMPT = "이 이미지의 글자를 줄바꿈을 유지해 그대로 옮겨 적으세요. 요약·설명·번역 없이 글자만 출력하세요."


def render_page(lines: list[str] = PAGE_TEXT) -> bytes:
    """A plain white page with black text, PNG bytes. Real scans are noisier: test with your own documents."""
    from PIL import Image, ImageDraw, ImageFont

    font_path = next((f for f in FONTS if Path(f).exists()), None)
    if font_path is None:
        raise SystemExit("한글 TTF 글꼴을 찾을 수 없습니다. / No Korean TTF font found (install fonts-nanum).")
    image = Image.new("RGB", (900, 120 + 56 * len(lines)), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.truetype(font_path, 28)
    for i, line in enumerate(lines):
        draw.text((40, 40 + 56 * i), line, fill="black", font=font)
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def ocr_page(llm, png: bytes) -> str:
    """qwen-vl-ocr takes the image as a data URI (or public URL) inside an OpenAI-style content block, plus a text prompt."""
    data_uri = "data:image/png;base64," + base64.b64encode(png).decode()
    message = HumanMessage(content=[{"type": "image_url", "image_url": {"url": data_uri}}, {"type": "text", "text": OCR_PROMPT}])
    return llm.invoke([message]).content


def ingest_ocr_text(text: str, source: str, page: int = 1) -> list[Document]:
    """Same pipeline as any other source; the metadata marks the text as machine-read so answers can say so."""
    doc = Document(page_content=clean_text(text), metadata={"source": source, "page": page, "doc_type": "공지", "status": "현행",
                                                            "access": "all", "updated": "2026-12-01", "ocr": True, "title": "방문 차량 주차 안내"})
    return split_documents([doc], chunk_size=100, chunk_overlap=10, heading_aware=False)


def main() -> None:
    mock = wants_mock()
    png = render_page()
    print(f"이미지 생성: {len(png):,} bytes (한도 10MB 이내)")
    kwargs, fake = chat_kwargs(mock, lambda body: {"content": "\n".join(PAGE_TEXT)})
    llm = get_chat_model("ocr", temperature=0.0, **kwargs)
    text = ocr_page(llm, png)
    chunks = ingest_ocr_text(text, "scan_주차안내.png")
    print(f"OCR 결과 {len(text)}자 -> 청크 {len(chunks)}개")
    print("첫 청크:", chunks[0].page_content.splitlines()[0], "| 메타:", {k: chunks[0].metadata[k] for k in ("source", "page", "ocr")})
    if fake:
        body = fake.chat_bodies()[0]
        part = body["messages"][0]["content"]
        print(f"요청: model={body['model']} 콘텐츠 블록={[p['type'] for p in part]} data URI 시작={part[0]['image_url']['url'][:22]}")


if __name__ == "__main__":
    run_main(main)
