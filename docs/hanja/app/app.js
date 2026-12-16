"use strict";
/* 한자 부수 박살내기 — 읽기 앱. 데이터와 그림은 이 파일 안에 들어 있어 인터넷 없이도 열립니다.
 * DOM은 모두 createElement로 만들고, HTML 문자열 삽입·eval·네트워크 요청은 쓰지 않습니다. */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const D = JSON.parse($("#data").textContent);
  const ASSETS = JSON.parse($("#assets").textContent);
  const R = D.r;
  const ORDER = D.order;
  const GROUPS = D.groups;
  const TOTAL = ORDER.length;

  const pos = {};
  ORDER.forEach((n, i) => { pos[n] = i; });
  const subOf = {};
  const groupOf = {};
  GROUPS.forEach((g) => g.children.forEach((c) => c.nos.forEach((n) => { subOf[n] = c; groupOf[n] = g; })));

  const LEVEL = { mid: "중학 한자", high: "고교 한자", none: "1800자 밖" };
  const USAGE = { modern: "현대 상용", limited: "제한 사용", archaic: "고어", dead: "사어" };
  const GROUP_CSS = { rose: "var(--rose)", teal: "var(--teal)", amber: "var(--amber)", green: "var(--green)", azure: "var(--azure)", violet: "var(--violet)" };
  const gcolor = (g) => GROUP_CSS[g.color] || "var(--seal)";

  /* ───────── 저장 상태 (읽은 곳, 익힌 부수, 별표, 보기 설정) ───────── */
  const KEY = "hanja.reader.v1";
  const S = { learned: new Set(), marks: new Set(), last: null, theme: "auto", size: 18, face: "serif" };
  function load() {
    try {
      const j = JSON.parse(localStorage.getItem(KEY) || "{}");
      (j.learned || []).forEach((n) => { if (R[n]) S.learned.add(n); });
      (j.marks || []).forEach((n) => { if (R[n]) S.marks.add(n); });
      if (R[j.last]) S.last = j.last;
      if (["auto", "paper", "night"].includes(j.theme)) S.theme = j.theme;
      if (Number.isFinite(j.size)) S.size = Math.min(24, Math.max(15, j.size));
      if (["serif", "sans"].includes(j.face)) S.face = j.face;
    } catch (e) { /* 저장소를 못 쓰는 환경(사생활 보호 모드 등)에서는 이번 방문 동안만 기억합니다 */ }
  }
  let storageOK = true;
  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify({ learned: [...S.learned], marks: [...S.marks], last: S.last, theme: S.theme, size: S.size, face: S.face }));
      storageOK = true;
    } catch (e) {
      // 저장이 막힌 기기에서는 익힘 표시가 이번 방문 동안만 남는다는 사실을 화면에 알려 줘야 하므로 상태를 기억해 둡니다.
      storageOK = false;
    }
  }
  const mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function applyPrefs() {
    const night = S.theme === "night" || (S.theme === "auto" && mq && mq.matches);
    document.documentElement.dataset.theme = night ? "night" : "paper";
    document.documentElement.dataset.face = S.face;
    document.documentElement.style.setProperty("--fs", S.size + "px");
    const m = $('meta[name="theme-color"]');
    if (m) m.setAttribute("content", night ? "#15130f" : "#f6efdc");
  }
  if (mq && mq.addEventListener) mq.addEventListener("change", applyPrefs);

  /* ───────── DOM 도우미 ───────── */
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v == null || v === false) continue;
        if (k === "class") el.className = v;
        else if (k === "style") el.style.cssText = v;
        else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
        else if (v === true) el.setAttribute(k, "");
        else el.setAttribute(k, v);
      }
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid == null || kid === false) continue;
      el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  const ICONS = {
    menu: "M4 7h16M4 12h16M4 17h16",
    search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
    gear: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM19 12l2-1.5-2-3.4-2.4.8a7 7 0 0 0-1.6-.9L14.6 4h-4l-.4 2.5a7 7 0 0 0-1.6.9L6.2 6.6 4.2 10 6.2 12l-2 1.5 2 3.4 2.4-.8a7 7 0 0 0 1.6.9l.4 2.5h4l.4-2.5a7 7 0 0 0 1.6-.9l2.4.8 2-3.4z",
    left: "M15 5l-7 7 7 7",
    right: "M9 5l7 7-7 7",
    book: "M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4zM5 17a3 3 0 0 1 3-3h10",
    cards: "M7 7h11a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zM8 4h9",
    star: "M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.9 6.8 19.7l1-5.9L3.5 9.7l5.9-.8z",
    check: "M5 12.5l4.5 4.5L19 7.5",
    close: "M6 6l12 12M18 6L6 18",
    info: "M12 11v6M12 7.5v.01M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z",
  };
  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "i");
    svg.setAttribute("aria-hidden", "true");
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", ICONS[name]);
    svg.append(p);
    return svg;
  }
  const img = (key, alt, extra) => {
    const src = ASSETS[key];
    if (!src) return null;
    return h("img", { src, alt: alt || "", decoding: "async", ...extra });
  };
  const live = $("#live");
  const say = (t) => { live.textContent = ""; setTimeout(() => { live.textContent = t; }, 30); };
  const strokeLabel = (r) => (r.s === r.d || !r.d ? `${r.s}획` : `${r.s}획(모양 ${r.d})`);
  const pct = (n, t) => Math.round((n / t) * 100);
  const learnedCount = () => S.learned.size;

  /* ───────── 상단 바 · 하단 탭 ───────── */
  const barEl = $("#bar");
  const tabsEl = $("#tabs");
  const viewEl = $("#view");
  let barTitle;
  function buildBar() {
    barTitle = h("span", null, "한자 부수 박살내기");
    barEl.replaceChildren(
      h("button", { class: "icon-btn", type: "button", "aria-label": "목차 열기", onclick: openToc }, icon("menu")),
      h("a", { class: "ttl", href: "#/", "aria-label": "서가(처음 화면)로" }, h("b", { class: "mini-seal", "aria-hidden": "true" }, "部"), barTitle),
      h("a", { class: "icon-btn", href: "#/q", "aria-label": "검색" }, icon("search")),
      h("button", { class: "icon-btn", type: "button", "aria-label": "읽기 설정", onclick: openPrefs }, icon("gear"))
    );
  }
  const TAB_DEFS = [
    ["home", "#/", "서가", "book"],
    ["search", "#/q", "찾기", "search"],
    ["study", "#/study", "복습", "cards"],
    ["more", "#/guide", "읽는 법", "info"],
  ];
  function buildTabs(active) {
    tabsEl.replaceChildren(
      ...TAB_DEFS.map(([id, href, label, ic]) => h("a", { href, "aria-current": id === active ? "page" : null }, icon(ic), label))
    );
  }

  /* ───────── 화면 바꾸기 ───────── */
  let lastPos = -1;
  function mount(node, { title, tab, dir, reading, doc }) {
    document.body.classList.toggle("reading", !!reading);
    barTitle.textContent = title || "한자 부수 박살내기";
    document.title = (doc || title ? `${doc || title} · ` : "") + "한자 부수 박살내기";
    buildTabs(tab);
    viewEl.className = dir === "next" ? "enter-next" : dir === "prev" ? "enter-prev" : "enter";
    viewEl.replaceChildren(node);
    document.querySelectorAll(".dock").forEach((d) => d.remove());
    if (node.dock) document.body.append(node.dock);
    window.scrollTo(0, 0);
    if (!reading) say(`${doc || title || "서가"} 화면`);
  }

  /* ───────── 서가(홈) ───────── */
  function ringEl() {
    const p = pct(learnedCount(), TOTAL);
    const r = h("div", { class: "ring", style: `--p:${p}` }, h("span", null, p + "%"));
    return r;
  }
  function todayNo() {
    const d = new Date();
    const day = Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86400000);
    return ORDER[(day * 7) % TOTAL];
  }
  function viewHome() {
    const resume = S.last && R[S.last] ? S.last : null;
    const first = ORDER[0];
    const hero = h("section", { class: "hero" },
      img("cover", ""),
      h("span", { class: "bu", "aria-hidden": "true" }, "部首"),
      h("h1", null, "한자 부수", h("br"), "박살내기"),
      h("p", null, "214 부수를 뜻으로 묶어", h("br"), "500자에서 3,000자까지"),
      h("p", { class: "meta" }, "중학생 이상 · 유래 · 변형 · 필순 · 낱말 · 암기 노하우"),
      h("div", { class: "row" },
        h("a", { class: "btn seal", href: `#/r/${resume || first}` }, resume ? `이어 읽기 · ${R[resume].c} ${R[resume].hun}` : "처음부터 읽기"),
        resume ? h("a", { class: "btn ghost", href: `#/r/${first}` }, "처음부터") : h("a", { class: "btn ghost", href: "#/guide" }, "읽는 법"))
    );
    const prog = h("section", { class: "card progress" }, ringEl(),
      h("div", null, h("b", null, `${learnedCount()} / ${TOTAL} 부수 익힘`),
        h("small", null, S.marks.size ? `별표 ${S.marks.size}개 · 읽다가 '익혔어요'를 누르면 쌓여요` : "읽다가 '익혔어요'를 누르면 여기에 쌓여요"),
        storageOK ? null : h("small", { style: "color:var(--seal);font-weight:700" }, "이 브라우저는 기록을 저장하지 못해요. 이번 방문 동안만 기억해요.")));
    const t = R[todayNo()];
    const today = h("a", { class: "card today", href: `#/r/${t.n}`, style: `--gc:${gcolor(groupOf[t.n])}` },
      h("div", { class: "char-box g", style: "--s:64px", "aria-hidden": "true" }, t.c),
      h("div", null, h("span", { class: "eyebrow" }, "오늘의 부수"), h("b", null, `${t.c} ${t.hun}`), h("small", null, `${groupOf[t.n].name} · ${subOf[t.n].name}`)));
    const list = h("div", { class: "group-list" }, GROUPS.map((g) => {
      const nos = g.children.flatMap((c) => c.nos);
      const done = nos.filter((n) => S.learned.has(n)).length;
      return h("a", { class: "gcard", href: `#/g/${g.id}`, style: `--gc:${gcolor(g)}` },
        h("div", { class: "pic" }, img("g" + g.id, ""), h("span", { class: "ltr", "aria-hidden": "true" }, g.id), h("div", { class: "nm" }, h("b", null, g.name), h("span", null, g.sub))),
        h("div", { class: "body" }, h("p", { class: "subs" }, g.children.map((c) => c.name).join(" · ")),
          h("div", { class: "bar2" }, h("div", { class: "meter", style: `--p:${pct(done, nos.length)}` }, h("i")), h("span", null, `${done}/${nos.length}`))));
    }));
    const sc = h("div", { class: "shortcuts" },
      h("a", { href: "#/guide" }, h("span", { class: "jp" }, "讀"), h("span", null, "읽는 법", h("small", null, "부수 한 장을 보는 순서"))),
      h("a", { href: "#/strokes" }, h("span", { class: "jp" }, "劃"), h("span", null, "획수순 찾기", h("small", null, "1획부터 17획까지"))),
      h("a", { href: "#/variants" }, h("span", { class: "jp" }, "變"), h("span", null, "변형 모음", h("small", null, "亻·氵·扌 한눈에"))),
      h("a", { href: "#/about" }, h("span", { class: "jp" }, "典"), h("span", null, "자료·주의", h("small", null, "출처와 읽을 때 주의"))));
    const root = h("div", null, hero, prog, today, h("h2", { class: "sec-h", style: "margin-top:26px;--gc:var(--seal)" }, "여섯 갈래 서가"), list, sc);
    return root;
  }

  /* ───────── 분류 ───────── */
  function tile(n) {
    const r = R[n];
    return h("a", { class: "tile" + (S.learned.has(n) ? " done" : "") + (S.marks.has(n) ? " mark" : ""), href: `#/r/${n}`, style: `--gc:${gcolor(groupOf[n])}`, "aria-label": `${r.c} ${r.hun}${S.learned.has(n) ? ", 익힘" : ""}` },
      h("span", { class: "no" }, n), h("span", { class: "c" }, r.c), h("span", { class: "t" }, r.hun));
  }
  function legendLine() {
    return h("p", { class: "legend" }, h("span", null, "● 색 점 = 익힌 부수"), h("span", null, "★ = 별표"), h("span", null, "왼쪽 위 숫자 = 강희자전 부수 번호"));
  }
  function viewGroup(id) {
    const g = GROUPS.find((x) => x.id === id);
    if (!g) return viewNotFound();
    const total = g.children.reduce((a, c) => a + c.nos.length, 0);
    const root = h("div", { style: `--gc:${gcolor(g)}` },
      h("section", { class: "group-head" }, img("g" + g.id, ""), h("small", null, `${g.id} · ${total}개 부수 · ${g.children.length}개 소분류`), h("h1", null, g.name), h("span", null, g.sub)),
      legendLine(),
      g.children.map((c) => h("section", { class: "sec" },
        h("h2", { class: "sec-h" }, `${c.id}  ${c.name}`, h("small", null, `${c.nos.filter((n) => S.learned.has(n)).length}/${c.nos.length}`)),
        h("div", { class: "tiles" }, c.nos.map(tile)))),
      h("div", { class: "row", style: "margin-top:26px" },
        h("a", { class: "btn seal", href: `#/r/${g.children[0].nos[0]}` }, `${g.name} 처음부터 읽기`),
        h("a", { class: "btn ghost", href: `#/study/G:${g.id}` }, "이 갈래 복습")));
    return { node: root, title: g.name, tab: "home", doc: `${g.name} · ${g.sub}` };
  }
  function viewStrokes() {
    const by = {};
    ORDER.forEach((n) => { (by[R[n].s] = by[R[n].s] || []).push(n); });
    const root = h("div", null, h("p", { class: "eyebrow" }, "찾아보기"), h("h1", { class: "h-page" }, "획수순으로 찾기"),
      h("p", { class: "lede" }, "부수의 획수를 알면 여기서 바로 찾을 수 있어요."), legendLine(),
      Object.keys(by).map(Number).sort((a, b) => a - b).map((s) => h("section", { class: "strokes-sec" }, h("h2", null, `${s}획 · ${by[s].length}개`), h("div", { class: "tiles" }, by[s].sort((a, b) => a - b).map(tile)))));
    return { node: root, title: "획수순 찾기", tab: "more" };
  }

  /* ───────── 부수 한 장 ───────── */
  function secHead(text, note) { return h("h2", { class: "sec-h" }, text, note ? h("small", null, note) : null); }
  function viewRadical(no, dir) {
    const r = R[no];
    if (!r) return viewNotFound();
    const g = groupOf[no];
    const sub = subOf[no];
    const i = pos[no];
    const prev = i > 0 ? ORDER[i - 1] : null;
    const next = i < TOTAL - 1 ? ORDER[i + 1] : null;
    S.last = no;
    save();

    const hero = h("section", { class: "r-hero" },
      h("div", { class: "char-box", "aria-hidden": "true" }, r.c, h("span", { class: "seal" }, no, h("small", null, "部"))),
      h("div", null,
        h("h1", null, r.hun, h("span", { class: "sr" }, ` (${r.c})`)),
        h("p", { class: "nm" }, r.names, r.n ? h("em", null, `  ·  ${strokeLabel(r)}`) : null),
        h("p", { class: "pos" }, `${g.name} › ${sub.name} · ${i + 1}/${TOTAL}번째`)));
    const chips = h("div", { class: "chips" },
      h("span", { class: "chip lv-" + r.lv }, h("i", { class: "dot", style: "background:currentColor" }), LEVEL[r.lv]),
      h("span", { class: "chip u-" + r.u }, USAGE[r.u]),
      h("span", { class: "chip f-chip" }, r.f));
    const parts = [hero, chips];
    if (r.un) parts.push(h("p", { class: "note u-" + r.u }, h("b", null, USAGE[r.u]), r.un));
    const scene = img("s" + no, `${r.c}의 원래 뜻을 그린 삽화`);
    if (scene) parts.push(h("figure", { class: "pic" }, scene, h("figcaption", null, "글자의 원래 그림 · AI가 그린 상상 삽화")));
    const stroke = img("k" + no, `${r.c}의 필순. ${strokeLabel(r)}을 한 획씩 보여 줍니다`);
    if (stroke) parts.push(h("section", { class: "sec" }, secHead("필순 · 한 획씩 따라 쓰기", strokeLabel(r)), h("figure", { class: "pic stroke" }, stroke, h("figcaption", null, "붉은 획이 지금 쓰는 획, 회색은 이미 쓴 획"))));
    parts.push(h("section", { class: "sec" }, secHead("왜 이런 모양일까?"), h("div", { class: "prose" }, h("p", null, r.o))));
    if (r.v.length) {
      parts.push(h("section", { class: "sec" }, secHead("모양이 달라도 같은 글자"),
        h("div", { class: "variants" }, r.v.map((v) => h("div", { class: "card variant" }, h("span", { class: "f" }, v.form), h("div", null, h("b", null, v.name), h("span", null, v.where)), v.example ? h("span", { class: "ex", "aria-label": `보기 ${v.example}` }, v.example) : null)))));
    }
    parts.push(h("section", { class: "sec" }, secHead("이 부수로 커지는 글자", `${r.fam.length}자`),
      h("div", { class: "family" }, r.fam.map((f) => h("div", { class: "card fam" }, h("span", { class: "c", lang: "ko" }, f.c),
        h("div", { class: "h" }, f.h, h("span", { class: "chip lv-" + f.lv, style: "height:20px;padding:0 7px;font-size:11px" }, LEVEL[f.lv])),
        h("p", { class: "w" }, f.w))))));
    parts.push(h("section", { class: "sec" }, secHead("일상에서 만나는 낱말"),
      h("div", { class: "words" }, r.words.map((w) => h("div", { class: "card word" }, h("span", { class: "k" }, w.word), h("span", { class: "r" }, w.reading), h("span", { class: "m" }, w.meaning))))));
    parts.push(h("div", { class: "expand" }, h("small", null, "3,000자로 확장"), h("p", null, r.exp)));
    parts.push(h("section", { class: "sec" }, secHead("이렇게 외우자 · 연상 노하우"), h("div", { class: "tips" }, r.tips.map((t, k) => h("div", { class: "card tip", "data-n": k + 1 }, t)))));
    if (r.conf.length) {
      parts.push(h("section", { class: "sec" }, secHead("헷갈리는 글자"),
        r.conf.map((c) => h("div", { class: "card conf" }, h("span", { class: "c" }, c.c), h("p", null, c.d)))));
    }
    const pn = (n, cls, label) => (n
      ? h("a", { class: cls, href: `#/r/${n}` }, h("span", { class: "c" }, R[n].c), h("span", null, h("small", null, label), h("b", null, R[n].hun)))
      : h("span", { class: cls + " empty" }));
    parts.push(h("nav", { class: "pager", "aria-label": "이전·다음 부수" }, pn(prev, "prev", "이전"), pn(next, "next", "다음")));

    const learn = h("button", { class: "learn", type: "button", "aria-pressed": String(S.learned.has(no)), onclick: (e) => {
      if (S.learned.has(no)) S.learned.delete(no); else S.learned.add(no);
      save();
      const on = S.learned.has(no);
      e.currentTarget.setAttribute("aria-pressed", String(on));
      e.currentTarget.replaceChildren(icon("check"), on ? "익혔어요" : "익혔어요?");
      say((on ? `${r.c} 익힘 표시` : `${r.c} 익힘 해제`) + (storageOK ? "" : ". 이 브라우저는 기록을 저장하지 못해 이번 방문 동안만 기억해요"));
      meterFill.style.setProperty("--p", pct(learnedCount(), TOTAL));
    } }, icon("check"), S.learned.has(no) ? "익혔어요" : "익혔어요?");
    const star = h("button", { class: "star", type: "button", "aria-label": "별표", "aria-pressed": String(S.marks.has(no)), onclick: (e) => {
      if (S.marks.has(no)) S.marks.delete(no); else S.marks.add(no);
      save();
      e.currentTarget.setAttribute("aria-pressed", String(S.marks.has(no)));
      say(S.marks.has(no) ? "별표를 달았어요" : "별표를 뗐어요");
    } }, icon("star"));
    const meterFill = h("div", { class: "meter", style: `--p:${pct(learnedCount(), TOTAL)};--gc:var(--seal)` }, h("i"));
    const navBtn = (n, ic, label) => h("button", { class: "nav", type: "button", disabled: n == null, "aria-label": label, onclick: () => { if (n != null) location.hash = `#/r/${n}`; } }, icon(ic));
    const dock = h("div", { class: "dock" }, h("div", { class: "in" },
      navBtn(prev, "left", "이전 부수"),
      h("div", { class: "mid" }, learn, star, meterFill),
      navBtn(next, "right", "다음 부수")));
    const root = h("article", { style: `--gc:${gcolor(g)}` }, parts);
    root.dock = dock;
    root.prevNo = prev;
    root.nextNo = next;
    return { node: root, title: `${g.name} · ${sub.name}`, reading: true, doc: `${r.c} ${r.hun}`, dir };
  }

  /* ───────── 찾기 ───────── */
  const norm = (s) => String(s).toLowerCase().replace(/\s+/g, "");
  const INDEX = ORDER.map((n) => {
    const r = R[n];
    const fields = [
      [90, r.c], [60, r.hun], [60, r.names],
      ...r.v.flatMap((v) => [[70, v.form], [40, v.name]]),
      ...r.fam.flatMap((f) => [[80, f.c], [45, f.h], [20, f.w]]),
      ...r.words.flatMap((w) => [[50, w.word], [50, w.reading], [25, w.meaning]]),
      ...r.conf.map((c) => [30, c.c + c.d]),
      [10, r.o], ...r.tips.map((t) => [10, t]), [15, r.exp],
    ];
    return { n, fields };
  });
  function hl(text, q) {
    if (!q) return [text];
    const i = text.toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) return [text];
    return [text.slice(0, i), h("mark", null, text.slice(i, i + q.length)), text.slice(i + q.length)];
  }
  function snippet(text, q) {
    const i = text.toLowerCase().indexOf(q.toLowerCase());
    if (i < 0) return text.slice(0, 60);
    const a = Math.max(0, i - 18);
    return (a > 0 ? "…" : "") + text.slice(a, i + q.length + 36) + (i + q.length + 36 < text.length ? "…" : "");
  }
  function runSearch(q) {
    const nq = norm(q);
    if (!nq) return [];
    const out = [];
    for (const { n, fields } of INDEX) {
      let best = 0;
      let why = null;
      for (const [w, t] of fields) {
        if (!t) continue;
        const lt = norm(t);
        if (lt === nq) { if (w + 40 > best) { best = w + 40; why = t; } }
        else if (lt.includes(nq) && w > best) { best = w; why = t; }
      }
      if (best) out.push({ n, score: best, why });
    }
    return out.sort((a, b) => b.score - a.score || pos[a.n] - pos[b.n]);
  }
  function viewSearch(q0) {
    let timer;
    const input = h("input", { type: "search", inputmode: "search", enterkeyhint: "search", placeholder: "글자, 뜻, 음, 낱말로 찾기", autocomplete: "off", spellcheck: "false", "aria-label": "부수 검색", value: q0 || "" });
    const out = h("div", { class: "results", "aria-live": "polite" });
    let composing = false;
    const draw = () => {
      const q = input.value.trim();
      // 뒤로 가기·새로고침 때 검색어가 남도록 주소만 조용히 바꿉니다(화면을 다시 그리지 않음).
      history.replaceState(null, "", q ? "#/q/" + encodeURIComponent(q) : "#/q");
      if (!q) {
        out.replaceChildren(h("p", { class: "muted" }, "이 글자가 들어 있는 부수도 찾아 줘요. 예를 들어 '休'를 넣으면 사람 인(人)이 나와요."),
          h("div", { class: "hints" }, ["休", "海", "물", "마음", "집", "학교"].map((t) => h("button", { type: "button", onclick: () => { input.value = t; draw(); input.focus(); } }, t))));
        return;
      }
      const res = runSearch(q);
      if (!res.length) { out.replaceChildren(h("p", { class: "muted" }, `'${q}'와 맞는 부수가 없어요. 훈이나 음, 한자 한 글자로 다시 찾아 보세요.`)); return; }
      out.replaceChildren(h("p", { class: "muted", style: "font:600 13px var(--sans)" }, `${res.length}개 찾았어요`),
        ...res.map(({ n, why }) => {
          const r = R[n];
          const direct = why === r.c || why === r.hun || why === r.names;
          return h("a", { class: "card res", href: `#/r/${n}`, style: `--gc:${gcolor(groupOf[n])}` }, h("span", { class: "c" }, r.c),
            h("div", null, h("b", null, hl(`${r.hun} · ${r.names}`, q)), direct ? null : h("small", null, hl(snippet(why, q), q))));
        }));
    };
    input.addEventListener("compositionstart", () => { composing = true; });
    input.addEventListener("compositionend", () => { composing = false; draw(); });
    input.addEventListener("input", () => { if (composing) return; clearTimeout(timer); timer = setTimeout(draw, 120); });
    const root = h("div", null, h("p", { class: "eyebrow" }, "찾아보기"), h("h1", { class: "h-page" }, "부수 찾기"), h("div", { class: "search" }, icon("search"), input), out);
    draw();
    setTimeout(() => { if (!q0 && matchMedia("(min-width: 760px)").matches) input.focus(); }, 60);
    return { node: root, title: "찾기", tab: "search" };
  }

  /* ───────── 복습 카드 ───────── */
  function viewStudy(scope) {
    const scopes = [["unlearned", "아직 안 익힌 것"], ["marks", "별표"], ["all", "전체"], ...GROUPS.map((g) => ["G:" + g.id, g.name])];
    const pool = (sc) => {
      if (sc === "all") return ORDER.slice();
      if (sc === "marks") return ORDER.filter((n) => S.marks.has(n));
      if (sc === "unlearned") return ORDER.filter((n) => !S.learned.has(n));
      if (sc.startsWith("G:")) { const g = GROUPS.find((x) => x.id === sc.slice(2)); return g ? g.children.flatMap((c) => c.nos) : []; }
      return [];
    };
    let sc = scopes.some(([k]) => k === scope) ? scope : "unlearned";
    let queue = [];
    let flipped = false;
    let known = 0;
    let total = 0;
    const root = h("div");
    const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
    function start() { queue = shuffle(pool(sc)); total = queue.length; known = 0; flipped = false; render(false); }
    // focusNext: 카드를 넘긴 뒤에도 키보드·스크린 리더 사용자가 길을 잃지 않도록 새 카드(또는 끝 안내)로 포커스를 옮깁니다.
    function render(focusNext) {
      const head = [h("p", { class: "eyebrow" }, "복습"), h("h1", { class: "h-page" }, "복습 카드"),
        h("div", { class: "scope", role: "group", "aria-label": "복습 범위" }, scopes.map(([k, label]) => h("button", { type: "button", "aria-pressed": String(k === sc), onclick: () => { sc = k; start(); } }, label)))];
      if (!queue.length) {
        const done = h("div", { class: "card done-card", tabindex: "-1" }, h("p", { class: "big" }, total ? "이 범위를 모두 끝냈어요!" : "이 범위에는 카드가 없어요"),
          h("p", { class: "muted", style: "margin-top:8px" }, total ? `${total}장 중 ${known}장을 알고 있었어요.` : sc === "marks" ? "읽다가 별표를 달면 여기에 모여요." : "다른 범위를 골라 보세요."),
          h("div", { class: "row", style: "justify-content:center;margin-top:16px" }, h("button", { class: "btn seal", type: "button", onclick: start }, "다시 섞어서 시작")));
        root.replaceChildren(...head, done);
        if (focusNext) { done.focus(); say(total ? "이 범위를 모두 끝냈어요" : "카드가 없어요"); }
        return;
      }
      const n = queue[0];
      const r = R[n];
      let card;
      if (!flipped) {
        // 앞면: 글자만 보이는 하나의 버튼. 스크린 리더가 글자를 읽고 "뒤집기"를 알립니다.
        card = h("button", { class: "card flash flash-front", type: "button", "aria-label": `${r.c}. 뜻을 떠올린 뒤 눌러서 정답 보기`, onclick: () => { flipped = true; render(true); } },
          h("span", { class: "big", "aria-hidden": "true" }, r.c), h("span", { class: "hint" }, "무슨 뜻일까요? 눌러서 확인"));
      } else {
        // 뒷면: 버튼 안에 링크를 넣지 않도록 일반 영역으로 만들고 읽을 수 있게 포커스를 줍니다.
        card = h("div", { class: "card flash back", tabindex: "-1", role: "group", "aria-label": `정답 ${r.c} ${r.hun}` },
          h("div", { class: "big", style: "font-size:5rem", "aria-hidden": "true" }, r.c), h("h2", null, r.hun), h("p", { class: "muted" }, `${r.names} · ${strokeLabel(r)}`),
          h("div", { class: "fam-line" }, r.fam.slice(0, 4).map((f) => h("span", null, `${f.c} ${f.h}`))), h("p", null, r.tips[0] || r.o),
          h("a", { class: "btn ghost sm", href: `#/r/${n}`, style: "margin-top:14px" }, "자세히 읽기"));
      }
      const actions = h("div", { class: "flash-actions" },
        h("button", { class: "btn ghost", type: "button", disabled: !flipped, onclick: () => { queue.push(queue.shift()); flipped = false; render(true); } }, "다시 볼래요"),
        h("button", { class: "btn seal", type: "button", disabled: !flipped, onclick: () => { queue.shift(); known++; S.learned.add(n); save(); flipped = false; render(true); } }, "알아요"));
      root.replaceChildren(...head, h("div", { class: "count" }, h("span", null, `남은 카드 ${queue.length}장`), h("span", null, `안 것 ${known}장`)), card, actions,
        h("p", { class: "muted", style: "margin-top:12px;font:500 13px/1.6 var(--sans)" }, "'알아요'를 누르면 그 부수가 익힘으로 표시돼요."));
      if (focusNext) {
        card.focus({ preventScroll: true });
        if (flipped) say(`정답: ${r.hun}`);
      }
    }
    start();
    return { node: root, title: "복습", tab: "study" };
  }

  /* ───────── 읽는 법 · 변형 · 자료 ───────── */
  function viewGuide() {
    const num = (n, c) => h("span", { class: "n", style: `--c:${c}` }, n);
    const how = [
      ["큰 글자와 훈음", "부수 번호·획수·수준·쓰임 배지", "var(--rose)"], ["삽화", "글자의 원래 뜻을 상상해 AI가 그린 그림", "var(--amber)"], ["필순", "획이 쓰이는 순서를 칸마다", "var(--teal)"],
      ["유래", "왜 이런 모양이 되었나", "var(--azure)"], ["변형", "모양은 달라도 같은 글자", "var(--violet)"], ["가족 글자", "이 부수가 들어간 글자와 이유", "var(--green)"],
      ["낱말", "일상에서 쓰는 한자어", "var(--rose)"], ["연상", "외우는 노하우와 헷갈리는 쌍", "var(--amber)"], ["3,000자로", "이 계열을 얼마나 읽게 되는가", "var(--ink)"],
    ];
    const steps = [
      ["그림으로 본다", "부수는 처음엔 그림이었다. 왜 이 모양인지 알면 모양이 의미 있는 그림이 된다.", "var(--rose)"],
      ["변형 3종 세트", "氵·扌·忄처럼 위치마다 달라진 모양도 같은 글자. 변형은 한 덩어리로 외운다.", "var(--amber)"],
      ["가족으로 묶는다", "같은 부수가 든 글자를 뜻 갈래별로 한 줄에 세운다. 낱개 암기보다 훨씬 오래 간다.", "var(--green)"],
      ["낱말로 되돌린다", "休息·海洋처럼 실제 낱말에 넣어 쓴다. 쓰임이 붙으면 잊히지 않는다.", "var(--azure)"],
      ["소리 부분을 찾는다", "靑→淸·請·晴·情처럼 소리 부분이 같은 글자끼리 읽는 법을 묶는다.", "var(--violet)"],
    ];
    const lv = { mid: 0, high: 0, none: 0 };
    ORDER.forEach((n) => { lv[R[n].lv]++; });
    const root = h("div", { style: "--gc:var(--seal)" },
      h("p", { class: "eyebrow" }, "읽는 법"), h("h1", { class: "h-page" }, "한자는 외우는 글자가 아니라 '읽는' 글자"),
      h("p", { class: "lede prose" }, "한자 대부분은 뜻을 알려 주는 부분(부수)과 소리를 알려 주는 부분이 합쳐진 글자(형성자)로 알려져 있어요. 부수 214개를 뜻으로 이해하면, 처음 보는 글자도 \"무슨 뜻의 범위인지\"를 짐작할 수 있어요."),
      h("section", { class: "sec" }, secHead("예: 소리 부분 靑(청) 하나로 4글자"),
        h("div", { class: "why-demo" }, h("div", { class: "c" }, h("b", null, "靑"), h("span", null, "푸를 청")),
          [["氵 물", "淸", "맑을 청"], ["言 말", "請", "청할 청"], ["日 해", "晴", "갤 청"], ["心 마음", "情", "뜻 정"]].map(([p, c, n]) => h("div", { class: "card p" }, h("span", { class: "k" }, c), h("div", null, h("small", null, p + " +"), h("span", null, n))))),
        h("p", { class: "prose", style: "margin-top:12px;font-weight:700" }, "뜻(부수)이 바뀌어도 소리는 '청'으로 이어져요. 부수를 알면 뜻이, 소리 부분을 알면 읽는 법이 따라와요."),
        h("p", { class: "prose", style: "margin-top:6px;font-size:.92em" }, "다만 情은 '정'으로 읽혀요. 이렇게 소리가 조금 달라지는 글자도 있어요."),
        h("p", { class: "muted prose", style: "margin-top:6px;font-size:.92em" }, "소리 부분이 같아도 읽는 법이 달라지는 예외가 있어서, 이 앱은 뜻 부분(부수)에 집중해요.")),
      h("section", { class: "sec" }, secHead("숫자로 보는 이 앱"),
        h("p", { class: "prose" }, `전체 부수 ${TOTAL}개를 모두 다뤄요. 1차 분류 ${GROUPS.length}갈래, 2차 분류 ${GROUPS.reduce((a, g) => a + g.children.length, 0)}소분류예요. 기초한자 1800자 기준으로 중학 한자 부수 ${lv.mid}개, 고교 한자 부수 ${lv.high}개, 1800자 밖 부수 ${lv.none}개예요. 1800자는 3,000자의 약 60%이고, 나머지는 '1800자 밖' 글자로 이어져요.`)),
      h("section", { class: "sec" }, secHead("한 부수는 이렇게 읽는다"),
        h("ol", { class: "map-list" }, how.map(([t, d, c], i) => h("li", { class: "card" }, num(i + 1, c), h("div", null, h("b", null, t), h("span", null, d)))))),
      h("section", { class: "sec" }, secHead("배지 읽는 법"),
        h("ul", { class: "badge-rows" },
          [["mid", "중학교에서 배우는 900자. 500자를 아는 학습자의 출발선"], ["high", "고등학교 900자. 3,000자로 가는 1차 관문"], ["none", "1800자 밖(대학·한자능력검정 상위). 3,000자 구간의 대부분"]].map(([k, t]) => h("li", null, h("span", { class: "chip lv-" + k }, LEVEL[k]), h("span", null, t))),
          [["modern", "신문·교과서·이름 등 현대 한자어에 흔히 등장"], ["limited", "특정 분야(법·의학·고전)나 일부 낱말에서만 보임"], ["archaic", "옛글(고어)에서 쓰이던 모양. 현대에선 거의 안 쓰임"], ["dead", "쓰임이 끊긴 사어. 부수 목록을 채우기 위해 실린 글자"]].map(([k, t]) => h("li", null, h("span", { class: "chip u-" + k }, USAGE[k]), h("span", null, t)))),
        h("p", { class: "muted prose", style: "margin-top:10px;font-size:.92em" }, "검정 급수는 기관마다 달라서, 공식 목록이 있는 교육부 기초한자로 표시했어요. 필순에서 획수가 다르면 'N획(모양 M)'으로 적었어요.")),
      h("section", { class: "sec" }, secHead("암기 5단계"),
        h("ol", { class: "steps" }, steps.map(([t, d, c], i) => h("li", { class: "card", style: `--c:${c}` }, h("b", null, `${i + 1}. ${t}`), h("span", null, d))))),
      h("div", { class: "row", style: "margin-top:26px" }, h("a", { class: "btn seal", href: `#/r/${ORDER[0]}` }, "첫 부수부터 읽기"), h("a", { class: "btn ghost", href: "#/variants" }, "변형 모음 보기")));
    return { node: root, title: "읽는 법", tab: "more" };
  }
  function viewVariants() {
    const rows = [["亻", "人", "사람인변", "休"], ["氵", "水", "삼수변", "海"], ["扌", "手", "재방변", "打"], ["忄", "心", "심방변", "情"], ["灬", "火", "연화발", "熱"], ["艹", "艸", "초두머리", "花"],
      ["辶", "辵", "책받침", "道"], ["刂", "刀", "선칼도방", "利"], ["犭", "犬", "개사슴록변", "狗"], ["衤", "衣", "옷의변", "初"], ["礻", "示", "보일시변", "神"], ["阝", "阜", "좌부변(왼쪽)", "陽"], ["阝", "邑", "우부방(오른쪽)", "都"]];
    const find = (ch) => ORDER.find((n) => R[n].c === ch);
    const root = h("div", null, h("p", { class: "eyebrow" }, "한눈에 보기"), h("h1", { class: "h-page" }, "자주 만나는 변형"),
      h("p", { class: "lede prose" }, "왼쪽 변·위쪽 머리·아래 발처럼 자리에 따라 모양이 줄어들어요. 처음 보면 낯설어도 본체 글자와 같은 글자예요."),
      h("div", { class: "var-table", style: "margin-top:16px" }, rows.map(([v, o, nm, ex]) => {
        const n = find(o);
        const body = [h("span", { class: "f" }, v), h("span", { class: "a" }, "←"), h("div", null, h("b", { class: "o" }, o), h("small", null, nm)), h("span", { class: "e" }, ex)];
        return n ? h("a", { class: "card vt", href: `#/r/${n}` }, body) : h("div", { class: "card vt" }, body);
      })));
    return { node: root, title: "변형 모음", tab: "more" };
  }
  function viewAbout() {
    const items = [
      ["부수 체계", "강희자전 214부수(유니코드 강희 부수 U+2F00~)를 기준으로 했어요."],
      ["수준 배지", "교육부 중·고등학교 기초한자 1800자 목록(중학 900·고교 900)에서 계산했어요."],
      ["필순", "Make Me a Hanzi 프로젝트의 필순 데이터(Arphic Public License 등)를 그려 만들었어요. 한국 학교 필순과 일부 다를 수 있어요."],
      ["유래", "설문해자 등에 바탕한 통설이에요. 불확실한 것은 \"~라는 설이 있다\"로 표시했어요."],
      ["연상", "암기를 돕는 이야기이지 어원이 아니에요. '연상' 표시를 붙였어요."],
      ["삽화", "MAI-Image-2.6-Flash로 만든 글자 원뜻 그림이에요. 학습 보조용 상상화예요."],
      ["자형", "한국 상용 정자(번체) 기준이에요. 일본 신자체·중국 간체는 쓰지 않았어요."],
      ["검증", "본문은 AI가 작성하고 별도 AI 검토로 사실을 점검했어요. 그래도 오류가 있을 수 있으니 중요한 곳은 옥편으로 확인하세요."],
      ["글꼴", "본문 글꼴은 Noto Serif CJK KR(SIL Open Font License 1.1)에서 이 앱에 쓰인 글자만 골라 담았어요."],
      ["저장", "익힘·별표·읽던 곳·보기 설정은 이 기기의 브라우저에만 저장돼요. 서버로 보내지 않아요."],
    ];
    const root = h("div", null, h("p", { class: "eyebrow" }, "자료"), h("h1", { class: "h-page" }, "자료와 읽을 때 주의"),
      h("ul", { class: "src" }, items.map(([t, d]) => h("li", { class: "card" }, h("b", null, t), h("span", null, d)))),
      h("p", { class: "muted", style: "margin-top:18px;font:500 13.5px/1.7 var(--sans)" }, "작성: Microsoft Korea STU. 같은 내용을 담은 PPT·PDF 판은 이 폴더의 한자_부수_박살내기_KO_v1 파일이에요."),
      h("div", { class: "row", style: "margin-top:16px" }, h("button", { class: "btn ghost sm", type: "button", onclick: () => {
        if (confirm("익힘·별표·읽던 곳 기록을 모두 지울까요?")) { S.learned.clear(); S.marks.clear(); S.last = null; save(); say("기록을 지웠어요"); route(); }
      } }, "내 기록 지우기")));
    return { node: root, title: "자료·주의", tab: "more" };
  }
  function viewNotFound() {
    return { node: h("div", null, h("h1", { class: "h-page" }, "찾을 수 없는 화면이에요"), h("a", { class: "btn seal", href: "#/" }, "서가로 돌아가기")), title: "없는 화면", tab: "home" };
  }

  /* ───────── 목차 · 설정 ───────── */
  const toc = $("#toc");
  const prefs = $("#prefs");
  function currentNo() { const m = location.hash.match(/^#\/r\/(\d+)/); return m ? +m[1] : null; }
  function openToc() {
    const cur = currentNo();
    const close = () => toc.close();
    toc.replaceChildren(
      h("div", { class: "dlg-h" }, "목차", h("button", { class: "icon-btn", type: "button", "aria-label": "닫기", onclick: close }, icon("close"))),
      h("div", { class: "toc-body" },
        h("div", { class: "toc-links" }, h("a", { href: "#/", onclick: close }, "서가(처음 화면)"), h("a", { href: "#/guide", onclick: close }, "읽는 법"), h("a", { href: "#/strokes", onclick: close }, "획수순 찾기"), h("a", { href: "#/variants", onclick: close }, "변형 모음"), h("a", { href: "#/study", onclick: close }, "복습 카드"), h("a", { href: "#/about", onclick: close }, "자료·주의")),
        GROUPS.map((g) => {
          const mine = g.children.some((c) => c.nos.includes(cur));
          const nos = g.children.flatMap((c) => c.nos);
          return h("details", { open: mine, style: `--gc:${gcolor(g)}` },
            h("summary", null, h("i", { class: "dot" }), `${g.id}  ${g.name}`, h("small", null, `${nos.filter((n) => S.learned.has(n)).length}/${nos.length}`)),
            g.children.map((c) => [h("h4", null, c.name), h("div", { class: "tiles" }, c.nos.map((n) => {
              const t = tile(n);
              t.addEventListener("click", close);
              if (n === cur) t.setAttribute("aria-current", "page");
              return t;
            }))]));
        })));
    toc.showModal();
    const open = toc.querySelector("details[open]");
    if (open) setTimeout(() => open.scrollIntoView({ block: "start" }), 30);
  }
  toc.addEventListener("click", (e) => { if (e.target === toc) toc.close(); });
  function openPrefs() {
    const sample = h("p", { class: "sample" }, "山은 세 개의 봉우리가 솟은 모양에서 나온 글자예요. 큰 글씨가 편하면 아래 슬라이더로 키워 보세요.");
    const seg = (items, cur, on) => h("div", { class: "seg" }, items.map(([k, label]) => h("button", { type: "button", "aria-pressed": String(k === cur), onclick: (e) => {
      on(k);
      e.currentTarget.parentElement.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", "false"));
      e.currentTarget.setAttribute("aria-pressed", "true");
    } }, label)));
    const slider = h("input", { type: "range", min: 15, max: 24, step: 1, value: S.size, "aria-label": "글자 크기", oninput: (e) => { S.size = +e.target.value; applyPrefs(); save(); out.textContent = S.size; } });
    const out = h("b", { style: "min-width:2ch;font-family:var(--sans)" }, S.size);
    prefs.replaceChildren(
      h("div", { class: "row", style: "justify-content:space-between" }, h("b", { style: "font:800 1.2rem var(--serif)" }, "읽기 설정"), h("button", { class: "icon-btn", type: "button", "aria-label": "닫기", onclick: () => prefs.close() }, icon("close"))),
      h("div", { class: "field" }, h("b", null, "바탕"), seg([["auto", "기기 설정"], ["paper", "한지"], ["night", "먹(어둡게)"]], S.theme, (k) => { S.theme = k; applyPrefs(); save(); })),
      h("div", { class: "field" }, h("b", null, "글꼴"), seg([["serif", "명조(책)"], ["sans", "고딕(화면)"]], S.face, (k) => { S.face = k; applyPrefs(); save(); })),
      h("div", { class: "field" }, h("b", null, "글자 크기"), h("div", { class: "size-row" }, h("span", { "aria-hidden": "true" }, "가"), slider, h("span", { "aria-hidden": "true", style: "font-size:1.4em" }, "가"), out)),
      sample);
    prefs.showModal();
  }
  prefs.addEventListener("click", (e) => { if (e.target === prefs) prefs.close(); });

  /* ───────── 길 찾기 ───────── */
  let curDock = null;
  function route() {
    const parts = location.hash.replace(/^#\/?/, "").split("/").map((s) => { try { return decodeURIComponent(s); } catch (e) { return s; } });
    const [a, b] = parts;
    let v;
    if (!a) v = { ...wrap(viewHome()), title: "서가", tab: "home", doc: "" };
    else if (a === "g") v = viewGroup(b);
    else if (a === "r") {
      const no = Number(b);
      const dir = lastPos >= 0 && R[no] ? (pos[no] > lastPos ? "next" : pos[no] < lastPos ? "prev" : undefined) : undefined;
      v = viewRadical(no, dir);
      if (R[no]) lastPos = pos[no];
    } else if (a === "q") v = viewSearch(b || "");
    else if (a === "study") v = viewStudy(b || "");
    else if (a === "guide") v = viewGuide();
    else if (a === "strokes") v = viewStrokes();
    else if (a === "variants") v = viewVariants();
    else if (a === "about") v = viewAbout();
    else v = viewNotFound();
    if (a !== "r") lastPos = -1;
    curDock = v.node.dock || null;
    mount(v.node, v);
  }
  function wrap(node) { return { node }; }

  /* 가로로 밀어서 이전·다음 부수 (세로 스크롤과 구분) */
  let sx = 0, sy = 0, st = 0, tracking = false;
  viewEl.addEventListener("touchstart", (e) => {
    const t = e.touches[0];
    tracking = e.touches.length === 1 && !!currentNo();
    sx = t.clientX; sy = t.clientY; st = Date.now();
  }, { passive: true });
  viewEl.addEventListener("touchend", (e) => {
    if (!tracking) return;
    tracking = false;
    const t = e.changedTouches[0];
    const dx = t.clientX - sx;
    const dy = t.clientY - sy;
    if (Math.abs(dx) < 70 || Math.abs(dx) < Math.abs(dy) * 1.8 || Date.now() - st > 700) return;
    go(dx < 0 ? 1 : -1);
  }, { passive: true });
  function go(step) {
    const no = currentNo();
    if (no == null) return;
    const to = ORDER[pos[no] + step];
    if (to != null) location.hash = `#/r/${to}`;
  }
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey) return;
    const tag = (e.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if (document.querySelector("dialog[open]")) return;
    if (e.key === "ArrowRight") go(1);
    else if (e.key === "ArrowLeft") go(-1);
    else if (e.key === "/") { e.preventDefault(); location.hash = "#/q"; }
  });

  const skip = $(".skip");
  if (skip) skip.addEventListener("click", (e) => { e.preventDefault(); viewEl.focus(); });
  load();
  applyPrefs();
  buildBar();
  window.addEventListener("hashchange", route);
  route();
  // 열 때 접근성: 화면이 바뀌면 본문으로 포커스를 옮겨 스크린 리더가 새 내용을 읽게 합니다.
  window.addEventListener("hashchange", () => { viewEl.focus({ preventScroll: true }); });
  window.__hanja = { route, S };
})();
