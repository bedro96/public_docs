"""Case 2 · run the extractor. `--offline` uses the scripted model (no key); without it the real Qwen models are called."""
from __future__ import annotations

import argparse

from dx_eval import format_table, load_labels, load_text, score
from dx_extract import extract_document
from dx_mock import scripted_extractor
from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="scripted model with planted faults, no API key needed")
    args = parser.parse_args()
    labels = load_labels()
    try:
        live = None if args.offline else get_chat_model("chat")
    except MissingApiKeyError as err:
        print(err)
        return
    everything: dict[str, dict] = {}
    verified: dict[str, dict] = {}
    for doc_id, doc in labels.items():
        model = live or scripted_extractor(doc_id, doc)
        result = extract_document(model, doc["doc_type"], load_text(doc))
        everything[doc_id], verified[doc_id] = result.values(), result.values(verified_only=True)
        flags = [n for n, f in result.fields.items() if f.value is not None and not f.verified]
        print(f"{doc_id}: {len(result.fields)} fields, {result.chunks} chunks, {result.model_calls} model calls, "
              f"PII masked {result.pii_masked}, unverified {flags or '-'}, status {result.status}"
              + (f", cross-field {result.errors}" if result.errors else ""))
    print()
    print(format_table(score(labels, everything), score(labels, verified)))
    if args.offline:
        print("\n* scripted answers with planted faults: shows how the evaluator works, NOT Qwen's accuracy")


if __name__ == "__main__":
    main()
