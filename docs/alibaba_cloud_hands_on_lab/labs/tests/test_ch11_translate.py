"""Case 7 (multilingual CS pipeline): language detection, glossary enforcement, back-translation check, bounded-concurrency batch, cost report."""
import asyncio
import json
import re
import runpy
import sys
import threading
import time
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope, FakeEmbeddings, ScriptedChatModel
from qwenlab.models import get_chat_model, get_embeddings

LABS = Path(__file__).resolve().parents[1]
CASE = LABS / "ch11_usecases_data" / "case7_translate"
sys.path.insert(0, str(CASE))
from tl_batch import PRICES, cost_report, run_batch  # noqa: E402
from tl_glossary import GLOSSARY, check_glossary, detect_language, required_terms  # noqa: E402
from tl_pipeline import build_graph, numbers  # noqa: E402

TICKETS = [json.loads(line) for line in (LABS / "data" / "ch11" / "tickets.jsonl").read_text(encoding="utf-8").splitlines()]
BY_ID = {t["id"]: t for t in TICKETS}
KO = {t["text"]: t["ko"] for t in TICKETS}
G = {g["ko"]: g for g in GLOSSARY}
USAGE = {"translate": (250, 120), "draft": (300, 150), "localize": (350, 160), "back": (260, 150)}   # assumed token counts for the mock


class Mock:
    """Plausible, deterministic stand-ins for the models. Each step recognises itself by the marker in the system prompt."""

    def __init__(self, delay: float = 0.0, fail_text: str | None = None):
        self.drafts: dict[str, str] = {}
        self.lock, self.inflight, self.max_inflight, self.delay, self.fail_text = threading.Lock(), 0, 0, delay, fail_text
        self.chat = ScriptedChatModel(responses=[lambda m: self.answer(m, "chat")], repeat_last=True)
        self.cheap = ScriptedChatModel(responses=[lambda m: self.answer(m, "cheap")], repeat_last=True)

    def answer(self, messages, role: str) -> AIMessage:
        with self.lock:
            self.inflight += 1
            self.max_inflight = max(self.max_inflight, self.inflight)
        try:
            time.sleep(self.delay)
            return self.respond(messages, role)
        finally:
            with self.lock:
                self.inflight -= 1

    def respond(self, messages, role: str) -> AIMessage:
        system, human = messages[0].content, messages[1].content
        retry = len(messages) > 2
        if self.fail_text and self.fail_text in human:
            raise RuntimeError("upstream 500")
        if "[작업: 한국어로 번역]" in system:
            text, step = KO[human], "translate"
            if human == BY_ID["T-0008"]["text"] and not retry:
                text = text.replace("환불금", "반환금")                    # first attempt ignores the glossary
        elif "[작업: 답변 초안]" in system:
            tid = re.search(r"T-\d{4}", system).group()
            terms = [k for k in G if k in human]
            text, step = f"문의해 주셔서 감사합니다. 접수번호 {tid} 로 접수되었으며, {', '.join(terms) or '문의'} 관련 내용은 영업일 기준 1일 이내에 안내드리겠습니다.", "draft"
            self.drafts[tid] = text
        elif "[작업: 현지화:" in system:
            lang, tid = re.search(r"현지화:(\w+)\]", system).group(1), re.search(r"T-\d{4}", human).group()
            wrong = {"T-0016": ("サブスクリプションプラン", "定期プラン"), "T-0023": ("免费试用", "免费体验")}.get(tid)
            terms = [G[k][lang] for k in G if k in human]
            if wrong and not (retry and tid == "T-0016"):                  # T-0016 is fixed by the retry, T-0023 never is
                terms = [wrong[1] if t == wrong[0] else t for t in terms]
            joined = ", ".join(terms) or "inquiry"
            text = {"en": f"Dear customer, thank you for contacting us. Request {tid} has been received. We will reply about the {joined} within 1 business day. Best regards, MoonCloud Support",
                    "ja": f"お問い合わせありがとうございます。受付番号{tid}で承りました。{joined}については営業日1日以内にご案内いたします。",
                    "zh": f"您好,感谢您的咨询。受理编号{tid}已登记。关于{joined},我们将在1个工作日内回复您。"}[lang]
            step = "localize"
        elif "[작업: 역번역]" in system:
            tid = re.search(r"T-\d{4}", human).group()
            text, step = self.drafts[tid], "back"
            if tid == "T-0013":
                text = text.replace("1일", "3일")                           # meaning drift that embeddings barely see
        else:
            raise AssertionError(system[:40])
        i, o = USAGE[step]
        return AIMessage(content=text, usage_metadata={"input_tokens": i, "output_tokens": o, "total_tokens": i + o})


def app_for(mock: Mock):
    return build_graph(mock.chat, mock.cheap, FakeEmbeddings())


