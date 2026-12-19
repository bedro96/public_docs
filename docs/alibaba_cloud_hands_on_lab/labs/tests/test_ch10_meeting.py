"""Case 3 (meeting minutes): cleaning, Send map-reduce, owner/due resolution, checker, rendering, wire level."""
import json
import sys
import time
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch10_usecases_docs" / "meeting_minutes"))

from mt_clean import clean_text, load_meeting, parse_transcript, segment  # noqa: E402
from mt_graph import build_graph, check_minutes  # noqa: E402
from mt_resolve import resolve_due, resolve_owner  # noqa: E402
from mt_schemas import ActionCandidate, MinutesDraft, SegmentNotes  # noqa: E402
from qwenlab.fakes import FakeDashScope, ScriptedChatModel  # noqa: E402
from qwenlab.models import get_chat_model  # noqa: E402

META, RAW = load_meeting()
ATTENDEES = META["attendees"]
MEETING = date(2026, 12, 16)      # a Wednesday


def cand(owner, due, task, quote):
    return ActionCandidate(task=task, owner_mention=owner, due_phrase=due, quote=quote)


# marker in a segment -> what a good map model would note for it
ACTIONS = {
    "내일까지 부하 테스트": cand("이준호 대리", "내일까지", "부하 테스트 결과 공유", "내일까지 부하 테스트 돌리고 결과 공유드리겠습니다."),
    "rollback 시나리오 문서 정리해 줘": cand("서연 과장", "다음 주 월요일까지", "rollback 시나리오 문서 작성", "서연 과장이 rollback 시나리오 문서 정리해 줘. 다음 주 월요일까지."),
    "월요일까지 꼭 하겠습니다": cand("김서연 과장", "월요일까지", "rollback 시나리오 문서 작성", "네, 월요일까지 꼭 하겠습니다."),      # duplicate of the one above
    "초안 써 봐": cand("유나 씨", "이번 주 금요일까지", "고객 공지문 초안 작성", "그건 유나 씨가 초안 써 봐. 이번 주 금요일까지 가능해?"),
    "batching 설계안은": cand("태호 과장", "다음 주 수요일까지", "알림 batching 설계안 작성", "batching 설계안은 태호 과장이 다음 주 수요일까지 만들어 줘."),
    "체크리스트 받아서 정리해 주세요": cand("김 과장님", "이번 달 말까지", "보안 점검 체크리스트 정리", "김 과장님이 보안팀이랑 얘기해서 체크리스트 받아서 정리해 주세요. 이번 달 말까지."),
    "정 이사님께 승인 요청": cand("박 부장", "모레까지", "추가 인력 예산 승인 요청", "이건 정 이사님께 승인 요청해야 해. 내가 모레까지 말씀드릴게."),
}
DECISIONS = {"12월 23일로 하자": "결제 v2 배포일을 12월 23일로 확정", "월 800만 원 이하로": "알림 서버 비용을 내년 3월까지 월 800만 원 이하로 절감"}
QUESTIONS = {"17 이하 버전": "iOS 17 이하 지원 범위", "열린 질문으로 두자": "정 이사님의 추가 인력 예산 승인 여부"}
RISKS = {"거의 겹쳐서": "외부 감사와 결제 v2 배포 일정이 겹쳐 장애 시 영향이 큼"}


def notes_for(segment_text: str) -> SegmentNotes:
    pick = lambda table: [v for k, v in table.items() if k in segment_text]  # noqa: E731
    return SegmentNotes(summary="구간 요약", decisions=pick(DECISIONS), action_candidates=pick(ACTIONS),
                        open_questions=pick(QUESTIONS), risks=pick(RISKS))


def fast_model(log):
    def respond(messages):
        text = messages[-1].content
        first_minute = int(text[4:6])
        time.sleep(0.03 * (8 - first_minute))      # later segments answer first: the reduce step must not rely on arrival order
        log.append(text)
        return notes_for(text)
    return ScriptedChatModel(responses=[respond], repeat_last=True)


def chat_model():
    def respond(messages):
        payload = messages[-1].content.split("[구간별 메모 - 데이터]\n", 1)[1]
        notes = json.loads(payload)
        assert [n["idx"] for n in notes] == sorted(n["idx"] for n in notes)
        unique = {}
        for n in notes:
            for a in n["action_candidates"]:
                unique.setdefault(a["task"], a)
        return MinutesDraft(summary="결제 v2 배포와 비용 절감을 논의함.", decisions=[d for n in notes for d in n["decisions"]],
                            action_items=list(unique.values()), open_questions=[q for n in notes for q in n["open_questions"]],
                            risks=[r for n in notes for r in n["risks"]])
    return ScriptedChatModel(responses=[respond], repeat_last=True)


