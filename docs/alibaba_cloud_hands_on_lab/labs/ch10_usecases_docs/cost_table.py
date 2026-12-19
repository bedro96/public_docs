"""Chapter 10 · cost estimates for the three cases. Pure arithmetic: no key, no network.
Prices are USD per 1M tokens, Singapore (international), checked 2026-12-19 (research/R2_facts.json).
Token counts are ASSUMPTIONS to be replaced by your own measurements (see the chapter's counting snippet)."""
from __future__ import annotations

PRICE = {  # model: (input, output) USD per 1M tokens
    "qwen3.8-flash": (0.15, 0.47),
    "qwen3.7-plus": (0.40, 1.60),      # 0-256K input tier
    "qwen4-max": (1.50, 4.50),
    "qwen-vl-ocr": (0.07, 0.16),
}


def usd(model: str, tokens_in: int, tokens_out: int) -> float:
    p_in, p_out = PRICE[model]
    return (tokens_in * p_in + tokens_out * p_out) / 1_000_000


def cs_conversation(turns: int = 3) -> float:
    """classify (flash) + reply with FAQ context (plus) per turn, one CSAT summary (flash) at the end."""
    return turns * (usd("qwen3.8-flash", 300, 40) + usd("qwen3.7-plus", 900, 120)) + usd("qwen3.8-flash", 700, 150)


def contract(chunks: int = 4, retry_rate: float = 0.2) -> float:
    return chunks * usd("qwen3.7-plus", 900, 350) * (1 + retry_rate)


def scanned_page() -> float:
    return usd("qwen-vl-ocr", 1500, 800)


def meeting(transcript_tokens: int, segment_tokens: int = 1500) -> float:
    """map on flash (transcript + prompt + ~400 tokens of notes per segment), reduce on plus (all notes in, 1,500 out)."""
    n = -(-transcript_tokens // segment_tokens)
    map_cost = usd("qwen3.8-flash", transcript_tokens + n * 150, n * 400)
    return map_cost + usd("qwen3.7-plus", n * 400 + 500, 1500)


def main() -> None:
    print("가정: 토큰 수는 측정값이 아니라 가정입니다. 단가: R2_facts (2026-12-19, 싱가포르 국제 리전)")
    rows = [
        ("고객센터 3턴 대화 1건", cs_conversation()),
        ("계약서 1건 (4청크, 재시도 20%)", contract()),
        ("스캔 1페이지 OCR", scanned_page()),
        ("회의 1시간 (전사 20k 토큰 가정)", meeting(20_000)),
        ("회의 1시간 (전사 40k 토큰 가정)", meeting(40_000)),
        ("회의 1시간 (전사 60k 토큰 가정)", meeting(60_000)),
    ]
    print(f"{'작업':<34}{'1건 (USD)':>12}{'1,000건 (USD)':>16}")
    for name, cost in rows:
        print(f"{name:<34}{cost:>12.5f}{cost * 1000:>16.2f}")


if __name__ == "__main__":
    main()
