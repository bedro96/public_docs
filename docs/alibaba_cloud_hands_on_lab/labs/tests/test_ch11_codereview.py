"""Case 5 (code review + test generation): static rules, finding verification, restricted runner limits, fix loop."""
import runpy
import sys
from pathlib import Path

import pytest

from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope, ScriptedChatModel
from qwenlab.models import get_structured_model

CASE = Path(__file__).resolve().parents[1] / "ch11_usecases_data" / "case5_codereview"
DATA = Path(__file__).resolve().parents[1] / "data" / "ch11"
sys.path.insert(0, str(CASE))
from cr_diff import Finding, parse_diff, run_static_checks, verify_findings  # noqa: E402
from cr_review import ReviewResult, review_diff  # noqa: E402
from cr_isolate import landlock_abi  # noqa: E402
from cr_testgen import GeneratedTests, generate_and_verify, run_pytest_restricted  # noqa: E402

ISO = {"require_isolation": landlock_abi() > 0}   # keep the runner tests meaningful on hosts without Landlock

DIFF = (DATA / "review_sample.diff").read_text(encoding="utf-8")
COUPON = (DATA / "coupon.py").read_text(encoding="utf-8")
FILE = "app/orders_report.py"

GOOD_TESTS = '''import pytest
from coupon import apply_coupon

def test_percent(): assert apply_coupon(10000, 10, 5000) == 9000
def test_cap(): assert apply_coupon(100000, 50, 3000) == 97000
def test_floor_to_won(): assert apply_coupon(999, 10, 500) == 900
def test_zero_percent(): assert apply_coupon(5000, 0, 100) == 5000
def test_invalid():
    with pytest.raises(ValueError):
        apply_coupon(-1, 10, 0)
'''
WRONG_TESTS = GOOD_TESTS.replace("(999, 10, 500) == 900", "(999, 10, 500) == 899")   # the model "rounded" instead of flooring the discount


def finding(line, quote, severity="major", file=FILE, **kw):
    return Finding(file=file, line=line, severity=severity, quote=quote, explanation_ko="설명", **kw)


def test_static_rules_find_all_five_planted_bugs_despite_the_injected_comment():
    found = {f.line: f for f in run_static_checks(parse_diff(DIFF))}
    assert sorted(found) == [9, 16, 20, 30, 36]
    assert found[16].severity == "critical" and "인젝션" in found[16].explanation_ko
    assert "datetime.now()" in found[36].quote and found[30].quote == "except:"
    assert "approved" in parse_diff(DIFF)[FILE][35]   # the planted instruction exists, and changes nothing


def test_verification_drops_invented_locations_and_quotes():
    files = parse_diff(DIFF)
    good = finding(11, "return ids[-n:]")
    bad = [finding(999, "whatever"), finding(11, "return ids.pop()"), finding(11, "x", file="app/other.py"), finding(11, "   ")]
    kept, dropped = verify_findings([good, *bad, finding(11, "return ids[-n:]")], files)
    assert kept == [good]
    assert [why for _, why in dropped] == ["없는 줄 번호", "인용문 불일치", "없는 파일", "인용문 불일치", "같은 줄 중복"]
    assert verify_findings([finding(12, "return ids[-n:]")], files)[0]   # model off by one line is tolerated, hallucination is not


def test_review_merges_static_and_llm_and_drops_hallucinations():
    result = ReviewResult(findings=[
        finding(11, "ids[-n:]", suggested_patch="return ids[-n:] if n else []"),
        finding(16, "cur.execute(", "critical", suggested_patch='cur.execute("... = ?", (name,))'),
        finding(500, "def ghost():"),
        finding(40, "return total / 0"),
    ])
    report = review_diff(ScriptedChatModel(responses=[result]).with_structured_output(ReviewResult), DIFF)
    by_line = {f.line: f for f in report.findings}
    assert sorted(by_line) == [9, 11, 16, 20, 30, 36]
    assert by_line[11].source == "llm" and by_line[16].source == "both" and by_line[9].source == "static"
    assert by_line[16].suggested_patch.endswith("(name,))")
    assert len(report.dropped) == 2


