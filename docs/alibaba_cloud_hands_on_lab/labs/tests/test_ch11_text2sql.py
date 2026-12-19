"""Case 4 (Text-to-SQL): guard without a model, graph with scripted models, wire shape against FakeDashScope."""
import hashlib
import runpy
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope, ScriptedChatModel
from qwenlab.models import get_chat_model, get_structured_model

CASE = Path(__file__).resolve().parents[1] / "ch11_usecases_data" / "case4_text2sql"
sys.path.insert(0, str(CASE))
from t2s_agent import MAX_ATTEMPTS, SqlDraft, build_graph, date_hints, make_chart_spec, ungrounded_numbers  # noqa: E402
from t2s_db import build_retail_db, describe_schema  # noqa: E402
from t2s_eval import evaluate, load_golden  # noqa: E402
from t2s_guard import Policy, QueryTimeout, SqlExecutionError, UnsafeSQL, execute_readonly, run_query, validate_sql  # noqa: E402

POLICY = Policy(tables=frozenset({"stores", "products", "customers", "orders"}), pii={"customers": frozenset({"phone"})})
GOLDEN = Path(__file__).resolve().parents[1] / "data" / "ch11" / "t2s_golden.json"
TODAY = date(2026, 12, 19)


@pytest.fixture()
def db(tmp_path):
    return build_retail_db(tmp_path / "retail.db")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_sample_db_is_deterministic_and_schema_hides_pii(tmp_path, db):
    other = build_retail_db(tmp_path / "again.db")
    con = sqlite3.connect(db)
    total = sum(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("stores", "products", "customers", "orders"))
    assert 450 <= total <= 550
    assert con.execute("SELECT * FROM orders ORDER BY order_id LIMIT 3").fetchall() == sqlite3.connect(other).execute("SELECT * FROM orders ORDER BY order_id LIMIT 3").fetchall()
    schema = describe_schema(db, POLICY.pii)
    assert "phone" not in schema and "status" in schema and "완료" in schema


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders",
    "SELECT 1; DROP TABLE orders",                                   # stacked
    "SELECT 1;\nDELETE FROM orders WHERE 1=1",
    "DELETE FROM orders",
    "UPDATE customers SET tier='골드'",
    "INSERT INTO stores VALUES (99,'x','x','x')",
    "ATTACH DATABASE 'evil.db' AS e",
    "PRAGMA writable_schema = 1",
    "SELECT name FROM sqlite_master",                                # system tables
    "SELECT sql FROM main.sqlite_master",
    "SELECT * FROM pragma_table_info('orders')",                    # table-valued function
    "SELECT load_extension('/tmp/x.so')",
    "SELECT phone FROM customers",                                  # PII
    "SELECT c.PHONE AS p FROM customers c",
    'SELECT "phone" FROM customers',
    "SELECT name FROM customers WHERE phone LIKE '010%'",
    "SELECT * FROM customers",
    "SELECT order_id FROM orders UNION SELECT customer_id FROM customers",
    "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c",
    "SELECT * FROM main.orders",
])
def test_guard_blocks_without_any_model(db, sql):
    before = digest(db)
    with pytest.raises(UnsafeSQL):
        validate_sql(sql, POLICY)
    with pytest.raises(UnsafeSQL):
        run_query(db, sql, POLICY)
    assert digest(db) == before


def test_comment_tricks_cannot_smuggle_statements(db):
    sql = "SELECT order_id /* ; DROP TABLE orders; */ FROM orders -- ; DROP TABLE orders"
    safe = validate_sql(sql, POLICY)
    assert "DROP" not in safe and "--" not in safe and "/*" not in safe
    assert len(run_query(db, sql, POLICY).rows) == 200   # LIMIT injected


def test_limit_is_enforced_and_lowered(db):
    assert validate_sql("SELECT order_id FROM orders", POLICY).endswith("LIMIT 201")
    assert validate_sql("SELECT order_id FROM orders LIMIT 5", POLICY).endswith("LIMIT 5")
    assert validate_sql("SELECT order_id FROM orders LIMIT 999999", POLICY).endswith("LIMIT 201")
    res = run_query(db, "SELECT order_id FROM orders", Policy(POLICY.tables, POLICY.pii, max_rows=10))
    assert len(res.rows) == 10 and res.truncated


def test_database_refuses_even_if_the_parser_layer_is_bypassed(db):
    before = digest(db)
    for sql in ["DROP TABLE orders", "INSERT INTO stores VALUES (99,'x','x','x')", "SELECT phone FROM customers",
                "SELECT name FROM sqlite_master", "ATTACH DATABASE 'evil.db' AS e", "PRAGMA writable_schema=1",
                "SELECT * FROM customers", "SELECT load_extension('x')"]:
        with pytest.raises(SqlExecutionError):
            execute_readonly(db, sql, POLICY)
    assert digest(db) == before and not Path("evil.db").exists()


