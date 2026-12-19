"""Markdown -> HTML for one chapter, with the lab's extra syntax (see SPEC.md section 5).

Everything that can go wrong in an author's file is reported as `file:line: message` through Ctx.error() so that
`build.py --check` can list all problems at once. Rendering never writes inline `style` attributes (the page CSP forbids them).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.tasklists import tasklists_plugin

import codeblock
import dotsvg
from ui import BADGES, CALLOUTS, badge, icon

STATUSES = tuple(BADGES)
DIRECTIVES = ("code", "run", "output")
CODE_KEYS = ("status", "title", "lines", "lang")
HTML_INLINE_OK = re.compile(r"^</?(kbd|br|sub|sup|mark|wbr|abbr|small)(\s+title=\"[^\"<>]*\")?\s*/?>$", re.I)
DIRECTIVE_START = re.compile(r"\{\{\s*([A-Za-z_][\w-]*)\s*:")
SOURCE_OPEN = re.compile(r"\((?:출처|Source)\s*[:：]", re.I)
CHAPTER_LINK = re.compile(r"^(?:\.{1,2}/)*(?:chapters/)?((\d+)-[^/#?]+\.md)(?:#(.*))?$")
TASK_HTML = re.compile(r'^(</?label>|<input class="task-list-item-checkbox"[^<>]*>)$')
LEVELS = ("입문", "중급", "고급")


@dataclass
class CodeRef:
    path: str
    chapter_key: str
    chapter_num: str
    chapter_title: str
    status: str
    title: str
    start: int
    end: int
    total: int
    anchor: str
    file: str
    line: int


@dataclass
class Heading:
    level: int  # rendered level (h3 for a markdown ##)
    id: str
    text: str


@dataclass
class Ctx:
    root: Path
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ids: set[str] = field(default_factory=set)
    links: list[tuple[str, int, str, str | None, str]] = field(default_factory=list)  # file, line, chapter_key, target_key, frag
    codes: list[CodeRef] = field(default_factory=list)
    counter_starts: set[int] = field(default_factory=set)
    display_text: list[str] = field(default_factory=list)
    chapter_files: dict[int, str] = field(default_factory=dict)  # chapter number -> file name, filled by build.py before rendering
    file_cache: dict[str, tuple] = field(default_factory=dict)
    dot_count: int = 0
    diagram_floors: set[int] = field(default_factory=set)  # minimum readable widths (px) of the diagrams -> generated `.dw-N` rules

    def error(self, file: str, line: int | None, msg: str) -> None:
        self.errors.append(f"{file}:{line if line else 1}: error: {msg}")

    def warn(self, file: str, line: int | None, msg: str) -> None:
        self.warnings.append(f"{file}:{line if line else 1}: warning: {msg}")

    def unique_id(self, want: str) -> str:
        base, n, cand = want, 2, want
        while cand in self.ids:
            cand = f"{base}-{n}"
            n += 1
        self.ids.add(cand)
        return cand


def slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", text.strip().lower(), flags=re.UNICODE).replace("_", " ")
    s = re.sub(r"[\s-]+", "-", s).strip("-")
    return s or "section"


def parse_front_matter(text: str, rel: str, ctx: Ctx) -> tuple[dict[str, str], str, int]:
    """Return (meta, body, n_front_matter_lines). Body keeps blank lines in place of the front matter so token.map = file lines."""
    text = text.replace("\r\n", "\n").lstrip("\ufeff")
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text, 0
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        ctx.error(rel, 1, "front matter 가 `---` 로 닫히지 않았습니다")
        return {}, text, 0
    meta: dict[str, str] = {}
    for i in range(1, end):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if ":" not in raw:
            ctx.error(rel, i + 1, f"front matter 줄이 `key: value` 형식이 아닙니다: {raw.strip()!r}")
            continue
        k, v = raw.split(":", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        k = k.strip().lower()
        if k not in ("title", "subtitle", "minutes", "level"):
            ctx.warn(rel, i + 1, f"알 수 없는 front matter 키 `{k}` (무시)")
            continue
        meta[k] = v
    return meta, "\n" * (end + 1) + "\n".join(lines[end + 1:]), end + 1


# --------------------------------------------------------------------------------------------- block rule: {{directive}}
def _directive_rule(state, start, end, silent):
    if state.sCount[start] - state.blkIndent >= 4:
        return False
    pos, mx = state.bMarks[start] + state.tShift[start], state.eMarks[start]
    first = state.src[pos:mx]
    if not first.startswith("{{"):
        return False
    if state.level or state.blkIndent:
        return False  # directives live at top level only (not in a list or quote); the post-check reports misplaced ones
    last = start
    if first.rstrip().endswith("}}") and len(first.strip()) >= 4:
        body = first.strip()
    else:
        found = None
        for ln in range(start + 1, end):
            s = state.src[state.bMarks[ln]:state.eMarks[ln]]
            if s.strip() == "}}":
                found = ln
                break
        if found is None:
            for ln in range(start + 1, end):
                if state.src[state.bMarks[ln]:state.eMarks[ln]].rstrip().endswith("}}"):
                    found = ln
                    break
        if found is None:
            if not silent:
                tok = state.push("directive", "", 0)
                tok.meta = {"name": None, "body": first, "line": start + 1, "error": "`{{` 지시문이 `}}` 로 닫히지 않았습니다"}
                tok.map = [start, start + 1]
                state.line = start + 1
            return True
        last = found
        body = "\n".join(state.src[state.bMarks[ln]:state.eMarks[ln]] for ln in range(start, last + 1)).strip()
    if silent:
        return True
    m = re.fullmatch(r"\{\{\s*([A-Za-z_][\w-]*)\s*:(.*)\}\}", body, re.S)
    tok = state.push("directive", "", 0)
    tok.map = [start, last + 1]
    if not m:
        tok.meta = {"name": None, "body": body, "line": start + 1, "error": "지시문 형식이 틀렸습니다 (`{{name: ...}}`)"}
    else:
        tok.meta = {"name": m.group(1).lower(), "body": m.group(2), "line": start + 1}
    state.line = last + 1
    return True


# --------------------------------------------------------------------------------------------- the renderer
class ChapterRenderer:
    def __init__(self, ctx: Ctx):
        self.ctx = ctx
        md = MarkdownIt("commonmark", {"html": True, "linkify": False, "typographer": False}).enable(["table", "strikethrough"])
        md.use(tasklists_plugin, enabled=True, label=True)
        md.block.ruler.before("fence", "directive", _directive_rule)
        md.core.ruler.push("lab_post", self._core_rule)
        r = md.renderer.rules
        r["directive"] = self._r_directive
        r["fence"] = self._r_fence
        r["code_block"] = self._r_code_block
        r["heading_open"] = self._r_heading_open
        r["heading_close"] = self._r_heading_close
        r["callout_open"] = self._r_callout_open
        r["callout_close"] = lambda t, i, o, e: "</div></div>\n"
        r["table_open"] = lambda t, i, o, e: '<div class="table-wrap" role="group" aria-label="표 (가로 스크롤 가능)" tabindex="0"><table>\n'
        r["table_close"] = lambda t, i, o, e: "</table></div>\n"
        r["th_open"] = self._r_cell("th")
        r["td_open"] = self._r_cell("td")
        r["link_open"] = self._r_link_open
        r["link_close"] = self._r_link_close
        r["html_block"] = lambda t, i, o, e: ""
        r["html_inline"] = lambda t, i, o, e: t[i].content
        r["image"] = lambda t, i, o, e: ""
        r["hardbreak"] = lambda t, i, o, e: "<br>\n"
        self.md = md

    # ---- public
    def render(self, body: str, rel: str, key: str, extra: dict | None = None) -> tuple[str, list[Heading], dict]:
        env = {"rel": rel, "key": key, "headings": [], "n_code": 0, "first_h1": None, "title_seen": False, **(extra or {})}
        out = self.md.render(body, env)
        return out, env["headings"], env

    # ---- core post-processing: callouts, headings, links, source notes, validation
    def _core_rule(self, state):
        env, ctx = state.env, self.ctx
        rel, toks = env["rel"], state.tokens

        # unclosed fences: markdown-it silently runs a fence to the end of the file
        src_lines = state.src.split("\n")
        for t in toks:
            if t.type == "fence" and t.map:
                last = src_lines[t.map[1] - 1] if 0 <= t.map[1] - 1 < len(src_lines) else ""
                closer = re.fullmatch(r"\s{0,3}" + re.escape(t.markup[:1]) + "{" + str(len(t.markup)) + ",}\\s*", last)
                if not closer or t.map[1] - t.map[0] < 2:
                    ctx.error(rel, t.map[0] + 1, f"코드 펜스 `{t.markup}` 가 닫히지 않았습니다")
            elif t.type == "html_block" and not t.content.strip().startswith("<!--"):
                ctx.error(rel, (t.map[0] + 1) if t.map else 1, "HTML 블록은 쓸 수 없습니다 (주석 `<!-- -->` 만 허용)")

        # `%% alt: ...` / `%% caption: ...` paragraph right before a ```dot fence
        i = 0
        while i < len(toks) - 3:
            if toks[i].type == "paragraph_open" and toks[i + 1].type == "inline" and re.match(r"^\s*%%", toks[i + 1].content):
                lines = [ln.strip() for ln in toks[i + 1].content.split("\n")]
                nxt = toks[i + 3]
                pend = {}
                for ln in lines:
                    m = re.match(r"^%%\s*(alt|caption)\s*:\s*(.*)$", ln)
                    if m:
                        pend[m.group(1)] = m.group(2).strip()
                    else:
                        ctx.error(rel, (toks[i].map[0] + 1) if toks[i].map else 1, f"`%%` 줄은 `%% alt: 설명` 또는 `%% caption: 설명` 형식이어야 합니다: {ln!r}")
                if nxt.type == "fence" and nxt.info.strip().split()[:1] and nxt.info.strip().split()[0].lower() in ("dot", "graphviz", "gv"):
                    nxt.meta = {**(nxt.meta or {}), "pending": pend}
                else:
                    ctx.error(rel, (toks[i].map[0] + 1) if toks[i].map else 1, "`%% alt:` 줄 바로 다음에는 ```dot 블록이 와야 합니다")
                del toks[i:i + 3]
                continue
            i += 1

        # callouts: > [!NOTE] ... turns a blockquote into a labelled box
        i = 0
        while i < len(toks):
            t = toks[i]
            if t.type == "blockquote_open" and i + 2 < len(toks) and toks[i + 1].type == "paragraph_open" and toks[i + 2].type == "inline":
                inline = toks[i + 2]
                m = re.match(r"\[!([A-Za-z]+)\][ \t]*", inline.content)
                if m:
                    kind = m.group(1).upper()
                    line = (t.map[0] + 1) if t.map else 1
                    if kind not in CALLOUTS:
                        ctx.error(rel, line, f"알 수 없는 callout `[!{m.group(1)}]` (허용: {', '.join(CALLOUTS)})")
                    else:
                        depth, j = 0, i
                        while j < len(toks):
                            if toks[j].type == "blockquote_open":
                                depth += 1
                            elif toks[j].type == "blockquote_close":
                                depth -= 1
                                if depth == 0:
                                    break
                            j += 1
                        t.type, t.meta = "callout_open", {"kind": kind}
                        if j < len(toks):
                            toks[j].type = "callout_close"
                        self._strip_marker(inline, m)
                        if not inline.children:
                            del toks[i + 1:i + 4]  # paragraph_open, inline, paragraph_close
                            j -= 3
                        if j <= i + 1:
                            ctx.error(rel, line, f"[!{kind}] callout 에 내용이 없습니다 (`> [!{kind}] 내용` 형식)")
            i += 1

        slug_counts: dict[str, int] = {}
        in_callout = 0
        for idx, t in enumerate(toks):
            if t.type == "callout_open":
                in_callout += 1
            elif t.type == "callout_close":
                in_callout -= 1
            elif t.type == "heading_open":
                self._heading(t, toks[idx + 1], env, slug_counts)
            elif t.type == "inline":
                self._inline_checks(t, env, in_callout)

    def _strip_marker(self, inline: Token, m: re.Match) -> None:
        inline.content = inline.content[m.end():]
        ch = inline.children or []
        if ch and ch[0].type == "text":
            ch[0].content = re.sub(r"^\[![A-Za-z]+\][ \t]*", "", ch[0].content)
            if not ch[0].content:
                ch.pop(0)
        if ch and ch[0].type in ("softbreak", "hardbreak"):
            ch.pop(0)
        inline.children = ch

    def _heading(self, t: Token, inline: Token, env: dict, slug_counts: dict) -> None:
        ctx, rel, key = self.ctx, env["rel"], env["key"]
        md_level = int(t.tag[1])
        text = inline.content.strip()
        line = (t.map[0] + 1) if t.map else 1
        if md_level == 1:
            if not env["title_seen"] and env["first_h1"] is None:
                env["first_h1"] = text
                t.meta = {"drop": True}
                inline.children = []
                inline.content = ""
                return
            ctx.error(rel, line, "본문에서 `#` (h1) 는 쓰지 않습니다. 장 제목은 front matter `title:`, 절은 `##` 부터 시작하세요")
            t.meta = {"drop": True}
            return
        plain = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", text)
        last = env.get("last_md_level", 1)
        if md_level > last + 1:
            ctx.warn(rel, line, f"제목 단계가 건너뜁니다 (h{last} 다음 h{md_level})")
        env["last_md_level"] = md_level
        ident = ctx.unique_id(f"{key}-{slugify(plain)}")
        level = min(6, md_level + 1)
        t.meta = {"id": ident, "level": level, "plain": plain}
        t.tag = f"h{level}"
        env["headings"].append(Heading(level, ident, plain))
        if level == 3:
            ctx.display_text.append(plain)

    def _inline_checks(self, inline: Token, env: dict, in_callout: int) -> None:
        ctx, rel, key = self.ctx, env["rel"], env["key"]
        line = (inline.map[0] + 1) if inline.map else 1
        content = inline.content or ""
        if DIRECTIVE_START.search(content):
            ctx.error(rel, line, "지시문 `{{...}}` 은 목록·인용·문단 안이 아니라 맨 앞 칸, 앞뒤 빈 줄이 있는 한 줄(또는 여러 줄)로 써야 합니다")
        mm = re.match(r"\[!([A-Za-z]+)\]", content)
        if mm and not in_callout:
            ctx.error(rel, line, f"`[!{mm.group(1)}]` 는 `> [!{mm.group(1).upper()}] 내용` 처럼 `>` 인용 안에서만 callout 이 됩니다")
        if re.search(r"\[\^[^\]\s]+\]", content):
            ctx.warn(rel, line, "각주 문법 `[^1]` 은 지원하지 않습니다. `(출처: … · 확인일 2026-12-19)` 형식을 쓰세요")
        children = inline.children or []
        new_children: list[Token] = []
        stack: list[Token] = []
        src_depth = 0
        for ch in children:
            if ch.type == "image":
                ctx.error(rel, line, "이미지는 쓸 수 없습니다 (오프라인 단일 파일). 도식은 ```dot 블록으로 그리세요")
                continue
            if ch.type == "html_inline" and not (HTML_INLINE_OK.match(ch.content.strip()) or TASK_HTML.match(ch.content.strip())):
                ctx.error(rel, line, f"허용되지 않는 HTML `{ch.content.strip()[:40]}` (허용: kbd, br, sub, sup, mark, abbr, small, wbr)")
                continue
            if ch.type == "link_open":
                self._link(ch, env, line)
                stack.append(ch)
            elif ch.type == "link_close":
                opener = stack.pop() if stack else None
                ch.meta = {"ext": bool(opener is not None and opener.meta.get("ext"))}
            if ch.type == "text":
                src_depth = self._split_source(ch, new_children, src_depth)
                continue
            new_children.append(ch)
        if src_depth > 0:
            tok = Token("html_inline", "", 0)
            tok.content = "</span>"
            new_children.append(tok)
        inline.children = new_children

    def _split_source(self, tok: Token, out: list[Token], depth: int) -> int:
        """Wrap `(출처: ...)` in <span class="src"> (also across links). Returns the open-paren depth at the end of this token."""
        text, pos = tok.content, 0

        def emit(s: str) -> None:
            if s:
                t = Token("text", "", 0)
                t.content = s
                out.append(t)

        def html_tok(s: str) -> None:
            t = Token("html_inline", "", 0)
            t.content = s
            out.append(t)

        while pos < len(text):
            if depth == 0:
                m = SOURCE_OPEN.search(text, pos)
                if not m:
                    emit(text[pos:])
                    return 0
                emit(text[pos:m.start()])
                html_tok('<span class="src">')
                depth, pos = 1, m.start() + 1
                emit("(")
                continue
            j = pos
            while j < len(text) and depth > 0:
                if text[j] == "(":
                    depth += 1
                elif text[j] == ")":
                    depth -= 1
                j += 1
            emit(text[pos:j])
            if depth == 0:
                html_tok("</span>")
            pos = j
        return depth

    def _link(self, ch: Token, env: dict, line: int) -> None:
        ctx, rel, key = self.ctx, env["rel"], env["key"]
        href = (ch.attrGet("href") or "").strip()
        ch.meta = {"ext": False}
        if re.match(r"^https?://", href, re.I):
            ch.attrSet("rel", "noopener noreferrer")
            ch.attrSet("class", "ext")
            ch.meta["ext"] = True
        elif href.startswith("mailto:") or href.startswith("tel:"):
            pass
        elif href.startswith("#"):
            idx = len(ctx.links)
            ctx.links.append((rel, line, key, None, unquote(href[1:])))
            ch.attrSet("href", f"#@L{idx}@")
        else:
            m = CHAPTER_LINK.match(href)
            if m:
                num = int(m.group(2))
                if ctx.chapter_files.get(num) != m.group(1):
                    have = ctx.chapter_files.get(num)
                    ctx.error(rel, line, f"링크한 장 파일 `{m.group(1)}` 이 없습니다" + (f" (해당 번호의 파일은 `{have}`)" if have else ""))
                    ch.attrSet("href", "#")
                else:
                    idx = len(ctx.links)
                    ctx.links.append((rel, line, key, m.group(2), unquote(m.group(3) or "")))
                    ch.attrSet("href", f"#@L{idx}@")
            else:
                ctx.error(rel, line, f"상대 경로 링크 `{href}` 는 단일 HTML 안에서 열리지 않습니다 (코드 경로는 `인라인 코드`로, 다른 장은 `04-xxx.md` 로 링크하세요)")

    # ---- renderers
    def _r_link_open(self, tokens, idx, options, env):
        t = tokens[idx]
        attrs = "".join(f' {k}="{html.escape(str(v), quote=True)}"' for k, v in t.attrs.items())
        return f"<a{attrs}>"

    def _r_link_close(self, tokens, idx, options, env):
        if tokens[idx].meta.get("ext"):
            return f'{icon("ext")}<span class="sr"> (외부 링크)</span></a>'
        return "</a>"

    def _r_cell(self, tag: str):
        def render(tokens, idx, options, env):
            t = tokens[idx]
            cls = ""
            style = t.attrGet("style") or ""
            if "text-align:right" in style:
                cls = ' class="al-r"'
            elif "text-align:center" in style:
                cls = ' class="al-c"'
            scope = ' scope="col"' if tag == "th" else ""
            return f"<{tag}{scope}{cls}>"
        return render

    def _r_heading_open(self, tokens, idx, options, env):
        t = tokens[idx]
        if t.meta.get("drop"):
            return ""
        return f'<{t.tag} id="{html.escape(t.meta["id"])}">'

    def _r_heading_close(self, tokens, idx, options, env):
        open_tok = next(tokens[j] for j in range(idx - 1, -1, -1) if tokens[j].type == "heading_open")
        if open_tok.meta.get("drop"):
            return ""
        ident = html.escape(open_tok.meta["id"])
        return f'<a class="h-anchor" href="#{ident}" aria-label="이 절의 고정 링크">{icon("link")}</a></{open_tok.tag}>\n'

    def _r_callout_open(self, tokens, idx, options, env):
        kind = tokens[idx].meta["kind"]
        label, ico = CALLOUTS[kind]
        return (f'<div class="callout c-{kind.lower()}" role="note" aria-label="{label}">'
                f'<div class="callout-head">{icon(ico)}<span>{label}</span></div><div class="callout-body">')

    def _r_code_block(self, tokens, idx, options, env):
        t = tokens[idx]
        self.ctx.error(env["rel"], (t.map[0] + 1) if t.map else 1, "들여쓰기 코드 블록은 쓰지 않습니다. ``` 펜스나 {{code:}} 를 쓰세요")
        return ""

    def _r_fence(self, tokens, idx, options, env):
        t = tokens[idx]
        rel, ctx = env["rel"], self.ctx
        line = (t.map[0] + 1) if t.map else 1
        info = t.info.strip()
        lang = info.split()[0].lower() if info else ""
        code = t.content
        if lang in ("dot", "graphviz", "gv"):
            return self._dot(code, rel, line, t)
        lexer = codeblock.lexer_for(lang)
        label = codeblock.lang_label(lexer, lang or "text")
        lines = codeblock.highlight_lines(code, lexer)
        return self._code_figure(lines, fence=True, label=label, what=f"{label} 코드")

    def _dot(self, src: str, rel: str, line: int, tok: Token) -> str:
        ctx = self.ctx
        alt = caption = None
        out_lines = []
        for ln in src.split("\n"):
            m = re.match(r"^\s*%%\s*(alt|caption)\s*:\s*(.*)$", ln)
            if m:
                if m.group(1) == "alt":
                    alt = m.group(2).strip()
                else:
                    caption = m.group(2).strip()
                out_lines.append("")  # keep line numbers stable for dot error messages
            else:
                out_lines.append(ln)
        pending = tok.meta.get("pending") if tok.meta else None
        if pending:
            alt = alt or pending.get("alt")
            caption = caption or pending.get("caption")
        try:
            raw, warn = dotsvg.run_dot("\n".join(out_lines))
            svg, _w, floor_px = dotsvg.to_inline_svg(raw, alt)
        except dotsvg.DotError as e:
            ctx.error(rel, line + (e.dot_line or 0), str(e))
            return ""
        except Exception as e:  # malformed SVG etc.
            ctx.error(rel, line, f"dot 결과를 처리하지 못했습니다: {e}")
            return ""
        if warn:
            ctx.warn(rel, line, "dot: " + warn.splitlines()[0])
        ctx.dot_count += 1
        ctx.diagram_floors.add(floor_px)
        if not alt:
            ctx.warn(rel, line, "dot 블록에 `%% alt: 설명` 이 없어 노드 이름으로 대체 텍스트를 만들었습니다")
        return dotsvg.figure_html(svg, caption)

    # ---- directives
    def _r_directive(self, tokens, idx, options, env):
        t = tokens[idx]
        meta, rel, ctx = t.meta, env["rel"], self.ctx
        line = meta["line"]
        if meta.get("error"):
            ctx.error(rel, line, meta["error"])
            return ""
        name = meta["name"]
        if name == "code":
            return self._code(meta["body"], rel, line, env)
        if name == "run":
            return self._run(meta["body"], rel, line)
        if name == "output":
            return self._output(meta["body"], rel, line)
        ctx.error(rel, line, f"알 수 없는 지시문 `{{{{{name}:}}}}` (허용: {', '.join(DIRECTIVES)})")
        return ""

    def _tool_btn(self, kind: str, what: str) -> str:
        if kind == "copy":
            return (f'<button type="button" class="tool" data-copy data-what="{html.escape(what, quote=True)}" '
                    f'aria-label="복사: {html.escape(what, quote=True)}">{icon("copy")}<span class="t-lbl">복사</span></button>')
        return f'<button type="button" class="tool" data-wrap aria-pressed="false">{icon("wrap")}<span class="t-lbl">줄바꿈</span></button>'

    def _code_figure(self, lines: list[str], *, fence: bool, label: str = "", what: str = "코드", path: str = "", title: str = "",
                     status: str = "", rng: str = "", start: int = 1, anchor: str = "", total: int = 0) -> str:
        body = "".join(f'<span class="l">{ln}</span>' for ln in lines)
        esc = html.escape
        if fence:
            head = (f'<figcaption class="code-head"><div class="code-id"><span class="code-lang">{esc(label)}</span></div>'
                    f'<div class="code-tools">{self._tool_btn("copy", what)}</div></figcaption>')
            return (f'<figure class="code fence" data-copy-root>{head}<div class="code-body" role="group" '
                    f'aria-label="{esc(what, quote=True)}" tabindex="0"><pre><code>{body}</code></pre></div></figure>\n')
        digits = min(5, max(1, len(str(start + len(lines) - 1))))
        cls = f"gw-{digits}" + (f" cs-{start}" if start > 1 else "")
        rng_html = f' <span class="rng">· {rng}</span>' if rng else ""
        head = (f'<figcaption class="code-head"><div class="code-id">{badge(status)}<span class="code-title">{esc(title)}</span>'
                f'<span class="code-path">{esc(path)}{rng_html}</span></div>'
                f'<div class="code-tools">{self._tool_btn("wrap", what)}{self._tool_btn("copy", what)}</div></figcaption>')
        return (f'<figure class="code" id="{esc(anchor)}" data-path="{esc(path, quote=True)}" data-status="{status}" '
                f'data-title="{esc(title, quote=True)}" data-copy-root>{head}<div class="code-body" role="group" '
                f'aria-label="코드: {esc(title or path, quote=True)}" tabindex="0"><pre class="{cls}"><code>{body}</code></pre></div></figure>\n')

    def _load_file(self, path_s: str, rel: str, line: int):
        ctx = self.ctx
        if path_s in ctx.file_cache:
            return ctx.file_cache[path_s]
        target = (ctx.root / path_s)
        try:
            resolved = target.resolve()
            resolved.relative_to(ctx.root.resolve())
        except (ValueError, OSError):
            ctx.error(rel, line, f"코드 경로가 lab 폴더 밖을 가리킵니다: {path_s}")
            return None
        if not resolved.is_file():
            ctx.error(rel, line, f"{{{{code}}}} 파일이 없습니다: {path_s} (기준 폴더 {ctx.root})")
            return None
        try:
            text = resolved.read_text(encoding="utf-8").replace("\r\n", "\n")
        except (UnicodeDecodeError, OSError) as e:
            ctx.error(rel, line, f"코드 파일을 UTF-8 로 읽지 못했습니다: {path_s} ({e})")
            return None
        entry = (text, resolved)
        ctx.file_cache[path_s] = entry
        return entry

    def _code(self, body: str, rel: str, line: int, env: dict) -> str:
        ctx, key = self.ctx, env["key"]
        body = body.strip()
        parts = re.split(r"\s*\|\s*(?=\w+\s*=)", body)
        path_s, opts = parts[0].strip(), {}
        for p in parts[1:]:
            k, _, v = p.partition("=")
            k, v = k.strip().lower(), v.strip()
            if k not in CODE_KEYS:
                ctx.error(rel, line, f"{{{{code:}}}} 에 알 수 없는 옵션 `{k}` (허용: {', '.join(CODE_KEYS)})")
                continue
            opts[k] = v
        if not path_s:
            ctx.error(rel, line, "{{code:}} 에 파일 경로가 없습니다")
            return ""
        status = opts.get("status", "")
        if not status:
            ctx.error(rel, line, f"{{{{code: {path_s}}}}} 에 `status=` 가 없습니다 (허용: {', '.join(STATUSES)})")
            status = "illustrative"
        elif status not in STATUSES:
            ctx.error(rel, line, f"알 수 없는 status `{status}` (허용: {', '.join(STATUSES)})")
            status = "illustrative"
        loaded = self._load_file(path_s, rel, line)
        if loaded is None:
            return ""
        text, resolved = loaded
        lexer = codeblock.lexer_for(opts.get("lang"), path_s)
        lines_all = codeblock.highlight_lines(text, lexer)
        total = len(lines_all)
        a, b = 1, total
        rng = ""
        if "lines" in opts:
            m = re.fullmatch(r"(\d+)\s*(?:-\s*(\d+))?", opts["lines"])
            if not m:
                ctx.error(rel, line, f"lines= 형식이 틀렸습니다: `{opts['lines']}` (예: lines=10-40)")
            else:
                a = int(m.group(1))
                b = int(m.group(2) or m.group(1))
                if a < 1 or b < a or b > total:
                    ctx.error(rel, line, f"lines={opts['lines']} 가 파일 범위(1-{total})를 벗어났습니다: {path_s}")
                    a, b = 1, total
                else:
                    rng = f"{a}–{b}행" if b != a else f"{a}행"
        if total == 0:
            ctx.error(rel, line, f"코드 파일이 비어 있습니다: {path_s}")
            return ""
        env["n_code"] += 1
        anchor = ctx.unique_id(f"{key}-code-{env['n_code']}")
        title = opts.get("title") or Path(path_s).name
        if a > 1:
            ctx.counter_starts.add(a)
        ctx.codes.append(CodeRef(path_s, key, env.get("num", ""), env.get("title", ""), status, title, a, b, total, anchor, rel, line))
        return self._code_figure(lines_all[a - 1:b], fence=False, path=path_s, title=title, status=status, rng=rng, start=a, anchor=anchor,
                                 what=f"{title} ({path_s})")

    def _run(self, body: str, rel: str, line: int) -> str:
        cmd = body.strip("\n").strip()
        if cmd.startswith("$ "):
            cmd = cmd[2:]
        if not cmd:
            self.ctx.error(rel, line, "{{run:}} 에 명령이 없습니다")
            return ""
        esc = html.escape(cmd, quote=False)
        return (f'<div class="run" data-copy-root><span class="prompt" aria-hidden="true">$</span>'
                f'<div class="run-body" role="group" aria-label="실행 명령" tabindex="0"><pre><code>{esc}</code></pre></div>'
                f'{self._tool_btn("copy", "명령")}</div>\n')

    def _output(self, body: str, rel: str, line: int) -> str:
        text = body.strip("\n")
        text = re.sub(r"^\s*\n", "", text)
        sample = False
        m = re.match(r"^\s*예시\s*출력\s*[:：\-—]?[ \t]*\n?", text)
        if m:
            sample, text = True, text[m.end():]
        text = text.rstrip()
        if not text.strip():
            self.ctx.error(rel, line, "{{output:}} 에 내용이 없습니다")
            return ""
        label = "예시 출력" if sample else "출력"
        note = '<span class="note">(직접 만든 가짜 출력 · 실제 결과와 다를 수 있습니다)</span>' if sample else ""
        return (f'<figure class="out{" sample" if sample else ""}"><figcaption class="out-head">{label}{note}</figcaption>'
                f'<div class="out-body" role="group" aria-label="{label}" tabindex="0"><pre><code>{html.escape(text, quote=False)}</code></pre></div></figure>\n')
