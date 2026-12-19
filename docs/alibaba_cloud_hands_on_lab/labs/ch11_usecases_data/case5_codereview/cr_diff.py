"""Unified-diff parsing, deterministic `ast` pre-checks and verification of (LLM) findings."""
from __future__ import annotations

import ast
import re
from typing import Literal

from pydantic import BaseModel, Field


class Finding(BaseModel):
    """코드 리뷰 지적 사항 하나."""
    file: str = Field(description="diff 에 나온 파일 경로")
    line: int = Field(description="새 파일 기준 줄 번호 (diff 에 'L12:' 처럼 표시된 번호)")
    severity: Literal["critical", "major", "minor", "info"]
    quote: str = Field(description="해당 줄의 코드 일부를 그대로 인용 (검증에 사용)")
    explanation_ko: str = Field(description="무엇이 왜 문제인지 한국어로 설명")
    suggested_patch: str = Field(default="", description="고친 코드 한 줄 이상")
    source: Literal["static", "llm", "both"] = "llm"


def parse_diff(text: str) -> dict[str, dict[int, str]]:
    """Return {file: {new_line_number: text}} for added/context lines (removed lines have no new number)."""
    files: dict[str, dict[int, str]] = {}
    current, new_no = None, 0
    for raw in text.splitlines():
        if raw.startswith("+++ "):
            current = raw[4:].removeprefix("b/")
            files.setdefault(current, {})
        elif (m := re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw)):
            new_no = int(m.group(1))
        elif current and raw[:1] in ("+", " ") and not raw.startswith("+++"):
            files[current][new_no] = raw[1:]
            new_no += 1
    return files


def numbered(files: dict[str, dict[int, str]]) -> str:
    """Prompt view of the diff: every line prefixed with the number the model must cite."""
    return "\n".join(f"### {name}\n" + "\n".join(f"L{no}: {txt}" for no, txt in lines.items()) for name, lines in files.items())


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s)


def verify_findings(findings: list[Finding], files: dict[str, dict[int, str]]) -> tuple[list[Finding], list[tuple[Finding, str]]]:
    """Keep only findings whose file+line exist and whose quote really appears on that line (or the one before/after)."""
    kept, dropped, seen = [], [], set()
    for f in findings:
        lines = files.get(f.file)
        if lines is None:
            dropped.append((f, "없는 파일"))
        elif f.line not in lines:
            dropped.append((f, "없는 줄 번호"))
        elif not f.quote.strip() or not any(_norm(f.quote) in _norm(lines.get(n, "")) for n in (f.line - 1, f.line, f.line + 1)):
            dropped.append((f, "인용문 불일치"))
        elif (f.file, f.line) in seen:
            dropped.append((f, "같은 줄 중복"))
        else:
            seen.add((f.file, f.line))
            kept.append(f)
    return kept, dropped


def static_findings(file: str, source: str) -> list[Finding]:
    """Rules that need no model: they cannot be talked out of a finding by a comment in the diff."""
    tree = ast.parse(source)
    lines = source.splitlines()
    out: list[Finding] = []

    def add(node, severity, explanation, patch):
        out.append(Finding(file=file, line=node.lineno, severity=severity, quote=lines[node.lineno - 1].strip(),
                           explanation_ko=explanation, suggested_patch=patch, source="static"))

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults + [d for d in node.args.kw_defaults if d]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    add(default, "major", "기본 인자로 가변 객체를 쓰면 호출 사이에 값이 공유됩니다.", "tags=None 으로 받고 함수 안에서 `tags = [] if tags is None else tags`")
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            add(node, "major", "bare except 는 KeyboardInterrupt 와 실제 버그까지 삼킵니다.", "except OSError: (예상하는 예외만 지정하고 로그를 남기세요)")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr in ("execute", "executemany") and node.args:
                q = node.args[0]
                if isinstance(q, (ast.JoinedStr, ast.BinOp)):
                    add(node, "critical", "SQL 문자열을 이어 붙이면 SQL 인젝션이 가능합니다.", 'cur.execute("... WHERE name = ?", (name,))')
            if isinstance(fn, ast.Attribute) and fn.attr in ("now", "utcnow") and not node.args and not node.keywords:
                add(node, "major", "시간대 없는(naive) 시각입니다. UTC 로 저장된 값과 비교하면 9시간(KST) 어긋납니다.", "datetime.now(timezone.utc)")
            if isinstance(fn, ast.Name) and fn.id == "range" and node.args and isinstance(node.args[-1], ast.BinOp) \
                    and isinstance(node.args[-1].op, ast.Add) and isinstance(node.args[-1].left, ast.Call) \
                    and getattr(node.args[-1].left.func, "id", "") == "len":
                add(node, "critical", "range(len(x) + 1) 은 마지막에 범위를 한 칸 넘어 IndexError 를 냅니다.", "for row in rows:")
    return sorted(out, key=lambda f: f.line)


def run_static_checks(files: dict[str, dict[int, str]]) -> list[Finding]:
    """Added files only: the new-file diff is the whole file, so `ast` can parse it. (For partial hunks, fetch the full file first.)"""
    found: list[Finding] = []
    for name, lines in files.items():
        if name.endswith(".py"):
            source = "\n".join(lines.get(n, "") for n in range(1, max(lines) + 1))
            found += static_findings(name, source)
    return found