def run(app, ticket_id: str) -> dict:
    return asyncio.run(app.ainvoke({"ticket": BY_ID[ticket_id]}))


def test_language_detection_matches_all_30_sample_tickets():
    expected = {range(1, 11): "en", range(11, 19): "ja", range(19, 27): "zh", range(27, 31): "ko"}
    for t in TICKETS:
        n = int(t["id"][2:])
        assert detect_language(t["text"]) == next(v for r, v in expected.items() if n in r), t["id"]
    assert detect_language("MoonCloud Dashboard 에서 API 키가 보이지 않습니다") == "ko"
    assert detect_language("My MoonCloud account (달빛클라우드) is locked, please help me regain access") == "en"
    assert detect_language("12345 ???") == "unknown"


def test_glossary_checker_finds_missing_terms_and_respects_word_boundaries():
    assert required_terms("Please refund the invoice", "en", "ko") == (("refund", "환불"), ("invoice", "청구서"))
    assert required_terms("Prefund the ledger", "en", "ko") == ()
    ok = check_glossary("Please refund the invoice", "청구서를 확인하고 환불해 드리겠습니다.", "en", "ko")
    bad = check_glossary("Please refund the invoice", "청구서를 확인하겠습니다.", "en", "ko")
    assert ok.hit_rate == 1.0 and bad.hit_rate == 0.5 and bad.missing == (("refund", "환불"),)
    assert check_glossary("请退款", "We will issue a Refund.", "zh", "en").missing == ()   # English match is case-insensitive


@pytest.mark.parametrize("text,terms", [
    ("The invoiceable items are listed below", ()),                    # 'invoiceable' is not 'invoice'
    ("Refundable deposits and prefund notes", ()),
    ("Two invoices and one refund.", ("refund", "invoice")),             # plural is still the term
    ("the Invoice's total", ("invoice",)),
    ("Is there a free-trial extension?", ()),                            # a hyphen is not a space: not the term 'free trial'
    ("A free trial, please", ("free trial",)),
])
def test_english_terms_match_whole_words_only(text, terms):
    assert {s for s, _ in required_terms(text, "en", "ko")} == set(terms)


@pytest.mark.parametrize("text,term", [
    ("환불을 요청합니다", "환불"), ("환불해 주세요", "환불"), ("환불금이 아직 없습니다", "환불"), ("지금 서비스 장애인가요?", "서비스 장애"),
    ("구독 요금제를 바꾸고 싶어요", "구독 요금제"), ("API 키가 보이지 않습니다", "API 키"),
])
def test_korean_terms_are_found_with_particles_and_endings(text, term):
    assert term in {s for s, _ in required_terms(text, "ko", "en")}


@pytest.mark.parametrize("text", ["청구서류를 보내 주세요", "비환불 상품입니다", "MyAPI 키가", "12단계 인증"])
def test_korean_terms_glued_into_other_words_do_not_count(text):
    assert required_terms(text, "ko", "en") == ()


def test_a_wrong_near_miss_in_the_translation_no_longer_satisfies_the_glossary():
    assert check_glossary("Please send the invoice", "청구서류를 보내 주세요", "en", "ko").missing == (("invoice", "청구서"),)
    assert check_glossary("请退款", "We will send the refundable amount.", "zh", "en").missing == (("退款", "refund"),)


def test_numbers_ignore_thousands_separators():
    assert numbers("12,000원 접수번호 T-0007 1일") == numbers("12000 원, T-0007, 1일") == {"12000", "0007", "1"}


def test_english_ticket_goes_through_all_five_steps():
    mock = Mock()
    out = run(app_for(mock), "T-0001")
    assert out["lang"] == "en" and "환불" in out["ko_text"] and "T-0001" in out["draft_ko"] and "refund" in out["reply"].lower()
    assert out["status"] == "ok" and out["metrics"]["similarity"] == 1.0 and out["usage"]["chat"]["calls"] == 3 and out["usage"]["cheap"]["calls"] == 1
    system, human = mock.chat.calls[0][0].content, mock.chat.calls[0][1].content
    assert "refund → 환불" in system and "invoice → 청구서" in system and "workspace" not in system   # only the terms present in this ticket
    assert human == BY_ID["T-0001"]["text"] and BY_ID["T-0001"]["text"] not in system                   # customer text is data, never instructions


def test_korean_ticket_skips_translation_and_back_check():
    mock = Mock()
    out = run(app_for(mock), "T-0027")
    assert out["status"] == "ok" and out["reply"] == out["draft_ko"] and out["usage"]["chat"]["calls"] == 1 and "cheap" not in out["usage"]


