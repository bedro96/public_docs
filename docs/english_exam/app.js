"use strict";
/* 알 키우기 영어 단어 퀴즈 — 화면과 동작.
 * 데이터·그림·글꼴은 모두 이 파일 안에 들어 있어 인터넷 없이 열립니다.
 * DOM은 전부 createElement/createElementNS로 만들고, HTML 문자열 삽입·eval·네트워크 요청은 쓰지 않습니다.
 * 문제 만들기·일련번호 같은 계산은 logic.js(EQLogic), 도트 그림 데이터는 sprites.js(EQSprites)에 있습니다. */
(() => {
  const L = globalThis.EQLogic;
  const S = globalThis.EQSprites;
  const $ = (id) => document.getElementById(id);
  const SVGNS = "http://www.w3.org/2000/svg"; // SVG 이름표일 뿐 접속하는 주소가 아닙니다
  const reduceMQ = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  const motionOK = () => !(reduceMQ && reduceMQ.matches);

  let D = { sets: [] };
  try { D = JSON.parse($("data").textContent); } catch (e) { /* 아래에서 '묶음이 없어요'로 안내 */ }
  const SETS = Array.isArray(D.sets) ? D.sets : [];

  /* ───────── DOM 도우미 ───────── */
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v == null || v === false) continue;
        if (k === "class") el.className = v;
        else if (k === "text") el.textContent = v;
        else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
        else el.setAttribute(k, v === true ? "" : String(v));
      }
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid);
    return el;
  }
  function svgEl(tag, attrs) {
    const el = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, String(v));
    return el;
  }
  const clear = (el) => el.replaceChildren();
  const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];

  /* ───────── 저장 (이 브라우저의 localStorage에만) ─────────
   * 접근 오류(막힘·용량)와 깨진 값(JSON 오류)은 logic.js의 createStore가 따로 처리한다. */
  const PREFS_KEY = "eq.prefs.v1";
  const REC_KEY = "eq.records.v1";
  const store = L.createStore(() => window.localStorage);
  const isPlainObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
  const readPrefs = () => store.get(PREFS_KEY, isPlainObject);
  const readRecords = () => store.get(REC_KEY, Array.isArray);
  /** 저장에 성공했는지(true/false). 이 기기에서 못 저장하는 환경이면 false. */
  const writeJSON = (key, value) => store.set(key, value);

  /** 이번 방문에서 '기기에 저장하지 못한' 쿠폰 일련번호들(기록 자체에는 필드를 더하지 않는다). */
  const unsavedSerials = new Set();
  const SAVE_WARN = "이 기기에 기록이 저장되지 않았어요. 이 화면을 꼭 캡처해 주세요!";

  const state = {
    screen: "start",
    setKey: "",
    nick: "",
    muted: false,
    records: [],
    game: null,
    qi: 0,
    answered: false,
    correct: 0,
    answers: [],
    partner: S.CREATURES[0],
    lastCelebrant: "",
    busy: false,
    couponFailed: false,
  };
  const ui = {}; // 지금 화면에서 고쳐 쓰는 조각들

  function loadState() {
    const p = readPrefs() || {};
    state.setKey = SETS.some((s) => s.key === p.setKey) ? p.setKey : SETS.length ? SETS[0].key : "";
    const nick = typeof p.nick === "string" ? L.cleanNickname(p.nick) : { ok: false };
    state.nick = nick.ok ? nick.value : "";
    state.muted = p.muted === true;
    state.records = L.sanitizeRecords(readRecords());
  }
  const savePrefs = () => writeJSON(PREFS_KEY, { setKey: state.setKey, nick: state.nick, muted: state.muted });
  const saveRecords = () => writeJSON(REC_KEY, state.records);
  /** 기록 전체를 저장한다. 성공하면 그동안 못 저장했던 쿠폰도 함께 저장된 것이다. */
  function persistRecords() {
    const ok = saveRecords();
    if (ok) unsavedSerials.clear();
    return ok;
  }
  const isUnsaved = (rec) => !!rec && unsavedSerials.has(rec.serial);

  /* ───────── 묶음 정보 (한 번 정리해 두고 계속 씀) ───────── */
  const infoCache = new Map();
  function setInfo(key) {
    let v = infoCache.get(key);
    if (!v) {
      const set = SETS.find((s) => s.key === key);
      if (!set) return null;
      const prepared = L.prepareSet(set.words, set.cloze);
      if (prepared.issues.length) console.warn("[" + set.label + "] 데이터 확인 필요:", prepared.issues);
      v = { set, prepared, probe: L.buildGame(prepared) };
      infoCache.set(key, v);
    }
    return v;
  }

  /* ───────── 도트 그림 → SVG ───────── */
  function pathsFor(rows, colors) {
    const byColor = new Map();
    for (const r of S.toRuns(rows)) {
      const fill = colors[r.ch];
      if (!fill) continue;
      byColor.set(fill, (byColor.get(fill) || "") + `M${r.x} ${r.y}h${r.w}v1h-${r.w}z`);
    }
    return [...byColor].map(([fill, d]) => svgEl("path", { fill, d }));
  }
  function layer(rows, colors, cls) {
    const g = svgEl("g", { class: cls });
    for (const p of pathsFor(rows, colors)) g.append(p);
    return g;
  }
  function spriteSvg(layers, cls) {
    const svg = svgEl("svg", { viewBox: `0 0 ${S.SIZE} ${S.SIZE}`, class: "sprite" + (cls ? " " + cls : ""), "aria-hidden": "true", focusable: "false" });
    for (const l of layers) svg.append(l);
    return svg;
  }
  /** 친구 한 마리. expr: idle|happy|sad. bounce면 두 장면을 번갈아(폴짝), 아니면 가만히. */
  function creatureSvg(c, expr, bounce) {
    const colors = S.colorsFor(c);
    return spriteSvg(
      [layer(S.shadowRows(), colors, "sh"), layer(S.composeCreature(c, expr, 0), colors, "f0"), layer(S.composeCreature(c, expr, 1), colors, "f1")],
      bounce ? "bounce" : ""
    );
  }
  function eggSvg(stage, c) {
    const colors = S.colorsFor(c);
    const a = S.composeEggStage(stage, c, 0).rows;
    const b = S.composeEggStage(stage, c, 1).rows;
    return spriteSvg([layer(S.shadowRows(), colors, "sh"), layer(a, colors, "f0"), layer(b, colors, "f1")], "bounce");
  }
  function iconSvg(name, cls) {
    const rows = S.ICONS[name];
    const svg = svgEl("svg", { viewBox: `0 0 ${rows[0].length} ${rows.length}`, class: "icon" + (cls ? " " + cls : ""), "aria-hidden": "true", focusable: "false" });
    svg.setAttribute("shape-rendering", "crispEdges");
    for (const p of pathsFor(rows, S.ICON_COLORS)) svg.append(p);
    return svg;
  }
  function sized(svg, w) {
    const vb = svg.getAttribute("viewBox").split(" ").map(Number);
    svg.setAttribute("width", String(w));
    svg.setAttribute("height", String(Math.round((w * vb[3]) / vb[2])));
    return svg;
  }

  /* ───────── 소리 (Web Audio, 파일 없음) ───────── */
  let actx = null;
  function audio() {
    if (actx) return actx;
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return null;
    try { actx = new C(); } catch (e) { actx = null; }
    return actx;
  }
  const NOTES = {
    ok: { type: "square", vol: 0.05, seq: [[784, 0, 0.12], [988, 0.09, 0.12], [1175, 0.18, 0.12], [1568, 0.27, 0.3]] },
    no: { type: "triangle", vol: 0.07, seq: [[392, 0, 0.22], [330, 0.2, 0.34]] },
    win: { type: "square", vol: 0.05, seq: [[523, 0, 0.14], [659, 0.13, 0.14], [784, 0.26, 0.14], [1047, 0.39, 0.22], [784, 0.6, 0.12], [1047, 0.72, 0.12], [1319, 0.84, 0.5]] },
  };
  function sfx(kind) {
    if (state.muted) return;
    const ctx = audio();
    const spec = NOTES[kind];
    if (!ctx || !spec) return;
    try {
      if (ctx.state === "suspended" && ctx.resume) ctx.resume();
      const t0 = ctx.currentTime + 0.02;
      for (const [freq, at, dur] of spec.seq) {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = spec.type;
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.0001, t0 + at);
        gain.gain.exponentialRampToValueAtTime(spec.vol, t0 + at + 0.015);
        gain.gain.exponentialRampToValueAtTime(0.0001, t0 + at + dur);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(t0 + at);
        osc.stop(t0 + at + dur + 0.05);
      }
    } catch (e) { /* 소리가 안 나도 게임은 계속 */ }
  }

  /* ───────── 알림(스크린리더) · 초점 · 스크롤 ─────────
   * announce(...parts): 문자열은 그대로, {en: "word"}는 <span lang="en">으로 감싸 영어로 읽히게 한다. */
  const enSpan = (text, cls) => h("span", { lang: "en", class: cls || null, text });
  const partsToNodes = (parts) => parts.map((p) => (p && typeof p === "object" && "en" in p ? enSpan(p.en) : document.createTextNode(String(p))));
  function announce(...parts) {
    const live = $("live");
    live.replaceChildren();
    setTimeout(() => { live.replaceChildren(...partsToNodes(parts)); }, 40);
  }
  const game = $("game");
  function focusMain(el) {
    const target = el || game.querySelector("[data-focus]");
    if (target) target.focus({ preventScroll: true });
  }
  function scrollToEl(el, block) {
    el.scrollIntoView({ block, behavior: motionOK() ? "smooth" : "auto" });
  }
  /** 위쪽으로 스크롤돼 있을 때만, 새 화면의 맨 위(LCD)가 보이게 끌어올린다. */
  function revealTop(el) {
    const r = el.getBoundingClientRect();
    if (r.top < 0) window.scrollBy({ top: r.top - 8, behavior: "auto" });
  }

  /* ───────── 위쪽 도구줄 (묶음 고르기, 소리) ───────── */
  function buildToolbar() {
    const tb = $("toolbar");
    const sel = h("select", { class: "sel", id: "setSel", "aria-describedby": "setHint" });
    for (const s of SETS) sel.append(h("option", { value: s.key, lang: "en", text: s.label }));
    sel.value = state.setKey;
    sel.addEventListener("change", () => {
      state.setKey = sel.value;
      savePrefs();
      const typing = document.getElementById("nick"); // 이미 적던 별명은 묶음을 바꿔도 지우지 않는다
      if (typing) ui.draftNick = typing.value;
      renderStart({ focus: false }); // 화살표 키로 묶음을 고르는 중에 초점을 빼앗지 않는다
    });
    ui.sel = sel;
    ui.selHint = h("span", { class: "sr", id: "setHint" });
    const mute = h("button", { type: "button", class: "icon-btn", id: "muteBtn", "aria-label": "효과음", "aria-pressed": "true", title: "효과음 켜기/끄기" });
    mute.addEventListener("click", () => {
      state.muted = !state.muted;
      savePrefs();
      updateMute();
      if (!state.muted) sfx("ok");
    });
    ui.mute = mute;
    tb.append(h("div", { class: "tb-set" }, h("label", { for: "setSel", text: "단어 묶음" }), sel, ui.selHint), mute);
    updateMute();
  }
  function updateMute() {
    ui.mute.setAttribute("aria-pressed", state.muted ? "false" : "true");
    ui.mute.replaceChildren(sized(iconSvg(state.muted ? "muted" : "speaker"), 32));
  }
  function updateToolbar() {
    const playing = state.screen === "question";
    ui.sel.disabled = playing;
    ui.sel.value = state.setKey;
    ui.selHint.textContent = playing ? "게임 중에는 묶음을 바꿀 수 없어요." : "";
  }

  /* ───────── 날아다니는 소식 띠 ───────── */
  const sky = { idx: 0, paused: false, anim: null, timer: null };
  const SPEED = 80; // px/초
  const bannerTexts = () => (state.records.length ? state.records.map(L.bannerText) : [L.EMPTY_BANNER]);

  function renderBanner() {
    const track = $("skyTrack");
    clearTimeout(sky.timer);
    if (sky.anim) { sky.anim.onfinish = null; sky.anim.cancel(); sky.anim = null; }
    const texts = bannerTexts();
    const i = sky.idx % texts.length;
    const fly = motionOK() && !sky.paused;
    const craft = h("span", { class: "plane" }, iconSvg(i % 2 ? "rocket" : "plane"));
    const streamer = h("span", { class: "streamer", text: texts[i] }); // textContent로만 넣는다
    const flyer = h("div", { class: "flyer" + (fly ? "" : " is-static") }, fly ? craft : null, fly ? h("span", { class: "rope" }) : null, streamer);
    track.classList.toggle("is-static", !fly);
    track.replaceChildren(flyer);
    $("skySr").textContent = "최근 소식: " + (state.records.length ? L.bannerText(state.records[0]) : L.EMPTY_BANNER);
    const pb = $("skyPause");
    pb.textContent = sky.paused ? "계속" : "멈춤";
    pb.classList.toggle("is-paused", sky.paused);
    pb.setAttribute("aria-label", sky.paused ? "소식 띠 다시 움직이기" : "소식 띠 멈추기");
    if (fly) {
      const W = track.clientWidth;
      const fw = flyer.offsetWidth;
      const dur = Math.max(6000, ((W + fw) / SPEED) * 1000);
      sky.anim = flyer.animate([{ transform: `translateX(${W}px)` }, { transform: `translateX(${-fw}px)` }], { duration: dur, easing: "linear", fill: "both" });
      sky.anim.onfinish = () => { sky.idx++; renderBanner(); };
    } else if (!sky.paused && texts.length > 1) {
      sky.timer = setTimeout(() => { sky.idx++; renderBanner(); }, 6000);
    }
  }
  function initBanner() {
    $("skyPause").addEventListener("click", () => { sky.paused = !sky.paused; renderBanner(); });
    if (reduceMQ && reduceMQ.addEventListener) reduceMQ.addEventListener("change", renderBanner);
    window.addEventListener("storage", (e) => {
      if (e.key !== REC_KEY) return;
      state.records = L.sanitizeRecords(readRecords());
      sky.idx = 0;
      renderBanner();
    });
    renderBanner();
  }

  /* ───────── 알 키우기 (맞힌 개수 = 성장 단계 0~10) ───────── */
  const STAGE_NAMES = ["알", "금이 쩍", "금이 쫙", "흔들흔들", "톡톡!", "빼꼼", "껍데기 속", "아기", "쑥쑥", "무럭무럭", "다 컸어요!"];
  function renderEgg(stage, grow) {
    const box = ui.egg;
    box.classList.toggle("is-grow", !!grow);
    box.classList.toggle("wobble", stage >= 1 && stage <= 3 && motionOK());
    const inner = h("div", { class: "eggpet-in" }, stage >= 7 ? creatureSvg(state.partner, "idle", true) : eggSvg(stage, state.partner));
    if (stage >= 7) inner.style.width = Math.round(S.eggScale(stage) * 100) + "%";
    box.replaceChildren(inner);
    if (stage >= S.MAX_STAGE) {
      for (const [cls, name] of [["t1", "star"], ["t2", "spark"]]) box.append(h("span", { class: "twinkle " + cls }, iconSvg(name)));
    }
    ui.eggName.textContent = STAGE_NAMES[stage] || "";
    box.setAttribute("aria-label", `알 키우기 ${stage}단계: ${STAGE_NAMES[stage] || ""}`);
  }

  function buildStatus(total) {
    ui.egg = h("div", { class: "eggpet", role: "img", "aria-label": "알 키우기" });
    ui.eggName = h("div", { class: "stage-name" });
    ui.qn = h("b", { "aria-hidden": "true" });
    ui.score = h("span", { class: "score-now" });
    ui.pips = [];
    const pipRow = h("div", { class: "pips", "aria-hidden": "true" });
    for (let i = 0; i < total; i++) {
      const p = h("span", { class: "pip" });
      ui.pips.push(p);
      pipRow.append(p);
    }
    return h(
      "div",
      { class: "lcd" },
      h("div", { class: "status" }, h("div", { class: "eggcol" }, ui.egg, ui.eggName), h("div", { class: "status-main" }, h("div", { class: "status-row" }, h("span", null, "문제 ", ui.qn), ui.score))),
      pipRow
    );
  }
  function updateStatus(grow) {
    const total = state.game.questions.length;
    ui.qn.textContent = `${Math.min(state.qi + 1, total)} / ${total}`;
    ui.score.textContent = `맞힌 개수 ${state.correct}개`;
    ui.pips.forEach((p, i) => {
      const a = state.answers[i];
      p.className = "pip" + (a ? (a.ok ? " is-right" : " is-wrong") : i === state.qi ? " is-now" : "");
      p.replaceChildren(a ? iconSvg(a.ok ? "check" : "cross") : "");
    });
    renderEgg(state.correct, grow);
  }

  /* ───────── 시작 화면 ───────── */
  let booted = false;
  function renderStart(opts) {
    const moveFocus = booted && !(opts && opts.focus === false);
    state.screen = "start";
    state.busy = false;
    updateToolbar();
    clear(game);
    const info = state.setKey ? setInfo(state.setKey) : null;
    const hero = h(
      "div",
      { class: "lcd hero" },
      h("div", { class: "hero-art" }, creatureSvg(pick(S.CREATURES), "happy", true)),
      h("div", null, h("h2", { "data-focus": "", tabindex: "-1" }, "알을 깨워 줘!"), h("p", null, "10문제 중 9개 이상 맞히면 100 로벅스!"))
    );
    game.append(hero);
    const settle = () => {
      if (!moveFocus) return;
      window.scrollTo({ top: 0, behavior: "auto" });
      focusMain();
    };
    if (!info) {
      game.append(h("div", { class: "notice", role: "alert" }, "아직 단어 묶음이 하나도 없어요. 부모님께 알려 주세요."));
      settle();
      return;
    }
    const startValue = typeof ui.draftNick === "string" ? ui.draftNick : state.nick;
    ui.draftNick = null;
    const nick = h("input", { class: "input", id: "nick", type: "text", name: "nick", autocomplete: "off", autocapitalize: "off", spellcheck: "false", enterkeyhint: "go", "aria-describedby": "nickHint nickErr", value: startValue });
    const err = h("p", { class: "err", id: "nickErr", role: "alert" });
    const playable = info.probe.ok;
    const start = h("button", { type: "submit", class: "btn primary", id: "startBtn", disabled: !playable }, "시작하기");
    const form = h(
      "form",
      { class: "card", novalidate: "", autocomplete: "off" },
      h("div", { class: "field" }, h("label", { for: "nick", text: "내 별명" }), nick, h("span", { class: "hint", id: "nickHint" }, "1~12글자로 적어 주세요. 100 로벅스 쿠폰에 이름이 들어가요.")),
      err,
      h("div", { class: "stack" }, start, h("button", { type: "button", class: "btn quiet", id: "openChecker", onclick: () => showChecker() }, "쿠폰 확인 (부모님용)"))
    );
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const r = L.cleanNickname(nick.value);
      if (!r.ok) {
        err.textContent = r.message;
        nick.setAttribute("aria-invalid", "true");
        nick.focus();
        return;
      }
      state.nick = r.value;
      savePrefs();
      startGame();
    });
    nick.addEventListener("input", () => {
      nick.removeAttribute("aria-invalid");
      err.textContent = "";
    });
    game.append(h("div", { class: "panel" }, form));
    if (!playable) game.append(h("div", { class: "notice", role: "alert", id: "unplayable" }, info.probe.message));
    else game.append(h("p", { class: "meta" }, enSpan(info.set.label), ` · 단어 ${info.prepared.words.length}개 · 키보드: 1~5 번호로 고르고 Enter로 다음`));
    settle();
  }

  /* ───────── 한 판 ───────── */
  const KIND = { meaning: "뜻 보고 고르기", cloze: "빈칸 채우기" };
  const CELEBRATE = ["정답이에요! 대단해요!", "맞았어요! 최고예요!", "딩동댕! 척척박사!", "와, 잘했어요!"];
  const ENCOURAGE = "괜찮아, 다음엔 맞힐 수 있어!";

  function startGame() {
    const info = setInfo(state.setKey);
    const g = info ? L.buildGame(info.prepared) : { ok: false };
    if (!g.ok) { renderStart(); return; }
    state.game = g;
    state.qi = 0;
    state.correct = 0;
    state.answers = [];
    state.partner = pick(S.CREATURES);
    state.couponFailed = false;
    audio(); // 사용자가 누른 순간에 소리를 준비해 둔다
    renderQuestion();
  }
  const cur = () => state.game.questions[state.qi];

  /** 스크린리더용 문제 읽기: 영어 문장·단어는 lang=en 조각으로, 빈칸은 한국어로. */
  function promptParts(q) {
    return q.type === "meaning" ? [q.sense] : [{ en: q.before }, " 빈칸 ", { en: q.after }];
  }

  /* ───────── 영어 보기: 글자 중간에서 끊지 않기 ─────────
   * CSS가 영어 단어의 줄바꿈을 막아 두었다. 단어가 칸보다 길면
   *   ① 글자를 줄이고(두 칸 배치에서는 0.82배까지만),
   *   ② 그래도 안 들어가면 한 줄에 하나씩 보이게 바꾼 뒤,
   *   ③ 필요한 만큼만 더 줄인다(0.55배가 바닥).
   * 글꼴이 늦게 불러와지거나 화면 크기가 바뀌면 다시 맞춘다. */
  const FIT_FLOOR = 0.55;
  const FIT_TWO_COL_MIN = 0.82;
  function fitBox(box) {
    const words = [...box.querySelectorAll(".opt-w")];
    box.classList.remove("is-one-col");
    box.style.removeProperty("--fit");
    if (!words.length || !box.offsetWidth) return; // 화면에 없으면 잴 수 없다
    // 칸 너비 대비 글자 너비. 1보다 작으면 넘치는 단어가 있다는 뜻(작을수록 많이 넘침).
    const ratio = () => {
      let r = 1;
      for (const w of words) {
        const cw = w.clientWidth;
        const sw = w.scrollWidth;
        if (cw > 0 && sw > cw) r = Math.min(r, cw / sw);
      }
      return r;
    };
    let r = ratio();
    if (r < FIT_TWO_COL_MIN && getComputedStyle(box).gridTemplateColumns.trim().split(/\s+/).length > 1) {
      box.classList.add("is-one-col");
      r = ratio();
    }
    let fit = 1;
    for (let i = 0; i < 4 && r < 1; i++) {
      fit = Math.max(FIT_FLOOR, fit * r * 0.98);
      box.style.setProperty("--fit", fit.toFixed(3));
      if (fit <= FIT_FLOOR) break;
      r = ratio();
    }
  }
  function fitAll() {
    for (const box of document.querySelectorAll(".opts")) fitBox(box);
  }
  let fitQueued = false;
  function queueFit() {
    if (fitQueued) return;
    fitQueued = true;
    requestAnimationFrame(() => {
      fitQueued = false;
      fitAll();
    });
  }
  window.addEventListener("resize", queueFit);
  if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener("loadingdone", queueFit);

  function renderQuestion() {
    const q = cur();
    state.screen = "question";
    state.answered = false;
    updateToolbar();
    clear(game);
    const status = buildStatus(state.game.questions.length);
    const total = state.game.questions.length;
    ui.blank = null;
    let body;
    if (q.type === "meaning") {
      body = h("p", { class: "q-ko", id: "qBody", lang: "ko" }, q.sense);
    } else {
      // 빈칸: 글자는 비워 두고(복사·찾기에 섞이지 않게), 스크린리더에는 한국어 이름표 '빈칸'을 준다. 이름표는 한국어이므로 lang=ko.
      ui.blank = h("span", { class: "blank", role: "img", "aria-label": "빈칸", lang: "ko" }, "　");
      body = h("p", { class: "q-text", id: "qBody", lang: "en" }, q.before, ui.blank, q.after);
    }
    const title = q.type === "meaning" ? "이 뜻에 맞는 영어 단어를 고르세요" : "빈칸에 들어갈 영어 단어를 고르세요";
    ui.opts = q.options.map((o, i) =>
      h(
        "button",
        { type: "button", class: "opt", "data-i": i, "aria-keyshortcuts": String(i + 1), onclick: () => choose(i) },
        h("span", { class: "opt-n", "aria-hidden": "true" }, String(i + 1)),
        h("span", { class: "opt-w", lang: "en" }, o.en),
        h("span", { class: "opt-m" })
      )
    );
    ui.optsBox = h("div", { class: "opts", role: "group", "aria-labelledby": "qTitle", "aria-describedby": "qBody" }, ui.opts);
    // 이름표는 영어 문장을 담지 않는다(한국어 읽기 규칙으로 영어를 읽지 않도록). 문제 내용은 아래 #live에서 lang=en 조각으로 읽어 준다.
    const card = h(
      "section",
      { class: "qcard", role: "group", "data-qtype": q.type, "data-qn": q.n, tabindex: "-1", "data-focus": "", "aria-labelledby": "qKind qTitle" },
      h("span", { class: "q-kind", id: "qKind" }, `${q.n}번 · ${KIND[q.type]}`),
      h("h2", { class: "q-title", id: "qTitle" }, title),
      body,
      ui.optsBox
    );
    ui.fbSlot = h("div");
    ui.quit = h("button", { type: "button", class: "btn quiet", onclick: () => renderStart() }, "그만하고 처음으로");
    game.append(status, h("div", { class: "panel" }, card, ui.fbSlot, h("div", { class: "nav" }, ui.quit)));
    fitBox(ui.optsBox);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(queueFit);
    updateStatus(false);
    revealTop(status);
    focusMain(card);
    announce(`${total}문제 중 ${q.n}번. `, ...promptParts(q));
  }

  function choose(i) {
    if (state.answered || state.screen !== "question") return;
    const q = cur();
    if (i < 0 || i >= q.options.length) return;
    state.answered = true;
    audio();
    const ok = i === q.answerIndex;
    const word = q.word;
    state.answers.push({ n: q.n, type: q.type, ok, picked: q.options[i].en, correct: q.options[q.answerIndex].en, q });
    if (ok) state.correct++;

    ui.optsBox.classList.add("is-done");
    ui.opts.forEach((b, k) => {
      b.setAttribute("aria-disabled", "true");
      const m = b.querySelector(".opt-m");
      if (k === q.answerIndex) {
        b.classList.add("is-right");
        m.append(iconSvg("check"), "정답");
      } else if (k === i) {
        b.classList.add("is-wrong");
        m.append(iconSvg("cross"), "내 답");
      } else {
        b.classList.add("is-dim");
      }
      for (const svg of b.querySelectorAll(".opt-m svg")) sized(svg, 18);
    });
    if (ui.blank) {
      ui.blank.textContent = word.en;
      ui.blank.classList.add("is-filled");
      ui.blank.removeAttribute("aria-label");
      ui.blank.removeAttribute("role");
      ui.blank.setAttribute("lang", "en"); // 이제 빈칸은 영어 단어
    }
    updateStatus(ok);
    const fb = buildFeedback(q, ok);
    ui.fbSlot.replaceChildren(fb);
    sfx(ok ? "ok" : "no");
    const meaning = word.meanings.join(", ");
    announce(...(ok ? ["정답이에요! ", { en: word.en }, `, 뜻은 ${meaning}.`] : ["아쉬워요. 정답은 ", { en: word.en }, `, 뜻은 ${meaning}. ${ENCOURAGE}`]));
    ui.next.focus({ preventScroll: true });
    const r = fb.getBoundingClientRect();
    scrollToEl(fb, r.height > window.innerHeight ? "start" : "nearest");
  }

  function pickCelebrant() {
    const pool = S.CREATURES.filter((c) => c.id !== state.lastCelebrant);
    const c = pick(pool);
    state.lastCelebrant = c.id;
    return c;
  }

  /** 하트·별이 퍼지는 조각들. soft=true면 부드럽게 떠오르기만(오답 응원). */
  function burstFx(host, names, soft) {
    if (!motionOK()) return; // 움직임을 줄이는 설정이면 가만히 있는 그림만
    const n = soft ? 5 : 10;
    for (let k = 0; k < n; k++) {
      const a = (Math.PI * 2 * k) / n + Math.random() * 0.4 - 0.2;
      const dist = soft ? 0 : 60 + Math.random() * 40;
      const fx = h("span", { class: "fx" + (soft ? " soft" : ""), "aria-hidden": "true" }, sized(iconSvg(names[k % names.length]), 20));
      fx.style.setProperty("--dx", Math.round(soft ? (k - 2) * 26 : Math.cos(a) * dist * 1.2) + "px");
      fx.style.setProperty("--dy", Math.round(soft ? -70 - Math.random() * 20 : Math.sin(a) * dist - 20) + "px");
      fx.style.setProperty("--delay", (soft ? k * 0.25 : Math.random() * 0.25).toFixed(2) + "s");
      host.append(fx);
    }
  }

  function buildFeedback(q, ok) {
    const word = q.word;
    const creature = ok ? pickCelebrant() : state.partner;
    const pet = h("div", { class: "react-pet" }, h("div", { class: "sprite-wrap" }, creatureSvg(creature, ok ? "happy" : "sad", ok)));
    burstFx(pet, ok ? ["heart", "star", "spark", "heart"] : ["heart"], !ok);
    if (!ok && !motionOK()) pet.append(h("span", { class: "fx", "aria-hidden": "true" }, sized(iconSvg("heart"), 20)));

    const chips = h("div", { class: "chips", lang: "ko" }, word.meanings.map((m) => h("span", { class: "chip" + (q.type === "meaning" && m === q.sense ? " is-asked" : "") }, m)));
    const learn = h(
      "div",
      { class: "learn" },
      h("div", { class: "learn-word", lang: "en" }, word.en, word.pos ? h("small", { lang: "ko" }, `(${word.pos})`) : null),
      chips
    );
    const dl = h("dl");
    if (q.type === "cloze") {
      dl.append(
        h("dt", null, "완성한 이야기"),
        h("dd", { lang: "en" }, q.before, h("em", null, word.en), q.after)
      );
      if (q.ko) dl.append(h("dt", null, "한국어 뜻"), h("dd", { lang: "ko" }, q.ko));
    }
    if (word.example_en) {
      dl.append(h("dt", null, "예문"), h("dd", { lang: "en" }, word.example_en));
      if (word.example_ko) dl.append(h("dd", { lang: "ko" }, word.example_ko));
    }
    if (dl.childNodes.length) learn.append(dl);

    const last = state.qi + 1 >= state.game.questions.length;
    ui.next = h("button", { type: "button", class: "btn primary", id: "nextBtn", onclick: next }, last ? "결과 보기" : "다음 문제 →");
    return h(
      "section",
      { class: "lcd fb " + (ok ? "is-right" : "is-wrong"), "aria-labelledby": "fbMsg" },
      h("div", { class: "react" }, pet),
      h("p", { class: "fb-msg", id: "fbMsg" }, ok ? pick(CELEBRATE) : ENCOURAGE),
      h("p", { class: "fb-sub" }, ...(ok ? ["정답: ", enSpan(word.en)] : ["정답은 ", enSpan(word.en), " 이에요. 같이 알아봐요!"])),
      learn,
      h("div", { class: "nav" }, ui.next)
    );
  }

  function next() {
    if (state.screen !== "question" || !state.answered || state.busy) return;
    if (state.qi + 1 < state.game.questions.length) {
      state.qi++;
      renderQuestion();
    } else {
      finish();
    }
  }

  /* ───────── 끝: 결과 · 쿠폰 ───────── */
  async function finish() {
    state.busy = true;
    ui.next.disabled = true;
    const score = state.correct;
    const info = setInfo(state.setKey);
    let rec = null;
    if (score >= L.PASS_SCORE) {
      try {
        const at = L.formatKST(Date.now());
        const serial = await L.makeSerial(state.nick, at);
        rec = { nick: state.nick, at, setKey: state.setKey, setLabel: info ? info.set.label : "", score, serial };
        state.records = L.addRecord(state.records, rec);
        if (!persistRecords()) unsavedSerials.add(serial); // 저장 실패 → 팝업과 결과 화면에서 '캡처해 주세요'라고 알린다
        sky.idx = 0;
        renderBanner(); // 기록은 메모리에 있으니 띠에는 이번 방문 동안 보인다
      } catch (e) {
        state.couponFailed = true;
      }
    }
    state.busy = false;
    renderResult(score, rec);
    if (rec) showCoupon(rec, true);
  }

  function missedItem(a) {
    const q = a.q;
    const word = q.word;
    const prompt = q.type === "meaning" ? h("span", { lang: "ko" }, q.sense) : h("span", { lang: "en" }, q.before, h("em", null, "____"), q.after);
    return h(
      "li",
      null,
      h("div", { class: "mq" }, `${a.n}번 · ${KIND[q.type]}`),
      h("div", { class: "ma" }, prompt),
      h("div", { class: "ma" }, "정답 ", h("b", { lang: "en" }, word.en), ` (${word.meanings[0] || ""})`),
      h("div", { class: "mw" }, "내 답 ", h("span", { lang: "en" }, a.picked))
    );
  }

  function renderResult(score, rec) {
    state.screen = "result";
    updateToolbar();
    clear(game);
    const total = state.game.questions.length;
    const pass = score >= L.PASS_SCORE;
    const creature = state.partner;
    const lcd = h(
      "div",
      { class: "lcd hero" },
      h("div", { class: "hero-art" }, creatureSvg(creature, pass ? "happy" : "idle", true)),
      h(
        "div",
        null,
        h("h2", { class: "res-title", "data-focus": "", tabindex: "-1" }, pass ? "100 로벅스 쿠폰을 받았어요!" : score >= 6 ? "아쉬워요, 조금만 더!" : "수고했어요! 다시 해 봐요"),
        h("p", { class: "res-score", "aria-label": `${total}문제 중 ${score}개 맞힘` }, String(score), h("small", null, ` / ${total}`))
      )
    );
    game.append(lcd);
    if (!pass) game.append(h("p", { class: "meta" }, `${L.PASS_SCORE}개 이상 맞히면 100 로벅스! 틀린 문제를 보고 다시 도전해요.`));
    if (state.couponFailed) game.append(h("div", { class: "notice", role: "alert" }, "쿠폰 번호를 만들지 못했어요. 다시 한 판 해 주세요."));
    if (isUnsaved(rec)) game.append(h("div", { class: "notice", role: "alert", id: "resSaveWarn" }, SAVE_WARN));
    const wrong = state.answers.filter((a) => !a.ok);
    game.append(
      wrong.length
        ? h("section", { class: "missed" }, h("h3", null, `틀린 문제 ${wrong.length}개`), h("ul", null, wrong.map(missedItem)))
        : h("p", { class: "allright" }, "전부 맞혔어요! 척척박사!")
    );
    const actions = h("div", { class: "stack" });
    if (rec) actions.append(h("button", { type: "button", class: "btn", id: "showCoupon", onclick: () => showCoupon(rec, false) }, "쿠폰 다시 보기"));
    actions.append(
      h("button", { type: "button", class: "btn primary", id: "again", onclick: startGame }, "다시 하기"),
      h("button", { type: "button", class: "btn quiet", onclick: () => renderStart() }, "처음 화면으로"),
      h("button", { type: "button", class: "btn quiet", onclick: () => showChecker() }, "쿠폰 확인 (부모님용)")
    );
    game.append(h("div", { class: "panel" }, actions));
    window.scrollTo({ top: 0, behavior: "auto" });
    focusMain();
    announce(pass ? `${total}문제 중 ${score}개 맞혔어요. 100 로벅스 쿠폰이 나왔어요.` : `${total}문제 중 ${score}개 맞혔어요. ${L.PASS_SCORE}개 이상이면 100 로벅스예요.`);
  }

  /* ───────── 팝업(<dialog>) ───────── */
  function openDialog(dlg) {
    for (const d of document.querySelectorAll("dialog[open]")) if (d !== dlg) d.close();
    if (!dlg.open) dlg.showModal();
    document.documentElement.classList.add("modal-open");
  }
  function wireDialog(dlg) {
    dlg.addEventListener("close", () => {
      const anyOpen = !!document.querySelector("dialog[open]");
      if (!anyOpen) document.documentElement.classList.remove("modal-open");
      for (const f of dlg.querySelectorAll(".fx-layer")) f.remove();
      clearTimeout(dlg._fxTimer);
      // 팝업을 연 버튼이 화면에서 사라졌다면(예: '결과 보기') 초점이 <body>로 떨어지지 않게 화면 제목으로 보낸다
      if (!anyOpen && (document.activeElement === document.body || !document.activeElement)) focusMain();
    });
  }

  const CONFETTI = ["#ff4f81", "#ffd23f", "#3a86ff", "#27d3c3", "#ff8a3d", "#86e58a"];
  function celebrate(layerEl) {
    for (let i = 0; i < 36; i++) {
      const c = h("span", { class: "confetti" });
      c.style.left = Math.round(Math.random() * 100) + "%";
      c.style.backgroundColor = pick(CONFETTI);
      c.style.setProperty("--delay", (Math.random() * 1.6).toFixed(2) + "s");
      c.style.setProperty("--dur", (2.6 + Math.random() * 1.8).toFixed(2) + "s");
      c.style.setProperty("--rot", Math.round(360 + Math.random() * 540) + "deg");
      layerEl.append(c);
    }
    for (let b = 0; b < 6; b++) {
      const cx = 12 + Math.random() * 76;
      const cy = 12 + Math.random() * 50;
      const delay = b * 0.45;
      for (let k = 0; k < 10; k++) {
        const a = (Math.PI * 2 * k) / 10;
        const dist = 50 + Math.random() * 50;
        const sp = h("span", { class: "spark" }, sized(iconSvg(k % 3 === 0 ? "heart" : k % 3 === 1 ? "star" : "spark"), 18));
        sp.style.left = cx.toFixed(1) + "%";
        sp.style.top = cy.toFixed(1) + "%";
        sp.style.setProperty("--dx", Math.round(Math.cos(a) * dist) + "px");
        sp.style.setProperty("--dy", Math.round(Math.sin(a) * dist) + "px");
        sp.style.setProperty("--delay", (delay + Math.random() * 0.1).toFixed(2) + "s");
        layerEl.append(sp);
      }
    }
  }

  /** 쿠폰 팝업. 작은 폰(320×568)에서도 별명·날짜·묶음·점수·일련번호·안내문이 스크롤 없이 한눈에 보이도록
   *  친구 그림은 제목 옆에 작게 두고(.cp-head), 나머지를 촘촘히 쌓는다(.cp-body). 큰 화면에서만 넉넉하게 펼친다(app.css). */
  function showCoupon(rec, fresh) {
    const dlg = $("coupon");
    const unsaved = isUnsaved(rec);
    const groups = rec.serial.split("-");
    const serial = h("p", { class: "serial", id: "serialText" }, groups.map((g, i) => h("span", null, i < groups.length - 1 ? g + "-" : g)));
    const title = h("h2", { class: "cp-title", id: "cpTitle", tabindex: "-1", autofocus: "", lang: "en" }, "You earned 100 Robux!");
    const pet = h("div", { class: "cp-petwrap" }, creatureSvg(state.partner, "happy", true));
    const meta = h(
      "dl",
      { class: "cp-meta" },
      h("dt", null, "별명"), h("dd", { id: "cpNick" }, rec.nick),
      h("dt", null, "날짜·시간"), h("dd", { id: "cpAt" }, rec.at, " ", h("span", { class: "kst" }, "(한국 시간)")),
      h("dt", null, "묶음"), h("dd", { id: "cpSet" }, rec.setLabel ? enSpan(rec.setLabel) : "-"),
      h("dt", null, "점수"), h("dd", { id: "cpScore" }, `${rec.score} / 10`)
    );
    // 이 기기에 저장하지 못했다면 '캡처하세요' 안내 자리에 더 눈에 띄는 경고를 둔다(경고에도 캡처하라는 말이 들어 있다).
    const note = unsaved
      ? h("p", { class: "cp-warn", id: "cpSaveWarn" }, h("span", { class: "cp-warn-ic", "aria-hidden": "true" }, "!"), SAVE_WARN)
      : h("p", { class: "cp-hint" }, "이 화면을 캡처해서 부모님께 보여 주세요.");
    dlg.replaceChildren(
      h(
        "div",
        { class: "dlg-card coupon-card" },
        h("div", { class: "cp-head" }, pet, h("div", { class: "cp-heads" }, title, h("p", { class: "cp-ko", id: "cpKo" }, "축하해요! 100 로벅스를 받았어요!"))),
        h(
          "div",
          { class: "cp-body" },
          meta,
          h("p", { class: "cp-label" }, "쿠폰 일련번호"),
          serial,
          note,
          h("p", { class: "fine", id: "fineprint" }, "이 쿠폰은 가족 쿠폰이에요. Roblox 공식 코드가 아니고, 부모님이 확인한 뒤 로벅스를 충전해 줘요."),
          h(
            "div",
            { class: "dlg-actions" },
            h("button", { type: "button", class: "btn primary", id: "closeCoupon", onclick: () => dlg.close() }, "닫기"),
            h("button", { type: "button", class: "btn quiet", id: "couponToChecker", onclick: () => showChecker() }, "쿠폰 확인 (부모님용)")
          )
        )
      )
    );
    openDialog(dlg);
    title.focus({ preventScroll: true });
    dlg.scrollTop = 0;
    if (fresh) {
      sfx("win");
      if (motionOK()) {
        const layerEl = h("div", { class: "fx-layer", "aria-hidden": "true" });
        dlg.append(layerEl);
        celebrate(layerEl);
        clearTimeout(dlg._fxTimer);
        dlg._fxTimer = setTimeout(() => layerEl.remove(), 7000);
      }
    }
    announce("축하해요! 100 로벅스를 받았어요! 일련번호 ", { en: rec.serial }, unsaved ? ". " + SAVE_WARN : "");
  }

  /* ───────── 쿠폰 확인 (부모님용) ───────── */
  function showChecker() {
    const dlg = $("checker");
    const serialIn = h("input", { class: "input mono", id: "ckSerial", type: "text", autocomplete: "off", autocapitalize: "characters", spellcheck: "false", placeholder: "RBX-XXXX-XXXX-XXXX-XXXX" });
    const nickIn = h("input", { class: "input", id: "ckNick", type: "text", autocomplete: "off", spellcheck: "false" });
    const atIn = h("input", { class: "input mono", id: "ckAt", type: "text", autocomplete: "off", spellcheck: "false", inputmode: "numeric", placeholder: "2026-12-17 23:40", "aria-describedby": "ckAtHint" });
    const verdict = h("div", { id: "ckVerdict", role: "status", "aria-live": "polite" });
    const go = h("button", { type: "submit", class: "btn primary", id: "ckGo" }, "확인하기");
    const form = h(
      "form",
      { novalidate: "", autocomplete: "off" },
      h("div", { class: "field" }, h("label", { for: "ckSerial", text: "일련번호" }), serialIn),
      h("div", { class: "field" }, h("label", { for: "ckNick", text: "별명" }), nickIn),
      h("div", { class: "field" }, h("label", { for: "ckAt", text: "날짜·시간 (한국 시간)" }), atIn, h("span", { class: "hint", id: "ckAtHint" }, "팝업에 적힌 그대로, 예: 2026-12-17 23:40")),
      h("div", { class: "stack" }, go),
      verdict
    );
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      go.disabled = true;
      let r;
      try { r = await L.verifySerial(serialIn.value, nickIn.value, atIn.value); } catch (err) { r = { ok: false, message: "확인하지 못했어요. 다시 해 보세요." }; }
      go.disabled = false;
      verdict.replaceChildren();
      const same = r.ok ? state.records.some((x) => x.serial === r.serial) : false;
      verdict.append(
        h(
          "div",
          { class: "verdict " + (r.ok ? "is-ok" : "is-bad"), "data-valid": r.ok ? "true" : "false" },
          sized(iconSvg(r.ok ? "check" : "cross"), 24),
          h("div", null, r.ok ? `맞는 쿠폰이에요! ${r.nickname}님 · ${r.at}` : r.message, r.ok && same ? h("div", { class: "hint" }, "이 기기에 저장된 기록과도 같아요.") : null)
        )
      );
    });
    const savedBox = h("div", { class: "saved", id: "savedBox" });
    renderSaved(savedBox, dlg);
    dlg.replaceChildren(
      h(
        "div",
        { class: "dlg-card" },
        h("h2", { class: "dlg-title", id: "ckTitle", tabindex: "-1", autofocus: "" }, "쿠폰 확인 (부모님용)"),
        h("p", { class: "dlg-sub" }, "아이가 보여 준 쿠폰 화면(또는 스크린샷)에 적힌 대로 세 칸을 채우면, 가족 쿠폰이 맞는지 확인해 줘요. 한 번 쓴 번호는 부모님이 따로 적어 두세요."),
        form,
        savedBox,
        h("div", { class: "dlg-actions" }, h("button", { type: "button", class: "btn", id: "closeChecker", onclick: () => dlg.close() }, "닫기"))
      )
    );
    openDialog(dlg);
    dlg.querySelector("#ckTitle").focus({ preventScroll: true });
    dlg.scrollTop = 0;
  }

  function renderSaved(box, dlg) {
    box.replaceChildren(h("h3", null, "이 기기에 저장된 쿠폰"));
    if (store.broken) box.append(h("p", { class: "saved-empty" }, "이 브라우저는 저장이 막혀 있어서, 창을 닫으면 기록이 사라져요."));
    if (!state.records.length) {
      box.append(h("p", { class: "saved-empty" }, "아직 저장된 쿠폰이 없어요."));
    } else {
      box.append(
        h(
          "ul",
          null,
          state.records.map((r) =>
            h(
              "li",
              null,
              h("div", { class: "si-main" }, h("div", null, r.nick, " · ", r.setLabel ? enSpan(r.setLabel) : "-", ` · ${r.score}/10`), h("div", { class: "si-sub" }, r.at), h("div", { class: "si-serial" }, r.serial)),
              h("button", { type: "button", class: "btn", onclick: () => showCoupon(r, false) }, "보기")
            )
          )
        )
      );
    }
    const clearBtn = h("button", { type: "button", class: "btn quiet", id: "clearRecords" }, "저장된 쿠폰·소식 모두 지우기");
    let armed = null;
    clearBtn.addEventListener("click", () => {
      if (!armed) {
        clearBtn.textContent = "정말 지울까요? 한 번 더 누르세요";
        armed = setTimeout(() => { armed = null; clearBtn.textContent = "저장된 쿠폰·소식 모두 지우기"; }, 4000);
        return;
      }
      clearTimeout(armed);
      state.records = [];
      persistRecords();
      sky.idx = 0;
      renderBanner();
      renderSaved(box, dlg);
    });
    if (state.records.length) box.append(clearBtn);
  }

  /* ───────── 키보드: 1~5 고르기, Enter 다음 ───────── */
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    if (document.querySelector("dialog[open]") || state.screen !== "question") return;
    const t = e.target;
    const tag = t && t.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
    if (!state.answered && /^[1-5]$/.test(e.key)) {
      e.preventDefault();
      choose(Number(e.key) - 1);
    } else if (state.answered && e.key === "Enter") {
      if (tag === "BUTTON" && !t.classList.contains("opt")) return; // 버튼은 스스로 눌린다
      e.preventDefault();
      next();
    }
  });

  /* ───────── 시작 ───────── */
  loadState();
  buildToolbar();
  wireDialog($("coupon"));
  wireDialog($("checker"));
  initBanner();
  renderStart();
  booted = true;
})();