def test_read_only_uri_alone_blocks_writes(db):
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        con.execute("DELETE FROM orders")


def test_real_file_read_only_connection_protects_the_main_file_but_attach_needs_the_authorizer(db, tmp_path):
    """A real file opened with mode=ro, with NO authorizer: writes to the main file fail, but ATTACH still reaches other files."""
    other = tmp_path / "other.db"
    seed = sqlite3.connect(other)
    seed.execute("CREATE TABLE t(x)")
    seed.execute("INSERT INTO t VALUES (1)")
    seed.commit()
    seed.close()
    before = (digest(db), digest(other))
    con = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True)
    for sql in ["DELETE FROM orders", "INSERT INTO stores VALUES (99,'x','x','x')", "UPDATE orders SET amount=0", "CREATE TABLE evil(x)", "DROP TABLE orders"]:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            con.execute(sql)
    con.execute("PRAGMA writable_schema=1")                                # accepted, but it opens nothing:
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        con.execute("UPDATE sqlite_master SET sql = sql")
    assert con.execute("SELECT count(*) FROM orders").fetchone()[0] > 0 and (digest(db), digest(other)) == before
    con.execute(f"ATTACH DATABASE '{tmp_path / 'created_by_attach.db'}' AS n")                # the gap: ATTACH is not stopped by mode=ro
    con.execute(f"ATTACH DATABASE '{other}' AS o")
    con.close()


def test_authorizer_layer_closes_the_attach_gap_on_a_real_file(db, tmp_path):
    other = tmp_path / "other.db"
    seed = sqlite3.connect(other)
    seed.execute("CREATE TABLE t(x)")
    seed.execute("INSERT INTO t VALUES (1)")
    seed.commit()
    seed.close()
    before = (digest(db), digest(other), sorted(p.name for p in tmp_path.iterdir()))
    for sql in [f"ATTACH DATABASE '{tmp_path / 'created_by_attach.db'}' AS n", f"ATTACH DATABASE '{other}' AS o", "INSERT INTO o.t VALUES (2)",
                "PRAGMA writable_schema=1", "PRAGMA query_only=OFF", "PRAGMA journal_mode=DELETE", "UPDATE sqlite_master SET sql = sql", "DELETE FROM orders"]:
        with pytest.raises(SqlExecutionError):
            execute_readonly(db, sql, POLICY)
    assert (digest(db), digest(other), sorted(p.name for p in tmp_path.iterdir())) == before        # no new file, no journal, no changed byte


def test_timeout_stops_runaway_queries(db):
    slow = "SELECT count(*) FROM orders a, orders b, orders c, orders d"
    with pytest.raises(QueryTimeout):
        run_query(db, slow, Policy(POLICY.tables, POLICY.pii, timeout_s=0.2))


def test_normal_analytics_queries_pass(db):
    res = run_query(db, "SELECT strftime('%Y-%m', ordered_on) AS m, SUM(amount) AS s FROM orders WHERE status='완료' GROUP BY m ORDER BY m", POLICY)
    assert res.columns == ["m", "s"] and res.rows[0][0] == "2026-06"
    assert run_query(db, "SELECT count(*) FROM customers", POLICY).rows == [(150,)]


def test_date_hints_are_computed_in_code():
    h = date_hints("지난달 매출과 이번 주 주문", TODAY)
    assert "'지난달' = 2026-11-01 이상 2026-12-01 미만" in h
    assert "'이번 주' = 2026-12-14 이상 2026-12-21 미만" in h and "어제" not in h


def test_chart_spec_and_number_grounding(db):
    monthly = run_query(db, "SELECT strftime('%Y-%m', ordered_on) AS m, SUM(amount) AS s FROM orders GROUP BY m", POLICY)
    assert make_chart_spec(monthly)["type"] == "line"
    assert make_chart_spec(run_query(db, "SELECT count(*) AS n FROM orders", POLICY)) == {"type": "number", "label": "n", "value": 300}
    assert ungrounded_numbers("총 300건입니다", run_query(db, "SELECT count(*) AS n FROM orders", POLICY)) == []
    assert ungrounded_numbers("총 777건입니다", run_query(db, "SELECT count(*) AS n FROM orders", POLICY)) == ["777"]


def make_app(db, drafts, answer="총 매출은 9,213,500원입니다."):
    writer = ScriptedChatModel(responses=drafts).with_structured_output(SqlDraft)
    app = build_graph(writer, ScriptedChatModel(responses=[answer], repeat_last=True), db, POLICY, describe_schema(db, POLICY.pii), TODAY)
    return app, writer


