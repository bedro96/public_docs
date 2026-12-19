#!/usr/bin/env python3
"""Build alibaba-qwen-langchain-lab.html: ONE offline file (text, code, diagrams, CSS, JS and a subset font all inside).

    ~/.venvs/hanja-app/bin/python build/build.py                 # chapters/*.md + labs/** -> ../alibaba-qwen-langchain-lab.html
    ~/.venvs/hanja-app/bin/python build/build.py --check         # validate only: write nothing, exit 1 on any error
    ~/.venvs/hanja-app/bin/python build/build.py --root build/sample --out <scratch>/sample.html

Inputs : <root>/chapters/NN-name.md (front matter: title, subtitle, minutes, level), the code files they include with
         {{code: path | status=... }} (paths are relative to <root>), build/howto.md, optional build/status.json.
Output : same bytes for the same inputs (no timestamps, sorted iteration, fixed font timestamps).
Errors : printed as `file:line: error: message`; the build stops before writing when there is any.
The page is guarded by a strict Content-Security-Policy (sha256 of the single inline <style> and <script>) and a structural
scan that refuses anything that could load from the network.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # never leave __pycache__ next to the sources

import argparse
import base64
import hashlib
import html as H
import io
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mdext  # noqa: E402
from mdext import ChapterRenderer, Ctx, Heading, parse_front_matter, slugify, LEVELS  # noqa: E402
from ui import BADGE_ORDER, BADGES, badge, icon, sprite  # noqa: E402

TITLE = "Alibaba Cloud × Qwen × LangChain/LangGraph Hands-on Lab"
ASOF = "2026-12-19"
AUTHOR = "Microsoft Korea STU"
OUTPUT_NAME = "alibaba-qwen-langchain-lab.html"
DESCRIPTION = ("Alibaba Cloud Model Studio 의 Qwen 모델을 LangChain 과 LangGraph 로 호출하고 챗봇·RAG·에이전트까지 직접 만들어 보는 "
               "한국어 실습서 (오프라인 단일 파일, 기준일 2026-12-19)")
FONT_PATH = Path("/usr/share/fonts/truetype/nanum/NanumSquareB.ttf")
FILE_RE = re.compile(r"^(\d+)-(.+)\.md$")
FIXED_IDS = ("top", "main", "side", "toc", "q", "results", "live", "menu-btn", "topbar", "guide", "guide-h", "chapters", "chapters-h",
             "code-index", "code-index-h", "verify")


@dataclass
class Chapter:
    num: int
    key: str
    file: str
    title: str
    subtitle: str
    level: str
    minutes: int
    estimated: bool
    body: str
    html: str = ""
    headings: list[Heading] = field(default_factory=list)
    n_codes: int = 0


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def rel_for_msg(p: Path) -> str:
    try:
        return os.path.relpath(p)
    except ValueError:
        return str(p)


# ------------------------------------------------------------------------------------------------ chapters
def discover(root: Path, ctx: Ctx) -> list[Chapter]:
    cdir = root / "chapters"
    if not cdir.is_dir():
        ctx.error(rel_for_msg(cdir), 1, "chapters/ 폴더가 없습니다")
        return []
    found: list[tuple[int, str, Path]] = []
    for p in sorted(cdir.iterdir(), key=lambda q: q.name):
        if p.suffix != ".md" or not p.is_file():
            continue
        m = FILE_RE.match(p.name)
        if not m:
            ctx.warn(rel_for_msg(p), 1, "파일 이름이 `NN-이름.md` 형식이 아니어서 건너뜁니다")
            continue
        found.append((int(m.group(1)), p.name, p))
    found.sort(key=lambda t: (t[0], t[1]))
    seen: dict[int, str] = {}
    chapters: list[Chapter] = []
    for num, name, p in found:
        rel = rel_for_msg(p)
        if num in seen:
            ctx.error(rel, 1, f"장 번호 {num:02d} 가 {seen[num]} 와 겹칩니다")
            continue
        seen[num] = name
        ctx.chapter_files[num] = name
        text = read_text(p)
        meta, body, _n = parse_front_matter(text, rel, ctx)
        h1 = re.search(r"^#\s+(.+?)\s*$", body, re.M)
        title = meta.get("title") or (h1.group(1) if h1 else "")
        if not title:
            title = re.sub(r"[-_]+", " ", FILE_RE.match(name).group(2)).strip().title()
            ctx.warn(rel, 1, f"front matter 에 title 이 없어 파일 이름으로 `{title}` 를 썼습니다")
        level = meta.get("level", "")
        if level and level not in LEVELS:
            ctx.warn(rel, 1, f"level `{level}` 은 {'|'.join(LEVELS)} 중 하나여야 합니다")
        minutes, estimated = 0, True
        if meta.get("minutes"):
            if re.fullmatch(r"\d{1,3}", meta["minutes"].strip()) and int(meta["minutes"]) > 0:
                minutes, estimated = int(meta["minutes"]), False
            else:
                ctx.warn(rel, 1, f"minutes `{meta['minutes']}` 는 1~999 사이의 정수여야 합니다 (대신 추정값을 씁니다)")
        if not re.sub(r"\s+", "", re.sub(r"(?m)^#\s.*$", "", body)):
            ctx.error(rel, 1, "장 내용이 비어 있습니다")
        chapters.append(Chapter(num, f"ch{num:02d}", rel, title, meta.get("subtitle", ""), level, minutes, estimated, body))
    if not chapters and not ctx.errors:
        ctx.error(rel_for_msg(cdir), 1, "chapters/ 에 `NN-이름.md` 장 원고가 하나도 없습니다")
    return chapters


def estimate_minutes(ch: Chapter, ctx: Ctx) -> int:
    ko = len(re.findall(r"[가-힣]", ch.body))
    code_lines = sum(c.end - c.start + 1 for c in ctx.codes if c.chapter_key == ch.key)
    return max(5, int(round((ko / 450 + code_lines / 25) / 5.0)) * 5)


# ------------------------------------------------------------------------------------------------ links
def resolve_links(text: str, ctx: Ctx) -> str:
    def sub(m: re.Match) -> str:
        file, line, key, target, frag = ctx.links[int(m.group(1))]
        if target is not None:
            tk = f"ch{int(target):02d}"
            if not frag:
                return f"#{tk}"
            cands = [f"{tk}-{frag}", f"{tk}-{slugify(frag)}"]
            where = f"{tk} 장"
        else:
            cands = [f"{key}-{frag}", f"{key}-{slugify(frag)}", frag]
            where = "이 장"
        for c in cands:
            if c in ctx.ids:
                return "#" + H.escape(c, quote=True)
        ctx.error(file, line, f"링크 대상 `#{frag}` 를 {where}에서 찾지 못했습니다 (제목은 `## 소제목` → `#소제목` 슬러그로 이어집니다)")
        return "#"
    return re.sub(r"#@L(\d+)@", sub, text)


# ------------------------------------------------------------------------------------------------ page parts
def fmt_minutes(total: int) -> str:
    h, m = divmod(total, 60)
    if h and m:
        return f"약 {h}시간 {m}분"
    return f"약 {h}시간" if h else f"약 {m}분"


def masthead(chs: list[Chapter], ctx: Ctx) -> str:
    total = sum(c.minutes for c in chs)
    items = ("Alibaba Cloud", "Qwen", "LangChain", "LangGraph")
    route = "".join(f"<li><span>{n}</span></li>" for n in items)
    return (
        f'<header class="masthead" id="top"><h1>Alibaba Cloud <span class="x">×</span> Qwen <span class="x">×</span> '
        f'LangChain/LangGraph <span class="nb">Hands-on Lab</span></h1>'
        '<p class="lede">Alibaba Cloud Model Studio 의 Qwen 모델을 LangChain 으로 호출하고, 메모리·RAG·LangGraph 에이전트까지 '
        '직접 만들어 보는 한국어 실습서입니다. 모든 코드는 실제 파일에서 그대로 가져왔고, 얼마나 확인했는지 코드마다 표시합니다.</p>'
        f'<ol class="route" aria-label="다루는 순서">{route}</ol>'
        '<dl class="titleblock">'
        f"<div><dt>기준일</dt><dd>{ASOF}</dd></div>"
        f"<div><dt>작성</dt><dd>{AUTHOR}</dd></div>"
        f"<div><dt>구성</dt><dd>{len(chs)}개 장 · 코드 {len(ctx.codes)}개</dd></div>"
        f"<div><dt>읽는 시간</dt><dd>{fmt_minutes(total)}</dd></div>"
        "</dl></header>\n"
    )


def howto(ctx: Ctx, prose_html: str) -> str:
    counts = {k: sum(1 for c in ctx.codes if c.status == k) for k in BADGE_ORDER}
    rows = []
    for k in BADGE_ORDER:
        what, promise = BADGES[k]
        n = counts[k]
        extra = f"이 문서의 코드 블록 {n}개" if n else "이 문서에는 아직 없음"
        if k == "live" and not n:
            extra = "이 문서에는 없음 — API 키 없이 만들어서, 실제 서버 응답은 확인하지 못했습니다"
        rows.append(f'<li>{badge(k)}<span class="lg-text"><strong>{H.escape(what)}</strong> {H.escape(promise)}'
                    f'<span class="lg-count">{extra}</span></span></li>')
    return (
        '<section class="howto" id="guide" aria-labelledby="guide-h"><h2 id="guide-h">이 실습서 사용법</h2>'
        '<p class="howto-lede">모든 코드 블록 머리에는 <strong>검증 배지</strong>가 붙어 있습니다. 배지는 "이 코드를 누가 어디까지 확인했는지"를 뜻합니다.</p>'
        f'<ul class="legend" aria-label="검증 배지 설명">{"".join(rows)}</ul>'
        f'<div class="howto-body prose">{prose_html}</div></section>\n'
    )


def cards(chs: list[Chapter], ctx: Ctx) -> str:
    out = []
    for c in chs:
        meta = [f"<li>{H.escape(c.level)}</li>"] if c.level else []
        meta.append(f"<li>{'약 ' if c.estimated else ''}{c.minutes}분</li>")
        if c.n_codes:
            meta.append(f"<li>코드 {c.n_codes}개</li>")
        sub = f'<span class="card-sub">{H.escape(c.subtitle)}</span>' if c.subtitle else ""
        out.append(f'<li><a class="card" href="#{c.key}"><span class="card-num" aria-hidden="true">{c.num:02d}</span>'
                   f'<span class="card-title"><span class="sr">{c.num}장. </span>{H.escape(c.title)}</span>{sub}'
                   f'<ul class="card-meta">{"".join(meta)}</ul></a></li>')
    return (f'<section class="chapter-cards" id="chapters" aria-labelledby="chapters-h"><h2 id="chapters-h">차례</h2>'
            f'<ol class="cards">{"".join(out)}</ol></section>\n')


def toc(chs: list[Chapter]) -> str:
    out = ['<ol class="toc" id="toc">',
           '<li class="toc-ch"><a class="toc-ch-link" href="#guide"><span class="toc-num" aria-hidden="true"></span>이 실습서 사용법</a></li>']
    for c in chs:
        subs = "".join(f'<li><a href="#{H.escape(h.id, quote=True)}">{H.escape(h.text)}</a></li>' for h in c.headings if h.level == 3)
        sub = f'<ol class="toc-sub">{subs}</ol>' if subs else ""
        out.append(f'<li class="toc-ch"><a class="toc-ch-link" href="#{c.key}"><span class="toc-num">{c.num:02d}</span>'
                   f'<span>{H.escape(c.title)}</span></a>{sub}</li>')
    out.append('<li class="toc-ch is-end"><a class="toc-ch-link" href="#code-index"><span class="toc-num" aria-hidden="true"></span>코드 색인</a></li>')
    out.append("</ol>")
    return "\n".join(out)


def chapter_article(c: Chapter, prev: tuple[str, str] | None, nxt: tuple[str, str] | None) -> str:
    meta = []
    if c.level:
        meta.append(f"<li>{H.escape(c.level)}</li>")
    meta.append(f"<li>{'약 ' if c.estimated else ''}{c.minutes}분</li>")
    if c.n_codes:
        meta.append(f"<li>코드 {c.n_codes}개</li>")
    sub = f'<p class="ch-sub">{H.escape(c.subtitle)}</p>' if c.subtitle else ""
    pager = []
    for side, ref, label, ico in (("prev", prev, "이전", "arrow-l"), ("next", nxt, "다음", "arrow-r")):
        href, ttl = ref
        pager.append(f'<a class="{side}" href="#{href}"><span class="dir">{icon(ico)}{label}</span><span class="ttl">{H.escape(ttl)}</span></a>')
    return (
        f'<article class="chapter" id="{c.key}" aria-labelledby="{c.key}-title" data-title="{H.escape(c.title, quote=True)}" '
        f'data-sub="{H.escape(c.subtitle, quote=True)}">'
        f'<header class="ch-head"><span class="ch-num" aria-hidden="true">{c.num:02d}</span><div class="ch-titles">'
        f'<h2 id="{c.key}-title"><span class="sr">{c.num}장. </span>{H.escape(c.title)}</h2>{sub}'
        f'<ul class="ch-meta" aria-label="장 정보">{"".join(meta)}</ul></div></header>'
        f'<div class="prose">{c.html}</div>'
        f'<nav class="pager" aria-label="{c.num}장 이동">{"".join(pager)}</nav></article>\n'
    )


def code_index(ctx: Ctx, chs: list[Chapter], status: dict | None) -> str:
    by_key = {c.key: c for c in chs}
    rows = []
    for r in ctx.codes:
        ch = by_key.get(r.chapter_key)
        num = f"{ch.num:02d}" if ch else "—"
        span = f"{r.start}–{r.end} / {r.total}" if (r.start, r.end) != (1, r.total) else f"{r.total}"
        rows.append(
            f'<tr><td><a href="#{H.escape(r.anchor, quote=True)}"><code>{H.escape(r.path)}</code></a></td>'
            f"<td>{H.escape(r.title)}</td>"
            f'<td><a href="#{r.chapter_key}">{num}장</a></td>'
            f"<td>{badge(r.status)}</td>"
            f'<td class="num">{span}</td></tr>')
    uniq = len({c.path for c in ctx.codes})
    table = ("<div class=\"table-wrap\" role=\"group\" aria-label=\"코드 색인 표 (가로 스크롤 가능)\" tabindex=\"0\">"
             '<table class="cidx"><caption class="sr">문서에 실린 코드 파일 목록</caption><thead><tr>'
             '<th scope="col">파일</th><th scope="col">제목</th><th scope="col">장</th><th scope="col">검증</th>'
             '<th scope="col" class="num">줄 수</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")
    box = ""
    if status:
        p, t, on = status["tests_passed"], status["tests_total"], status["checked_on"]
        ok = p == t
        head = f"pytest {p} / {t} 통과" if ok else f"pytest {t}개 중 {p}개 통과 · {t - p}개 실패"
        box = (f'<div class="verify-box" id="verify" role="group" aria-label="검증 현황"><h3>검증 현황</h3><p><strong>{H.escape(head)}</strong>'
               f" · 확인일 {H.escape(on)}. 가짜 모델과 가짜 HTTP 전송으로 오프라인에서 돌린 테스트입니다. "
               "실제 Qwen 엔드포인트를 호출한 결과가 아닙니다.</p></div>")
    lede = (f"문서에 실린 코드 {len(ctx.codes)}개 (파일 {uniq}개). 파일 이름을 누르면 해당 코드로 이동합니다. "
            "줄 수는 일부만 실었을 때 '실은 줄 / 전체 줄' 로 적습니다.")
    return (f'<section class="appendix" id="code-index" aria-labelledby="code-index-h"><h2 id="code-index-h">코드 색인</h2>'
            f"<p>{lede}</p>{table}{box}</section>\n")


def colophon(has_font: bool) -> str:
    font = " 표제 글꼴: 나눔스퀘어 (NAVER, SIL OFL 1.1) 부분 집합." if has_font else ""
    return ('<footer class="colophon">'
            f"<p>{TITLE} · 기준일 {ASOF} · 작성 {AUTHOR}</p>"
            "<p>이 파일은 외부 네트워크 없이 열립니다 (글꼴·이미지·스크립트 모두 파일 안에 들어 있음). "
            f"본문의 외부 링크만 눌렀을 때 브라우저가 따로 엽니다.{font}</p></footer>\n")


# ------------------------------------------------------------------------------------------------ assets
def make_font(chars: str) -> tuple[str, int] | None:
    if not FONT_PATH.is_file():
        return None
    from fontTools import subset
    from fontTools.ttLib import TTFont
    tt = TTFont(str(FONT_PATH), recalcTimestamp=False)
    cmap = tt.getBestCmap()
    keep = "".join(c for c in sorted(set(chars)) if ord(c) in cmap and c not in "\n\r\t")
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "locl", "ccmp"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # keep the licence / copyright strings
    opts.notdef_outline = True
    opts.hinting = False
    opts.recalc_timestamp = False
    sub = subset.Subsetter(opts)
    sub.populate(text=keep)
    sub.subset(tt)
    buf = io.BytesIO()
    tt.flavor = "woff2"
    tt.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii"), len(buf.getvalue())


def assemble_css(css: str, counter_starts: set[int], diagram_floors: set[int], font_b64: str | None) -> str:
    m = re.search(r"/\* @dark:begin \*/\n(.*?)/\* @dark:end \*/", css, re.S)
    if not m:
        sys.exit("style.css: /* @dark:begin */ ... /* @dark:end */ markers not found")
    inner = re.match(r':root\[data-theme="dark"\]\{(.*)\}\s*$', m.group(1), re.S)
    if not inner:
        sys.exit("style.css: the dark block must be exactly `:root[data-theme=\"dark\"]{...}`")
    media = '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){' + inner.group(1) + "}}\n"
    css = css.replace(m.group(0), m.group(0) + media)
    starts = "".join(f".code pre.cs-{n}{{counter-reset:ln {n - 1}}}\n" for n in sorted(counter_starts))
    font = ""
    if font_b64:
        font = ("/* NanumSquare Bold (c) NAVER Corp., SIL Open Font License 1.1, subset to the glyphs this page uses for headings */\n"
                f'@font-face{{font-family:"Lab Display";font-weight:700;font-display:swap;src:url(data:font/woff2;base64,{font_b64}) format("woff2")}}\n')
    floors = "".join(f".diagram svg.dw-{n}{{min-width:{n}px}}\n" for n in sorted(diagram_floors))
    return (font + css + "\n/* generated: first line number of partial code listings */\n" + starts
            + "/* generated: narrowest width (px) at which each diagram's smallest label is still >= 11px; narrower screens scroll */\n" + floors)


# ------------------------------------------------------------------------------------------------ scans
CSS_BAD = (re.compile(r"@import", re.I), re.compile(r"url\((?!\s*['\"]?data:)", re.I), re.compile(r"https?://", re.I))
JS_BAD = ("http://", "https://", "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "importScripts", "eval(", "new Function",
          "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "setAttribute('style'", 'setAttribute("style"')
URL_ATTRS = {"src", "srcset", "poster", "action", "formaction", "data", "ping", "background", "manifest"}
RESOURCE_TAGS = {"img", "iframe", "object", "embed", "source", "video", "audio", "base", "frame", "track", "picture", "portal"}


class Scanner(HTMLParser):
    """Structural scan of the final page. Text (code samples that mention https://) is fine; only things the browser would fetch or run are not."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.problems: list[str] = []
        self.ids: dict[str, int] = {}
        self.dups: list[str] = []
        self.hrefs: list[tuple[int, str]] = []
        self.scripts = 0
        self.styles = 0
        self.headings: list[tuple[int, str, int]] = []
        self._in_h: tuple[int, int] | None = None
        self._h_text = ""
        self.empty_articles: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        if tag == "script":
            self.scripts += 1
            if "src" in a:
                self.problems.append(f"line {line}: <script src> 는 쓸 수 없습니다")
        if tag == "style":
            self.styles += 1
        if tag == "link" and not str(a.get("href", "")).startswith("data:"):
            self.problems.append(f"line {line}: <link href={a.get('href')!r}> 는 쓸 수 없습니다 (data: 아이콘만 허용)")
        if tag in RESOURCE_TAGS:
            self.problems.append(f"line {line}: <{tag}> 는 쓸 수 없습니다 (네트워크/외부 리소스)")
        if tag == "form" and a.get("action"):
            self.problems.append(f"line {line}: <form action> 은 쓸 수 없습니다")
        for k, v in a.items():
            if k == "style":
                self.problems.append(f"line {line}: 인라인 style 속성은 CSP 때문에 쓸 수 없습니다 (<{tag}>)")
            if k.startswith("on"):
                self.problems.append(f"line {line}: 인라인 이벤트 핸들러 {k}= 는 쓸 수 없습니다 (<{tag}>)")
            if k in URL_ATTRS and tag != "link":
                self.problems.append(f"line {line}: <{tag} {k}=…> 는 쓸 수 없습니다")
            if k == "href" and tag != "a" and tag not in ("link", "use") and not str(v).startswith("#"):
                self.problems.append(f"line {line}: <{tag} href> 는 쓸 수 없습니다")
            if k == "href" and tag == "use" and not str(v).startswith("#"):
                self.problems.append(f"line {line}: <use href={v!r}> 는 문서 안 기호만 가리켜야 합니다")
            if k == "id":
                if v in self.ids:
                    self.dups.append(v)
                self.ids[v] = line
            if k == "href" and tag == "a" and str(v).startswith("#"):
                self.hrefs.append((line, str(v)[1:]))
        if re.fullmatch(r"h[1-6]", tag):
            self._in_h, self._h_text = (int(tag[1]), line), ""

    def handle_data(self, data):
        if self._in_h:
            self._h_text += data

    def handle_endtag(self, tag):
        if self._in_h and tag == f"h{self._in_h[0]}":
            self.headings.append((self._in_h[0], self._h_text.strip(), self._in_h[1]))
            self._in_h = None


def scan_page(page: str, ctx: Ctx, out_name: str) -> None:
    sc = Scanner()
    sc.feed(page)
    for p in sc.problems:
        ctx.error(out_name, None, p)
    for d in sorted(set(sc.dups)):
        ctx.error(out_name, sc.ids.get(d), f"id 가 중복되었습니다: {d}")
    for line, target in sc.hrefs:
        if target and target not in sc.ids and H.unescape(target) not in sc.ids:
            ctx.error(out_name, line, f"내부 링크 #{target} 의 대상 id 가 없습니다")
    if sc.scripts != 1:
        ctx.error(out_name, None, f"<script> 는 정확히 1개여야 합니다 (지금 {sc.scripts}개)")
    if sc.styles != 1:
        ctx.error(out_name, None, f"<style> 은 정확히 1개여야 합니다 (지금 {sc.styles}개)")
    # exactly one h1 (level skips inside a chapter are reported by mdext with file:line)
    h1s = [h for h in sc.headings if h[0] == 1]
    if len(h1s) != 1:
        ctx.error(out_name, None, f"h1 은 정확히 1개여야 합니다 (지금 {len(h1s)}개)")


def scan_sources(css: str, js: str, ctx: Ctx) -> None:
    for rx in CSS_BAD:
        for m in rx.finditer(css):
            ctx.error("build/style.css", css.count("\n", 0, m.start()) + 1, f"금지된 CSS 패턴 `{m.group(0)}` (네트워크 로드)")
    body = js.replace("http://www.w3.org/2000/svg", "")
    for tok in JS_BAD:
        pos = body.find(tok)
        if pos != -1:
            ctx.error("build/app.js", body.count("\n", 0, pos) + 1, f"금지된 토큰 `{tok}`")
    for needle in ("</script", "<!--"):
        if needle in js:
            ctx.error("build/app.js", 1, f"{needle!r} 가 인라인 <script> 를 깨뜨립니다")


def sha_b64(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


# ------------------------------------------------------------------------------------------------ main
def load_status(path: Path | None, ctx: Ctx) -> dict | None:
    if path is None or not path.is_file():
        return None
    rel = rel_for_msg(path)
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        p, t, on = d["tests_passed"], d["tests_total"], d["checked_on"]
        if not (isinstance(p, int) and isinstance(t, int) and isinstance(on, str) and 0 <= p <= t and t > 0 and on.strip()):
            raise ValueError("tests_passed/tests_total 는 0 <= passed <= total 정수, checked_on 은 문자열이어야 합니다")
        return {"tests_passed": p, "tests_total": t, "checked_on": on.strip()}
    except (OSError, ValueError, KeyError, TypeError) as e:
        ctx.warn(rel, 1, f"status.json 을 읽지 못해 '검증 현황'을 생략합니다: {e}")
        return None


def build(root: Path, status_path: Path | None) -> tuple[str | None, Ctx, dict]:
    ctx = Ctx(root=root)
    ctx.ids.update(FIXED_IDS)
    chapters = discover(root, ctx)
    for c in chapters:
        ctx.ids.update((c.key, f"{c.key}-title"))
    renderer = ChapterRenderer(ctx)
    for c in chapters:
        c.html, c.headings, env = renderer.render(c.body, c.file, c.key, {"num": f"{c.num:02d}", "title": c.title})
        c.n_codes = env["n_code"]
        heads = {h.text.strip() for h in c.headings if h.level == 3}
        missing = [n for n in ("정리", "직접 해보기") if not any(n in h for h in heads)]
        if missing and c.headings:
            ctx.warn(c.file, 1, "SPEC: 장 끝에 " + ", ".join(f"`## {n}`" for n in missing) + " 절이 필요합니다")
        if not c.headings:
            ctx.warn(c.file, 1, "`##` 절이 하나도 없습니다")
        if c.estimated:
            c.minutes = estimate_minutes(c, ctx)

    howto_path = HERE / "howto.md"
    if howto_path.is_file():
        prose, _h, _e = renderer.render(read_text(howto_path), rel_for_msg(howto_path), "guide")
    else:
        prose = ""
        ctx.warn(rel_for_msg(howto_path), 1, "howto.md 가 없어 사용법의 준비물 절을 생략합니다")

    status = load_status(status_path, ctx)
    html_parts = {
        "masthead": masthead(chapters, ctx),
        "howto": howto(ctx, prose),
        "cards": cards(chapters, ctx),
        "chapters": "".join(
            chapter_article(
                c,
                (chapters[i - 1].key, f"{chapters[i - 1].num:02d} {chapters[i - 1].title}") if i else ("chapters", "차례"),
                (chapters[i + 1].key, f"{chapters[i + 1].num:02d} {chapters[i + 1].title}") if i + 1 < len(chapters) else ("code-index", "코드 색인"),
            )
            for i, c in enumerate(chapters)),
        "index": code_index(ctx, chapters, status),
    }
    main_html = "".join(html_parts[k] for k in ("masthead", "howto", "cards", "chapters", "index"))

    css_src, js, template = read_text(HERE / "style.css"), read_text(HERE / "app.js"), read_text(HERE / "template.html")
    scan_sources(css_src, js, ctx)

    # heading font subset: only the glyphs the display font can be asked for
    chars = set("".join(chr(i) for i in range(0x20, 0x7F)) + "·…—–×→←↑↓「」“”‘’")
    for s in [TITLE, ASOF, AUTHOR, "이 실습서 사용법", "차례", "코드 색인", "검증 현황", "Qwen × LangChain Lab", *ctx.display_text,
              *(c.title for c in chapters)]:
        chars.update(s)
    font = make_font("".join(sorted(chars)))
    if font is None:
        ctx.warn(rel_for_msg(FONT_PATH), 1, "표제 글꼴 파일이 없어 시스템 글꼴로 대체합니다")
    css = assemble_css(css_src, ctx.counter_starts, ctx.diagram_floors, font[0] if font else None)

    main_html = resolve_links(main_html, ctx)
    # one regex pass over the template: substituted text is never scanned again for tokens
    values = {
        "__CSP__": "__CSP__", "__TITLE__": H.escape(TITLE), "__DESCRIPTION__": H.escape(DESCRIPTION, quote=True), "__ASOF__": ASOF,
        "/*__STYLE__*/": css, "/*__SCRIPT__*/": js, "<!--@SPRITE@-->": sprite(), "<!--@TOC@-->": toc(chapters), "<!--@MAIN@-->": main_html,
    }
    for token in values:
        if template.count(token) < 1:
            sys.exit(f"template.html must contain {token}")
    page = re.sub("|".join(re.escape(t) for t in values), lambda m: values[m.group(0)], template)
    # CSP hashes are taken from the exact text between the tags, after every substitution
    style_txt = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    script_txt = re.search(r"<script>(.*?)</script>", page, re.S).group(1)
    csp = ("default-src 'none'; img-src data:; font-src data:; "
           f"style-src 'sha256-{sha_b64(style_txt)}'; script-src 'sha256-{sha_b64(script_txt)}'; base-uri 'none'; form-action 'none'")
    page = page.replace("__CSP__", csp)
    stats = {"chapters": len(chapters), "codes": len(ctx.codes), "files": len({c.path for c in ctx.codes}), "dots": ctx.dot_count,
             "font_kb": round(font[1] / 1000) if font else 0}
    scan_page(page, ctx, "alibaba-qwen-langchain-lab.html")
    return (None if ctx.errors else page), ctx, stats


def main() -> int:
    ap = argparse.ArgumentParser(description="Build the offline lab handbook (see the module docstring).")
    ap.add_argument("--root", default=str(HERE.parent), help="lab root holding chapters/ and the code files (default: the folder above build/)")
    ap.add_argument("--out", default=None, help=f"output HTML (default: <root>/{OUTPUT_NAME}; REQUIRED with a non-default --root)")
    ap.add_argument("--check", action="store_true", help="validate only: write nothing, exit 1 on errors")
    ap.add_argument("--status", default=None, help="status.json with tests_passed/tests_total/checked_on (default: build/status.json for the default root)")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    default_root = root == HERE.parent.resolve()
    if args.out is None and not default_root and not args.check:
        print("error: --out is required when --root is not the lab folder (so sample builds never land in the repo)", file=sys.stderr)
        return 2
    out = Path(args.out).resolve() if args.out else root / OUTPUT_NAME
    status_path = Path(args.status).resolve() if args.status else (HERE / "status.json" if default_root else None)

    page, ctx, stats = build(root, status_path)
    for w in ctx.warnings:
        print(w, file=sys.stderr)
    for e in ctx.errors:
        print(e, file=sys.stderr)
    if ctx.errors:
        print(f"\nFAILED: {len(ctx.errors)} error(s), {len(ctx.warnings)} warning(s). Nothing was written.", file=sys.stderr)
        return 1
    summary = (f"{stats['chapters']} chapters, {stats['codes']} code blocks ({stats['files']} files), {stats['dots']} diagrams, "
               f"heading font {stats['font_kb']} KB")
    if args.check:
        print(f"OK (check only): {summary}; {len(ctx.warnings)} warning(s)")
        return 0
    assert page is not None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(page.encode("utf-8"))
    print(f"wrote {out} ({out.stat().st_size / 1e3:.0f} KB): {summary}; {len(ctx.warnings)} warning(s)")
    if out.stat().st_size > 4_000_000:
        print("warning: output is larger than 4 MB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        shutil.rmtree(HERE / "__pycache__", ignore_errors=True)
    sys.exit(code)
