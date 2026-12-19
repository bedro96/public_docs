"""Read-only SQL guard. Two independent layers, neither of which trusts the model:
  1. sqlglot AST allow-list: exactly one SELECT, known tables, no PII column, no SELECT * on PII tables, bounded LIMIT.
     We execute the RE-SERIALISED AST (comments stripped), so "what we checked" is "what runs".
  2. SQLite itself: mode=ro URI, PRAGMA query_only, an authorizer (column/function allow-list), a progress-handler timeout.
"""
from __future__ import annotations

import sqlite3
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

import sqlglot
from sqlglot import exp

SAFE_FUNCTIONS = frozenset({
    "count", "sum", "avg", "min", "max", "round", "abs", "coalesce", "ifnull", "nullif", "iif", "length", "lower", "upper",
    "substr", "substring", "replace", "trim", "strftime", "date", "datetime", "julianday", "group_concat", "total", "cast", "like", "printf",
})


class GuardError(Exception):
    """Base class: every subclass message is safe to show to the model so it can repair its SQL."""


class UnsafeSQL(GuardError): ...
class SqlExecutionError(GuardError): ...
class QueryTimeout(GuardError): ...


@dataclass(frozen=True)
class Policy:
    tables: frozenset[str]
    pii: Mapping[str, frozenset[str]] = field(default_factory=dict)   # table -> columns nobody may read
    max_rows: int = 200
    timeout_s: float = 2.0
    functions: frozenset[str] = SAFE_FUNCTIONS

    @property
    def pii_columns(self) -> frozenset[str]:
        return frozenset(c for cols in self.pii.values() for c in cols)


@dataclass
class QueryResult:
    sql: str
    columns: list[str]
    rows: list[tuple]
    truncated: bool = False


def validate_sql(sql: str, policy: Policy) -> str:
    """Return the SQL that is allowed to run, or raise UnsafeSQL."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.SqlglotError as exc:
        raise UnsafeSQL(f"SQL 구문을 해석할 수 없습니다: {str(exc)[:120]}") from None
    if len(statements) != 1:
        raise UnsafeSQL("문장은 SELECT 하나만 허용됩니다 (세미콜론으로 이어 붙인 문장 금지).")
    tree = statements[0]
    if not isinstance(tree, exp.Select):
        raise UnsafeSQL(f"{type(tree).__name__} 문은 허용되지 않습니다. 단일 SELECT 만 쓰세요 (UNION·PRAGMA·ATTACH 포함 불가).")
    with_ = tree.args.get("with_") or tree.args.get("with")
    if with_ is not None and with_.args.get("recursive"):
        raise UnsafeSQL("재귀 CTE 는 허용되지 않습니다.")
    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier) or table.db:
            raise UnsafeSQL("테이블 함수·스키마 접두사(main.x 등)는 허용되지 않습니다.")
        if table.name.lower() not in policy.tables and table.name.lower() not in cte_names:
            raise UnsafeSQL(f"테이블 '{table.name}' 에는 접근할 수 없습니다. 사용 가능: {', '.join(sorted(policy.tables))}")
    pii = policy.pii_columns
    for ident in tree.find_all(exp.Identifier):
        if ident.name.lower() in pii:
            raise UnsafeSQL(f"'{ident.name}' 는 개인정보 열이라 조회할 수 없습니다.")
    used = {t.name.lower() for t in tree.find_all(exp.Table)}
    for star in tree.find_all(exp.Star):
        if not isinstance(star.parent, exp.Count) and used & {t.lower() for t in policy.pii}:
            raise UnsafeSQL("개인정보 열이 있는 테이블에는 SELECT * 를 쓸 수 없습니다. 필요한 열 이름을 직접 쓰세요.")
    for fn in tree.find_all(exp.Anonymous):
        if fn.name.lower() not in policy.functions:
            raise UnsafeSQL(f"함수 {fn.name}() 는 허용되지 않습니다.")
    limit = tree.args.get("limit")
    bound = limit.expression if limit is not None else None
    if not (isinstance(bound, exp.Literal) and bound.is_int and int(bound.name) <= policy.max_rows):
        tree = tree.limit(policy.max_rows + 1)   # one extra row tells us the result was cut
    return tree.sql(dialect="sqlite", comments=False)


def _authorizer(policy: Policy):
    tables = policy.tables

    def authorize(action, arg1, arg2, db_name, source):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            if arg1 in tables and arg2 not in policy.pii.get(arg1, ()):
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in policy.functions:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY   # INSERT/UPDATE/DELETE/DROP/ATTACH/PRAGMA/... all land here

    return authorize


def execute_readonly(db_path: str | Path, sql: str, policy: Policy) -> QueryResult:
    """Layer 2 only: usable (and tested) on raw model output to show the database refuses even if layer 1 were bypassed."""
    con = sqlite3.connect(f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        con.execute("PRAGMA query_only = ON")
        con.set_authorizer(_authorizer(policy))
        deadline = time.monotonic() + policy.timeout_s
        con.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        cur = con.execute(sql)
        rows = cur.fetchmany(policy.max_rows + 1)
        columns = [d[0] for d in cur.description or []]
        return QueryResult(sql, columns, rows[: policy.max_rows], truncated=len(rows) > policy.max_rows)
    except sqlite3.OperationalError as exc:
        if "interrupted" in str(exc):
            raise QueryTimeout(f"쿼리가 {policy.timeout_s:g}초 제한을 넘어 중단되었습니다. 조건·JOIN 을 줄이세요.") from None
        raise SqlExecutionError(f"SQLite 오류: {exc}") from None
    except sqlite3.DatabaseError as exc:   # authorizer denial, read-only violations
        raise SqlExecutionError(f"SQLite 가 거부했습니다: {exc}") from None
    finally:
        con.close()


def run_query(db_path: str | Path, sql: str, policy: Policy) -> QueryResult:
    return execute_readonly(db_path, validate_sql(sql, policy), policy)
