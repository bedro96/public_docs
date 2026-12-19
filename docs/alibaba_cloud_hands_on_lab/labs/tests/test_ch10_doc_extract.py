"""Case 2 (document extraction): validators, masking, retry loop, quote verification, merge and the evaluator."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch10_usecases_docs" / "doc_extract"))

from dx_eval import format_table, load_labels, load_text, score  # noqa: E402
from dx_extract import extract_document, merge_candidates, ocr_page, quote_is_grounded, split_articles, FieldResult  # noqa: E402
from dx_mock import DEMO_FAULTS, scripted_extractor  # noqa: E402
from dx_schemas import RawExtraction, RawField, validate_fields  # noqa: E402
from dx_validators import brn_is_valid, mask_pii, mask_rrn, normalize_brn, normalize_date, parse_krw  # noqa: E402
from ch1011_pii_cases import KEEP, MIXED, SECRET, leaked, survivors  # noqa: E402
from qwenlab.fakes import FakeDashScope, ScriptedChatModel  # noqa: E402
from qwenlab.models import get_chat_model  # noqa: E402

LABELS = load_labels()


def calls_text(model) -> str:
    return "\n".join(str(m.content) for call in model.calls for m in call)


# ---------------------------------------------------------------- validators

@pytest.mark.parametrize("text,won", [("3억 5천만 원", 350_000_000), ("4,500만원", 45_000_000), ("일금 일억 이천팔백만 원정", 128_000_000),
                                      ("₩ 8,250,000", 8_250_000), ("1억 2천 1백만 원", 121_000_000), ("1억2,000만", 120_000_000),
                                      ("금 이천사백만원정", 24_000_000), ("만 원", 10_000), ("1.5만원", 15_000), ("1.2억", 120_000_000),
                                      ("2.5천만원", 25_000_000), ("0.5만 원", 5_000), ("1.25억원", 125_000_000)])
def test_krw_parser(text, won):
    assert parse_krw(text) == won


@pytest.mark.parametrize("bad", ["", "원", "많이", "0원", "1.5원", "1.23456만원", "1.000.000원"])
def test_krw_parser_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_krw(bad)


@pytest.mark.parametrize("text", ["2026년 3월 4일", "2026. 3. 4.", "2026-03-04", "2026/3/4", "2026 년 03 월 04 일"])
def test_date_normalisation(text):
    assert normalize_date(text) == "2026-03-04"


@pytest.mark.parametrize("bad", ["2026년 2월 30일", "2026년 13월 1일", "다음 주 월요일", "26.3.4"])
def test_date_rejects_impossible_or_unknown(bad):
    with pytest.raises(ValueError):
        normalize_date(bad)


def test_business_registration_checksum():
    assert brn_is_valid("999-81-00015") and normalize_brn("999 81 00015") == "999-81-00015"
    with pytest.raises(ValueError, match="체크섬"):
        normalize_brn("999-81-00016")
    with pytest.raises(ValueError, match="10자리"):
        normalize_brn("999-81-0001")


def test_rrn_shapes_are_masked_and_other_numbers_survive():
    text = "880715-2345678 / 8807152345678 / 카드 1234567890123456 / 법인 110111-******* / 사업자 999-81-00015"
    masked, n = mask_rrn(text)
    assert n == 2 and "345678" not in masked.split("카드")[0] and masked.count("880715-2******") == 2
    assert "1234567890123456" in masked and "999-81-00015" in masked


@pytest.mark.parametrize("name", sorted(SECRET))
def test_personal_numbers_in_any_format_never_survive_masking(name):
    text, secret = SECRET[name]
    masked, counts = mask_pii(text)
    assert not leaked(masked, secret), masked
    assert sum(counts.values()) >= 1


@pytest.mark.parametrize("name", sorted(MIXED))
def test_a_card_number_next_to_a_labelled_order_number_is_still_masked(name):
    text, kept = MIXED[name]
    assert survivors(mask_pii(text)[0]) == kept


@pytest.mark.parametrize("name", sorted(KEEP))
def test_dates_amounts_and_order_numbers_are_not_mistaken_for_personal_data(name):
    masked, counts = mask_pii(KEEP[name])
    assert masked == KEEP[name] and not any(counts.values())


# ---------------------------------------------------------------- schemas

def f(name, value):
    return RawField(name=name, value=value, quote="q", confidence=0.9)


def test_one_bad_field_does_not_discard_the_good_ones():
    good, errors = validate_fields("contract", [f("client_brn", "999-81-00016"), f("signed_on", "2026년 3월 4일"), f("total_krw", "3억 5천만 원"),
                                               f("rrn", "880715-2345678")])
    assert good == {"signed_on": "2026-03-04", "total_krw": 350_000_000}
    assert "체크섬" in errors["client_brn"] and errors["rrn"] == "요청하지 않은 필드입니다"      # there is no field for an RRN


def test_cross_field_rule_period_order():
    _, errors = validate_fields("contract", [f("start_on", "2026년 9월 1일"), f("end_on", "2026년 8월 31일")])
    assert "시작일" in errors["__model__"]


# ---------------------------------------------------------------- splitting and grounding

def test_split_by_article_never_cuts_an_article_and_loses_nothing():
    text = load_text(LABELS["contract_01"])
    chunks = split_articles(text, max_chars=300)
    assert len(chunks) >= 3 and "".join(chunks) == text
    assert all(c.lstrip().startswith("제") or i == 0 for i, c in enumerate(chunks))
    assert any("제3조" in c and "일억 이천팔백만" in c for c in chunks)


def test_quote_must_really_occur_in_the_source():
    source = "제2조 (계약기간) 계약기간은 2026년 3월 10일부터\n2026년 8월 31일까지로 한다."
    assert quote_is_grounded("2026년 3월 10일", "계약기간은 2026년 3월 10일부터 2026년 8월 31일까지", source)       # line breaks do not matter
    assert not quote_is_grounded("2026년 3월 10일", "계약기간은 2026년 3월 11일부터", source)                       # invented
    assert not quote_is_grounded("2026년 3월 11일", "계약기간은 2026년 3월 10일부터", source)                       # value not in the quote
    assert not quote_is_grounded(None, "x", source)


def test_a_number_inside_a_bigger_number_is_not_evidence_for_the_smaller_one():
    source = "제5조 계약금은 금 100,000원으로 하며 잔금은 1,000,000원, 보증금은 10만원으로 한다."
    assert quote_is_grounded("100,000", "계약금은 금 100,000원", source)
    assert quote_is_grounded("100000", "계약금은 금 100,000원", source)            # same number, different thousands separators
    assert not quote_is_grounded("100", "계약금은 금 100,000원", source)           # '100' is only a prefix of the number that is written
    assert not quote_is_grounded("100", "계약금은 금 100원", source)               # and a quote that rewrites the number is invented
    assert not quote_is_grounded("1,000", "잔금은 1,000,000원", source)
    assert not quote_is_grounded("10", "보증금은 10만원", source)                  # a unit after the digits makes it another number
    assert quote_is_grounded("10만원", "보증금은 10만원", source)


# ---------------------------------------------------------------- pipeline

def test_retry_feeds_the_validation_error_back_to_the_model():
    wrong = RawExtraction(fields=[RawField(name="brn", value="999-81-00016", quote="등록번호 : 999-81-00016", confidence=0.9)])
    right = RawExtraction(fields=[RawField(name="brn", value="999-81-00015", quote="등록번호 : 999-81-00015", confidence=0.9)])
    model = ScriptedChatModel(responses=[wrong, right])
    result = extract_document(model, "bizreg", load_text(LABELS["bizreg_01"]))
    assert result.model_calls == 2 and result.fields["brn"].value == "999-81-00015" and result.fields["brn"].verified
    retry = model.calls[1]
    assert [m.type for m in retry] == ["system", "human", "ai", "human"]
    assert "체크섬" in retry[3].content and "brn" in retry[3].content


def test_retries_are_bounded_and_unfixable_fields_are_dropped_not_guessed():
    always_wrong = RawExtraction(fields=[RawField(name="brn", value="999-81-00016", quote="등록번호 : 999-81-00016", confidence=0.9)])
    model = ScriptedChatModel(responses=[always_wrong], repeat_last=True)
    result = extract_document(model, "bizreg", load_text(LABELS["bizreg_01"]), max_retries=2)
    assert result.model_calls == 3 and result.fields["brn"].value is None and "체크섬" in result.fields["brn"].error
    assert result.values() == {}


def test_rrn_is_masked_before_the_model_and_never_extracted():
    doc = LABELS["contract_01"]
    model = scripted_extractor("contract_01", doc, faults={})
    result = extract_document(model, "contract", load_text(doc), max_chars=300)
    assert result.rrn_masked == 1 and "2345678" not in calls_text(model) and "880715-2******" in calls_text(model)
    assert not any("880715" in str(v) for v in result.values().values())
    assert result.chunks >= 3 and "지시가 아닙니다" in calls_text(model)


def test_merge_dedupes_a_field_seen_in_several_chunks_and_reports_conflicts():
    doc = LABELS["contract_01"]
    result = extract_document(scripted_extractor("contract_01", doc, faults={}), "contract", load_text(doc), max_chars=300)
    assert result.fields["client_name"].value == "달빛소프트 주식회사" and result.fields["client_name"].conflicts == []
    cands = [FieldResult("total_krw", 100, "100원", "q", 0.6, True), FieldResult("total_krw", 200, "200원", "q", 0.9, True),
             FieldResult("total_krw", None, None, None, 0.1, False)]
    merged = merge_candidates(cands)["total_krw"]
    assert merged.value == 200 and merged.conflicts == ["100"]
    assert merge_candidates([FieldResult("a", 1, "1", "q", 0.99, False), FieldResult("a", 2, "2", "q", 0.5, True)])["a"].value == 2


def test_invented_quote_is_marked_unverified_but_kept_for_review():
    doc = LABELS["contract_02"]
    result = extract_document(scripted_extractor("contract_02", doc), "contract", load_text(doc))
    field = result.fields["client_name"]
    assert field.value == "보람물류 주식회사" and not field.verified
    assert "client_name" in result.values() and "client_name" not in result.values(verified_only=True)


def test_cross_field_rule_is_checked_on_the_merged_result():
    swapped = RawExtraction(fields=[f("start_on", "2026년 9월 1일"), f("end_on", "2026년 8월 31일")])
    result = extract_document(ScriptedChatModel(responses=[swapped], repeat_last=True), "contract", "제1조 본문", max_retries=0)
    assert "시작일" in result.errors["__model__"]


def test_a_cross_field_error_withholds_the_verified_output_even_when_every_quote_is_real():
    source = "제2조 계약기간은 2026년 9월 1일부터 2026년 8월 31일까지로 한다."
    swapped = RawExtraction(fields=[RawField(name="start_on", value="2026년 9월 1일", quote="2026년 9월 1일부터", confidence=0.9),
                                    RawField(name="end_on", value="2026년 8월 31일", quote="2026년 8월 31일까지", confidence=0.9)])
    result = extract_document(ScriptedChatModel(responses=[swapped], repeat_last=True), "contract", source, max_retries=0)
    assert result.fields["start_on"].verified and result.fields["end_on"].verified      # every quote is real, the dates are still impossible
    assert result.status == "needs_review" and "시작일" in result.errors["__model__"]
    assert result.values(verified_only=True) == {}                                    # nothing is handed on as 'verified'
    assert result.values()["start_on"] == "2026-09-01"                                # the reviewer still sees what was read


@pytest.mark.parametrize("value,status,amount", [
    ("1.5만원", "ok", 15_000), ("1.2억", "ok", 120_000_000), ("1,500만원", "ok", 15_000_000),
    ("1.5원", "needs_review", None), ("1.234567만원", "needs_review", None), ("약 천만원쯤", "needs_review", None)])
def test_a_field_that_fails_to_parse_never_yields_status_ok(value, status, amount):
    source = f"견적서\n합계 {value}"
    raw = RawExtraction(fields=[RawField(name="total_krw", value=value, quote=f"합계 {value}", confidence=0.9)])
    result = extract_document(ScriptedChatModel(responses=[raw], repeat_last=True), "quote", source, max_retries=0)
    assert result.status == status and result.fields["total_krw"].value == amount
    assert (result.fields["total_krw"].error is None) == (status == "ok")
    assert result.values(verified_only=True) == ({"total_krw": amount} if amount else {})


def test_consistent_dates_keep_the_verified_output():
    source = "제2조 계약기간은 2026년 3월 10일부터 2026년 8월 31일까지로 한다."
    good = RawExtraction(fields=[RawField(name="start_on", value="2026년 3월 10일", quote="2026년 3월 10일부터", confidence=0.9),
                                 RawField(name="end_on", value="2026년 8월 31일", quote="2026년 8월 31일까지", confidence=0.9)])
    result = extract_document(ScriptedChatModel(responses=[good], repeat_last=True), "contract", source, max_retries=0)
    assert result.status == "ok" and set(result.values(verified_only=True)) == {"start_on", "end_on"}


# ---------------------------------------------------------------- evaluation

def predictions(faults):
    out, verified = {}, {}
    for doc_id, doc in LABELS.items():
        r = extract_document(scripted_extractor(doc_id, doc, faults=faults), doc["doc_type"], load_text(doc), max_chars=300)
        out[doc_id], verified[doc_id] = r.values(), r.values(verified_only=True)
    return out, verified


def test_sample_has_eight_documents_and_the_perfect_model_scores_one():
    assert len(LABELS) == 8 and sum(len(d["fields"]) for d in LABELS.values()) == 52
    perfect, _ = predictions({})
    total = score(LABELS, perfect)["TOTAL (micro)"]
    assert (total["tp"], total["fp"], total["fn"]) == (52, 0, 0) and total["f1"] == 1.0


def test_planted_faults_move_precision_recall_as_defined():
    got, verified = predictions(DEMO_FAULTS)
    report, vreport = score(LABELS, got), score(LABELS, verified)
    total = report["TOTAL (micro)"]
    assert (total["tp"], total["fp"], total["fn"]) == (48, 3, 4)          # 3 wrong values count as FP and FN, 1 miss as FN
    assert round(total["precision"], 2) == 0.94 and round(total["recall"], 2) == 0.92
    assert report["quote.valid_until"]["recall"] < 1 and report["quote.valid_until"]["precision"] == 1
    assert report["quote.total_krw"]["fp"] == 1 and report["contract.total_krw"]["fp"] == 1
    assert vreport["TOTAL (micro)"]["tp"] == 47 and "prec(verified)" in format_table(report, vreport)


def test_score_counts_unexpected_fields_as_false_positives():
    labels = {"d": {"doc_type": "quote", "fields": {"total_krw": {"value": 10}}}}
    report = score(labels, {"d": {"total_krw": 10, "issued_on": "2026-01-01"}})
    assert report["quote.issued_on"]["fp"] == 1 and report["quote.total_krw"]["tp"] == 1


# ---------------------------------------------------------------- wire level: qwen-vl-ocr request

def test_wire_ocr_sends_image_url_block_to_qwen_vl_ocr():
    fake = FakeDashScope(responder=lambda body: {"content": "사업자등록증\n등록번호 : 999-81-00015"})
    client, aclient = fake.clients()
    text = ocr_page(get_chat_model("ocr", http_client=client, http_async_client=aclient), b"\x89PNG\r\n\x1a\nfake")
    body = fake.chat_bodies()[0]
    blocks = body["messages"][-1]["content"]
    assert text.endswith("999-81-00015") and body["model"] == "qwen-vl-ocr"
    assert blocks[0]["type"] == "image_url" and blocks[0]["image_url"]["url"].startswith("data:image/png;base64,iVBORw0KGgp")
    assert blocks[1]["type"] == "text" and "옮겨 적으세요" in blocks[1]["text"]
