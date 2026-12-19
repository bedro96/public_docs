from __future__ import annotations

import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from ch12_helpers import FlakyDashScope, ai, load, patch_usage
from qwenlab.fakes import ScriptedChatModel
from qwenlab.models import get_chat_model

usage = load("01_usage_tracker")
report = load("02_cost_report")
diet = load("03_prompt_diet")
router = load("04_model_router")


def test_usd_uses_the_tier_chosen_by_input_tokens():
    small = usage.usd("qwen3.7-plus", 1000, 1000)
    big = usage.usd("qwen3.7-plus", 300_000, 1000)
    rows = usage.PRICES["models"]["qwen3.7-plus"]["tiers"]
    assert small == pytest.approx((1000 * rows[0]["in"] + 1000 * rows[0]["out"]) / 1e6)
    assert big == pytest.approx((300_000 * rows[1]["in"] + 1000 * rows[1]["out"]) / 1e6)


def test_usd_cache_discount_only_for_models_with_a_confirmed_ratio():
    plain = usage.usd("qwen3.7-plus", 5000, 100)
    cached = usage.usd("qwen3.7-plus", 5000, 100, cached_tokens=4000)
    assert cached < plain
    # qwen3.8-flash has an unconfirmed cache ratio: priced without a discount (upper bound)
    assert usage.usd("qwen3.8-flash", 5000, 100, cached_tokens=4000) == usage.usd("qwen3.8-flash", 5000, 100)


def test_unknown_model_is_priced_high_not_free():
    assert usage.usd("qwen-future", 1000, 1000) >= usage.usd("qwen3.8-flash", 1000, 1000)


def test_tracker_records_per_node_and_model_and_stops_a_runaway_loop(tmp_path):
    llm = ScriptedChatModel(responses=[ai("계속", 1000, 500)], repeat_last=True)
    tracker = usage.UsageTracker(budget_usd=0.002, ledger=tmp_path / "ledger.jsonl", default_max_tokens=100)
    graph = usage.build_loop_graph(llm)
    with pytest.raises(usage.BudgetExceeded) as err:
        graph.invoke({"messages": [HumanMessage("x")]}, config={"callbacks": [tracker], "recursion_limit": 100})
    assert tracker.spent <= 0.002 < err.value.spent + err.value.requested, "refused BEFORE the call that would not have fit, so the cap holds"
    assert 2 <= len(tracker.records) <= 10, "stops after a handful of calls, not at the recursion limit"
    assert set(tracker.by("node")) == {"think"}
    assert set(tracker.by("model")) == {"qwen3.8-flash"}
    lines = (tmp_path / "ledger.jsonl").read_text("utf-8").splitlines()
    assert len(lines) == len(tracker.records) and json.loads(lines[0])["output_tokens"] == 500


def test_loop_ends_normally_when_the_model_stops():
    llm = ScriptedChatModel(responses=[ai("계속", 10, 5), ai("DONE", 10, 5)])
    tracker = usage.UsageTracker(budget_usd=1.0)
    out = usage.build_loop_graph(llm).invoke({"messages": [HumanMessage("x")]}, config={"callbacks": [tracker]})
    assert out["messages"][-1].content == "DONE" and len(tracker.records) == 2


def test_tracker_reads_reasoning_and_cached_tokens_over_the_wire():
    fake = FlakyDashScope([patch_usage(prompt_tokens=3000, completion_tokens=900, completion_tokens_details={"reasoning_tokens": 700},
                                       prompt_tokens_details={"cached_tokens": 2048})])
    http, _ = fake.clients()
    llm = get_chat_model("chat", http_client=http, max_retries=0)
    tracker = usage.UsageTracker()
    llm.invoke("안녕", config={"callbacks": [tracker]})
    rec = tracker.records[0]
    assert (rec.model, rec.input_tokens, rec.output_tokens, rec.reasoning_tokens, rec.cached_tokens) == ("qwen3.7-plus", 3000, 900, 700, 2048)
    assert rec.usd == pytest.approx(usage.usd("qwen3.7-plus", 3000, 900, 2048))