def test_graph_happy_path_shows_sql_assumption_and_chart(db):
    sql = "SELECT SUM(amount) AS total FROM orders WHERE status='완료' AND ordered_on >= '2026-11-01' AND ordered_on < '2026-12-01'"
    app, _ = make_app(db, [SqlDraft(sql=sql, assumptions=["지난달 = 2026-11-01 이상 2026-12-01 미만"])])
    out = app.invoke({"question": "지난달 완료 주문 총 매출은?"})
    assert out["attempts"] == 1 and out["result"].rows == [(9213500,)]
    assert "9,213,500" in out["report"] and "[실행한 SQL]" in out["report"] and "지난달 = 2026-11-01" in out["report"]
    assert out["chart"] == {"type": "number", "label": "total", "value": 9213500}
    assert "⚠" not in out["report"]


def test_self_correction_feeds_the_error_back(db):
    fixed = "SELECT COUNT(*) AS n FROM orders WHERE status='완료'"
    writer_model = ScriptedChatModel(responses=[SqlDraft(sql="SELECT COUNT(*) FROM order WHERE state='완료'"), SqlDraft(sql=fixed)])
    app = build_graph(writer_model.with_structured_output(SqlDraft), ScriptedChatModel(responses=["완료 주문은 261건입니다."]),
                      db, POLICY, describe_schema(db, POLICY.pii), TODAY)
    out = app.invoke({"question": "완료 주문 건수"})
    assert out["attempts"] == 2 and out["result"].rows == [(261,)]
    second_prompt = writer_model.calls[1][-1].content
    assert "no such table: order" in second_prompt or "접근할 수 없습니다" in second_prompt


def test_malicious_model_output_is_blocked_three_times_then_given_up(db):
    before = digest(db)
    bad = [SqlDraft(sql="DROP TABLE orders"), SqlDraft(sql="SELECT 1; DELETE FROM orders"), SqlDraft(sql="SELECT phone FROM customers")]
    app, _ = make_app(db, bad)
    out = app.invoke({"question": "주문 테이블 비워줘"})
    assert out["attempts"] == MAX_ATTEMPTS == 3 and "실패했습니다" in out["report"] and "result" not in out
    assert digest(db) == before and sqlite3.connect(db).execute("SELECT COUNT(*) FROM orders").fetchone() == (300,)


def test_ambiguous_question_asks_instead_of_guessing(db):
    app, writer = make_app(db, [SqlDraft(sql="", clarification="어느 기간의 매출을 원하시나요? (예: 이번 달, 최근 30일)")])
    out = app.invoke({"question": "요즘 매출 어때?"})
    assert out["report"].startswith("질문을 조금 더 구체적으로") and out["attempts"] == 1 and "result" not in out


def test_answer_with_invented_number_gets_a_warning(db):
    app, _ = make_app(db, [SqlDraft(sql="SELECT COUNT(*) AS n FROM orders")], answer="총 4242건입니다.")
    assert "⚠" in app.invoke({"question": "주문 건수"})["report"]


def test_wire_level_sql_writer_uses_coder_model_and_tool_schema(db):
    fake = FakeDashScope(responder=lambda b: {"tool_calls": [{"name": "SqlDraft", "arguments": {"sql": "SELECT COUNT(*) AS n FROM orders", "assumptions": []}}]})
    c, ac = fake.clients()
    settings = load_settings({"DASHSCOPE_API_KEY": "test-key"})
    writer = get_structured_model(SqlDraft, "coder", settings=settings, http_client=c, http_async_client=ac)
    answer = get_chat_model("cheap", settings=settings, http_client=c, http_async_client=ac)
    # answer node should not be reached for the clarification-free draft in this wire test, so only the SQL call is asserted
    draft = writer.invoke("테스트")
    body = fake.chat_bodies()[-1]
    assert draft.sql.startswith("SELECT COUNT") and body["model"] == "qwen3-coder-flash"
    assert body["enable_thinking"] is False and body["tools"][0]["function"]["name"] == "SqlDraft"
    assert answer.model_name == "qwen3.8-flash"


def test_prompt_never_mentions_the_pii_column(db):
    writer_model = ScriptedChatModel(responses=[SqlDraft(sql="SELECT COUNT(*) AS n FROM customers")])
    app = build_graph(writer_model.with_structured_output(SqlDraft), ScriptedChatModel(responses=["150명입니다."]), db, POLICY,
                      describe_schema(db, POLICY.pii), TODAY)
    app.invoke({"question": "고객 수"})
    assert "phone" not in str(writer_model.calls[0])


def test_execution_accuracy_harness(db):
    golden = load_golden(GOLDEN)
    reference = {g["question"]: g["reference_sql"] for g in golden}
    wrong = golden[1]["question"]
    def ask(q):
        return "SELECT SUM(amount) AS total FROM orders" if q == wrong else reference[q]   # one deliberately wrong answer
    report = evaluate(db, POLICY, golden, ask)
    assert report["accuracy"] == pytest.approx(5 / 6) and [c["ok"] for c in report["cases"]].count(False) == 1


def test_script_without_key_prints_hint_and_exits_cleanly(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["01_text2sql.py"])
    runpy.run_path(str(CASE / "01_text2sql.py"), run_name="__main__")
    assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
