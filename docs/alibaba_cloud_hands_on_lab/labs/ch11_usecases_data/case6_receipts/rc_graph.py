"""LangGraph: process (OCR -> extract -> policy) -> review (interrupt for violations) -> finalize (report)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from rc_extract import Receipt, extract_receipt, ungrounded_fields
from rc_ocr import file_sha256, mask_sensitive, ocr_cost_usd, ocr_with_rotation, prepare_image
from rc_policy import Ledger, Rules, check_receipt, verdict


class State(TypedDict, total=False):
    claims: list[dict]
    processed: list[dict]
    decisions: dict[str, dict]
    report: dict[str, Any]


def build_graph(ocr_llm, extractor, image_dir: Path, rules: Rules, checkpointer):
    def process(state: State) -> dict:
        """All paid model calls live here, in their own node: resuming after the human answers must not run OCR again."""
        ledger, out = Ledger(), []
        for claim in state["claims"]:
            path = image_dir / claim["file"]
            sha = file_sha256(path)
            text, rotation, calls = ocr_with_rotation(ocr_llm, path)
            masked = mask_sensitive(text)
            receipt = extract_receipt(extractor, masked)
            text_sha = hashlib.sha256(" ".join(masked.split()).encode()).hexdigest()   # same receipt photographed twice: different bytes, same OCR text
            violations = check_receipt(receipt, claim, sha, ledger, rules, ungrounded_fields(receipt, masked), text_sha)
            status = verdict(violations)
            if status != "rejected":
                ledger.hashes.update((sha, text_sha))
                ledger.keys.add((receipt.merchant, receipt.date, receipt.total))
            tokens = prepare_image(path).est_tokens * calls
            out.append({"claim_id": claim["claim_id"], "employee": claim["employee"], "status": status, "receipt": receipt.model_dump(),
                        "violations": [vars(x) for x in violations], "rotation": rotation, "ocr_calls": calls,
                        "est_cost_usd": ocr_cost_usd(tokens, 250 * calls)})
        return {"processed": out}

    def review(state: State) -> dict:
        flagged = [p for p in state["processed"] if p["status"] == "needs_review"]
        if not flagged:
            return {"decisions": {}}
        answer = interrupt({"type": "expense_review", "items": [
            {"claim_id": p["claim_id"], "employee": p["employee"], "merchant": p["receipt"]["merchant"], "date": p["receipt"]["date"],
             "total": p["receipt"]["total"], "violations": [f"{v['code']}: {v['message']}" for v in p["violations"]]} for p in flagged]})
        return {"decisions": answer}

    def finalize(state: State) -> dict:
        rows, approved = [], 0
        for p in state["processed"]:
            status, note = p["status"], ""
            if status == "needs_review":
                d = state["decisions"].get(p["claim_id"]) or {"approve": False, "reason": "승인자 결정 없음 → 반려"}
                status, note = ("approved_by_human" if d.get("approve") else "rejected_by_human"), d.get("reason", "")
            if status in ("auto_approved", "approved_by_human"):
                approved += p["receipt"]["total"]
            rows.append({"claim_id": p["claim_id"], "employee": p["employee"], "merchant": p["receipt"]["merchant"],
                         "total": p["receipt"]["total"], "status": status, "note": note, "codes": [v["code"] for v in p["violations"]]})
        cost = sum(p["est_cost_usd"] for p in state["processed"])
        return {"report": {"rows": rows, "approved_total": approved, "ocr_calls": sum(p["ocr_calls"] for p in state["processed"]), "est_ocr_cost_usd": round(cost, 6)}}

    g = StateGraph(State)
    g.add_node("process", process)
    g.add_node("review", review)
    g.add_node("finalize", finalize)
    g.add_edge(START, "process")
    g.add_edge("process", "review")
    g.add_edge("review", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)
