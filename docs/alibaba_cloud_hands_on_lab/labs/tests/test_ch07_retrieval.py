"""Chapter 07, part 1: corpus, loading, cleaning, chunking, BM25/RRF, vector stores, cost maths, production helpers (all offline)."""
import unicodedata

import pytest

from ch07_helpers import load_script

import chunking  # noqa: E402  (resolved by ch07_helpers)
import common  # noqa: E402
import hybrid  # noqa: E402
import index_sync as isync  # noqa: E402
import loaders  # noqa: E402
from langchain_community.vectorstores import FAISS  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langchain_core.vectorstores import InMemoryVectorStore  # noqa: E402
from qwenlab.fakes import FakeEmbeddings  # noqa: E402

cost = load_script("01_rag_vs_long_context.py")
prod = load_script("14_production_notes.py")


@pytest.fixture(scope="module")
def docs():
    return loaders.load_documents(common.DATA_DIR)


@pytest.fixture(scope="module")
def chunks(docs):
    return chunking.split_documents(docs, 400, 60)


@pytest.fixture(scope="module")
def items():
    return common.load_eval()


# ---------- corpus + loading ----------
def test_corpus_has_the_planned_traps(docs):
    by_source = {}
    for d in docs:
        by_source.setdefault(d.metadata["source"], []).append(d)
    assert len(by_source) == 11 and len(docs) == 12
    assert by_source["03_정보보안_수칙_v1.md"][0].metadata["status"] == "폐기"  # near-duplicate of the current version
    assert [d.metadata["page"] for d in by_source["08_복리후생_안내.pdf"]] == [1, 2]
    assert by_source["10_인사평가_운영지침_관리자용.md"][0].metadata["access"] == "manager"
    assert by_source["09_행사_공지.txt"][0].metadata["doc_type"] == "공지"  # from manifest.json


def test_eval_set_shape(items):
    assert len(items) == 25 and sum(not i["answerable"] for i in items) == 3
    assert all((common.DATA_DIR / i["source"]).exists() for i in items if i["answerable"])
    assert {"overlap", "stale", "near_duplicate", "access", "number", "exception"} <= {i["kind"] for i in items}
    assert all((common.DATA_DIR / alt["source"]).exists() for i in items for alt in i.get("also_ok", []))
    assert {"05_FAQ.md"} == {alt["source"] for i in items if i["id"] in ("q14", "q16") for alt in i["also_ok"]}


def test_clean_text_fixes_nfd_zero_width_rulers_and_blank_lines():
    nfd = unicodedata.normalize("NFD", "연차휴가")
    assert loaders.clean_text(nfd) == "연차휴가"
    assert loaders.clean_text("연차\u200b휴가\u00a0신청") == "연차휴가 신청"
    assert loaders.clean_text("제목\n=========\n\n\n\n본문   끝") == "제목\n\n본문 끝"


def test_pdf_header_footer_and_page_numbers_are_removed(docs):
    pages = [d for d in docs if d.metadata["source"].endswith(".pdf")]
    for page in pages:
        assert "사내 배포용" not in page.page_content and "/ 2" not in page.page_content
    assert "120만원" in pages[0].page_content and "12월 15일까지" in pages[0].page_content


def test_front_matter_is_metadata_not_text(docs):
    d = next(d for d in docs if d.metadata["source"] == "01_취업규칙_휴가.md")
    assert d.metadata["version"] == "3.2" and "doc_type:" not in d.page_content


# ---------- chunking ----------
def test_every_chunk_carries_its_citation_metadata(chunks):
    assert all(c.metadata["chunk_id"].startswith(c.metadata["source"] + "#") for c in chunks)
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)
    md = [c for c in chunks if c.metadata["source"].endswith(".md")]
    assert all(c.metadata.get("section_key") for c in md if "제" in c.metadata.get("section", "") or "Q" in c.metadata.get("section", ""))
    assert common.citation_label(next(c for c in chunks if c.metadata["source"] == "05_FAQ.md" and c.metadata["section_key"] == "Q5").metadata) == "[05_FAQ.md §Q5]"
    pdf = next(c for c in chunks if c.metadata["source"].endswith(".pdf"))
    assert common.citation_label(pdf.metadata).startswith("[08_복리후생_안내.pdf §")


