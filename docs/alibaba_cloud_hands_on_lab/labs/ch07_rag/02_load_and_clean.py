"""Step 2 - load the corpus (markdown / txt / PDF), look at the metadata, and see what cleaning changes. No API call."""
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA_DIR  # noqa: E402
from loaders import clean_text, load_documents  # noqa: E402
from pypdf import PdfReader  # noqa: E402


def corpus_table(docs) -> list[tuple]:
    return [(d.metadata["source"], d.metadata.get("page", "-"), d.metadata.get("doc_type"), d.metadata.get("status"),
             d.metadata.get("access"), len(d.page_content)) for d in docs]


def cleaning_report() -> dict[str, object]:
    """Before/after numbers for the three kinds of noise this corpus (and most real ones) contains."""
    raw_txt = (DATA_DIR / "09_행사_공지.txt").read_text(encoding="utf-8")
    cleaned = clean_text(raw_txt)
    raw_page = PdfReader(DATA_DIR / "08_복리후생_안내.pdf").pages[0].extract_text()
    pdf_page1 = next(d for d in load_documents(DATA_DIR) if d.metadata.get("page") == 1)
    nfd = unicodedata.normalize("NFD", "연차휴가")  # what a macOS file name or some PDFs deliver
    return {
        "txt 글자 수 (전 -> 후)": (len(raw_txt), len(cleaned)),
        "txt 연속 공백 구간 수 (전 -> 후)": (raw_txt.count("  "), cleaned.count("  ")),
        "txt 빈 줄 3개 이상 (전 -> 후)": (raw_txt.count("\n\n\n"), cleaned.count("\n\n\n")),
        "PDF 1쪽 첫 줄 (전)": raw_page.splitlines()[0],
        "PDF 1쪽 첫 줄 (후)": pdf_page1.page_content.splitlines()[0],
        "PDF 1쪽 끝 줄 (전)": raw_page.splitlines()[-1],
        "PDF 1쪽 끝 줄 (후)": pdf_page1.page_content.splitlines()[-1],
        "NFD '연차휴가' 길이 / NFC 로 복원": (len(nfd), len(clean_text(nfd)), clean_text(nfd) == "연차휴가"),
    }


def main() -> None:
    docs = load_documents(DATA_DIR)
    print(f"{len(docs)}개 Document (PDF 는 쪽마다 1개)")
    print("source | page | type | status | access | chars")
    for row in corpus_table(docs):
        print(" | ".join(str(c) for c in row))
    print()
    for key, value in cleaning_report().items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