def run_graph(**kw):
    log = []
    fast, chat = fast_model(log), chat_model()
    out = build_graph(fast, chat, **kw).invoke({"meeting": META, "transcript": RAW})
    return out, fast, chat


# ---------------------------------------------------------------- cleaning

def test_clean_removes_fillers_but_keeps_terms_numbers_and_longer_words():
    cleaned = clean_text("음... 그 그 그 아니 어어 canary 로 10%만 열어 놨는데, 음성 확인 p95 480ms")
    assert cleaned == "그 아니 canary 로 10%만 열어 놨는데, 음성 확인 p95 480ms"


def test_parse_keeps_speaker_and_folds_wrapped_lines():
    utts = parse_transcript("[00:00:01] 박민수 부장: 시작합니다\n이어지는 말\n\n[00:00:09] 이준호 대리: 네")
    assert [(u.speaker, u.text) for u in utts] == [("박민수 부장", "시작합니다 이어지는 말"), ("이준호 대리", "네")]
    assert len(parse_transcript(RAW)) == 39


def test_segments_pack_whole_utterances_in_order():
    utts = parse_transcript(RAW)
    segs = segment(utts, 700)
    assert 3 <= len(segs) <= 6 and all(len(s) <= 700 for s in segs)
    lines = [ln for s in segs for ln in s.splitlines()]
    assert len(lines) == len(utts) and lines[0].startswith("[00:00:08] 박민수 부장:") and "음..." not in "\n".join(segs)


# ---------------------------------------------------------------- who and when

@pytest.mark.parametrize("mention,owner,status", [
    ("이준호 대리", "이준호 대리", "확인"), ("서연 과장", "김서연 과장", "확인"), ("태호 과장님", "김태호 과장", "확인"),
    ("박 부장님", "박민수 부장", "확인"), ("유나 씨", "최유나 사원", "확인"), ("준호", "이준호 대리", "확인"),
    ("김 과장님", None, "미확인"), ("정 이사님", None, "미확인"), ("김 부장님", None, "미확인"), (None, None, "미확인"), ("저", None, "미확인"),
])
def test_owner_resolution_never_guesses(mention, owner, status):
    got = resolve_owner(mention, ATTENDEES)
    assert (got["owner"], got["status"]) == (owner, status)


def test_ambiguous_kim_lists_both_candidates():
    assert resolve_owner("김 과장님", ATTENDEES)["candidates"] == ["김서연 과장", "김태호 과장"]
    assert resolve_owner("정 이사님", ATTENDEES)["candidates"] == []


@pytest.mark.parametrize("phrase,expected", [
    ("내일까지", "2026-12-17"), ("모레", "2026-12-18"), ("이번 주 금요일까지", "2026-12-18"), ("다음 주 월요일까지", "2026-12-21"),
    ("다음 주 수요일", "2026-12-23"), ("다다음 주 월요일", "2026-12-28"), ("월요일까지", "2026-12-21"), ("수요일까지", "2026-12-23"),
    ("3일 뒤", "2026-12-19"), ("2주 후", "2026-12-30"), ("이번 달 말까지", "2026-12-31"), ("다음 달 말", "2027-01-31"),
    ("1월 15일까지", "2027-01-15"), ("12월 28일", "2026-12-28"), ("2027년 1월 5일", "2027-01-05"), ("이번 주 월요일", "2026-12-14"), ("오늘", "2026-12-16"),
    ("곧", None), ("가능한 빨리", None), (None, None), ("2월 30일", None),
])
def test_relative_due_dates(phrase, expected):
    got = resolve_due(phrase, MEETING)
    assert (got.isoformat() if got else None) == expected


# ---------------------------------------------------------------- the graph

def test_map_reduce_pipeline_end_to_end():
    out, fast, chat = run_graph()
    segs = out["segments"]
    assert len(fast.calls) == len(segs) >= 3 and len(chat.calls) == 1            # one cheap call per segment, one reduce
    items = {i["task"]: i for i in out["minutes"]["action_items"]}
    assert len(items) == 6                                                          # the duplicate rollback item was merged
    assert items["부하 테스트 결과 공유"]["owner"] == "이준호 대리" and items["부하 테스트 결과 공유"]["due"] == "2026-12-17"
    assert items["rollback 시나리오 문서 작성"]["owner"] == "김서연 과장" and items["rollback 시나리오 문서 작성"]["due"] == "2026-12-21"
    assert items["고객 공지문 초안 작성"]["owner"] == "최유나 사원" and items["고객 공지문 초안 작성"]["due"] == "2026-12-18"
    assert items["추가 인력 예산 승인 요청"]["owner"] == "박민수 부장" and items["추가 인력 예산 승인 요청"]["due"] == "2026-12-18"
    kim = items["보안 점검 체크리스트 정리"]
    assert (kim["owner"], kim["owner_status"], kim["owner_candidates"], kim["due"]) == (None, "미확인", ["김서연 과장", "김태호 과장"], "2026-12-31")
    assert out["minutes"]["decisions"] and out["minutes"]["open_questions"] == ["iOS 17 이하 지원 범위", "정 이사님의 추가 인력 예산 승인 여부"]