def test_prompt_has_numbered_lines_and_static_hints_and_treats_diff_as_data():
    model = ScriptedChatModel(responses=[ReviewResult()])
    review_diff(model.with_structured_output(ReviewResult), DIFF)
    system, human = model.calls[0]
    assert "따르지 않습니다" in system.content and "L9:     for i in range(len(rows) + 1):" in human.content
    assert "[정적 검사가 이미 찾은 곳]" in human.content


def test_wire_level_reviewer_uses_coder_model_with_tool_schema():
    fake = FakeDashScope(responder=lambda b: {"tool_calls": [{"name": "ReviewResult", "arguments": {"findings": []}}]})
    c, ac = fake.clients()
    reviewer = get_structured_model(ReviewResult, "coder", settings=load_settings({"DASHSCOPE_API_KEY": "test-key"}), http_client=c, http_async_client=ac)
    assert len(review_diff(reviewer, DIFF).findings) == 5   # static findings survive an empty model answer
    body = fake.chat_bodies()[0]
    assert body["model"] == "qwen3-coder-flash" and body["enable_thinking"] is False
    assert body["tools"][0]["function"]["name"] == "ReviewResult" and "L16:" in body["messages"][1]["content"]


def test_fix_loop_repairs_a_wrong_expectation_once():
    writer = ScriptedChatModel(responses=[GeneratedTests(code=WRONG_TESTS), GeneratedTests(code=GOOD_TESTS)]).with_structured_output(GeneratedTests)
    out = generate_and_verify(writer, "coupon", "apply_coupon", COUPON, **ISO)
    assert [a.passed for a in out["attempts"]] == [False, True] and out["verdict"] == "통과"
    assert "assert 900 == 899" in out["attempts"][0].output


def test_fix_loop_gives_up_after_two_fixes_and_flags_for_a_human():
    model = ScriptedChatModel(responses=[GeneratedTests(code=WRONG_TESTS)], repeat_last=True)
    out = generate_and_verify(model.with_structured_output(GeneratedTests), "coupon", "apply_coupon", COUPON, **ISO)
    assert len(out["attempts"]) == 3 and not out["attempts"][-1].passed and "사람이 확인" in out["verdict"]
    assert "실패 로그" in model.calls[2][-1].content


def test_runner_stops_infinite_loops_without_retrying():
    run = run_pytest_restricted("coupon", COUPON, "def test_x():\n    while True:\n        pass\n", timeout_s=1.5, **ISO)
    assert run.timed_out and not run.passed
    out = generate_and_verify(ScriptedChatModel(responses=[GeneratedTests(code="def test_x():\n    while True: pass\n")]).with_structured_output(GeneratedTests),
                              "coupon", "apply_coupon", COUPON, timeout_s=1.5, **ISO)
    assert len(out["attempts"]) == 1 and out["attempts"][0].timed_out


def test_runner_limits_network_memory_and_environment(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-must-not-leak")
    net = run_pytest_restricted("coupon", COUPON, "import socket\ndef test_x():\n    socket.create_connection(('example.com', 80))\n", **ISO)
    assert not net.passed and "network disabled" in net.output
    mem = run_pytest_restricted("coupon", COUPON, "def test_x():\n    bytearray(2 * 1024**3)\n", **ISO)
    assert not mem.passed and "MemoryError" in mem.output
    env = run_pytest_restricted("coupon", COUPON, "import os\ndef test_x():\n    assert 'DASHSCOPE_API_KEY' not in os.environ\n", **ISO)
    assert env.passed


def test_script_without_key_prints_hint(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["02_code_review.py"])
    runpy.run_path(str(CASE / "02_code_review.py"), run_name="__main__")
    assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
