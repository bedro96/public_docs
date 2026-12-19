"""Syntax highlighting for the handbook: Pygments tokens -> per-line HTML with a small, theme-able class set.

Why our own line splitter instead of HtmlFormatter(linenos=...): we need
  * one <span class="l"> per source line (CSS counters draw the numbers, so they cannot be selected or copied),
  * the whole file lexed once, then sliced for `lines=a-b` (a slice that starts inside a docstring still colours correctly),
  * a handful of semantic classes (t-k, t-s, ...) that map to CSS variables for light and dark.
"""
from __future__ import annotations

import html
import os
from pathlib import Path

from pygments import lex
from pygments.lexers import get_lexer_by_name, get_lexer_for_filename
from pygments.token import Token
from pygments.util import ClassNotFound

# language label shown in the header, keyed by Pygments lexer alias
LANG_LABELS = {
    "python": "Python", "bash": "Bash", "console": "Shell", "json": "JSON", "yaml": "YAML", "toml": "TOML", "ini": "INI",
    "properties": "ENV", "text": "Text", "sql": "SQL", "javascript": "JavaScript", "typescript": "TypeScript",
    "markdown": "Markdown", "diff": "Diff", "html": "HTML", "css": "CSS", "powershell": "PowerShell", "docker": "Dockerfile",
}
# fence-info aliases -> pygments alias
ALIASES = {
    "py": "python", "python3": "python", "sh": "bash", "shell": "bash", "zsh": "bash", "env": "properties", "dotenv": "properties",
    "yml": "yaml", "js": "javascript", "ts": "typescript", "md": "markdown", "output": "text", "txt": "text", "plain": "text",
    "shell-session": "console", "terminal": "console", "ps1": "powershell", "dockerfile": "docker", "jsonc": "json",
}
SUFFIX_LANG = {".env": "properties", ".example": "properties", ".txt": "text", ".csv": "text", ".cfg": "ini"}


def tok_class(tt) -> str | None:
    """Collapse Pygments' ~100 token types into 12 semantic classes (see .t-* in style.css)."""
    if tt in Token.Comment:
        return "c"
    if tt in Token.Literal.String.Doc:
        return "c"
    if tt in Token.Literal.String:
        return "s"
    if tt in Token.Literal.Number:
        return "n"
    if tt in Token.Keyword.Constant:
        return "b"
    if tt in Token.Keyword:
        return "k"
    if tt in Token.Operator.Word:
        return "k"
    if tt in Token.Operator:
        return "o"
    if tt in Token.Name.Builtin:
        return "b"
    if tt in Token.Name.Function:
        return "f"
    if tt in Token.Name.Class or tt in Token.Name.Exception:
        return "t"
    if tt in Token.Name.Decorator:
        return "d"
    if tt in Token.Name.Attribute or tt in Token.Name.Tag:
        return "a"
    if tt in Token.Name.Variable:
        return "v"
    if tt in Token.Generic.Prompt:
        return "p"
    if tt in Token.Generic.Heading or tt in Token.Generic.Subheading:
        return "f"
    if tt in Token.Generic.Deleted:
        return "k"
    if tt in Token.Generic.Inserted:
        return "s"
    if tt in Token.Error or tt in Token.Generic.Error:
        return "e"
    return None


def lexer_for(lang: str | None, filename: str | None = None):
    """Return a Pygments lexer or None (plain text)."""
    name = (lang or "").strip().lower()
    name = ALIASES.get(name, name)
    if name:
        try:
            return get_lexer_by_name(name, stripnl=False, ensurenl=True)
        except ClassNotFound:
            return None
    if filename:
        base = os.path.basename(filename)
        suffix = Path(base).suffix.lower()
        if base.startswith(".env") or suffix in SUFFIX_LANG:
            return get_lexer_by_name(SUFFIX_LANG.get(suffix, "properties"), stripnl=False, ensurenl=True)
        try:
            return get_lexer_for_filename(base, stripnl=False, ensurenl=True)
        except ClassNotFound:
            return None
    return None


def lang_label(lexer, fallback: str = "") -> str:
    if lexer is None:
        return fallback or "Text"
    alias = lexer.aliases[0] if lexer.aliases else ""
    return LANG_LABELS.get(alias, lexer.name)


def highlight_lines(code: str, lexer) -> list[str]:
    """HTML for each line of `code` (no trailing newline characters). Token spans never cross a line boundary."""
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    n_lines = len(code.rstrip("\n").split("\n")) if code.strip("\n") != "" else 0
    if n_lines == 0:
        return []
    if lexer is None:
        return [html.escape(line, quote=False) for line in code.rstrip("\n").split("\n")]

    lines: list[list[tuple[str | None, str]]] = [[]]
    for ttype, value in lex(code, lexer):
        cls = tok_class(ttype)
        parts = value.split("\n")
        for i, part in enumerate(parts):
            if i > 0:
                lines.append([])
            if part:
                row = lines[-1]
                if row and row[-1][0] == cls:  # merge neighbours with the same class: fewer spans, smaller file
                    row[-1] = (cls, row[-1][1] + part)
                else:
                    row.append((cls, part))
    out = []
    for row in lines[:n_lines]:
        chunks = []
        for cls, text in row:
            esc = html.escape(text, quote=False)
            chunks.append(f'<span class="t-{cls}">{esc}</span>' if cls else esc)
        out.append("".join(chunks))
    while len(out) < n_lines:
        out.append("")
    return out
