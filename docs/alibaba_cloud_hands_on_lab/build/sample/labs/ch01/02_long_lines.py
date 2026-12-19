"""A file with very long lines: they must scroll sideways inside the block and never widen the page."""

SYSTEM_PROMPT = "당신은 한국 기업의 사내 문서를 읽고 근거가 되는 문장을 인용하면서 정확하게 답하는 도우미입니다. 문서에 없는 내용은 모른다고 답하고, 추측하지 마세요. 숫자와 날짜는 원문 그대로 옮기세요."

ENDPOINTS = {"singapore": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1", "tokyo": "https://ap-northeast-1.example.invalid/compatible-mode/v1", "virginia": "https://us.example.invalid/compatible-mode/v1"}


def build_messages(question: str, context_chunks: list[str], *, max_chars_per_chunk: int = 800, language: str = "ko") -> list[tuple[str, str]]:
    joined = "\n\n".join(chunk[:max_chars_per_chunk] for chunk in context_chunks)
    return [("system", SYSTEM_PROMPT), ("human", f"[문서]\n{joined}\n\n[질문]\n{question}\n\n[언어] {language}")]


class Retriever:
    def __init__(self, texts: list[str]) -> None:
        self.texts = texts

    def top_k(self, query: str, k: int = 3) -> list[str]:
        scored = sorted(self.texts, key=lambda t: -sum(1 for w in query.split() if w in t))
        return scored[:k]