def test_heading_aware_chunks_start_with_title_and_heading(chunks):
    c = next(c for c in chunks if c.metadata["source"] == "01_취업규칙_휴가.md" and c.metadata["section_key"] == "제3조")
    assert c.page_content.startswith("한빛전자 취업규칙 (휴가 편) > 제3조")
    assert "반차" in c.page_content and "\\n" not in c.page_content  # no regex source leaking in


def test_every_key_phrase_survives_chunking(chunks, items):
    for item in (i for i in items if i["answerable"]):
        for source, phrase in [(item["source"], item["key_phrase"]), *((a["source"], a["key_phrase"]) for a in item.get("also_ok", []))]:
            assert any(c.metadata["source"] == source and phrase in c.page_content for c in chunks), item["id"]


def test_every_chunk_has_its_own_citation_label(chunks):
    assert len({common.citation_label(c.metadata) for c in chunks}) == len(chunks)  # the headingless 09 notice used to produce two "§?"
    notice = [common.citation_label(c.metadata) for c in chunks if c.metadata["source"] == "09_행사_공지.txt"]
    assert notice == ["[09_행사_공지.txt §본문-1]", "[09_행사_공지.txt §본문-2]"]
    assert common.citation_label({"source": "x.md", "section_key": "Q1"}) == "[x.md §Q1]"  # a section kept in one piece keeps its short label


def test_also_ok_counts_an_equivalent_source_as_a_hit(items):
    q14 = next(i for i in items if i["id"] == "q14")
    doc = lambda source, text: Document(page_content=text, metadata={"source": source, "chunk_id": source})  # noqa: E731
    faq, wrong_file = doc("05_FAQ.md", "복합 필터 보통 12개월마다 교체하며"), doc("02_출장_경비_규정.md", "보통 12개월마다 교체")
    assert common.hit_rank([wrong_file, faq], q14) == 2 and common.hit_rank([wrong_file], q14) is None
    assert common.hit_rank([doc("05_FAQ.md", "렌탈은 제공하지 않습니다")], q14) is None  # right file, but not the evidence
    assert common.retrieval_metrics(lambda q: [faq], [q14]) == {"hit@1": 1.0, "hit@4": 1.0, "mrr": 1.0}


