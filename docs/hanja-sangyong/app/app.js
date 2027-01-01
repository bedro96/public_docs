"use strict";
/* 상용 한자 박살내기 — 앱 스크립트. 데이터와 글꼴이 이 파일 안에 있어 인터넷 없이도 열립니다.
 * 화면은 모두 createElement로 만들고, HTML 문자열 삽입·동적 코드 실행·네트워크 요청은 쓰지 않습니다. */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  // 자료가 크면 빌드 때 gzip+base64로 줄여 넣습니다(data-enc="gzip"). 풀 때는 브라우저 안의 DecompressionStream만 쓰므로 바깥 요청이 없습니다.
  const dataEl = $("#data");
  const fail = (msg) => { $("#view").textContent = msg; };
  const start = (D) => {
  const CH = D.chars;
  const ORDER = D.order;
  const BUNDLES = D.bundles;
  const DESKS = D.desks;
  const TOTAL = ORDER.length;
  const BY_ID = {};
  BUNDLES.forEach((b) => { b.ext = !!b.ext; BY_ID[b.id] = b; });
  // 한 면 안에서는 기본 묶음이 먼저, 확장 묶음이 그다음에 옵니다(파일 순서는 유지).
  const DESK = {};
  DESKS.forEach((d) => { DESK[d.id] = d; d.bundles = BUNDLES.filter((b) => b.desk === d.id).sort((a, b) => Number(a.ext) - Number(b.ext)); d.chars = d.bundles.flatMap((b) => [...b.c]); });
  const SEQ = DESKS.flatMap((d) => d.bundles);
  SEQ.forEach((b, i) => { b.i = i; });
  // 기본(교육부 기초한자)과 확장을 나누는 기준은 자료의 lv("e")입니다. 숫자는 모두 자료에서 셉니다.
  const isExt = (c) => !!CH[c] && CH[c].lv === "e";
  const CORE_CHARS = ORDER.filter((c) => !isExt(c));
  const EXT_CHARS = ORDER.filter(isExt);
  const NCORE = CORE_CHARS.length;
  const NEXT = EXT_CHARS.length;
  const NMID = ORDER.filter((c) => CH[c].lv === "m").length;
  const NHIGH = ORDER.filter((c) => CH[c].lv === "h").length;
  const HAS_EXT = NEXT > 0;
  const POS = {};
  ORDER.forEach((c, i) => { POS[c] = i; });
  const nf = (n) => n.toLocaleString("ko-KR");
  const enc = encodeURIComponent;
  const SCOPES = ["all", "core", "ext"];
  const SCOPE_NAME = { all: `전체 ${nf(TOTAL)}자`, core: `기본 ${nf(NCORE)}자`, ext: `확장 ${nf(NEXT)}자` };
  const SCOPE_LABEL = { all: `전체 ${nf(TOTAL)}`, core: `기본 ${nf(NCORE)}`, ext: `확장 ${nf(NEXT)}` };
  // 범위 설정(전체·기본·확장)은 목록·검색·퀴즈·진도 숫자에 적용됩니다. 글자 링크로 여는 카드는 범위와 상관없이 열립니다.
  const inScope = (c) => S.scope === "all" || (S.scope === "ext") === isExt(c);
  const bundleIn = (b) => S.scope === "all" || (S.scope === "ext") === b.ext;
  const scopeChars = () => (S.scope === "ext" ? EXT_CHARS : S.scope === "core" ? CORE_CHARS : ORDER);
  const deskBundles = (d) => d.bundles.filter(bundleIn);
  const deskChars = (d) => d.chars.filter(inScope);
  const HAN = /\p{Script=Han}/u;
  const HAN_RUN = /(\p{Script=Han}+)/u;
  const deskVar = (id) => `var(--d-${id})`;
  const bundleOf = (c) => (CH[c] && CH[c].b ? BY_ID[CH[c].b] : null);
  const dcStyle = (c) => { const b = bundleOf(c); return b ? `--dc:${deskVar(b.desk)}` : ""; };
  const eumOf = (c) => CH[c].e.join("/");
  const hunEum = (c) => (CH[c].x ? CH[c].x.h : null);
  const hunPart = (c) => { const h = hunEum(c); return h ? h.split(" ").slice(0, -1).join(" ") : ""; };
  const label = (c) => hunEum(c) || eumOf(c);

  /* ───────── 단어 · 음부 가족 색인 ───────── */
  const ALLWORDS = [];
  const seenWord = new Set();
  ORDER.forEach((c) => {
    const x = CH[c].x;
    if (!x) return;
    x.w.forEach((w) => { if (!seenWord.has(w[0])) { seenWord.add(w[0]); ALLWORDS.push({ c, w }); } });
  });
  const HUNCHARS = ORDER.filter((c) => CH[c].x);
  // 같은 소리 부분(mmh.phonetic)을 가진 글자끼리의 가족. 이 앱의 글자 안에 있는 글자만 담습니다.
  const FAMS = new Map();
  ORDER.forEach((c) => { const p = CH[c].ph; if (p) { if (!FAMS.has(p)) FAMS.set(p, []); FAMS.get(p).push(c); } });
  FAMS.forEach((arr, p) => { if (CH[p] && !arr.includes(p)) arr.unshift(p); });
  const famList = [...FAMS.entries()].filter(([, a]) => a.length >= 2)
    .sort((a, b) => b[1].length - a[1].length || (POS[a[0]] ?? 99999) - (POS[b[0]] ?? 99999) || a[0].codePointAt(0) - b[0].codePointAt(0));

  /* ───────── 저장 ───────── */
  // 키는 이 앱 이름으로 시작해 같은 주소를 쓰는 다른 앱과 섞이지 않게 합니다.
  const KEY = "hanja-sangyong:state";
  const S = { m: {}, last: null, theme: "auto", scope: "all" };
  let storageOK = true;
  function load() {
    let raw = null;
    try { raw = localStorage.getItem(KEY); } catch (e) { storageOK = false; }
    if (!raw) return;
    try {
      const j = JSON.parse(raw);
      Object.entries(j.m || {}).forEach(([c, v]) => { if (CH[c] && (v === 1 || v === 2)) S.m[c] = v; });
      if (BY_ID[j.last]) S.last = j.last;
      if (["auto", "light", "dark"].includes(j.theme)) S.theme = j.theme;
      if (HAS_EXT && SCOPES.includes(j.scope)) S.scope = j.scope;
    } catch (e) { /* 저장된 값이 깨졌으면 새로 시작합니다 */ }
  }
  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify({ v: 1, m: S.m, last: S.last, theme: S.theme, scope: S.scope }));
      storageOK = true;
    } catch (e) {
      // 저장소가 막힌 브라우저(사생활 보호 모드 등)에서는 이번 방문 동안만 기억하므로, 화면에 그 사실을 알립니다.
      storageOK = false;
    }
  }
  const counts = () => { let k = 0, u = 0; for (const c in S.m) { if (CH[c] && inScope(c)) { if (S.m[c] === 1) k++; else u++; } } return { k, u }; };
  const knownIn = (chars) => chars.filter((c) => S.m[c] === 1).length;
  function setMark(c, v) {
    if (v) S.m[c] = v; else delete S.m[c];
    save();
    say(`${c} ${v === 1 ? "알아요로 표시" : v === 2 ? "헷갈려요로 표시" : "표시 해제"}` + (storageOK ? "" : ". 이 브라우저는 기록을 저장하지 못해 이번 방문 동안만 기억해요"));
  }
  const mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function applyTheme() {
    const dark = S.theme === "dark" || (S.theme === "auto" && mq && mq.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    const m = $('meta[name="theme-color"]');
    if (m) m.setAttribute("content", dark ? "#12151F" : "#F6F1E7");
  }
  if (mq && mq.addEventListener) mq.addEventListener("change", applyTheme);

  /* ───────── DOM 도우미 ───────── */
  const SVGNS = "http://www.w3.org/2000/svg";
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
    home: "M5 4h11a2 2 0 0 1 2 2v13H7a2 2 0 0 1-2-2V4zM18 9h2v8a2 2 0 0 1-2 2M8 8h7M8 12h7M8 16h4",
    search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
    list: "M4 6h16M4 12h16M4 18h10",
    quiz: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.6 9.4a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1.9-1.1 1.7M12 17v.01",
    read: "M4 20l4-1 10-10-3-3L5 16l-1 4zM14 6l3 3",
    chev: "M6 9l6 6 6-6",
    check: "M5 12.5l4.5 4.5L19 7.5",
    x: "M6 6l12 12M18 6L6 18",
    help: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM9.6 9.4a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1.1.9-1.1 1.7M12 17v.01",
    lock: "M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6l7-3zM9 12l2.2 2.2L15.5 10",
    sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M2 12h2M20 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
    moon: "M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z",
    auto: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 3v18",
    arrow: "M5 12h14M13 6l6 6-6 6",
  };
  function icon(name) {
    const svg = document.createElementNS(SVGNS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "i");
    svg.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(SVGNS, "path");
    p.setAttribute("d", ICONS[name]);
    svg.append(p);
    return svg;
  }
  const live = $("#live");
  function say(t) { live.textContent = ""; setTimeout(() => { live.textContent = t; }, 30); }
  // 문장 속 한자 덩어리를 .hz로 감싸 같은 글꼴에서 조금 더 굵게 보이게 합니다(굵은 글꼴에는 한자를 담지 않아 용량을 아낍니다).
  const hanRuns = (text) => text.split(HAN_RUN).map((t, i) => (i % 2 ? h("span", { class: "hz" }, t) : t));
  const pct = (n, t) => (t ? Math.round((n / t) * 100) : 0);
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  const meter = (p) => h("div", { class: "meter", "aria-hidden": "true" }, h("i", { style: `--p:${p}` }));

  /* ───────── 확장 배지 · 급수 칩 · 글자 링크 ───────── */
  const charHref = (c) => `#/c/${enc(c)}`;
  const extMarks = (c) => (isExt(c) ? [h("span", { class: "xbadge" }, "확장"), CH[c].g ? h("span", { class: "xgrade", title: `한국어문회 ${CH[c].g}` }, CH[c].g) : null] : null);
  const extSpan = (c) => (isExt(c) ? h("span", { class: "xm" }, extMarks(c)) : null);
  const extSay = (c) => (isExt(c) ? `, 확장 한자${CH[c].g ? ` ${CH[c].g}` : ""}` : "");
  const lvText = (c) => (isExt(c) ? `확장 한자${CH[c].g ? ` · ${CH[c].g}` : ""}` : `${LV[CH[c].lv]} 한자`);
  const charLink = (ch) => h("a", { class: "xl", href: charHref(ch), lang: "ko", title: label(ch), "aria-label": `${ch} ${label(ch)} 보기` }, ch);
  // 글 속 한자 가운데 이 앱의 글자이면서 카드 주인이 아닌 것만 링크로 바꿉니다. 나머지는 글로 그대로 둡니다(텍스트 노드만 만들어 HTML이 끼어들 수 없습니다).
  // tipOut이면 이 앱 밖의 한자에 안내 말풍선을 답니다(구성 요소 칩용).
  function linkify(text, self, tipOut) {
    const out = [];
    String(text).split(HAN_RUN).forEach((seg, i) => {
      if (!seg) return;
      if (!(i % 2)) { out.push(seg); return; }
      const run = [];
      let plain = "";
      const flush = () => { if (plain) { run.push(plain); plain = ""; } };
      for (const ch of seg) {
        if (ch !== self && CH[ch]) { flush(); run.push(charLink(ch)); }
        else if (tipOut && ch !== self) { flush(); run.push(h("span", { class: "xo", title: `이 앱의 ${nf(TOTAL)}자에 없는 글자예요` }, ch)); }
        else plain += ch;
      }
      flush();
      out.push(h("span", { class: "hz" }, run));
    });
    return out;
  }
  function scopeSeg(onChange) {
    if (!HAS_EXT) return null;
    const btns = SCOPES.map((k) => h("button", { class: "scope-opt", type: "button", "data-k": k, "aria-pressed": String(S.scope === k), onclick: () => {
      if (S.scope === k) return;
      S.scope = k;
      save();
      btns.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.k === S.scope)));
      say(`글자 범위 ${SCOPE_NAME[k]}`);
      onChange(k);
    } }, SCOPE_LABEL[k]));
    return h("div", { class: "scope", role: "group", "aria-label": "글자 범위" }, h("span", { class: "scope-l" }, "범위"), h("div", { class: "seg seg--scope" }, btns));
  }
  // 목록 화면(홈·면·가나다·음부 가족)은 범위가 바뀌면 같은 자리에서 다시 그립니다.
  function rescope(k) {
    saveScroll();
    route(true);
    const b = $(`.scope-opt[data-k="${k}"]`);
    if (b) b.focus({ preventScroll: true });
  }

  /* ───────── 상단 바 · 탭 ───────── */
  const barEl = $("#bar");
  const tabsEl = $("#tabs");
  const viewEl = $("#view");
  const THEME_LABEL = { auto: "자동", light: "밝게", dark: "어둡게" };
  function buildBar() {
    const next = { auto: "light", light: "dark", dark: "auto" };
    const btn = h("button", {
      class: "icon-btn", type: "button", "aria-label": `화면 밝기: ${THEME_LABEL[S.theme]}. 누르면 바뀝니다`,
      onclick: () => { S.theme = next[S.theme]; save(); applyTheme(); buildBar(); say(`화면 밝기 ${THEME_LABEL[S.theme]}`); },
    }, icon(S.theme === "dark" ? "moon" : S.theme === "light" ? "sun" : "auto"));
    barEl.replaceChildren(
      h("a", { class: "brand", href: "#/", "aria-label": "상용 한자 박살내기 처음 화면" }, h("b", { class: "seal", "aria-hidden": "true" }, "常"), h("span", null, "상용 한자 박살내기")),
      btn);
  }
  const TAB_DEFS = [["home", "#/", "홈", "home"], ["search", "#/q", "찾기", "search"], ["index", "#/index", "가나다", "list"], ["quiz", "#/quiz", "퀴즈", "quiz"], ["read", "#/read", "기사 읽기", "read"]];
  function buildTabs(active) {
    tabsEl.replaceChildren(...TAB_DEFS.map(([id, href, text, ic]) => h("a", { href, "aria-current": id === active ? "page" : null }, icon(ic), text)));
  }

  /* ───────── 길 찾기 (location.hash, 뒤로 가기 지원) ───────── */
  let shown = null;
  let current = null;
  let teardown = null;
  let booted = false;
  function saveScroll() { try { history.replaceState({ y: Math.round(window.scrollY) }, ""); } catch (e) { /* 주소 표시줄만 영향 */ } }
  function replaceHash(hash) { try { history.replaceState(history.state, "", hash); } catch (e) { /* 일부 환경 */ } shown = location.hash; }
  function go(href) {
    if (href === location.hash) { route(false); return; }
    saveScroll();
    try { history.pushState({ y: 0 }, "", href); } catch (e) { location.hash = href; return; }
    route(false);
  }
  document.addEventListener("click", (e) => {
    const a = e.target.closest ? e.target.closest('a[href^="#/"]') : null;
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || a.target) return;
    e.preventDefault();
    go(a.getAttribute("href"));
  });
  window.addEventListener("popstate", () => route(true));
  window.addEventListener("hashchange", () => { if (location.hash !== shown) route(false); });
  let scrollTimer;
  window.addEventListener("scroll", () => { clearTimeout(scrollTimer); scrollTimer = setTimeout(saveScroll, 300); }, { passive: true });
  try { history.scrollRestoration = "manual"; } catch (e) { /* 무시 */ }

  // 뒤로·앞으로 가기로 돌아온 화면에서만 떠날 때의 스크롤 자리가 있습니다(주소창에 직접 쓴 이동에는 없음).
  const savedY = (isPop) => (isPop && history.state && Number.isFinite(history.state.y) ? history.state.y : undefined);
  function mount(v, isPop) {
    if (teardown) { teardown(); teardown = null; }
    shown = location.hash;
    current = v;
    document.title = (v.doc || v.title ? `${v.doc || v.title} · ` : "") + "상용 한자 박살내기";
    buildTabs(v.tab);
    viewEl.classList.remove("enter");
    viewEl.replaceChildren(v.node);
    void viewEl.offsetWidth;
    viewEl.classList.add("enter");
    teardown = v.teardown || null;
    const saved = savedY(isPop);
    window.scrollTo(0, saved || 0);
    if (v.after) v.after(saved);
    else if (booted) viewEl.focus({ preventScroll: true });
    if (booted) say(`${v.doc || v.title || "홈"} 화면`);
  }
  function route(isPop) {
    const parts = location.hash.replace(/^#\/?/, "").split("/").map((s) => { try { return decodeURIComponent(s); } catch (e) { return s; } });
    const [a, b, c] = parts;
    // #/c/<글자>가 기본 주소이고, 예전 #/char/<글자>도 같은 곳으로 갑니다.
    if ((a === "c" || a === "char") && b && current && current.bundleId && CH[b] && CH[b].b === current.bundleId && current.openChar) {
      shown = location.hash;
      current.openChar(b, true, savedY(isPop));
      return;
    }
    let v;
    if (!a) v = viewHome();
    else if (a === "desk") v = viewDesk(b);
    else if (a === "bundle") v = viewBundle(b);
    else if (a === "c" || a === "char") v = viewBundle(CH[b] ? CH[b].b : null, b);
    else if (a === "q") v = viewSearch(b || "");
    else if (a === "index") v = viewIndex(b);
    else if (a === "family") v = viewFamily(b);
    else if (a === "quiz") v = viewQuiz(b, c);
    else if (a === "read") v = viewRead();
    else if (a === "about") v = viewAbout();
    else v = viewNotFound();
    mount(v, isPop);
  }

  /* ───────── 오늘의 5자 (날짜로 정해지고 하루 동안 같음) ───────── */
  function todayChars(date = new Date()) {
    const L = scopeChars();
    const N = L.length;
    if (!N) return [];
    const day = Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 864e5);
    const gcd = (a, b) => (b ? gcd(b, a % b) : a);
    const stride = [7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47].find((s) => gcd(s, N) === 1) || 1;
    const n = Math.min(5, N);
    return Array.from({ length: n }, (_, k) => L[(((day * 5 + k) * stride) % N + N) % N]);
  }
  const dateLine = (date = new Date()) => date.toLocaleDateString("ko-KR", { year: "numeric", month: "long", day: "numeric", weekday: "long" });

  /* ───────── 홈 ───────── */
  const scopeNote = () => (HAS_EXT
    ? `기본 ${nf(NCORE)}자는 교육부 한문교육용 기초한자(중학 ${nf(NMID)} + 고교 ${nf(NHIGH)}), 확장 ${nf(NEXT)}자는 한국어문회 급수(3급Ⅱ 이하·2급·1급) 한자 가운데 현대 한자어에서 쓰임이 있는 글자를 골라 더했습니다.`
    : `한자는 교육부 한문교육용 기초한자(중학 ${nf(NMID)} + 고교 ${nf(NHIGH)}) 기준이며,`);
  function ringEl(p) {
    const C = 2 * Math.PI * 40;
    const svg = document.createElementNS(SVGNS, "svg");
    svg.setAttribute("viewBox", "0 0 100 100");
    svg.setAttribute("aria-hidden", "true");
    const mk = (cls) => {
      const c = document.createElementNS(SVGNS, "circle");
      c.setAttribute("cx", "50"); c.setAttribute("cy", "50"); c.setAttribute("r", "40"); c.setAttribute("class", cls);
      return c;
    };
    const bg = mk("bg");
    const fg = mk("fg");
    fg.setAttribute("stroke-dasharray", C.toFixed(1));
    fg.setAttribute("stroke-dashoffset", (C * (1 - p / 100)).toFixed(1));
    svg.append(bg, fg);
    return h("div", { class: "ring", role: "img", "aria-label": `전체의 ${p}%를 알아요로 표시했어요` }, svg, h("b", null, p + "%"));
  }
  function tcharLink(c) {
    const m = S.m[c];
    return h("a", { class: "tchar" + (m === 1 ? " k" : m === 2 ? " u" : ""), href: charHref(c), lang: "ko", "aria-label": `${c} ${label(c)}${extSay(c)}` },
      h("span", { class: "c", "aria-hidden": "true" }, c), h("span", { class: "h" }, hunPart(c) || eumOf(c)), extSpan(c));
  }
  function viewHome() {
    const { k, u } = counts();
    const list = scopeChars();
    const resume = S.last && BY_ID[S.last] && bundleIn(BY_ID[S.last]) ? BY_ID[S.last] : null;
    const first = SEQ.find((b) => b.w && bundleIn(b)) || SEQ.find(bundleIn);
    const mast = h("section", { class: "mast" },
      h("div", { class: "mast-top" }, h("span", null, dateLine()), h("span", null, HAS_EXT ? `한자 ${nf(TOTAL)}자 · 기초 ${nf(NCORE)} + 확장 ${nf(NEXT)}` : `한문교육용 기초한자 ${nf(TOTAL)}자`)),
      h("h1", null, "상용 ", h("em", null, "한자"), " 박살내기"),
      h("p", { class: "mast-sub" }, "신문 제목 속 한자어를 뜻으로 짐작하며 읽는다"),
      h("div", { class: "mast-han", "aria-hidden": "true" }, "常用漢字"));
    const prog = h("section", { class: "card prog", "aria-labelledby": "prog-h" }, ringEl(pct(k, list.length)),
      h("div", null,
        h("h2", { id: "prog-h" }, `알아요 ${nf(k)} / ${nf(list.length)}자`),
        h("p", null, `헷갈려요 ${nf(u)}자 · 아직 ${nf(list.length - k)}자 남았어요`),
        storageOK ? null : h("p", { class: "warn-note" }, "이 브라우저는 기록을 저장하지 못해요. 이번 방문 동안만 기억해요."),
        h("div", { class: "btns" },
          first ? h("a", { class: "btn btn--vm btn--sm", href: `#/bundle/${resume ? resume.id : first.id}` }, resume ? `이어 보기 · ${resume.name}` : "첫 묶음 시작") : null,
          u ? h("a", { class: "btn btn--ghost btn--sm", href: "#/quiz/marks" }, "헷갈려요 퀴즈") : null)));
    const tc = todayChars();
    const today = h("section", { class: "card today", "aria-labelledby": "today-h" },
      h("div", { class: "today-h" }, h("h2", { id: "today-h" }, "오늘의 5자"), h("small", null, "날마다 바뀌어요")),
      h("div", { class: "today-grid" }, tc.map(tcharLink)),
      h("div", { class: "btns", style: "margin-top:12px" }, tc.length ? h("a", { class: "btn btn--ghost btn--sm", href: "#/quiz/today" }, "5자 퀴즈") : null));
    const desks = h("div", { class: "desks" }, DESKS.map((d) => {
      const nb = deskBundles(d).length;
      const dc = deskChars(d);
      const nc = dc.length;
      const kk = knownIn(dc);
      return h("a", { class: "card dcard" + (nb ? "" : " empty"), href: `#/desk/${d.id}`, style: `--dc:${deskVar(d.id)}`, "aria-label": `${d.name} 면, 묶음 ${nb}개` },
        h("span", { class: "em", "aria-hidden": "true" }, d.em),
        h("h3", null, d.name),
        h("p", { class: "bl" }, nb ? d.blurb : d.bundles.length ? "이 범위에는 묶음이 없어요" : "준비 중이에요"),
        h("div", { class: "ct" }, h("span", null, `묶음 ${nb} · ${nf(nc)}자`), nb ? meter(pct(kk, nc)) : null, nb ? h("span", null, `${kk}/${nc}`) : null));
    }));
    const sc = h("div", { class: "shortcuts" },
      h("a", { class: "card sc", href: "#/family" }, h("b", null, "음부 가족"), h("span", null, "소리 부분이 같은 글자끼리 묶어 읽기")),
      h("a", { class: "card sc", href: "#/read" }, h("b", null, "기사 읽기 도우미"), h("span", null, "붙여넣은 기사에서 상용 한자 찾기")),
      h("a", { class: "card sc", href: "#/quiz" }, h("b", null, "퀴즈"), h("span", null, "훈음과 낱말 독음을 맞혀 보기")),
      h("a", { class: "card sc", href: "#/about" }, h("b", null, "소개와 자료"), h("span", null, "범위, 출처, 읽을 때 주의할 점")));
    const root = h("div", null, mast, scopeSeg(rescope), h("div", { class: "front" }, prog, today),
      h("h2", { class: "h-sec" }, "열 개의 면(데스크)", h("small", null, `묶음 ${SEQ.filter(bundleIn).length}개`)), desks,
      h("h2", { class: "h-sec" }, "더 보기"), sc,
      h("p", { class: "foot" }, `작성: Microsoft Korea STU · ${scopeNote()} 낱말의 신문 사용은 작성자의 판단입니다.`));
    return { node: root, title: "", tab: "home" };
  }

  /* ───────── 데스크 ───────── */
  function viewDesk(id) {
    const d = DESK[id];
    if (!d) return viewNotFound();
    const dbs = deskBundles(d);
    const dcs = deskChars(d);
    const kk = knownIn(dcs);
    const head = h("section", { class: "dhead", style: `--dc:${deskVar(d.id)}` },
      h("div", { class: "em", "aria-hidden": "true" }, d.em),
      h("div", null, h("span", { class: "kicker" }, "데스크"), h("h1", null, d.name), h("p", null, `${d.blurb} · 묶음 ${dbs.length}개 · ${nf(dcs.length)}자`),
        dcs.length ? h("div", { "aria-label": `알아요 ${kk}자, 전체 ${dcs.length}자` }, meter(pct(kk, dcs.length))) : null));
    const list = dbs.length
      ? h("div", { class: "blist" }, dbs.map((b) => {
        const cs = [...b.c];
        const bk = knownIn(cs);
        return h("a", { class: "card bcard" + (b.ext ? " is-ext" : ""), href: `#/bundle/${b.id}`, style: `--dc:${deskVar(d.id)}`, lang: "ko" },
          h("span", { class: "n", "aria-hidden": "true" }, String(d.bundles.indexOf(b) + 1).padStart(2, "0")),
          h("h2", null, b.name, b.ext ? h("span", { class: "xbadge" }, "확장") : null, b.w ? null : h("span", { class: "badge-wip" }, "작성 중")),
          h("p", { class: "th" }, b.theme),
          h("div", { class: "cs", "aria-label": `글자 ${cs.length}자` }, b.c),
          h("div", { class: "ct" }, h("span", null, `알아요 ${bk}/${cs.length}`), meter(pct(bk, cs.length))));
      }))
      : h("div", { class: "wip" }, h("b", null, d.bundles.length ? "이 범위에는 묶음이 없어요" : "이 면은 준비 중이에요"), h("p", null, d.bundles.length ? "위의 범위를 바꾸면 다른 묶음이 보여요." : "묶음이 채워지면 여기에 나타나요."));
    const root = h("div", null, h("nav", { class: "crumbs", "aria-label": "현재 위치" }, h("a", { href: "#/" }, "홈"), "›", h("span", null, d.name)), head, scopeSeg(rescope),
      dcs.length ? h("div", { class: "btns", style: "margin-top:14px" }, h("a", { class: "btn btn--vm btn--sm", href: `#/quiz/desk/${d.id}` }, "이 면 퀴즈")) : null, list);
    return { node: root, title: d.name, tab: "home", doc: `${d.name} 면` };
  }

  /* ───────── 글자 카드 ───────── */
  const LV = { m: "중학", h: "고교" };
  function partsList(x, self) {
    return h("ul", { class: "parts", "aria-label": "구성 요소" }, x.p.map(([part, role, note]) =>
      h("li", { class: `part role-${role}` }, h("span", { class: "pc" }, linkify(part, self, true)), h("span", { class: "pr" }, role), h("span", { class: "pn" }, note))));
  }
  function sibBlock(c) {
    const r = CH[c];
    const blocks = [];
    const chipFor = (s, isPhon) => h("a", { class: "sib" + (isPhon ? " is-phon" : ""), href: charHref(s), "aria-label": `${s} ${label(s)}${isPhon ? ", 소리 부분 글자" : ""}${extSay(s)}` },
      h("span", { class: "sc-c" }, s), h("span", { class: "sc-e" }, eumOf(s)), isExt(s) ? h("span", { class: "xbadge xbadge--s" }, "확장") : null);
    if (r.ph && FAMS.has(r.ph)) {
      const sibs = FAMS.get(r.ph).filter((s) => s !== c);
      if (sibs.length) {
        blocks.push(h("section", { class: "sec-mini" }, h("h4", null, "같은 소리 부분을 가진 글자"),
          h("p", { class: "small muted" }, `소리 부분 ${r.ph}${CH[r.ph] ? `(${eumOf(r.ph)})` : ""} — ${nf(TOTAL)}자 안에서 ${sibs.length}자`),
          h("div", { class: "sibs" }, sibs.map((s) => chipFor(s, s === r.ph))),
          h("p", { class: "fam-note" }, "읽는 소리가 같은 경우가 많지만 달라진 글자도 있어요. "), h("a", { class: "small", href: `#/family/${enc(r.ph)}`, style: "text-decoration:underline" }, "가족 전체 보기")));
      }
    }
    if (FAMS.has(c)) {
      const kids = FAMS.get(c).filter((s) => s !== c);
      if (kids.length) {
        blocks.push(h("section", { class: "sec-mini" }, h("h4", null, "이 글자를 소리 부분으로 가진 글자"),
          h("div", { class: "sibs" }, kids.map((s) => chipFor(s, false))),
          h("a", { class: "small", href: `#/family/${enc(c)}`, style: "text-decoration:underline" }, "가족 전체 보기")));
      }
    }
    return blocks;
  }
  function charCard(c, ctx) {
    const r = CH[c];
    const x = r.x;
    const id = "cb-" + c.codePointAt(0).toString(16);
    let open = false;
    const body = h("div", { class: "cc-body", id, hidden: true });
    const toggle = h("button", { class: "cc-toggle", type: "button", "aria-expanded": "false", "aria-controls": id, onclick: () => setOpen(!open, true) },
      h("span", { class: "hzbox", lang: "ko" }, c),
      h("span", { class: "cc-main" },
        h("span", { class: "cc-hun" }, x ? x.h : `${eumOf(c)} · 훈은 작성 중`),
        h("span", { class: "cc-chips" }, isExt(c) ? extMarks(c) : h("span", { class: "chip" }, LV[r.lv] + " 한자"), h("span", { class: "chip" }, `${r.s}획`), r.r ? h("span", { class: "chip" }, `부수 ${r.r}`) : null,
          x ? h("span", { class: "chip chip--dc" }, x.f) : null)),
      icon("chev"));
    const know = h("button", { class: "mk mk-know", type: "button", "aria-pressed": "false", "aria-label": `${c} 알아요`, onclick: () => flip(1) }, icon("check"), "알아요");
    const unsure = h("button", { class: "mk mk-unsure", type: "button", "aria-pressed": "false", "aria-label": `${c} 헷갈려요`, onclick: () => flip(2) }, icon("help"), "헷갈려요");
    const el = h("article", { class: "cc" + (isExt(c) ? " is-ext" : ""), id: "c-" + c.codePointAt(0).toString(16), style: dcStyle(c), "data-char": c }, h("h3", { class: "sr" }, `${c} ${label(c)}${extSay(c)}`), toggle, h("div", { class: "cc-marks", role: "group", "aria-label": `${c} 학습 표시` }, know, unsure), body);
    function sync() {
      know.setAttribute("aria-pressed", String(S.m[c] === 1));
      unsure.setAttribute("aria-pressed", String(S.m[c] === 2));
    }
    function flip(v) { setMark(c, S.m[c] === v ? 0 : v); sync(); if (ctx && ctx.onMark) ctx.onMark(c); }
    function build() {
      if (!x) {
        body.append(h("section", { class: "sec-mini" }, h("h4", null, "기본 정보"),
          h("p", null, `음 ${eumOf(c)} · ${lvText(c)} · ${r.s}획${r.r ? ` · 부수 ${r.r}` : ""}`),
          h("p", { class: "small muted" }, "이 글자의 구성 원리와 낱말은 작성 중이에요.")), ...sibBlock(c));
        return;
      }
      const left = h("div", null,
        h("section", { class: "sec-mini" }, h("h4", null, "구성 원리"), h("p", null, linkify(x.st, c)), partsList(x, c)),
        x.o ? h("section", { class: "sec-mini" }, h("h4", null, "유래"), h("p", null, linkify(x.o, c))) : null);
      const right = h("div", null,
        h("section", { class: "sec-mini" }, h("h4", null, "신문 속 낱말"),
          h("ul", { class: "wlist" }, x.w.map(([w, rd, mn, news]) => h("li", { class: "w" },
            h("div", { class: "w-top" }, h("span", { class: "w-han" }, linkify(w, c)), h("span", { class: "w-rd" }, rd), h("span", { class: "w-mn" }, mn)),
            h("q", { class: "w-news" }, news))))),
        h("section", { class: "sec-mini tip" }, h("h4", null, "외우기 연상"), h("p", null, linkify(x.t, c))),
        x.cf ? h("section", { class: "sec-mini" }, h("h4", null, "헷갈리는 글자"), h("div", { class: "conf" },
          CH[x.cf[0]] && x.cf[0] !== c ? h("a", { class: "cch", href: charHref(x.cf[0]), "aria-label": `${x.cf[0]} ${label(x.cf[0])} 보기${extSay(x.cf[0])}` }, x.cf[0]) : h("span", { class: "cch" }, x.cf[0]),
          h("p", { class: "small" }, linkify(x.cf[1], c)))) : null);
      body.append(h("div", { class: "two" }, left, right), ...sibBlock(c));
    }
    function setOpen(v, user) {
      open = v;
      toggle.setAttribute("aria-expanded", String(v));
      body.hidden = !v;
      el.classList.toggle("open", v);
      if (v && !body.firstChild) build();
      if (user && ctx && ctx.onToggle) ctx.onToggle(c, v);
    }
    sync();
    return { el, toggle, sync, setOpen, get open() { return open; } };
  }

  /* ───────── 묶음 한 장 ───────── */
  function viewBundle(id, openC) {
    const b = BY_ID[id];
    if (!b) {
      const lone = openC && CH[openC];
      if (!lone) return viewNotFound();
      const card = charCard(openC, {});
      card.setOpen(true);
      return { node: h("div", null, h("h1", { class: "h-page" }, "묶음에 아직 넣지 않은 글자"), h("div", { class: "cgrid" }, card.el)), title: openC, tab: "home", doc: `${openC} ${label(openC)}` };
    }
    const d = DESK[b.desk];
    S.last = b.id;
    save();
    const cs = [...b.c];
    const cards = {};
    const refresh = () => {
      cs.forEach((c) => {
        const a = stripEls[c];
        if (a) a.className = S.m[c] === 1 ? "k" : S.m[c] === 2 ? "u" : "";
      });
      const kk = knownIn(cs);
      prog.textContent = `알아요 ${kk}/${cs.length}`;
    };
    const ctx = {
      onMark: refresh,
      onToggle: (c, v) => {
        replaceHash(v ? charHref(c) : `#/bundle/${b.id}`);
        if (v) say(`${c} ${label(c)} 펼침`);
      },
    };
    cs.forEach((c) => { cards[c] = charCard(c, ctx); });
    const stripEls = {};
    const strip = h("nav", { class: "strip", "aria-label": "이 묶음의 글자" }, cs.map((c) => {
      const a = h("a", { href: charHref(c), lang: "ko", "aria-label": `${c} ${label(c)}` }, c);
      stripEls[c] = a;
      return a;
    }));
    const prog = h("span", null, "");
    const allBtn = h("button", { class: "btn btn--ghost btn--sm", type: "button", "aria-pressed": "false", onclick: () => {
      const on = allBtn.getAttribute("aria-pressed") !== "true";
      allBtn.setAttribute("aria-pressed", String(on));
      allBtn.textContent = on ? "모두 접기" : "모두 펼치기";
      cs.forEach((c) => cards[c].setOpen(on));
      replaceHash(`#/bundle/${b.id}`);
    } }, "모두 펼치기");
    // 범위 밖 묶음을 글자 링크로 열었을 때는 같은 갈래(기본/확장)의 이웃으로 넘깁니다.
    const near = (dir) => { for (let k = b.i + dir; k >= 0 && k < SEQ.length; k += dir) { if (bundleIn(SEQ[k]) || (!bundleIn(b) && SEQ[k].ext === b.ext)) return SEQ[k]; } return null; };
    const prev = near(-1);
    const next = near(1);
    const pn = (t, cls, text) => (t ? h("a", { class: cls, href: `#/bundle/${t.id}` }, h("small", null, text), h("b", null, t.name)) : h("span", { class: cls }));
    const parts = [
      h("nav", { class: "crumbs", "aria-label": "현재 위치" }, h("a", { href: "#/" }, "홈"), "›", h("a", { href: `#/desk/${d.id}` }, d.name), "›", h("span", null, b.name)),
      h("section", { class: "bhead" }, h("span", { class: "kicker" }, `${d.name} 면 · ${d.bundles.indexOf(b) + 1}/${d.bundles.length}`, b.ext ? h("span", { class: "xbadge" }, "확장") : null), h("h1", null, b.name), h("p", { class: "th" }, b.theme),
        h("div", { class: "btns" }, h("a", { class: "btn btn--vm btn--sm", href: `#/quiz/bundle/${b.id}` }, "이 묶음 퀴즈"), allBtn)),
    ];
    if (b.w) {
      parts.push(h("section", { class: "clip", "aria-label": "이 묶음의 신문 제목" }, h("span", { class: "clip-label" }, "오늘의 제목"),
        h("p", { class: "clip-h", lang: "ko" }, hanRuns(b.hl[0])), h("p", { class: "clip-g" }, b.hl[1])));
    } else {
      parts.push(h("div", { class: "wip" }, h("b", null, "이 묶음은 작성 중이에요"), h("p", null, "글자의 음과 기본 정보를 먼저 보여 드려요. 구성 원리와 낱말은 곧 채워져요.")));
    }
    parts.push(strip, h("p", { class: "legend" }, h("span", null, h("i", { class: "d" }), "알아요"), h("span", null, h("i", { class: "q" }), "헷갈려요"), prog),
      h("div", { class: "cbar" }, h("h2", null, `글자 ${cs.length}자`)), h("div", { class: "cgrid" }, cs.map((c) => cards[c].el)));
    if (b.w) parts.push(h("section", { class: "story" }, h("h2", null, "이야기로 이어 외우기"), h("p", null, hanRuns(b.story))));
    parts.push(h("nav", { class: "pager", "aria-label": "이전·다음 묶음" }, pn(prev, "prev", "이전 묶음"), pn(next, "next", "다음 묶음")));
    const root = h("article", { style: `--dc:${deskVar(d.id)}` }, parts);
    refresh();
    let hitTimer;
    // y가 있으면(뒤로 가기) 떠날 때의 스크롤 자리로 돌아가되, 카드가 화면 밖이면 카드로 옮깁니다. 없으면 카드를 맨 위로 가져옵니다.
    function openChar(c, focus, y) {
      const card = cards[c];
      if (!card) return;
      card.setOpen(true);
      cs.forEach((k) => cards[k].el.classList.remove("hit"));
      card.el.classList.add("hit");
      clearTimeout(hitTimer);
      hitTimer = setTimeout(() => card.el.classList.remove("hit"), 2600);
      if (Number.isFinite(y)) {
        window.scrollTo(0, y);
        const r = card.el.getBoundingClientRect();
        if (r.bottom < 0 || r.top > window.innerHeight) card.el.scrollIntoView({ block: "start" });
      } else card.el.scrollIntoView({ block: "start" });
      if (focus) card.toggle.focus({ preventScroll: true });
      document.title = `${c} ${label(c)} · 상용 한자 박살내기`;
      say(`${c} ${label(c)}`);
    }
    return {
      node: root, title: b.name, tab: "home", doc: openC && cards[openC] ? `${openC} ${label(openC)} · ${b.name}` : b.name, bundleId: b.id, cards, openChar,
      after: (y) => { if (openC && cards[openC]) openChar(openC, true, y); else viewEl.focus({ preventScroll: true }); },
    };
  }

  /* ───────── 찾기 ───────── */
  const norm = (s) => String(s).toLowerCase().replace(/\s+/g, "");
  const SIDX = ORDER.map((c) => {
    const x = CH[c].x;
    return { c, e: CH[c].e.map(norm), full: x ? norm(x.h) : "", part: x ? norm(hunPart(c)) : "", b: bundleOf(c) };
  });
  const WIDX = ALLWORDS.map(({ c, w }) => ({ c, w, k: norm(w[0]), r: norm(w[1]), m: norm(w[2]), n: norm(w[3]) }));
  function runSearch(q) {
    const nq = norm(q);
    const out = { chars: [], words: [], bundles: [] };
    if (!nq) return out;
    const hanOnly = [...nq].every((ch) => HAN.test(ch));
    const inQ = hanOnly && nq.length >= 2 ? new Set([...nq]) : null;
    SIDX.forEach((r, i) => {
      let s = 0;
      let why = "";
      if (r.c === nq) s = 100;
      else if (r.e.includes(nq)) { s = 85; why = "음"; }
      else if (r.full === nq) { s = 95; why = "훈음"; }
      else if (r.part && r.part === nq) { s = 90; why = "훈"; }
      else if (r.part && r.part.includes(nq)) { s = 65; why = "훈"; }
      else if (r.full.includes(nq)) { s = 50; why = "훈음"; }
      else if (inQ && inQ.has(r.c)) { s = 70; why = "검색어에 들어 있는 글자"; }
      // 범위 밖 글자는 거르되, 글자 하나를 정확히 쳤을 때는 범위와 상관없이 보여 줍니다.
      if (s && (s === 100 || inScope(r.c))) out.chars.push({ c: r.c, s, why, i });
    });
    WIDX.forEach((r, i) => {
      let s = 0;
      let why = "";
      if (r.k === nq) { s = 95; why = "낱말"; }
      else if (r.r === nq) { s = 80; why = "독음"; }
      else if (r.k.includes(nq)) { s = 60; why = "낱말"; }
      else if (r.r.includes(nq)) { s = 55; why = "독음"; }
      else if (r.m.includes(nq)) { s = 30; why = "뜻"; }
      else if (nq.length >= 2 && r.n.includes(nq)) { s = 15; why = "신문 속 쓰임"; }
      if (s && inScope(r.c)) out.words.push({ ...r, s, why, i });
    });
    if (!hanOnly || nq.length < 2) {
      SEQ.forEach((b) => { if (nq.length >= 2 && bundleIn(b) && (norm(b.name).includes(nq) || norm(b.theme).includes(nq))) out.bundles.push(b); });
    }
    out.chars.sort((a, b) => b.s - a.s || a.i - b.i);
    out.words.sort((a, b) => b.s - a.s || a.i - b.i);
    return out;
  }
  function hl(text, q) {
    const nq = String(q).trim();
    if (!nq) return [text];
    const i = text.toLowerCase().indexOf(nq.toLowerCase());
    if (i < 0) return [text];
    return [text.slice(0, i), h("mark", null, text.slice(i, i + nq.length)), text.slice(i + nq.length)];
  }
  // 한자 한 글자(이 앱의 글자)만 넣었을 때 곧장 갈 글자. 입력하는 도중에 옮기면 두 글자 낱말을 칠 수 없어 Enter에서만 옮깁니다.
  const jumpTarget = (q) => { const t = String(q).trim(); return t && [...t].length === 1 && CH[t] ? t : null; };
  function viewSearch(q0) {
    const input = h("input", { type: "search", inputmode: "search", enterkeyhint: "search", placeholder: "한자, 음, 훈, 낱말, 독음으로 찾기", autocomplete: "off", spellcheck: "false", "aria-label": "한자 검색", value: q0 || "" });
    const out = h("div", { class: "results", "aria-live": "polite" });
    let composing = false;
    let nChars = 30;
    let nWords = 30;
    const draw = () => {
      const q = input.value.trim();
      // 뒤로 가기·새로고침 때 검색어가 남도록 주소만 조용히 바꿉니다(화면을 다시 그리지 않음).
      replaceHash(q ? `#/q/${enc(q)}` : "#/q");
      if (!q) {
        const eg = (todayChars()[0] || ORDER[0] || "");
        out.replaceChildren(h("p", { class: "muted" }, "한자 한 글자, 음(선), 훈(가릴), 낱말(選擧), 독음(선거), 뜻으로 찾을 수 있어요. 한자 한 글자를 넣고 Enter를 누르면 그 글자 카드로 바로 가요."),
          h("div", { class: "hints" }, [eg, "선", "가릴", "선거"].filter(Boolean).map((t) => h("button", { type: "button", onclick: () => { input.value = t; nChars = 30; nWords = 30; draw(); input.focus(); } }, t))));
        return;
      }
      const res = runSearch(q);
      const total = res.chars.length + res.words.length + res.bundles.length;
      if (!total) { out.replaceChildren(h("p", { class: "muted" }, `'${q}'와 맞는 글자나 낱말이 없어요. 음이나 훈, 한자 한 글자로 다시 찾아 보세요.`)); return; }
      const rows = [h("p", { class: "muted small", id: "sr-count" }, `글자 ${res.chars.length}개 · 낱말 ${res.words.length}개${res.bundles.length ? ` · 묶음 ${res.bundles.length}개` : ""}를 찾았어요`)];
      if (jumpTarget(q)) rows.push(h("p", { class: "muted small jump-hint" }, `Enter를 누르면 ${q} 카드로 바로 가요`));
      if (res.bundles.length) {
        rows.push(h("h2", { class: "res-h" }, "묶음"));
        res.bundles.slice(0, 12).forEach((b) => rows.push(h("a", { class: "card res", href: `#/bundle/${b.id}`, style: `--dc:${deskVar(b.desk)}` },
          h("span", { class: "r-ch", "aria-hidden": "true" }, "▤"), h("div", null, h("b", null, hl(b.name, q)), h("small", null, `${DESK[b.desk].name} · ${b.theme}`)))));
      }
      if (res.chars.length) {
        rows.push(h("h2", { class: "res-h" }, "글자"));
        res.chars.slice(0, nChars).forEach(({ c, why }) => {
          const b = bundleOf(c);
          rows.push(h("a", { class: "card res res-ch", href: charHref(c), style: dcStyle(c), lang: "ko" }, h("span", { class: "r-ch" }, c),
            h("div", null, h("b", null, hl(label(c), q), extSpan(c)), h("small", null, `${why ? why + " · " : ""}${b ? `${b.name} · ${DESK[b.desk].name}` : "묶음 없음"}`))));
        });
        if (res.chars.length > nChars) rows.push(h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => { nChars += 60; draw(); } }, `글자 더 보기 (${res.chars.length - nChars}개 남음)`));
      }
      if (res.words.length) {
        rows.push(h("h2", { class: "res-h" }, "낱말"));
        res.words.slice(0, nWords).forEach(({ c, w, why }) => {
          rows.push(h("a", { class: "card res res-wd", href: charHref(c), style: dcStyle(c), lang: "ko" }, h("span", { class: "r-wd" }, w[0]),
            h("div", null, h("b", null, hl(w[1], q), extSpan(c)), h("small", null, h("span", null, hl(w[2], q)), ` · ${why}`), h("small", null, hl(w[3], q)))));
        });
        if (res.words.length > nWords) rows.push(h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => { nWords += 60; draw(); } }, `낱말 더 보기 (${res.words.length - nWords}개 남음)`));
      }
      out.replaceChildren(...rows);
    };
    input.addEventListener("compositionstart", () => { composing = true; });
    input.addEventListener("compositionend", () => { composing = false; nChars = 30; nWords = 30; draw(); });
    input.addEventListener("input", () => { if (composing) return; nChars = 30; nWords = 30; draw(); });
    const root = h("div", null, h("span", { class: "kicker" }, "찾아보기"), h("h1", { class: "h-page" }, "글자·낱말 찾기"),
      scopeSeg(() => { nChars = 30; nWords = 30; draw(); }),
      h("form", { class: "search", role: "search", onsubmit: (e) => { e.preventDefault(); const t = jumpTarget(input.value); if (t) go(charHref(t)); } }, icon("search"), input), out);
    draw();
    return { node: root, title: "찾기", tab: "search", after: () => { if (!q0) input.focus(); else viewEl.focus({ preventScroll: true }); } };
  }

  /* ───────── 가나다 찾아보기 · 음부 가족 ───────── */
  const CONS = ["ㄱ", "ㄴ", "ㄷ", "ㄹ", "ㅁ", "ㅂ", "ㅅ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
  const INITIAL_OF = [0, 0, 1, 2, 2, 3, 4, 5, 5, 6, 6, 7, 8, 8, 9, 10, 11, 12, 13];
  const consOf = (c) => {
    const code = CH[c].e[0].codePointAt(0) - 0xAC00;
    return code >= 0 && code < 11172 ? CONS[INITIAL_OF[Math.floor(code / 588)]] : "기타";
  };
  const byCons = () => {
    const m = {};
    scopeChars().forEach((c) => { (m[consOf(c)] = m[consOf(c)] || []).push(c); });
    return m;
  };
  function tile(c, extra) {
    const m = S.m[c];
    return h("a", { class: "tile" + (m === 1 ? " k" : m === 2 ? " u" : "") + (extra ? " " + extra : ""), href: charHref(c), style: dcStyle(c), lang: "ko", "aria-label": `${c} ${label(c)}${bundleOf(c) ? `, ${bundleOf(c).name} 묶음` : ""}${extSay(c)}` },
      h("span", { class: "c", "aria-hidden": "true" }, c), h("span", { class: "h", "aria-hidden": "true" }, hunPart(c) || (CH[c].x ? "" : "·")), extSpan(c));
  }
  const indexTabs = (cur) => h("div", { class: "seg", role: "group", "aria-label": "찾아보기 방식" },
    h("a", { href: "#/index", "aria-current": cur === "index" ? "page" : null }, "음으로 찾기"), h("a", { href: "#/family", "aria-current": cur === "family" ? "page" : null }, "음부 가족"));
  function viewIndex(cons) {
    const BYCONS = byCons();
    const avail = CONS.filter((k) => BYCONS[k]).concat(BYCONS["기타"] ? ["기타"] : []);
    const cur = avail.includes(cons) ? cons : avail[0];
    const bar = h("nav", { class: "cons", "aria-label": "첫 자음" }, avail.map((k) => h("a", { href: `#/index/${enc(k)}`, "aria-current": k === cur ? "page" : null }, k, h("small", null, BYCONS[k].length))));
    const groups = new Map();
    (BYCONS[cur] || []).forEach((c) => { const e = CH[c].e[0]; if (!groups.has(e)) groups.set(e, []); groups.get(e).push(c); });
    const secs = [...groups.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([e, cs]) =>
      h("section", { class: "syl", "aria-label": `${e} 음` }, h("h3", null, e, h("small", null, `${cs.length}자`)), h("div", { class: "tiles" }, cs.map((c) => tile(c)))));
    const root = h("div", null, h("span", { class: "kicker" }, "찾아보기"), h("h1", { class: "h-page" }, "가나다로 찾기"), indexTabs("index"), scopeSeg(rescope), bar,
      cur ? h("p", { class: "muted small" }, `'${cur}'으로 시작하는 음의 글자 ${BYCONS[cur].length}자 · 글자를 누르면 그 묶음으로 가요`) : h("p", { class: "muted" }, "글자가 없어요."), secs);
    return { node: root, title: "가나다 찾기", tab: "index" };
  }
  const famDist = (members) => {
    const m = new Map();
    members.forEach((c) => { const e = eumOf(c); m.set(e, (m.get(e) || 0) + 1); });
    return [...m.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
  };
  function viewFamily(p) {
    if (p) {
      const members = FAMS.get(p);
      if (!members || members.length < 1) return viewNotFound();
      const dist = famDist(members);
      const root = h("div", null,
        h("nav", { class: "crumbs", "aria-label": "현재 위치" }, h("a", { href: "#/family" }, "음부 가족"), "›", h("span", null, `소리 부분 ${p}`)),
        h("section", { class: "dhead", style: "--dc:var(--role-sound)" }, h("div", { class: "em", "aria-hidden": "true", lang: "ko" }, p),
          h("div", null, h("span", { class: "kicker" }, "음부 가족"), h("h1", null, `소리 부분 ${p}${CH[p] ? ` · ${label(p)}` : ""}`),
            h("p", null, `${nf(TOTAL)}자 안에서 이 소리 부분을 가진 글자 ${members.length}자`))),
        h("div", { class: "dist", "aria-label": "음 분포" }, dist.map(([e, n]) => h("span", { class: "chip" }, `${e} ${n}자`))),
        h("p", { class: "muted small" }, "소리 부분이 같아도 읽는 소리가 달라진 글자가 있어요. 음 분포를 보고 예외를 눈여겨보세요."),
        h("div", { class: "tiles", style: "margin-top:12px" }, members.map((c) => tile(c, c === p ? "is-phon" : ""))));
      return { node: root, title: `소리 부분 ${p}`, tab: "index", doc: `음부 가족 ${p}` };
    }
    const list = h("div", { class: "fams" });
    const input = h("input", { type: "search", placeholder: "글자나 음으로 거르기 (예: 청)", "aria-label": "음부 가족 거르기", autocomplete: "off", spellcheck: "false" });
    const cards = famList.map(([k, all]) => ({ k, members: all.filter((c) => inScope(c) || c === k) })).filter((f) => f.members.length >= 2).map(({ k, members }) => {
      const dist = famDist(members);
      const el = h("a", { class: "card fam", href: `#/family/${enc(k)}`, lang: "ko", "aria-label": `소리 부분 ${k}, ${members.length}자` },
        h("span", { class: "pc", "aria-hidden": "true" }, k), h("div", null, h("div", { class: "ms", "aria-hidden": "true" }, members.filter((c) => c !== k).join("")),
          h("div", { class: "ct" }, `${members.length}자 · ${dist.slice(0, 4).map(([e, n]) => `${e} ${n}`).join(" · ")}`)));
      return { el, hay: k + members.join("") + dist.map((d) => d[0]).join(" ") };
    });
    const count = h("p", { class: "muted small", role: "status" });
    const apply = () => {
      const q = input.value.trim();
      let n = 0;
      cards.forEach(({ el, hay }) => { const ok = !q || hay.includes(q); el.hidden = !ok; if (ok) n++; });
      count.textContent = `${n}개 가족`;
    };
    input.addEventListener("input", apply);
    list.append(...cards.map((c) => c.el));
    apply();
    const root = h("div", null, h("span", { class: "kicker" }, "찾아보기"), h("h1", { class: "h-page" }, "음부 가족"), indexTabs("family"),
      scopeSeg(rescope),
      h("p", { class: "lede" }, `한자의 상당수는 뜻 부분과 소리 부분이 합쳐진 글자예요. 소리 부분이 같은 글자끼리 묶으면 읽는 법이 한꺼번에 외워져요. ${nf(TOTAL)}자 안의 글자만 보여 드려요.`),
      h("div", { class: "search", style: "margin-top:12px" }, icon("search"), input), count, list);
    return { node: root, title: "음부 가족", tab: "index" };
  }

  /* ───────── 퀴즈 ───────── */
  const QCFG = { kind: "mixed", count: 10 };
  let QZ = null;
  let PASTE = { text: "", chars: [] };
  function scopeInfo(sc) {
    const [k, id] = sc.split(":");
    const tag = S.scope === "all" ? "" : S.scope === "core" ? " · 기본" : " · 확장";
    if (k === "desk" && DESK[id]) return { chars: deskChars(DESK[id]), name: `${DESK[id].name} 면${tag}` };
    if (k === "bundle" && BY_ID[id]) return { chars: [...BY_ID[id].c], name: `${BY_ID[id].name} 묶음` };
    if (k === "marks") return { chars: scopeChars().filter((c) => S.m[c] === 2), name: `헷갈려요로 표시한 글자${tag}` };
    if (k === "today") return { chars: todayChars(), name: "오늘의 5자" };
    if (k === "paste") return { chars: PASTE.chars.slice(), name: "붙여넣은 기사 속 글자" };
    return { chars: scopeChars().slice(), name: SCOPE_NAME[S.scope] };
  }
  const itemsFor = (chars) => ({
    hun: chars.filter((c) => CH[c] && CH[c].x).map((c) => ({ t: "hun", c })),
    read: (() => { const seen = new Set(); const o = []; chars.forEach((c) => { const x = CH[c] && CH[c].x; if (x) x.w.forEach((w) => { if (!seen.has(w[0])) { seen.add(w[0]); o.push({ t: "read", c, w }); } }); }); return o; })(),
  });
  // 헷갈려요로 표시한 글자는 더 자주, 알아요 글자는 덜 나오도록 가중치를 두어 뽑습니다.
  function sample(items, n) {
    const keyed = items.map((it) => { const m = S.m[it.c]; const wgt = m === 2 ? 3 : m === 1 ? 0.35 : 1; return { it, k: Math.pow(Math.random(), 1 / wgt) }; });
    return keyed.sort((a, b) => b.k - a.k).slice(0, n).map((o) => o.it);
  }
  function buildItems(chars, kind, count) {
    const { hun, read } = itemsFor(chars);
    if (kind === "hun") return shuffle(sample(hun, count));
    if (kind === "read") return shuffle(sample(read, count));
    const a = sample(hun, Math.ceil(count / 2));
    const b = sample(read, Math.ceil(count / 2));
    // 한쪽이 모자라면 다른 쪽으로 채웁니다.
    const need = count - a.length - b.length;
    let extra = [];
    if (need > 0) extra = sample(hun.filter((x) => !a.includes(x)).concat(read.filter((x) => !b.includes(x))), need);
    return shuffle(a.concat(b, extra)).slice(0, count);
  }
  // 보기는 고른 범위 안의 글자에서 뽑되, 후보가 너무 적으면 전체에서 뽑습니다.
  const distractorChars = (c) => { const L = S.scope !== "all" && inScope(c) ? HUNCHARS.filter(inScope) : HUNCHARS; return L.length >= 12 ? L : HUNCHARS; };
  const distractorWords = (c) => { const L = S.scope !== "all" && inScope(c) ? ALLWORDS.filter((o) => inScope(o.c)) : ALLWORDS; return L.length >= 12 ? L : ALLWORDS; };
  function makeQuestion(it) {
    if (it.t === "hun") {
      const ans = CH[it.c].x.h;
      const r = CH[it.c];
      const cands = distractorChars(it.c).filter((c) => c !== it.c && CH[c].x.h !== ans).map((c) => {
        const o = CH[c];
        return { v: o.x.h, s: (o.e[0] === r.e[0] ? 3 : 0) + (o.r && o.r === r.r ? 2 : 0) + (o.b === r.b ? 2 : 0) + (bundleOf(c) && bundleOf(it.c) && bundleOf(c).desk === bundleOf(it.c).desk ? 1 : 0) + Math.random() * 2 };
      }).sort((a, b) => b.s - a.s);
      const picks = [];
      for (const c of cands) { if (!picks.includes(c.v)) picks.push(c.v); if (picks.length === 3) break; }
      if (!picks.length) return null;
      return { prompt: it.c, big: it.c, kindLabel: "이 한자의 훈과 음은?", ans, choices: shuffle([ans, ...picks]) };
    }
    const ans = it.w[1];
    const first = ans[0];
    const last = ans[ans.length - 1];
    const cands = distractorWords(it.c).filter((o) => o.w[1] !== ans).map((o) => {
      const rd = o.w[1];
      return { v: rd, s: (rd.length === ans.length ? 2 : 0) + (rd[0] === first ? 1.5 : 0) + (rd[rd.length - 1] === last ? 1.5 : 0) + ([...o.w[0]].some((ch) => it.w[0].includes(ch)) ? 1 : 0) + Math.random() * 1.5 };
    }).sort((a, b) => b.s - a.s);
    const picks = [];
    for (const c of cands) { if (!picks.includes(c.v)) picks.push(c.v); if (picks.length === 3) break; }
    if (!picks.length) return null;
    return { prompt: it.w[0], big: it.w[0], word: true, kindLabel: "이 낱말의 독음은?", ans, choices: shuffle([ans, ...picks]) };
  }
  function scopeOptions(cur) {
    const og = (name, opts) => h("optgroup", { label: name }, opts);
    return [
      h("option", { value: "all" }, SCOPE_NAME[S.scope]), h("option", { value: "marks" }, "헷갈려요로 표시한 글자"), h("option", { value: "today" }, "오늘의 5자"),
      PASTE.chars.length ? h("option", { value: "paste" }, "붙여넣은 기사 속 글자") : null,
      og("면(데스크)", DESKS.filter((d) => deskChars(d).length || cur === `desk:${d.id}`).map((d) => h("option", { value: `desk:${d.id}` }, d.name))),
      og("묶음", SEQ.filter((b) => bundleIn(b) || cur === `bundle:${b.id}`).map((b) => h("option", { value: `bundle:${b.id}` }, `${DESK[b.desk].name} · ${b.name}${b.ext ? " (확장)" : ""}`))),
    ];
  }
  function viewQuiz(a, b) {
    let sc = a === "desk" || a === "bundle" ? `${a}:${b}` : ["all", "marks", "today", "paste"].includes(a) ? a : "all";
    if (!scopeInfo(sc).chars.length && sc !== "all" && sc !== "marks" && sc !== "today" && sc !== "paste") sc = "all";
    const root = h("div");
    let keyHandler = null;
    const unbind = () => { if (keyHandler) { document.removeEventListener("keydown", keyHandler); keyHandler = null; } };
    function setup() {
      unbind();
      QZ = null;
      const select = h("select", { id: "q-scope", "aria-label": "퀴즈 범위" }, scopeOptions(sc));
      select.value = sc;
      if (select.value !== sc) select.value = "all";
      const info = h("p", { class: "card qs-info", role: "status" });
      const startBtn = h("button", { class: "btn btn--vm", type: "button" }, "시작하기");
      const seg = (name, opts, cur, on) => h("div", { class: "opts", role: "group", "aria-label": name }, opts.map(([k, t]) => h("button", { class: "opt", type: "button", "aria-pressed": String(k === cur), onclick: (e) => {
        on(k);
        e.currentTarget.parentElement.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", "false"));
        e.currentTarget.setAttribute("aria-pressed", "true");
        refresh();
      } }, t)));
      function refresh() {
        const { chars, name } = scopeInfo(sc);
        const it = itemsFor(chars);
        const feasibleHun = new Set(HUNCHARS.map((c) => CH[c].x.h)).size >= 2;
        const feasibleRead = new Set(ALLWORDS.map((o) => o.w[1])).size >= 2;
        const nh = feasibleHun ? it.hun.length : 0;
        const nr = feasibleRead ? it.read.length : 0;
        const n = QCFG.kind === "hun" ? nh : QCFG.kind === "read" ? nr : nh + nr;
        info.textContent = chars.length
          ? `${name} · 글자 ${chars.length}자 → 훈음 문제 ${nh}개, 독음 문제 ${nr}개를 낼 수 있어요.` + (n ? ` 이번엔 ${Math.min(QCFG.count, n)}문제를 풀어요.` : " 아직 이 범위에는 풀 문제가 없어요(작성 중).")
          : `${name}: 글자가 없어요. ` + (sc === "marks" ? "글자 카드에서 '헷갈려요'를 누르면 여기에 모여요." : sc === "paste" ? "기사 읽기에서 글을 붙여 넣으면 생겨요." : "다른 범위를 골라 보세요.");
        startBtn.disabled = !n;
        startBtn.setAttribute("aria-disabled", String(!n));
      }
      select.addEventListener("change", () => { sc = select.value; replaceHash(sc === "all" ? "#/quiz" : `#/quiz/${sc.replace(":", "/")}`); refresh(); });
      startBtn.addEventListener("click", () => {
        const { chars, name } = scopeInfo(sc);
        const items = buildItems(chars, QCFG.kind, QCFG.count).filter((it) => makeQuestion(it));
        if (items.length) run(items, name);
      });
      const scopeBar = scopeSeg(() => {
        select.replaceChildren(...scopeOptions(sc));
        select.value = sc;
        refresh();
      });
      root.replaceChildren(h("span", { class: "kicker" }, "퀴즈"), h("h1", { class: "h-page" }, "훈음·독음 맞히기"),
        h("p", { class: "lede" }, "네 개의 보기 중에서 고르세요. 틀린 문제는 잠시 뒤에 다시 나와요."), scopeBar,
        h("div", { class: "qs" },
          h("fieldset", null, h("legend", null, "범위"), select),
          h("fieldset", null, h("legend", null, "문제 종류"), seg("문제 종류", [["hun", "한자 → 훈음"], ["read", "낱말 → 독음"], ["mixed", "섞어서"]], QCFG.kind, (k) => { QCFG.kind = k; })),
          h("fieldset", null, h("legend", null, "문제 수"), seg("문제 수", [[10, "10문제"], [20, "20문제"], [30, "30문제"]], QCFG.count, (k) => { QCFG.count = k; })),
          info, h("div", { class: "btns" }, startBtn)));
      refresh();
    }
    function run(items, scopeName) {
      const total = items.length;
      const queue = items.slice();
      let resolved = 0;
      let first = 0;
      const missed = [];
      QZ = { scope: sc, total, get resolved() { return resolved; }, get first() { return first; }, cur: null };
      function ask() {
        if (!queue.length) { finish(); return; }
        let it = queue.shift();
        let q = makeQuestion(it);
        while (!q && queue.length) { it = queue.shift(); q = makeQuestion(it); }
        if (!q) { finish(); return; }
        let answered = false;
        QZ.cur = { item: it, q, answerIndex: q.choices.indexOf(q.ans) };
        const retry = it.tries ? h("span", { class: "chip qretry", style: "--c:var(--vm-t)" }, "다시 나온 문제") : null;
        const nextBtn = h("button", { class: "btn btn--vm qnext", type: "button", disabled: true, onclick: ask }, queue.length || (it.tries && !it.done) ? "다음 문제" : "결과 보기");
        const fb = h("div", { class: "qfb", role: "status", hidden: true });
        const btns = q.choices.map((txt, i) => h("button", { class: "choice", type: "button", "data-i": String(i), onclick: () => choose(i) },
          h("span", { class: "no", "aria-hidden": "true" }, String(i + 1)), h("span", null, txt), h("span", { class: "mark-slot" })));
        function choose(i) {
          if (answered) return;
          answered = true;
          const ok = q.choices[i] === q.ans;
          it.tries = (it.tries || 0) + 1;
          if (it.firstOK === undefined) { it.firstOK = ok; if (ok) first++; else if (!missed.includes(it)) missed.push(it); }
          if (ok) { it.done = true; resolved++; } else if (it.tries < 3) queue.splice(Math.min(queue.length, 2 + Math.floor(Math.random() * 2)), 0, it); else { it.done = true; resolved++; }
          btns.forEach((bt, k) => {
            bt.disabled = true;
            const slot = bt.querySelector(".mark-slot");
            if (q.choices[k] === q.ans) { bt.classList.add("ok"); slot.append(icon("check")); slot.firstChild.setAttribute("class", "i mark"); bt.append(h("span", { class: "sr" }, "정답")); }
            else if (k === i) { bt.classList.add("bad"); slot.append(icon("x")); slot.firstChild.setAttribute("class", "i mark"); bt.append(h("span", { class: "sr" }, "내가 고른 오답")); }
            else bt.classList.add("dim");
          });
          const x = CH[it.c].x;
          fb.hidden = false;
          fb.className = "qfb " + (ok ? "ok" : "bad");
          fb.replaceChildren(h("b", null, ok ? "정답이에요!" : `아쉬워요. 정답은 '${q.ans}'`),
            it.t === "hun"
              ? [h("p", null, `${it.c} = ${q.ans}`), x ? h("p", null, hanRuns(x.st)) : null]
              : [h("p", null, `${it.w[0]}(${it.w[1]}) — ${it.w[2]}`), h("p", null, `「${it.w[3]}」`)],
            h("a", { class: "small", href: charHref(it.c), style: "text-decoration:underline" }, `${it.c} 카드 보기`));
          nextBtn.disabled = false;
          nextBtn.setAttribute("aria-disabled", "false");
          nextBtn.textContent = queue.length ? "다음 문제" : "결과 보기";
          nextBtn.focus();
          say(ok ? "정답이에요" : `오답. 정답은 ${q.ans}`);
          updateMeta();
        }
        const meta = h("div", { class: "qm" });
        const bar = h("div", { class: "meter qbar", role: "progressbar", "aria-label": "진행률", "aria-valuemin": "0", "aria-valuemax": String(total) }, h("i", { style: "--p:0" }));
        function updateMeta() {
          meta.replaceChildren(h("span", null, `푼 문제 ${resolved} / ${total}`), h("span", null, `처음에 맞힌 문제 ${first}`));
          bar.setAttribute("aria-valuenow", String(resolved));
          bar.firstChild.style.setProperty("--p", pct(resolved, total));
        }
        updateMeta();
        root.replaceChildren(meta, bar,
          h("section", { class: "card qcard", "aria-label": "문제" }, retry, h("p", { class: "qk" }, q.kindLabel, extSpan(it.c)), h("p", { class: "qbig" + (q.word ? " word" : ""), lang: "ko" }, q.big)),
          h("div", { class: "choices", role: "group", "aria-label": "보기" }, btns), fb, nextBtn);
        keyHandler = (e) => {
          if (e.metaKey || e.ctrlKey || e.altKey) return;
          const n = Number(e.key);
          if (n >= 1 && n <= q.choices.length && !answered) { e.preventDefault(); choose(n - 1); }
        };
        document.addEventListener("keydown", keyHandler);
        window.scrollTo(0, 0);
        const firstChoice = btns[0];
        if (firstChoice) firstChoice.focus({ preventScroll: true });
      }
      function finish() {
        unbind();
        const p = pct(first, total);
        const msg = p >= 90 ? "신문 1면도 거뜬히 읽겠어요!" : p >= 70 ? "잘했어요. 틀린 글자만 한 번 더 보면 돼요." : p >= 40 ? "절반쯤 왔어요. 틀린 글자를 카드에서 다시 읽어 보세요." : "처음엔 다 그래요. 묶음 카드를 읽고 다시 도전해요.";
        const miss = missed.filter((it) => it.firstOK === false);
        const markBtn = h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => {
          miss.forEach((it) => { if (S.m[it.c] !== 2) S.m[it.c] = 2; });
          save();
          markBtn.disabled = true;
          markBtn.textContent = "표시했어요";
          say("틀린 글자를 헷갈려요로 표시했어요" + (storageOK ? "" : ". 이 브라우저는 기록을 저장하지 못해요"));
        } }, "틀린 글자를 '헷갈려요'로 표시");
        const again = h("button", { class: "btn btn--vm", type: "button", onclick: () => { const it = buildItems(scopeInfo(sc).chars, QCFG.kind, QCFG.count).filter((x) => makeQuestion(x)); if (it.length) run(it, scopeName); } }, "다시 풀기");
        root.replaceChildren(h("span", { class: "kicker" }, "결과"), h("h1", { class: "h-page" }, scopeName),
          h("section", { class: "card score", "aria-label": "점수" }, h("div", { class: "n" }, `${first}`, h("small", null, ` / ${total}`)), h("p", null, `처음에 맞힌 문제 · ${p}%`), p >= 70 ? h("div", { class: "stamp", "aria-hidden": "true" }, "합격") : null, h("p", { style: "margin-top:8px" }, msg)),
          miss.length ? h("section", null, h("h2", { class: "h-sec" }, `다시 볼 글자 ${miss.length}개`),
            h("div", { class: "missed" }, miss.map((it) => h("a", { class: "sib", href: charHref(it.c), lang: "ko", "aria-label": `${it.c} ${label(it.c)}${extSay(it.c)}` }, h("span", { class: "sc-c" }, it.t === "hun" ? it.c : it.w[0]), h("span", { class: "sc-e" }, it.t === "hun" ? label(it.c) : it.w[1]), isExt(it.c) ? h("span", { class: "xbadge xbadge--s" }, "확장") : null))),
            miss.some((it) => S.m[it.c] !== 2) ? markBtn : null) : h("p", { class: "muted", style: "margin:12px 0" }, "틀린 문제가 없어요."),
          h("div", { class: "btns", style: "margin-top:16px" }, again, h("button", { class: "btn btn--ghost", type: "button", onclick: setup }, "범위·종류 바꾸기")));
        window.scrollTo(0, 0);
        const hd = $("h1", root);
        if (hd) { hd.setAttribute("tabindex", "-1"); hd.focus({ preventScroll: true }); }
        say(`점수 ${first} / ${total}`);
      }
      ask();
    }
    setup();
    return { node: root, title: "퀴즈", tab: "quiz", teardown: unbind };
  }

  /* ───────── 새 기사 읽기 도우미 (붙여넣은 글은 이 기기 밖으로 나가지 않고 저장도 하지 않음) ───────── */
  function analyze(text) {
    const first = new Map();
    const out = new Set();
    let total = 0;
    const nodes = [];
    let buf = "";
    const flush = () => { if (buf) { nodes.push(buf); buf = ""; } };
    for (const ch of text) {
      if (CH[ch]) {
        total++;
        first.set(ch, (first.get(ch) || 0) + 1);
        flush();
        nodes.push(h("a", { class: "hz-in" + (S.m[ch] === 1 ? " k" : S.m[ch] === 2 ? " u" : ""), href: charHref(ch), tabindex: "-1", title: label(ch), lang: "ko" }, ch));
      } else if (HAN.test(ch)) {
        total++;
        out.add(ch);
        flush();
        nodes.push(h("span", { class: "hz-out", title: `이 앱의 ${nf(TOTAL)}자 밖의 한자` }, ch));
      } else buf += ch;
    }
    flush();
    return { nodes, first, out, total };
  }
  const SAMPLE = "與野 大選 候補 單一化 合意… 經濟 成長 鈍化 憂慮, 銀行 金利 引上 檢討";
  function viewRead() {
    const ta = h("textarea", { id: "paste-in", rows: 6, maxlength: "20000", placeholder: "신문 기사 글을 여기에 붙여 넣으세요. 예) 與野, 大選 候補 單一化 合意", spellcheck: "false", "aria-describedby": "paste-note" });
    ta.value = PASTE.text;
    const outBox = h("div", { "aria-live": "polite" });
    let hide = false;
    let timer;
    function draw() {
      const text = ta.value;
      PASTE.text = text;
      const a = analyze(text);
      PASTE.chars = [...a.first.keys()];
      if (!text.trim()) { outBox.replaceChildren(h("p", { class: "muted" }, `붙여넣으면 이 앱의 한자 ${nf(TOTAL)}자에 해당하는 글자에 형광펜을 칠하고, 훈음과 함께 목록으로 보여 드려요.`)); return; }
      if (!a.total) { outBox.replaceChildren(h("p", { class: "muted" }, "한자가 보이지 않아요. 한자로 쓰인 낱말이 들어 있는 글을 붙여 넣어 보세요.")); return; }
      const inCount = [...a.first.values()].reduce((x, y) => x + y, 0);
      const listChars = [...a.first.keys()].filter((c) => !(hide && S.m[c] === 1));
      const rows = listChars.map((c) => {
        const b = bundleOf(c);
        return h("a", { class: "card res", href: charHref(c), style: dcStyle(c), lang: "ko" }, h("span", { class: "r-ch" }, c),
          h("div", null, h("b", null, label(c), h("span", { class: "cnt" }, `${a.first.get(c)}번`), extSpan(c)), h("small", null, `${lvText(c)}${S.m[c] === 1 ? " · 알아요" : S.m[c] === 2 ? " · 헷갈려요" : ""}${b ? ` · ${b.name}` : ""}`)));
      });
      const sum = h("p", { class: "card rsum" }, `한자 ${a.total}자 중 이 앱의 ${nf(TOTAL)}자에 있는 글자 `, h("b", null, `${inCount}자`), `(서로 다른 글자 ${a.first.size}자), 목록 밖 ${a.total - inCount}자예요.`);
      const hideLbl = h("label", { class: "chk" }, h("input", { type: "checkbox", onchange: (e) => { hide = e.target.checked; draw(); } }), "알아요로 표시한 글자는 목록에서 숨기기");
      hideLbl.firstChild.checked = hide;
      outBox.replaceChildren(sum,
        h("h2", { class: "h-sec", style: "margin-top:12px" }, "형광펜으로 본 글"), h("div", { class: "pout", lang: "ko", tabindex: "0", role: "region", "aria-label": "이 앱의 한자를 표시한 글" }, a.nodes),
        h("p", { class: "legend" }, h("span", null, "노란 바탕 = 이 앱의 한자"), h("span", null, "점선 = 알아요"), h("span", null, "붉은 바탕 = 헷갈려요"), h("span", null, `물결선 = ${nf(TOTAL)}자 밖`)),
        a.out.size ? h("p", { class: "out-list" }, `${nf(TOTAL)}자 밖의 한자: `, [...a.out].map((c) => h("span", { class: "hz" }, c))) : null,
        h("h2", { class: "h-sec" }, "이 글에서 만난 한자", h("small", null, `${listChars.length}자`)),
        h("div", { class: "btns" }, h("a", { class: "btn btn--vm btn--sm", href: "#/quiz/paste" }, "이 글자들로 퀴즈"), hideLbl),
        h("div", { class: "rl" }, rows.length ? rows : h("p", { class: "muted" }, "모두 알아요로 표시한 글자예요. 대단해요!")));
    }
    ta.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(draw, 150); });
    const sampleBtn = h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => { ta.value = SAMPLE; draw(); ta.focus(); } }, "예시 넣어 보기");
    const clearBtn = h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => { ta.value = ""; draw(); ta.focus(); } }, "지우기");
    const root = h("div", null, h("span", { class: "kicker" }, "새 기사 읽기 도우미"), h("h1", { class: "h-page" }, "기사 속 한자 찾기"),
      h("p", { class: "lede" }, `읽고 있는 기사 글을 붙여 넣으면, 이 앱의 한자 ${nf(TOTAL)}자에 해당하는 글자를 찾아 훈음과 함께 보여 드려요.`),
      h("p", { class: "note-priv", id: "paste-note" }, icon("lock"), h("span", null, "붙여넣은 글은 이 기기의 브라우저 안에서만 처리돼요. 서버로 보내지도, 저장하지도 않아요.")),
      h("div", { class: "paste" }, h("label", { for: "paste-in", class: "sr" }, "기사 글 붙여넣기"), ta, h("div", { class: "btns", style: "margin-top:10px" }, sampleBtn, clearBtn)), outBox);
    draw();
    return { node: root, title: "기사 읽기", tab: "read" };
  }

  /* ───────── 소개 ───────── */
  function viewAbout() {
    const items = [
      ["범위", HAS_EXT
        ? `모두 ${nf(TOTAL)}자예요. 기본 ${nf(NCORE)}자는 교육부 한문교육용 기초한자(중학 ${nf(NMID)} + 고교 ${nf(NHIGH)})이고, 확장 ${nf(NEXT)}자는 한국어문회 급수(3급Ⅱ 이하·2급·1급) 한자 가운데 현대 한자어에서 쓰임이 있는 글자를 골라 더했어요. 확장 글자에는 '확장' 표시와 급수가 붙어요. 신문 빈도 코퍼스를 새로 측정하지 않았고, 낱말의 신문 사용은 작성자의 판단이에요.`
        : `상용 한자는 교육부 한문교육용 기초한자 ${nf(TOTAL)}자(중학 ${nf(NMID)} + 고교 ${nf(NHIGH)})를 뜻해요. 신문 빈도 코퍼스를 새로 측정하지 않았고, 낱말의 신문 사용은 작성자의 판단이에요.`],
      ["글자 링크", "구성 원리·유래·연상·낱말 속 한자가 이 앱의 글자이면 밑줄 친 링크가 돼요. 누르면 그 글자 카드로 가고, 뒤로 가기로 돌아올 수 있어요."],
      ["구성", "열 개의 면(데스크)마다 6~10자의 묶음으로 엮었어요. 같은 기사에 함께 나오거나 뜻이 이어지는 글자끼리 이야기로 외우도록 했어요."],
      ["구성 원리", "설문해자와 한국 한자 교육의 통설을 따랐어요. 확실하지 않은 것은 '~라는 설이 있다'로 표시했어요."],
      ["연상", "외우기를 돕는 이야기이며 어원이 아니에요."],
      ["음부 가족", "소리 부분 정보는 Make Me a Hanzi 분해 데이터에서 가져왔어요. 일부는 한국 한자의 설명과 다를 수 있고, 같은 소리 부분이라도 읽는 소리가 달라진 글자가 있어요."],
      ["자형", "한국 상용 정자(번체) 기준이에요. 일본 신자체와 중국 간체는 쓰지 않았어요."],
      ["검증", "본문은 AI가 작성하고 별도 AI 검토로 점검했어요. 중요한 곳은 옥편이나 사전으로 한 번 더 확인하세요."],
      ["글꼴", "Noto Serif CJK KR(SIL Open Font License 1.1)에서 이 앱에 쓰인 글자만 골라 담았어요."],
      ["저장", "알아요·헷갈려요 표시와 보기 설정은 이 기기의 브라우저(localStorage, 이름이 'hanja-sangyong:'으로 시작)에만 저장돼요. 서버로 보내지 않고, 기사 읽기에 붙여 넣은 글은 저장하지 않아요."],
    ];
    const root = h("div", null, h("span", { class: "kicker" }, "소개"), h("h1", { class: "h-page" }, "소개와 자료"),
      h("ul", { class: "src" }, items.map(([t, d]) => h("li", { class: "card" }, h("b", null, t), h("span", null, d)))),
      h("p", { class: "foot" }, "작성: Microsoft Korea STU"),
      storageOK ? null : h("p", { class: "warn-note" }, "이 브라우저는 기록을 저장하지 못하고 있어요."),
      h("div", { class: "btns", style: "margin-top:16px" }, h("button", { class: "btn btn--ghost btn--sm", type: "button", onclick: () => {
        if (confirm("알아요·헷갈려요 표시와 읽던 곳 기록을 모두 지울까요?")) { S.m = {}; S.last = null; save(); say("기록을 지웠어요"); }
      } }, "내 기록 지우기")));
    return { node: root, title: "소개", tab: "" };
  }
  function viewNotFound() {
    return { node: h("div", null, h("h1", { class: "h-page" }, "찾을 수 없는 화면이에요"), h("p", { class: "lede" }, "주소가 바뀌었거나 아직 없는 묶음이에요."), h("a", { class: "btn btn--vm", href: "#/" }, "처음 화면으로")), title: "없는 화면", tab: "home" };
  }

  /* ───────── 시작 ───────── */
  const skip = $(".skip");
  if (skip) skip.addEventListener("click", (e) => { e.preventDefault(); viewEl.focus(); });
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || e.key !== "/") return;
    const tag = (e.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    e.preventDefault();
    go("#/q");
  });
  load();
  applyTheme();
  buildBar();
  route(false);
  booted = true;
  window.__hs = { D, S, CH, ORDER, FAMS, route, go, today: todayChars, quiz: () => QZ, analyze, runSearch, storageOK: () => storageOK, linkify, isExt, inScope, bundleIn, charCard: (c) => charCard(c, {}) };
  };
  if (dataEl.dataset.enc === "gzip") {
    if (typeof DecompressionStream !== "function") { fail("이 브라우저는 압축된 자료를 풀지 못해요. 최신 Chrome, Edge, Safari, Firefox로 열어 주세요."); return; }
    const bin = atob(dataEl.textContent.trim());
    const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
    new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text()
      .then((t) => start(JSON.parse(t)))
      .catch(() => fail("자료를 불러오지 못했어요. 파일을 다시 내려받아 열어 주세요."));
  } else start(JSON.parse(dataEl.textContent));
})();
