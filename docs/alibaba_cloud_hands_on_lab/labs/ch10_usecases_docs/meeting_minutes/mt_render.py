"""Case 3 · two plain renderings of the checked minutes. No calendar format on purpose (see the chapter)."""
from __future__ import annotations

from datetime import date

from mt_resolve import kdate


def _due(item: dict) -> str:
    return kdate(date.fromisoformat(item["due"])) if item["due"] else f"미확인({item['due_phrase'] or '언급 없음'})"


def _owner(item: dict) -> str:
    if item["owner"]:
        return item["owner"]
    hint = f" — 후보: {', '.join(item['owner_candidates'])}" if item["owner_candidates"] else ""
    return f"미확인({item['owner_mention'] or '언급 없음'}{hint})"


def to_markdown(meeting: dict, minutes: dict, issues: list[str]) -> str:
    attendees = ", ".join(f"{a['name']} {a['title']}" for a in meeting["attendees"])
    out = [f"# {meeting['title']} ({meeting['date']})", "", f"**참석자**: {attendees}", "", "## 요약", minutes["summary"], "", "## 결정 사항"]
    out += [f"- {d}" for d in minutes["decisions"]] or ["- (없음)"]
    out += ["", "## 액션 아이템", "", "| 담당 | 할 일 | 기한 |", "|---|---|---|"]
    out += [f"| {_owner(i)} | {i['task']} | {_due(i)} |" for i in minutes["action_items"]]
    out += ["", "## 미결 질문"] + ([f"- {q}" for q in minutes["open_questions"]] or ["- (없음)"])
    out += ["", "## 리스크"] + ([f"- {r}" for r in minutes["risks"]] or ["- (없음)"])
    out += ["", "## 검수 메모"] + ([f"- {m}" for m in issues] or ["- 자동 점검 통과"])
    return "\n".join(out) + "\n"


def to_plain(minutes: dict) -> str:
    return "\n".join(f"- [ ] {_owner(i)} · {_due(i)} · {i['task']}" for i in minutes["action_items"]) + "\n"
