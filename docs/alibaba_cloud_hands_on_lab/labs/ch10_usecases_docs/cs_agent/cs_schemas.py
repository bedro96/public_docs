"""Case 1 · data shapes. The model may only fill `Intent` and `CsatSummary`; money, identity and approval live in code."""
from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class Intent(BaseModel):
    """고객 문의의 의도와 감정을 분류한다."""

    intent: Literal["faq", "order_status", "refund", "smalltalk", "other"] = Field(
        description="faq=정책·절차 질문, order_status=내 주문 조회, refund=환불·반품 요청, smalltalk=인사·잡담, other=그 외"
    )
    sentiment: Literal["calm", "upset", "angry"] = Field(description="고객의 감정. 욕설·강한 항의는 angry")


class CsatSummary(BaseModel):
    """상담 종료 후 품질 요약 (개인정보 없이)."""

    topic: str = Field(description="상담 주제 한 줄")
    resolved: bool = Field(description="고객의 문의가 이 대화에서 해결되었는가")
    csat_estimate: int = Field(ge=1, le=5, description="고객 만족도 추정 1~5")
    summary: str = Field(description="두세 문장 요약")
    follow_up: str | None = Field(default=None, description="후속 조치가 필요하면 한 줄")


class CsState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]   # masked text only
    lang: str                  # ko | en | ja | zh, detected by code
    intent: str
    sentiment: str
    order_no: str | None       # extracted by regex before masking
    auth: str                  # verdict computed by send(): verified | failed | locked | missing. The phone digits never enter state
    verified_order: str | None
    auth_failures: int
    amount: int                # from the order DB, never from the user or the model
    review_reasons: list[str]
    draft: str | None
    approved: bool | None
    ticket_id: str | None
    reply: str | None
    escalated: bool
    closing: bool
    csat: dict | None
