"use strict";
/* 상용 한자 박살내기 — 읽기 앱. 데이터와 글꼴은 이 파일 안에 들어 있어 인터넷 없이도 열립니다.
 * DOM은 모두 createElement로 만들고, HTML 문자열 삽입·eval·네트워크 요청은 쓰지 않습니다. */
(() => {
  const D = JSON.parse(document.getElementById("data").textContent);
  const view = document.getElementById("view");
  const BUNDLES = D.themes.flatMap((t) => t.bundles.map((b) => Object.assign(b, { theme: t })));
  const CHARS = BUNDLES.flatMap((b) => b.chars.map((c) => Object.assign(c, { bundle: b })));
  const BY_CHAR = new Map(CHARS.map((c) => [c.char, c]));

  /* Progress and theme live in localStorage. The fallback to an empty state exists because storage can
   * be unavailable (private mode, blocked site data, some file:// viewers) or hold a value we did not
   * write; either way the book must stay readable, so reads return the default and writes are dropped. */
  const store = {
    get(key, fallback) {
      try { return JSON.parse(localStorage.getItem("sangyong." + key)) ?? fallback; } catch { return fallback; }
    },
    set(key, value) {
      try { localStorage.setItem("sangyong." + key, JSON.stringify(value)); } catch { /* see above */ }
    },
  };
  const saved = store.get("known", []);
  const known = new Set(Array.isArray(saved) ? saved.filter((c) => BY_CHAR.has(c)) : []);
  const setKnown = (c, on) => {
    if (on) known.add(c); else known.delete(c);
    store.set("known", [...known]);
  };

  const el = (tag, props, ...kids) => {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (k === "class") node.className = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v);
    }
    node.append(...kids.flat(Infinity).filter((x) => x !== null && x !== undefined));
    return node;
  };

  const countKnown = (chars) => chars.filter((c) => known.has(c.char)).length;

  function home() {
    return [
      el("img", { class: "cover", src: D.cover, alt: "" }),
      el("h1", null, "상용 한자 박살내기"),
      el("p", null, "신문의 한자어가 글자에서 바로 읽히도록, 상용 한자를 8개 주제와 64개 묶음으로 엮었습니다. 묶음 하나는 여섯 글자입니다. 제목 예문을 읽고, 글자마다 훈음·구성 원리·낱말·연상을 익힌 뒤 복습 카드로 확인하세요."),
      el("p", { class: "soft" }, `익힌 글자 ${known.size} / ${CHARS.length} · Microsoft Korea STU`),
      D.themes.map((t) => [
        el("h2", null, `${t.id}. ${t.name} `, el("span", { class: "soft" }, t.sub)),
        el("div", { class: "grid" }, t.bundles.map((b) => el("a", { class: `tile ${t.color}`, href: `#/b/${b.id}` },
          el("b", null, `${b.id} ${b.name}`),
          el("span", { class: "glyphs" }, b.chars.map((c) => c.char).join("")),
          el("span", { class: "soft" }, ` ${countKnown(b.chars)}/${b.chars.length}`)))),
      ]),
    ];
  }

  function card(c) {
    const toggle = el("button", { type: "button", class: "done", "aria-pressed": String(known.has(c.char)) }, "익혔어요");
    toggle.addEventListener("click", () => {
      setKnown(c.char, !known.has(c.char));
      toggle.setAttribute("aria-pressed", String(known.has(c.char)));
    });
    return el("article", { class: "char", id: "c-" + c.char },
      el("div", { class: "head" },
        el("span", { class: "big" }, c.char),
        el("div", null, el("strong", null, c.hun_eum),
          el("span", { class: "soft" }, `${c.formation}자 · 부수 ${c.radical} · ${c.strokes}획 · ${c.level}`))),
      c.parts.length ? el("ul", { class: "parts", "aria-label": "구성 요소" },
        c.parts.map((p) => el("li", null, el("b", null, p.form), `${p.gloss} · ${p.role}`))) : null,
      el("p", null, c.principle),
      el("dl", null, c.words.map((w) => [el("dt", null, `${w.word} ${w.reading}`), el("dd", null, w.meaning)])),
      el("p", { class: "tip" }, c.tip),
      toggle);
  }

  function bundle(b) {
    const i = BUNDLES.indexOf(b);
    const link = (other, label) => el("a", { class: "tile", href: `#/b/${other.id}` }, el("span", { class: "soft" }, label), el("b", null, other.name));
    return [
      el("p", { class: "soft" }, `${b.theme.name} · ${b.id}`),
      el("h1", null, b.name),
      el("p", null, b.intro),
      el("div", { class: "news" }, el("b", null, b.headline.hanja), el("div", null, b.headline.reading), el("p", { class: "soft" }, b.headline.meaning)),
      b.chars.map(card),
      el("div", { class: "pager" },
        i > 0 ? link(BUNDLES[i - 1], "← 앞 묶음") : null,
        i < BUNDLES.length - 1 ? link(BUNDLES[i + 1], "다음 묶음 →") : null),
    ];
  }

  function search() {
    const out = el("div", { class: "grid", "aria-live": "polite" });
    const input = el("input", { type: "search", placeholder: "한자, 음, 뜻, 낱말 (예: 選, 선, 가릴, 선거)", "aria-label": "한자 찾기" });
    input.addEventListener("input", () => {
      const q = input.value.trim();
      const hits = q ? CHARS.filter((c) => c.char === q || c.hun_eum.split(" ").some((s) => s === q) ||
        c.words.some((w) => w.word.includes(q) || w.reading.includes(q))).slice(0, 60) : [];
      out.replaceChildren(...hits.map((c) => el("a", { class: `tile ${c.bundle.theme.color}`, href: `#/b/${c.bundle.id}/${c.char}` },
        el("span", { class: "glyphs" }, c.char), el("b", null, c.hun_eum), el("span", { class: "soft" }, c.bundle.name))));
      if (q && !hits.length) out.replaceChildren(el("p", null, "찾는 글자가 없습니다."));
    });
    return [el("h1", null, "찾기"), input, el("p", null), out];
  }

  function review() {
    const deck = CHARS.filter((c) => !known.has(c.char));
    // Fisher–Yates, so every order is equally likely
    for (let i = deck.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [deck[i], deck[j]] = [deck[j], deck[i]];
    }
    const box = el("div");
    let at = 0;
    function show(open) {
      const c = deck[at];
      if (!c) {
        box.replaceChildren(el("p", null, "이번 복습이 끝났습니다."), el("a", { href: "#/" }, "묶음 목록으로"));
        return;
      }
      const flip = el("button", { type: "button", class: "char flash", onclick: () => show(!open) },
        el("span", { class: "big" }, c.char),
        open ? [el("br"), el("strong", null, c.hun_eum), el("br"), c.words.map((w) => `${w.word} ${w.reading}`).join(" · "), el("br"), c.tip] : [el("br"), "눌러서 뜻 보기"]);
      const next = (ok) => { setKnown(c.char, ok); at += 1; show(false); };
      box.replaceChildren(el("p", { class: "soft" }, `${at + 1} / ${deck.length}`), flip,
        el("div", { class: "row" },
          el("button", { type: "button", onclick: () => next(false) }, "아직 몰라요"),
          el("button", { type: "button", onclick: () => next(true) }, "알아요")));
      flip.focus();
    }
    show(false);
    return [el("h1", null, "복습 카드"), box];
  }

  function route() {
    const [, kind, id, ch] = decodeURIComponent(location.hash.slice(1)).split("/");
    const b = kind === "b" && BUNDLES.find((x) => x.id === id);
    const nodes = b ? bundle(b) : kind === "search" ? search() : kind === "review" ? review() : home();
    view.replaceChildren(...nodes.flat(2).filter(Boolean));
    const target = ch && document.getElementById("c-" + ch);
    if (target) target.scrollIntoView(); else scrollTo(0, 0);
  }

  const root = document.documentElement;
  const dark = store.get("dark", matchMedia("(prefers-color-scheme: dark)").matches);
  root.dataset.theme = dark ? "dark" : "paper";
  document.getElementById("theme").addEventListener("click", () => {
    const next = root.dataset.theme !== "dark";
    root.dataset.theme = next ? "dark" : "paper";
    store.set("dark", next);
  });
  addEventListener("hashchange", () => { route(); view.focus({ preventScroll: true }); });
  addEventListener("keydown", (e) => {
    const [, kind, id] = location.hash.slice(1).split("/");
    if (kind !== "b" || e.altKey || e.ctrlKey || e.metaKey) return;
    const i = BUNDLES.findIndex((b) => b.id === id);
    const to = e.key === "ArrowLeft" ? BUNDLES[i - 1] : e.key === "ArrowRight" ? BUNDLES[i + 1] : null;
    if (to) location.hash = `#/b/${to.id}`;
  });
  route();
})();