def test_smaller_chunk_size_means_more_chunks(docs):
    counts = [len(chunking.split_documents(docs, size, size // 10, heading_aware=False)) for size in (100, 200, 400, 800)]
    assert counts == sorted(counts, reverse=True) and counts[0] > 2 * counts[-1]


def test_korean_separators_cut_after_sentences_not_mid_sentence(docs):
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    flat = [Document(page_content=" ".join(d.page_content.split()), metadata=d.metadata) for d in docs]
    naive = chunking.chunk_stats(RecursiveCharacterTextSplitter(chunk_size=150, chunk_overlap=0).split_documents(flat))
    aware = chunking.chunk_stats(chunking.split_documents(flat, 150, 0, heading_aware=False))
    assert aware["ends_cleanly"] > 0.9 and naive["ends_cleanly"] < 0.5


# ---------- BM25, RRF, retrieval ----------
def test_bigram_tokens_survive_korean_particles():
    shared = set(hybrid.tokenize("연차휴가는 신청")) & set(hybrid.tokenize("연차휴가를 신청"))
    assert {"연차", "차휴", "휴가", "신청"} <= shared and "연차휴가는" not in hybrid.tokenize("연차휴가는")


def test_bm25_finds_evidence_for_nearly_every_question(chunks, items):
    bm25 = hybrid.BM25(chunks)
    metrics = common.retrieval_metrics(lambda q: bm25.search(q, k=4), items)
    assert metrics["hit@4"] >= 0.9 and metrics["mrr"] > 0.7
    top = bm25.search("HB-F300 필터는 몇 개월마다 교체하나요?", k=2)
    assert {d.metadata["source"] for d in top} <= {"04_제품매뉴얼_스마트공기청정기.md", "05_FAQ.md"}


def test_bm25_doc_filter_is_applied_before_ranking(chunks):
    bm25 = hybrid.BM25(chunks)
    hits = bm25.search("인사평가 등급 비율", k=4, doc_filter=lambda d: d.metadata["access"] == "all")
    assert hits and all(d.metadata["access"] == "all" for d in hits)


@pytest.mark.parametrize("corpus", [[], [Document(page_content="!!! ???", metadata={"chunk_id": "x"})]], ids=["empty", "tokenless"])
def test_bm25_over_an_empty_or_tokenless_corpus_finds_nothing_instead_of_dividing_by_zero(corpus):
    bm25 = hybrid.BM25(corpus)
    assert bm25.search("연차휴가") == [] and bm25.search("") == []


def test_bm25_query_without_tokens_finds_nothing(chunks):
    assert hybrid.BM25(chunks).search("?!") == []


def test_rrf_rewards_agreement_and_ignores_raw_scores():
    d = lambda i: Document(page_content=i, metadata={"chunk_id": i})  # noqa: E731
    fused = hybrid.rrf([[d("A"), d("B"), d("C")], [d("B"), d("D"), d("A")]], top=4)
    assert [x.page_content for x in fused] == ["B", "A", "D", "C"]
    assert hybrid.rrf([[d("A")], [d("B")]], top=1)[0].page_content == "A"  # tie: first ranking wins


def test_vector_hybrid_and_metrics_with_fake_embeddings(chunks, items):
    store = common.build_store(FakeEmbeddings(dim=256), chunks)
    bm25 = hybrid.BM25(chunks)
    vec = common.retrieval_metrics(lambda q: store.similarity_search(q, k=4), items)
    hyb = common.retrieval_metrics(lambda q: hybrid.hybrid_search(store, bm25, q, k=4), items)
    assert vec["hit@4"] >= 0.7 and hyb["hit@4"] >= vec["hit@4"] and hyb["hit@4"] >= 0.8
    assert common.retrieval_metrics(lambda q: [], items)["mrr"] == 0  # unanswerable items are skipped, not counted as hits


def test_metadata_filter_drops_the_obsolete_near_duplicate(chunks):
    store = common.build_store(FakeEmbeddings(dim=256), chunks)
    q = "비밀번호는 몇 자 이상이어야 하나요?"
    assert "03_정보보안_수칙_v1.md" in {d.metadata["source"] for d in store.similarity_search(q, k=4)}
    current = store.similarity_search(q, k=4, filter=lambda d: d.metadata["status"] == "현행")
    assert "03_정보보안_수칙_v1.md" not in {d.metadata["source"] for d in current} and "12자" in current[0].page_content


def test_mmr_trades_relevance_for_diversity(chunks):
    store = common.build_store(FakeEmbeddings(dim=256), chunks)
    q = "비밀번호는 몇 자 이상이어야 하나요?"
    plain = [d.metadata["chunk_id"] for d in store.similarity_search(q, k=4)]
    mmr = [d.metadata["chunk_id"] for d in store.max_marginal_relevance_search(q, k=4, fetch_k=20, lambda_mult=0.2)]
    assert plain != mmr and len(set(mmr)) == 4


def test_faiss_save_load_and_dict_filter(chunks, tmp_path):
    emb = FakeEmbeddings(dim=256)
    FAISS.from_documents(chunks, emb).save_local(str(tmp_path), index_name="t")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["t.faiss", "t.pkl"]
    loaded = FAISS.load_local(str(tmp_path), emb, index_name="t", allow_dangerous_deserialization=True)
    with pytest.raises(ValueError, match="dangerous"):
        FAISS.load_local(str(tmp_path), emb, index_name="t")
    hits = loaded.similarity_search("비밀번호는 몇 자 이상?", k=3, filter={"status": "현행"}, fetch_k=len(chunks))
    assert hits and all(h.metadata["status"] == "현행" for h in hits)


# ---------- cost maths (research/R2_facts.json list prices) ----------
def test_long_context_tier_is_chosen_by_input_size():
    assert cost.llm_cost("qwen3.7-plus", 200_000, 500) == pytest.approx((200_000 * 0.4 + 500 * 1.6) / 1e6)
    assert cost.llm_cost("qwen3.7-plus", 800_000, 500) == pytest.approx((800_000 * 1.2 + 500 * 4.8) / 1e6)
    assert cost.llm_cost("qwen3.7-plus", 800_000, 500, cached_ratio=1.0) < cost.llm_cost("qwen3.7-plus", 800_000, 500) * 0.25
    with pytest.raises(ValueError):
        cost.llm_cost("qwen3.7-plus", 1_000_001)


def test_rag_cost_is_flat_while_full_context_grows():
    rows = {name: (full, rag) for name, _, full, _, rag in cost.comparison()}
    assert rows["문서 창고 800K"][0] > 400 * rows["문서 창고 800K"][1] and 0.001 < rows["문서 창고 800K"][1] < 0.005
    assert rows["이 실습 코퍼스"][0] < 0.01  # tiny corpus: stuffing everything is fine


# ---------- production notes ----------
def index_of(chunks, emb=None, batch_size=10):
    index = isync.RagIndex(emb or prod.CountingEmbeddings(dim=64), batch_size=batch_size)
    index.sync(chunks)
    return index


def from_02(docs):
    return [d for d in docs if d.metadata["source"].startswith("02")]


def with_access(chunks, prefix, access):
    return [Document(page_content=c.page_content, metadata={**c.metadata, "access": access}) if c.metadata["source"].startswith(prefix) else c for c in chunks]


def edited_without_09(chunks, suffix=" (개정)"):
    return [Document(page_content=c.page_content + suffix, metadata=c.metadata) if c.metadata["source"].startswith("02") else c
            for c in chunks if not c.metadata["source"].startswith("09")]


def test_incremental_reindex_embeds_only_what_changed(chunks):
    emb = prod.CountingEmbeddings(dim=64)
    index = index_of(chunks, emb)
    assert emb.texts_embedded == len(chunks)
    edited = [Document(page_content=c.page_content.replace("7영업일", "5영업일"), metadata=c.metadata) for c in chunks if not c.metadata["source"].startswith("09")]
    n = emb.texts_embedded
    plan = index.sync(edited)
    assert len(plan["update"]) == 1 and plan["add"] == [] and len(plan["delete"]) == 2 and emb.texts_embedded - n == 1
    assert isync.plan_reindex(index.ledger, edited) == {"add": [], "update": [], "delete": []}  # idempotent


def test_acl_filter_hides_manager_documents_from_everyone_else(chunks):
    store = common.build_store(FakeEmbeddings(dim=256), chunks)
    q = "인사평가 등급별 비율은 어떻게 되나요?"
    staff = store.similarity_search(q, k=3, filter=isync.acl_filter({"all"}))
    assert all(d.metadata["access"] == "all" for d in staff)
    manager = store.similarity_search(q, k=1, filter=isync.acl_filter({"all", "manager"}))
    assert manager[0].metadata["source"].startswith("10_")


class Outage(prod.CountingEmbeddings):
    down: bool = False

    def embed_documents(self, texts):
        if self.down:
            raise ConnectionError("embedding API unavailable")
        return super().embed_documents(texts)


class ShortEmbeddings(prod.CountingEmbeddings):
    """A faulty embedder: while `short` is on it returns one vector fewer than it was given texts."""
    short: bool = False

    def embed_documents(self, texts):
        vectors = super().embed_documents(texts)
        return vectors[:-1] if self.short else vectors


def test_a_revoked_document_is_gone_from_every_retriever_for_the_old_audience(chunks):
    index = index_of(chunks)
    q, staff, manager = "출장 숙박비 한도는 얼마인가요?", {"all"}, {"all", "manager"}
    before = index.search(q, staff, k=len(chunks))  # also fills the result cache
    assert from_02(before["vector"]) and from_02(before["bm25"])
    plan = index.sync(with_access(chunks, "02", "manager"))  # text identical, only `access` differs
    assert len(plan["update"]) == len(from_02(chunks)) > 0 and plan["add"] == [] and plan["delete"] == []
    after = index.search(q, staff, k=len(chunks))
    assert not from_02(after["vector"]) and not from_02(after["bm25"]) and index.search(q, staff, k=len(chunks)) is after  # vector, BM25, cache
    assert not [d for d in index.bm25.docs if d.metadata["source"].startswith("02") and d.metadata["access"] == "all"]
    both = index.search(q, manager, k=len(chunks))
    assert from_02(both["vector"]) and from_02(both["bm25"])
    assert isync.plan_reindex(index.ledger, with_access(chunks, "02", "manager")) == {"add": [], "update": [], "delete": []}


def test_a_deleted_document_leaves_the_bm25_index_and_the_cache_too(chunks):
    index = index_of(chunks)
    q = "인사평가 등급별 비율"
    assert any(d.metadata["source"].startswith("10") for d in index.search(q, {"all", "manager"}, k=5)["bm25"])
    index.sync([c for c in chunks if not c.metadata["source"].startswith("10")])
    found = index.search(q, {"all", "manager"}, k=len(chunks))
    assert not any(d.metadata["source"].startswith("10") for d in found["vector"] + found["bm25"])


def test_content_hash_covers_text_and_every_metadata_field():
    a = Document(page_content="본문", metadata={"chunk_id": "x#1", "access": "all"})
    assert isync.content_hash(a) == isync.content_hash(Document(page_content="본문", metadata={"access": "all", "chunk_id": "x#1"}))  # key order is irrelevant
    assert len({isync.content_hash(a), isync.content_hash(Document(page_content="본문!", metadata=a.metadata)),
                isync.content_hash(Document(page_content="본문", metadata={**a.metadata, "access": "manager"}))}) == 3


def test_embedding_outage_loses_nothing_and_the_next_plan_still_has_the_work(chunks):
    emb = Outage(dim=64)
    index = index_of(chunks, emb)
    before, edited = dict(index.ledger), edited_without_09(chunks)
    plan = isync.plan_reindex(index.ledger, edited)
    emb.down = True
    with pytest.raises(ConnectionError):
        index.apply(plan)
    assert index.ledger == before and len(index.store.store) == len(chunks)  # no delete happened, no hash was recorded
    assert isync.plan_reindex(index.ledger, edited) == plan and plan["update"] and plan["delete"]
    assert index.search("출장 경비 정산", {"all"}, k=len(chunks))["bm25"]  # the old version is still searchable
    emb.down = False
    index.sync(edited)
    assert isync.plan_reindex(index.ledger, edited) == {"add": [], "update": [], "delete": []} and len(index.store.store) == len(edited)
    hits = index.search("출장", {"all", "manager"}, k=len(chunks))
    assert from_02(hits["vector"]) and all("(개정)" in d.page_content for d in from_02(hits["vector"] + hits["bm25"]))


def test_failed_delete_keeps_the_new_versions_and_only_the_delete_is_retried(chunks, monkeypatch):
    index = index_of(chunks)
    edited = edited_without_09(chunks)
    plan = isync.plan_reindex(index.ledger, edited)
    monkeypatch.setattr(index.store, "delete", lambda ids: (_ for _ in ()).throw(RuntimeError("store down")))
    with pytest.raises(RuntimeError):
        index.apply(plan)
    retry = isync.plan_reindex(index.ledger, edited)
    assert retry["update"] == [] and retry["add"] == [] and retry["delete"] == plan["delete"]  # new versions were committed, stale ids still pending


def test_a_failure_on_the_second_write_leaves_the_ledger_describing_exactly_the_first(chunks, monkeypatch):
    index = index_of(chunks, batch_size=2)
    edited = edited_without_09(chunks, " (개정)")
    plan = isync.plan_reindex(index.ledger, edited)
    assert len(plan["update"]) >= 4
    real, calls = index.store.add_documents, []

    def flaky(batch, **kwargs):
        calls.append(len(batch))
        if len(calls) == 2:
            raise ConnectionError("second write failed")
        return real(batch, **kwargs)

    monkeypatch.setattr(index.store, "add_documents", flaky)
    with pytest.raises(ConnectionError):
        index.apply(plan)
    first = [c.metadata["chunk_id"] for c in plan["update"][:2]]
    assert all(index.ledger[i] == isync.content_hash(c) for i, c in zip(first, plan["update"][:2]))
    assert all(index.ledger[c.metadata["chunk_id"]] != isync.content_hash(c) for c in plan["update"][2:])  # not recorded: never written
    assert index.reconcile() == []  # the ledger and the store agree
    assert [c.metadata["chunk_id"] for c in isync.plan_reindex(index.ledger, edited)["update"]] == [c.metadata["chunk_id"] for c in plan["update"][2:]]
    monkeypatch.setattr(index.store, "add_documents", real)
    index.sync(edited)
    assert isync.plan_reindex(index.ledger, edited) == {"add": [], "update": [], "delete": []} and len(index.store.store) == len(edited)


def test_one_vector_for_two_documents_is_detected_and_the_missing_one_is_retried(chunks):
    emb = ShortEmbeddings(dim=64)
    index = index_of(chunks[:6], emb)
    emb.short = True
    new = [Document(page_content=f"새 문서 {n}", metadata={"source": "99_new.md", "chunk_id": f"99_new.md#{n}", "access": "all"}) for n in (1, 2)]
    with pytest.raises(isync.IndexMismatch, match="1/2"):
        index.sync([*chunks[:6], *new])
    assert list(index.ledger)[-1:] == [new[0].metadata["chunk_id"]] and new[1].metadata["chunk_id"] not in index.ledger  # only the stored one is recorded
    assert [d.metadata["chunk_id"] for d in index.docs.values()][-1] == new[0].metadata["chunk_id"]
    emb.short = False
    plan = index.sync([*chunks[:6], *new])  # the retry plans exactly the document that never made it
    assert [c.metadata["chunk_id"] for c in plan["add"]] == [new[1].metadata["chunk_id"]] and len(index.ledger) == 8


def test_a_short_embedder_cannot_mark_a_stale_version_as_updated(chunks):
    emb = ShortEmbeddings(dim=64)
    index = index_of(chunks[:6], emb)
    emb.short = True
    changed = [Document(page_content=c.page_content + " (개정)", metadata=c.metadata) for c in chunks[:2]] + chunks[2:6]
    with pytest.raises(isync.IndexMismatch):
        index.sync(changed)
    stale = [i for i, c in zip((c.metadata["chunk_id"] for c in chunks[:2]), changed[:2]) if index.ledger[i] != isync.content_hash(c)]
    assert len(stale) == 1  # the old version is still stored AND still recorded as the old one
    assert [c.metadata["chunk_id"] for c in isync.plan_reindex(index.ledger, changed)["update"]] == stale


def test_reconcile_drops_ledger_entries_the_store_lost_so_the_next_plan_redoes_them(chunks):
    index = index_of(chunks[:6])
    lost = chunks[3].metadata["chunk_id"]
    index.store.delete([lost])  # e.g. a restored or half-written store: the ledger still says "done"
    assert isync.plan_reindex(index.ledger, chunks[:6]) == {"add": [], "update": [], "delete": []}  # the ledger alone cannot see it
    assert index.reconcile() == [lost] and lost not in index.docs
    plan = index.sync(chunks[:6])
    assert [c.metadata["chunk_id"] for c in plan["add"]] == [lost] and lost in index.ledger and len(index.store.store) == 6


def test_mask_pii_covers_korean_formats():
    out = prod.mask_pii("010-1234-5678 / 01012345678 / kim@hanbit.example / 900101-1234567")
    assert out == "[전화번호] / [전화번호] / [이메일] / [주민번호]"