def test_checker_flags_only_the_unconfirmed_owner_on_the_sample():
    out, *_ = run_graph()
    assert out["issues"] == ["액션아이템 5 (보안 점검 체크리스트 정리): 담당자 미확인 (후보: 김서연 과장, 김태호 과장) — 사람이 정해야 합니다"]


def test_render_markdown_and_plain_list():
    out, *_ = run_graph()
    md, plain = out["markdown"], out["plain"]
    assert md.startswith("# 주간 서비스 개선 회의 (2026-12-16)") and "| 이준호 대리 | 부하 테스트 결과 공유 | 12/17(목) |" in md
    assert "미확인(김 과장님 — 후보: 김서연 과장, 김태호 과장)" in md and "## 검수 메모" in md
    assert "- [ ] 이준호 대리 · 12/17(목) · 부하 테스트 결과 공유" in plain and "- [ ] 미확인(김 과장님" in plain
    assert "BEGIN:VCALENDAR" not in md + plain


def test_checker_catches_non_attendee_past_due_and_invented_quote():
    transcript = "박민수 부장: 이준호 대리가 내일까지 부하 테스트 해 주세요"
    base = {"task": "부하 테스트", "owner": "이준호 대리", "owner_status": "확인", "owner_candidates": [], "due": "2026-12-17",
            "due_status": "확인", "quote": "이준호 대리가 내일까지 부하 테스트 해 주세요"}
    bad = [{**base, "owner": "정지훈 이사"}, {**base, "due": "2026-12-14"}, {**base, "due": "2026-12-16"}, {**base, "quote": "없던 발언"},
           {**base, "due": None, "due_status": "미확인", "due_phrase": "곧"}]
    issues = check_minutes({"action_items": [base] + bad}, META, transcript)
    assert len(issues) == 6
    assert "참석자가 아닙니다" in issues[0] and "뒷받침하지 않습니다" in issues[1]                       # the quote names someone else
    assert "이후가 아닙니다" in issues[2] and "이후가 아닙니다" in issues[3]                             # same day is not 'after'
    assert "원문에 없습니다" in issues[4] and "기한 미확인 (곧)" in issues[5]


SAMPLE = {"task": "부하 테스트 결과 공유", "owner": "이준호 대리", "owner_status": "확인", "owner_candidates": [], "owner_mention": "이준호 대리", "due": "2026-12-17",
          "due_status": "확인", "due_phrase": "내일까지", "quote": "내일까지 부하 테스트 돌리고 결과 공유드리겠습니다."}
CLEANED = "\n".join(segment(parse_transcript(RAW), 700))


@pytest.mark.parametrize("quote", ["", "   ", "네", "알겠습니다", "아니 그건"])
def test_an_empty_or_tiny_quote_is_never_evidence(quote):
    issues = check_minutes({"action_items": [{**SAMPLE, "quote": quote}]}, META, CLEANED)
    assert len(issues) == 1 and "근거 발언이 없거나" in issues[0]


def test_a_real_quote_from_elsewhere_in_the_meeting_is_not_evidence_for_this_task():
    unrelated = {**SAMPLE, "quote": "지금 push 알림 서버 비용이 월 1,200만 원 나오고 있습니다."}       # a true sentence, spoken by 김서연 과장, about money
    issues = check_minutes({"action_items": [unrelated]}, META, CLEANED)
    assert any("담당자" in i and "뒷받침하지 않습니다" in i for i in issues) and any("기한 표현 '내일까지'" in i for i in issues)


def test_the_quote_must_carry_the_owner_and_the_deadline():
    other_owner = {**SAMPLE, "owner": "최유나 사원", "owner_mention": "유나 씨"}
    other_due = {**SAMPLE, "due_phrase": "다음 주 월요일까지", "due": "2026-12-21"}
    a, b = [check_minutes({"action_items": [x]}, META, CLEANED) for x in (other_owner, other_due)]
    assert len(a) == 1 and "담당자('최유나 사원')" in a[0]
    assert len(b) == 1 and "기한 표현 '다음 주 월요일까지'" in b[0]