def test_failed_call_is_not_recorded_and_open_run_is_cleaned():
    fake = FlakyDashScope([500])
    http, _ = fake.clients()
    llm = get_chat_model("cheap", http_client=http, max_retries=0)
    tracker = usage.UsageTracker()
    with pytest.raises(Exception):
        llm.invoke("안녕", config={"callbacks": [tracker]})
    assert tracker.records == [] and tracker._open == {}


def test_report_aggregates_by_day_and_month():
    from pathlib import Path
    ledger = report.load_ledger(Path(__file__).resolve().parents[1] / "data/ch12/ledger_sample.jsonl")
    days = report.aggregate(ledger, "day")
    assert list(days) == ["2026-12-17", "2026-12-18", "2026-12-19"]
    assert days["2026-12-18"]["qwen4-max"]["calls"] == 1
    month = report.aggregate(ledger, "month")
    assert list(month) == ["2026-12"]
    assert sum(m["usd"] for m in month["2026-12"].values()) == pytest.approx(sum(r["usd"] for r in ledger))
    assert "합계" in report.format_report(days)
    assert report.month_forecast({"a": 1.0, "b": 3.0}, 30) == 60.0


def test_cache_and_batch_arithmetic_documented_ratios_only():
    plans = report.plan_costs("qwen3.7-plus", prefix=4000, variable=200, output=300, calls=1000)
    assert plans["explicit"] < plans["implicit"] < plans["plain"]
    assert plans["batch"] == pytest.approx(plans["plain"] * 0.5)
    assert plans["best_single"] == min(plans["explicit"], plans["implicit"], plans["batch"])  # they do not stack
    # re-creating the explicit cache on every call (idle > 5 min) is worse than not caching
    churn = report.plan_costs("qwen3.7-plus", prefix=4000, variable=200, output=300, calls=1000, creations=1000)
    assert churn["explicit"] > churn["plain"]
    with pytest.raises(ValueError):
        report.plan_costs("qwen3.8-flash", 4000, 200, 300, 10)


def test_prompt_diet_dedupe_and_estimates():
    from pathlib import Path
    bloated = (Path(__file__).resolve().parents[1] / "data/ch12/bloated_prompt.txt").read_text("utf-8")
    slim = diet.dedupe_lines(bloated)
    assert diet.estimate_tokens(slim) < diet.estimate_tokens(bloated) * 0.6
    assert slim.count("반드시 제공된 문서(context)에 있는 내용만 근거로 답합니다.") == 1
    assert "[예시]" in slim and "[말투]" in slim, "sections survive the dedupe"
    assert diet.dedupe_lines(slim) == slim, "idempotent"


def test_trim_history_keeps_system_and_newest_and_never_orphans_a_tool_message():
    history = [SystemMessage("규칙"), HumanMessage("가" * 200), AIMessage("", tool_calls=[{"name": "t", "args": {}, "id": "1", "type": "tool_call"}]),
               ToolMessage("결과", tool_call_id="1"), AIMessage("나" * 50), HumanMessage("다" * 40)]
    out = diet.trim_history(history, max_tokens=80)
    assert out[0].content == "규칙" and out[-1].content == "다" * 40
    assert not isinstance(out[1], ToolMessage)
    assert diet.trim_history(history, max_tokens=10_000) == history


def test_truncate_tool_output_marks_the_gap():
    text = "x" * 5000
    out = diet.truncate_tool_output(text, 300)
    assert len(out) < 400 and "생략" in out and diet.truncate_tool_output("짧음", 300) == "짧음"


def test_router_rules_and_cascade():
    assert router.route("반품 기간이 며칠인가요?") == "cheap"
    assert router.route("반품 기간이 며칠인가요?", needs_tools=True) == "balanced"
    assert router.route("배송 정책을 단계별로 비교 분석해 주세요.") == "strong"
    answers = {"cheap": "확인되지 않습니다", "balanced": "수령 후 7일 이내입니다", "strong": "x"}
    res = router.cascade("반품?", lambda role, q: answers[role], router.default_accept)
    assert res.tried == ["cheap", "balanced"] and res.role == "balanced"
    res = router.cascade("반품?", lambda role, q: "모르겠습니다", router.default_accept)
    assert res.tried == ["cheap", "balanced", "strong"], "last tier's answer is returned even if rejected"
