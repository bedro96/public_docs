"""Case 3 · schemas. The model writes `owner_mention` and `due_phrase` exactly as spoken; code resolves them to a person and a date."""
from __future__ import annotations

import operator
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field


class ActionCandidate(BaseModel):
    """회의에서 합의된 해야 할 일 하나."""

    task: str = Field(description="해야 할 일 (한 문장)")
    owner_mention: str | None = Field(description="담당자를 말한 그대로 ('김 과장님', '서연 과장'). 담당자를 알 수 없으면 null")
    due_phrase: str | None = Field(description="기한을 말한 그대로 ('내일까지', '다음 주 월요일'). 날짜를 계산하지 말 것. 없으면 null")
    quote: str = Field(description="근거가 되는 발언 원문을 그대로 복사")


class SegmentNotes(BaseModel):
    """회의 한 구간의 메모. 이 구간에 없는 내용은 비워 둔다."""

    summary: str = Field(description="구간 요약 2~3문장")
    decisions: list[str] = Field(description="이 구간에서 확정된 결정")
    action_candidates: list[ActionCandidate]
    open_questions: list[str] = Field(description="결론이 나지 않은 질문")
    risks: list[str]


class MinutesDraft(BaseModel):
    """전체 회의록 초안 (구간 메모를 합치고 중복을 제거한 것)."""

    summary: str = Field(description="전체 요약 3~5문장")
    decisions: list[str]
    action_items: list[ActionCandidate]
    open_questions: list[str]
    risks: list[str]


class ActionItem(BaseModel):
    """코드가 담당자와 기한을 확정한 액션아이템."""

    task: str
    owner: str | None                       # '박민수 부장' or None
    owner_status: Literal["확인", "미확인"]
    owner_candidates: list[str] = []        # filled when the mention was ambiguous
    owner_mention: str | None = None
    due: str | None                         # ISO date or None
    due_status: Literal["확인", "미확인"]
    due_phrase: str | None = None
    quote: str


class MtState(TypedDict, total=False):
    meeting: dict
    transcript: str
    segments: list[str]
    notes: Annotated[list[dict], operator.add]      # each parallel worker appends; the reducer concatenates
    draft: dict
    minutes: dict
    issues: list[str]
    markdown: str
    plain: str