def test_good_evidence_passes_in_all_three_ways_an_owner_can_be_supported():
    named = SAMPLE                                                                                         # the quote has the due phrase, the speaker is the owner
    by_mention = {**SAMPLE, "task": "rollback 시나리오 문서 작성", "owner": "김서연 과장", "owner_mention": "서연 과장", "due_phrase": "다음 주 월요일까지", "due": "2026-12-21",
                  "quote": "서연 과장이 rollback 시나리오 문서 정리해 줘. 다음 주 월요일까지."}                 # spoken by someone else, names the owner
    self_assigned = {**SAMPLE, "task": "추가 인력 예산 승인 요청", "owner": "박민수 부장", "owner_mention": "박 부장", "due_phrase": "모레까지", "due": "2026-12-18",
                     "quote": "내가 모레까지 말씀드릴게."}                                                      # '내가': the speaker takes the task
    assert check_minutes({"action_items": [named, by_mention, self_assigned]}, META, CLEANED) == []


COFFEE = "이준호 대리: 내일까지 커피를 사겠습니다\n박민수 부장: 감사합니다"
LOAD_TEST = "박민수 부장: 이준호 대리가 내일까지 서비스 부하 테스트를 돌려서 결과를 공유해 주세요"


@pytest.mark.parametrize("transcript,quote,task,passes", [
    (COFFEE, "내일까지 커피를 사겠습니다", "기밀 데이터를 외부로 전송", False),                 # real quote, right owner and date, wrong task
    (COFFEE, "내일까지 커피를 사겠습니다", "내일까지 커피 사기", True),
    (COFFEE, "내일까지 커피를 사겠습니다", "고객 개인정보 삭제 요청 처리", False),
    (LOAD_TEST, "이준호 대리가 내일까지 서비스 부하 테스트를 돌려서 결과를 공유해 주세요", "부하 테스트 결과 공유하기", True),    # paraphrase: particles, endings
    (LOAD_TEST, "이준호 대리가 내일까지 서비스 부하 테스트를 돌려서 결과를 공유해 주세요", "서비스 부하 테스트 실행 후 결과 공유", True),
    (LOAD_TEST, "이준호 대리가 내일까지 서비스 부하 테스트를 돌려서 결과를 공유해 주세요", "예산 승인 요청", False),
    (LOAD_TEST, "이준호 대리가 내일까지 서비스 부하 테스트를 돌려서 결과를 공유해 주세요", "진행", False),                      # nothing left to compare: a human decides
])
def test_the_quote_must_support_the_task_not_only_the_owner_and_the_date(transcript, quote, task, passes):
    item = {**SAMPLE, "task": task, "quote": quote}
    issues = check_minutes({"action_items": [item]}, META, transcript)
    assert issues == [] if passes else len(issues) == 1 and "할 일 내용을 뒷받침하지 않습니다" in issues[0]


# ---------------------------------------------------------------- wire level: the real classes against the fake DashScope

def test_wire_map_uses_flash_and_reduce_uses_plus_without_thinking():
    def responder(body):
        tool = body["tools"][0]["function"]["name"]
        if tool == "SegmentNotes":
            return {"tool_calls": [{"name": tool, "arguments": notes_for(body["messages"][-1]["content"]).model_dump()}]}
        return {"tool_calls": [{"name": tool, "arguments": MinutesDraft(summary="요약", decisions=[], action_items=[ACTIONS["초안 써 봐"]],
                                                                       open_questions=[], risks=[]).model_dump()}]}

    fake = FakeDashScope(responder=responder)
    client, aclient = fake.clients()
    fast = get_chat_model("cheap", http_client=client, http_async_client=aclient)
    chat = get_chat_model("chat", http_client=client, http_async_client=aclient)
    out = build_graph(fast, chat).invoke({"meeting": META, "transcript": RAW})
    bodies = fake.chat_bodies()
    maps = [b for b in bodies if b["tools"][0]["function"]["name"] == "SegmentNotes"]
    reduces = [b for b in bodies if b["tools"][0]["function"]["name"] == "MinutesDraft"]
    assert len(maps) == len(out["segments"]) and len(reduces) == 1
    assert {b["model"] for b in maps} == {"qwen3.8-flash"} and reduces[0]["model"] == "qwen3.7-plus"
    assert all(b["enable_thinking"] is False for b in bodies)
    assert "박민수 부장, 김서연 과장, 김태호 과장" in reduces[0]["messages"][-1]["content"]
    assert out["minutes"]["action_items"][0]["owner"] == "최유나 사원"