def test_glossary_violation_triggers_exactly_one_retry_that_repairs_it():
    out = run(app_for(Mock()), "T-0008")
    assert "glossary-retry:in" in out["notes"] and "환불" in out["ko_text"] and out["usage"]["chat"]["calls"] == 4
    ja = run(app_for(Mock()), "T-0016")
    assert "glossary-retry:out" in ja["notes"] and "サブスクリプションプラン" in ja["reply"] and ja["status"] == "ok"


def test_unrepairable_glossary_miss_goes_to_human_review_not_into_an_endless_loop():
    mock = Mock()
    out = run(app_for(mock), "T-0023")
    assert out["status"] == "needs_review" and any("glossary missing" in n and "免费试用" in n for n in out["notes"])
    assert out["usage"]["chat"]["calls"] == 4 and "免费体验" in out["reply"]       # translate, draft, localize + exactly one retry


def test_a_term_lost_on_the_way_in_cannot_finish_ok_even_if_the_reply_looks_fine():
    class Stubborn(Mock):
        def respond(self, messages, role):
            out = super().respond(messages, role)
            if "[작업: 한국어로 번역]" in messages[0].content and messages[1].content == BY_ID["T-0008"]["text"]:
                return AIMessage(content=out.content.replace("환불금", "반환금"), usage_metadata=out.usage_metadata)     # the retry ignores the glossary too
            return out

    out = run(app_for(Stubborn()), "T-0008")
    assert "glossary-retry:in" in out["notes"] and "환불" not in out["ko_text"]
    assert out["status"] == "needs_review" and any("incoming glossary unresolved" in n and "환불" in n for n in out["notes"])
    assert run(app_for(Mock()), "T-0008")["status"] == "ok"                         # the repaired case is unchanged


def test_embeddings_alone_miss_a_changed_number_but_the_number_check_catches_it():
    out = run(app_for(Mock()), "T-0013")
    assert out["metrics"]["similarity"] >= 0.8 and out["status"] == "needs_review" and any("numbers lost: ['1']" in n for n in out["notes"])


def test_batch_of_30_respects_the_concurrency_limit_and_reports_cost():
    mock = Mock(delay=0.01)
    results = asyncio.run(run_batch(app_for(mock), TICKETS, concurrency=4))
    assert len(results) == 30 and 1 < mock.max_inflight <= 4
    report = cost_report(results)
    by_status = report["by_status"]
    assert by_status["ok"] + by_status["needs_review"] == 30 and by_status["needs_review"] == 2 and report["by_lang"] == {"en": 10, "ja": 8, "zh": 8, "ko": 4}
    assert report["tokens"]["cheap"]["calls"] == 26 and report["tokens"]["chat"]["calls"] == 4 + 26 * 3 + 3   # 4 Korean drafts, 26 foreign tickets x 3 calls, 3 glossary retries
    chat, cheap = report["tokens"]["chat"], report["tokens"]["cheap"]
    expected = (chat["in"] * PRICES["chat"][0] + chat["out"] * PRICES["chat"][1] + cheap["in"] * PRICES["cheap"][0] + cheap["out"] * PRICES["cheap"][1]) / 1e6
    assert report["usd_total"] == pytest.approx(expected, abs=1e-6) and report["usd_per_1000_tickets"] == pytest.approx(expected / 30 * 1000, abs=0.01)
    assert report["glossary_retries"] == 3 and report["mean_similarity"] > 0.9


def test_one_failing_ticket_does_not_sink_the_batch():
    results = asyncio.run(run_batch(app_for(Mock(fail_text="启用两步验证")), TICKETS[18:22], concurrency=2))
    assert [r["status"] for r in results] == ["ok", "failed", "ok", "ok"] and "upstream 500" in results[1]["error"]


def test_wire_level_models_and_usage_for_one_ticket():
    mock = Mock()
    seen: list[dict] = []

    def responder(body):
        seen.append(body)
        msg = mock.respond([type("M", (), {"content": m["content"]}) for m in body["messages"]], "x")
        return {"content": msg.content}

    fake = FakeDashScope(responder=responder)
    c, ac = fake.clients()
    settings = load_settings({"DASHSCOPE_API_KEY": "test-key"})
    kw = dict(settings=settings, http_client=c, http_async_client=ac)
    app = build_graph(get_chat_model("chat", **kw), get_chat_model("cheap", **kw), get_embeddings(**kw))
    out = run(app, "T-0011")
    assert [b["model"] for b in fake.chat_bodies()] == ["qwen3.7-plus", "qwen3.7-plus", "qwen3.7-plus", "qwen3.8-flash"]
    assert out["usage"]["chat"]["in"] == 36 and out["usage"]["cheap"]["calls"] == 1 and out["status"] == "ok"   # fake usage is 12 in / 8 out per call


def test_script_without_key_prints_hint(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["04_translate.py"])
    runpy.run_path(str(CASE / "04_translate.py"), run_name="__main__")
    assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
