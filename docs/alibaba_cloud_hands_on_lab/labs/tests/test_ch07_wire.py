"""Chapter 07, part 2: wire-level tests against FakeDashScope - embeddings, rerank, grounded chat, structured output, OCR (offline)."""
import base64

import openai
import pytest
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from ch07_helpers import load_script

import common  # noqa: E402
import generation  # noqa: E402
from qwenlab.config import MissingApiKeyError, load_settings  # noqa: E402
from qwenlab.fakes import FakeDashScope  # noqa: E402
from qwenlab.models import get_chat_model, get_structured_model  # noqa: E402

embed_script = load_script("04_embeddings.py")
rerank_script = load_script("08_rerank.py")
grounded = load_script("09_grounded_answer.py")
ocr = load_script("12_ocr_ingest.py")
evaluation = load_script("13_evaluation.py")


def docs(n: int = 3) -> list[Document]:
    return common.load_chunks()[:n]


# ---------- embeddings ----------
def test_default_openai_embeddings_send_token_ids_and_get_400():
    fake = FakeDashScope()
    client, async_client = fake.clients()
    emb = OpenAIEmbeddings(model="text-embedding-v4", api_key="test-key", base_url="https://x/compatible-mode/v1", dimensions=1024,
                           http_client=client, http_async_client=async_client)
    with pytest.raises(openai.BadRequestError, match="neither str nor list of str"):
        emb.embed_documents(["연차휴가"])
    assert fake.requests[0]["json"]["input"][0] != "연차휴가"  # token ids, not text


def test_without_chunk_size_10_the_batch_limit_is_hit():
    out = embed_script.try_config("no-ctx", check_embedding_ctx_length=False)
    assert out.startswith("FAIL") and "larger than 10" in out


def test_get_embeddings_batches_23_texts_as_10_10_3():
    assert embed_script.try_config("good") == "OK  23개 x 1024차원, 요청 3번 (배치 [10, 10, 3])"


def test_embedding_request_has_model_and_dimensions():
    backends = common.get_backends(mock=True)
    backends.embeddings.embed_query("연차")
    body = backends.fake.requests[-1]["json"]
    assert body["model"] == "text-embedding-v4" and body["dimensions"] == 1024 and body["input"] == ["연차"]
    assert backends.fake.requests[-1]["path"].endswith("/compatible-mode/v1/embeddings") or backends.fake.requests[-1]["path"].endswith("/embeddings")


def test_live_mode_without_a_key_prints_a_hint_instead_of_a_traceback(capsys):
    common.run_main(lambda: common.get_backends(mock=False))
    out = capsys.readouterr().out
    assert "DASHSCOPE_API_KEY" in out and "--mock" in out


# ---------- rerank ----------
def test_rerank_request_and_scores_are_sorted_with_metadata():
    backends = common.get_backends(mock=True, top_n=4)
    store = common.build_store(backends.embeddings, common.load_chunks())
    out = rerank_script.retrieve_then_rerank(store, backends.reranker, "해외 출장 숙박비 한도는 얼마인가요?")
    sent = backends.fake.requests[-1]
    assert sent["path"] == "/compatible-api/v1/reranks"
    assert sent["json"]["model"] == "qwen3-rerank" and sent["json"]["top_n"] == 4 and len(sent["json"]["documents"]) == 20
    assert all(isinstance(d, str) for d in sent["json"]["documents"])
    scores = [d.metadata["relevance_score"] for d in out]
    assert len(out) == 4 and scores == sorted(scores, reverse=True)
    assert all("chunk_id" in d.metadata for d in out)  # original metadata survives rerank


def test_rerank_cost_formula_matches_the_documented_billing():
    chunk = Document(page_content="가" * 229, metadata={})  # 200 tokens at 0.87 tokens/char
    tokens, usd = rerank_script.rerank_cost("가" * 57, [chunk] * 20)  # 50-token query
    assert tokens == 50 * 20 + 20 * 200 and usd == pytest.approx(0.0005)


# ---------- grounded chat ----------
def test_grounded_request_has_rules_labelled_documents_and_no_thinking():
    kwargs, fake = common.chat_kwargs(True, grounded.mock_model)
    llm = get_chat_model("chat", temperature=0.0, **kwargs)
    context = docs()
    text = generation.answer_question(llm, "연차는 며칠 전에 신청하나요?", context)
    body = fake.chat_bodies()[0]
    system, user = body["messages"][0]["content"], body["messages"][1]["content"]
    assert generation.NOT_FOUND in system and "[파일명" not in system and "§" in system
    assert user.count("<문서 id=") == 3 and "질문: 연차는 며칠" in user
    assert body["enable_thinking"] is False and text.startswith("[mock]")


def test_quote_mode_only_adds_the_rule():
    plain, quoted = generation.build_messages("q", docs(1)), generation.build_messages("q", docs(1), quote=True)
    assert quoted[0].content.startswith(plain[0].content) and "근거 인용" in quoted[0].content and "근거 인용" not in plain[0].content


