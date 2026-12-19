"""Case 3 · deterministic resolution of who and when. 'Unknown' is a valid answer; guessing is not."""
from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

TITLES = ("사원", "주임", "대리", "과장", "차장", "부장", "팀장", "파트장", "이사", "상무", "전무", "사장", "대표")
WEEKDAYS = {"월": 0, "화": 1, "수": 2, "목": 3, "금": 4, "토": 5, "일": 6}
WEEKDAY_KO = "월화수목금토일"


def resolve_owner(mention: str | None, attendees: list[dict]) -> dict:
    """Returns {owner, status, candidates}. Several people match ('김 과장님' with two 김 과장) or nobody matches
    ('정 이사님' is not in the room) -> status '미확인' and the candidates are listed for a human."""
    unknown = {"owner": None, "status": "미확인", "candidates": []}
    if not mention:
        return unknown
    text = re.sub(r"(님|씨)$", "", re.sub(r"\s+", " ", mention).strip()).strip()
    label = lambda a: f"{a['name']} {a['title']}"  # noqa: E731
    hits = [a for a in attendees if a["name"] in text.replace(" ", "")]                          # full name
    if not hits:
        m = re.fullmatch(rf"([가-힣])\s?({'|'.join(TITLES)})", text)                                 # surname + title
        if m:
            hits = [a for a in attendees if a["name"][0] == m[1] and a["title"] == m[2]]
        else:
            m = re.fullmatch(rf"([가-힣]{{2}})(?:\s?({'|'.join(TITLES)}))?", text)                     # given name (+ title)
            if m:
                hits = [a for a in attendees if a["name"][1:] == m[1] and (not m[2] or a["title"] == m[2])]
    if len(hits) == 1:
        return {"owner": label(hits[0]), "status": "확인", "candidates": []}
    return {**unknown, "candidates": [label(a) for a in hits]}


def resolve_due(phrase: str | None, meeting: date) -> date | None:
    """Korean relative dates -> a calendar date. Weeks start on Monday. Returns None for anything it does not understand."""
    if not phrase:
        return None
    s = re.sub(r"\s+", "", phrase)
    s = re.sub(r"(까지|이내|안으로|중으로|중)$", "", s)
    monday = meeting - timedelta(days=meeting.weekday())
    fixed = {"오늘": 0, "내일": 1, "모레": 2, "글피": 3}
    if s in fixed:
        return meeting + timedelta(days=fixed[s])
    if m := re.fullmatch(r"(\d+)(일|주)(?:뒤|후)", s):
        return meeting + timedelta(days=int(m[1]) * (7 if m[2] == "주" else 1))
    if m := re.fullmatch(r"(이번|다음|다다음)주(?:([월화수목금토일])요일)?", s):
        offset = {"이번": 0, "다음": 7, "다다음": 14}[m[1]]
        return monday + timedelta(days=offset + (WEEKDAYS[m[2]] if m[2] else 4))      # 'by next week' = that Friday
    if m := re.fullmatch(r"([월화수목금토일])요일", s):                                       # the coming weekday
        return meeting + timedelta(days=(WEEKDAYS[m[1]] - meeting.weekday() - 1) % 7 + 1)
    if m := re.fullmatch(r"(이번|다음)(?:달|월)(?:말|말일)", s) or re.fullmatch(r"(월말)", s):
        shift = 1 if m[1] == "다음" else 0
        month0 = meeting.month - 1 + shift
        year, month = meeting.year + month0 // 12, month0 % 12 + 1
        return date(year, month, calendar.monthrange(year, month)[1])
    if s == "연말":
        return date(meeting.year, 12, 31)
    if m := re.fullmatch(r"(?:(\d{4})년)?(\d{1,2})월(\d{1,2})일", s):
        try:
            found = date(int(m[1] or meeting.year), int(m[2]), int(m[3]))
            if not m[1] and found < meeting:        # '1월 15일' said in December means next January
                found = found.replace(year=found.year + 1)
            return found
        except ValueError:
            return None
    return None


def kdate(d: date) -> str:
    return f"{d.month}/{d.day}({WEEKDAY_KO[d.weekday()]})"
