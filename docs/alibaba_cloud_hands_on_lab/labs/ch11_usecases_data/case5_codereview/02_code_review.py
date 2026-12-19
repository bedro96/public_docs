"""Case 5 entry point: review a planted-bug diff, then generate and run tests. Run: python 02_code_review.py [--model coder|chat]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_structured_model

sys.path.insert(0, str(Path(__file__).parent))
from cr_review import ReviewResult, render, review_diff
from cr_testgen import GeneratedTests, generate_and_verify

DATA = Path(__file__).resolve().parents[2] / "data" / "ch11"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["coder", "chat"], default="coder")   # coder = qwen3-coder-flash, chat = qwen3.7-plus
    args = parser.parse_args()
    try:
        reviewer = get_structured_model(ReviewResult, args.model)
        writer = get_structured_model(GeneratedTests, args.model)
    except MissingApiKeyError as exc:
        print(exc)
        return
    print(render(review_diff(reviewer, (DATA / "review_sample.diff").read_text(encoding="utf-8"))))
    outcome = generate_and_verify(writer, "coupon", "apply_coupon", (DATA / "coupon.py").read_text(encoding="utf-8"))
    print(f"\n테스트 실행 {len(outcome['attempts'])}회 → {outcome['verdict']}")


if __name__ == "__main__":
    main()