def test_structured_answer_is_a_forced_tool_call_and_citations_verify():
    kwargs, fake = common.chat_kwargs(True, grounded.mock_model)
    context = docs()
    answer = generation.answer_structured(get_structured_model(generation.GroundedAnswer, **kwargs), "q", context)
    body = fake.chat_bodies()[0]
    assert body["tools"][0]["function"]["name"] == "GroundedAnswer" and body["tool_choice"]["function"]["name"] == "GroundedAnswer"
    assert answer.answerable and generation.verify_citations(answer, context) == []


def test_verify_citations_catches_forged_ids_and_quotes():
    context = docs()
    label = common.citation_label(context[0].metadata)
    ok = generation.Citation(doc_id=label, quote=context[0].page_content.splitlines()[-1])
    bad_id = generation.Citation(doc_id="[없음.md §제1조]", quote="x")
    bad_quote = generation.Citation(doc_id=label, quote="이 문장은 문서에 없습니다")
    problems = generation.verify_citations(generation.GroundedAnswer(answerable=True, answer="a", citations=[ok, bad_id, bad_quote]), context)
    assert len(problems) == 2 and "검색되지 않은" in problems[0]
    assert generation.verify_citations(generation.GroundedAnswer(answerable=True, answer="a"), context) == ["답이 있다고 했지만 인용이 없습니다"]
    assert generation.verify_citations(generation.GroundedAnswer(answerable=False, answer=""), context) == []


def test_verify_citations_rejects_empty_quotes_and_ambiguous_labels():
    context = docs()
    label = common.citation_label(context[0].metadata)
    answer = lambda *cites: generation.GroundedAnswer(answerable=True, answer="a", citations=list(cites))  # noqa: E731
    for empty in ("", "   \n"):  # "" is a substring of every text, so it used to pass
        problems = generation.verify_citations(answer(generation.Citation(doc_id=label, quote=empty)), context)
        assert len(problems) == 1 and "비어" in problems[0]
    twin_a = Document(page_content="제1조 연차는 15일입니다.", metadata={"source": "x.md", "section_key": "제1조"})
    twin_b = Document(page_content="제1조 연차는 25일입니다.", metadata={"source": "x.md", "section_key": "제1조"})
    twins = generation.verify_citations(answer(generation.Citation(doc_id="[x.md §제1조]", quote="25일입니다")), [twin_a, twin_b])
    assert len(twins) == 1 and "여러 청크" in twins[0]  # the last chunk used to silently win
    same = generation.verify_citations(answer(generation.Citation(doc_id="[x.md §제1조]", quote="15일입니다")), [twin_a, twin_a])
    assert same == []  # the same chunk retrieved twice is not ambiguous


def test_mock_judge_flags_numbers_that_are_not_in_the_documents():
    kwargs, _ = common.chat_kwargs(True, evaluation.mock_judge)
    judge = get_structured_model(evaluation.Verdict, **kwargs)
    context = [d for d in common.load_chunks() if d.metadata["source"] == "01_취업규칙_휴가.md" and d.metadata["section_key"] == "제2조"]
    good = evaluation.judge_faithfulness(judge, "연차는?", "15일을 부여합니다.", context)
    bad = evaluation.judge_faithfulness(judge, "연차는?", "18일을 부여합니다.", context)
    assert good.faithful and not bad.faithful and "18" in bad.unsupported[0]


# ---------- OCR ----------
def test_ocr_request_is_an_image_data_uri_plus_a_prompt_for_qwen_vl_ocr():
    pytest.importorskip("PIL")
    png = ocr.render_page()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    kwargs, fake = common.chat_kwargs(True, lambda body: {"content": "\n".join(ocr.PAGE_TEXT)})
    text = ocr.ocr_page(get_chat_model("ocr", temperature=0.0, **kwargs), png)
    body = fake.chat_bodies()[0]
    blocks = body["messages"][0]["content"]
    assert body["model"] == "qwen-vl-ocr" and [b["type"] for b in blocks] == ["image_url", "text"]
    url = blocks[0]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,") and base64.b64decode(url.split(",", 1)[1]) == png
    assert "방문 차량" in text


def test_ocr_text_is_cleaned_chunked_and_marked_as_ocr():
    noisy = "한빛전자   방문 차량 주차 안내\u200b\n\n\n\n방문 등록은 하루 전까지 합니다.  무료 주차는 최대 3시간입니다. 초과 시 30분당 1,000원입니다."
    chunks = ocr.ingest_ocr_text(noisy, "scan.png")
    assert chunks and all(c.metadata["ocr"] and c.metadata["source"] == "scan.png" for c in chunks)
    assert "\u200b" not in chunks[0].page_content and "   " not in chunks[0].page_content
    assert load_settings({"DASHSCOPE_API_KEY": "k"}).model_for("ocr") == "qwen-vl-ocr"


def test_missing_key_error_is_the_one_scripts_catch():
    with pytest.raises(MissingApiKeyError):
        common.get_backends(mock=False)
