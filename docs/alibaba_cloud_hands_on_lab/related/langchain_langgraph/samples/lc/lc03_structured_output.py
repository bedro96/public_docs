"""lc03 - Structured output with GPT-6 Astra: with_structured_output and create_agent(response_format=...).

Purpose : typed results from a model, the 2 native mechanisms (json_schema / function_calling), the agent-level
          strategies (ProviderStrategy / ToolStrategy), validation-error retry, and what a failure looks like.
Run     : cd samples && . .venv/bin/activate && az login
          export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
          python lc/lc03_structured_output.py
Expected: A) 3 methods -> Ticket objects (json_mode fails)  B) agent strategies -> structured_response
          C) ProviderStrategy raises on a failed validator, ToolStrategy retries  D) refusal handling pattern.
Status  : Live-tested (Entra ID, eus2, 2026-11-25).  D) refusal try/except = Signature-only (cannot be triggered on demand).
"""

import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import astra  # noqa: E402

from langchain.agents import create_agent  # noqa: E402
from langchain.agents.structured_output import (  # noqa: E402
    ProviderStrategy,
    StructuredOutputValidationError,
    ToolStrategy,
)
from langchain_core.exceptions import ModelRefusalError  # noqa: E402

TEXT = "Hi, I was charged twice for my March invoice and now I can't log in to download it. Please help!"


class Ticket(BaseModel):
    """Support ticket extracted from a customer message."""

    category: Literal["billing", "technical", "account", "other"] = Field(description="Primary topic")
    priority: Literal["low", "medium", "high"]
    summary: str = Field(description="One-line summary, max 15 words")


class Reply(BaseModel):
    """Short reply; the validator is NOT visible to the model, so it can fail on the first try."""

    text: str

    @field_validator("text")
    @classmethod
    def must_sign(cls, v: str) -> str:
        if not v.rstrip().endswith("- Support Bot"):
            raise ValueError("reply must end with the signature '- Support Bot'")
        return v


def main() -> None:
    llm = astra(reasoning={"effort": "low"})

    print("== A) with_structured_output(method=...)")
    for method in ("json_schema", "function_calling", "json_mode"):  # json_schema = default for OpenAI models
        try:
            out = llm.with_structured_output(Ticket, method=method).invoke(TEXT + " (answer as JSON)")
            print(f"{method:<17} -> {out!r}")
        except Exception as e:  # json_mode only guarantees *valid JSON*, not your schema
            print(f"{method:<17} -> FAIL {type(e).__name__}: {str(e)[:70]}")
    r = llm.with_structured_output(Ticket, include_raw=True).invoke(TEXT)  # never raises on parse errors
    print("include_raw keys:", sorted(r), "| parsing_error:", r["parsing_error"], "| strict dict schema ->",
          llm.with_structured_output(Ticket.model_json_schema(), strict=True).invoke(TEXT)["category"])

    print("\n== B) create_agent(response_format=...)  -> result['structured_response']")
    for label, fmt in (("Ticket (auto)", Ticket), ("ProviderStrategy", ProviderStrategy(Ticket)),
                       ("ToolStrategy", ToolStrategy(Ticket))):
        out = create_agent(llm, tools=[], response_format=fmt).invoke({"messages": TEXT})
        print(f"{label:<17} -> {out['structured_response']!r}  msgs={[type(m).__name__ for m in out['messages']]}")

    print("\n== C) validation failure: ProviderStrategy raises, ToolStrategy feeds the error back and retries")
    ask = {"messages": "Reply politely to: 'Where is my refund?' in one sentence."}
    try:  # AutoStrategy picks ProviderStrategy for models whose profile says structured_output=True (Astra)
        create_agent(llm, tools=[], response_format=ProviderStrategy(Reply)).invoke(ask)
    except StructuredOutputValidationError as e:
        print("ProviderStrategy ->", type(e).__name__, "(no retry: use ToolStrategy when validators can fail)")
    out = create_agent(llm, tools=[], response_format=ToolStrategy(Reply)).invoke(ask)  # handle_errors=True default
    for m in out["messages"][1:]:
        print(f"  {type(m).__name__:<12}", (m.text or str(m.tool_calls))[:100])
    print("  final:", out["structured_response"])

    print("\n== D) refusal handling (Signature-only)")
    try:
        llm.with_structured_output(Ticket).invoke(TEXT)
    except ModelRefusalError as e:  # langchain-openai raises OpenAIRefusalError (subclass) on refusal / content_filter
        print("model refused:", e)  # or add langchain.agents.middleware.ModelRefusalMiddleware to an agent
    else:
        print("no refusal for this input (expected); catch ModelRefusalError around the call in production")


if __name__ == "__main__":
    main()
