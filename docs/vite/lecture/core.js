/* Vite 강의 재생기 — 순수 함수 모음(DOM·오디오 없음).
   브라우저에서는 window.LectureCore 로, Node(build.mjs·tests)에서는 require/import 로 같은 코드를 씁니다.
   재생 상태 기계(reduce)는 "이벤트 → 새 상태 + 해야 할 일(effects)" 만 계산하고,
   실제 오디오·타이머·DOM 조작은 player.js 가 effects 를 보고 수행합니다. */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.LectureCore = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const CHARS_PER_SEC = 6.8; // MAI-Voice-2 가 한국어를 읽는 속도(자/초)
  const GAP_MS = 900; // 클립이 끝난 뒤 다음 슬라이드로 넘어가기 전 쉬는 시간
  const SPEEDS = [0.75, 1, 1.25, 1.5, 1.75, 2];
  const MAX_SPEED = 16; // 시험용 훅(window.__lecture.setSpeed)에서만 허용
  const MARKUP = /\{([^{}|]+)\|([^{}|]+)\}/g;

  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

  /* ---------------------------------------------------------------- 대본 표기 */

  const norm = (t) => String(t == null ? '' : t).replace(/\s+/g, ' ').trim();

  /** {표시|발음} 표기에서 자막용(표시)과 음성용(발음) 글을 각각 만듭니다.
      tools/lint_script.py 의 display_text/speak_text + normalize 와 글자 하나까지 같아야 합니다(클립 해시가 이 글에서 나옵니다). */
  function parseMarkup(text) {
    const src = String(text == null ? '' : text);
    const rest = src.replace(MARKUP, '');
    return {
      display: norm(src.replace(MARKUP, (_, d) => d)),
      speak: norm(src.replace(MARKUP, (_, __, s) => s)),
      balanced: !/[{}|]/.test(rest)
    };
  }

  /** 문장 단위로 나눕니다. tools/lecture_common.split_sentences 와 같은 규칙: {…|…} 묶음 안은 자르지 않고,
      . ? ! 바로 뒤의 공백에서만 자릅니다(8.4.4 같은 소수점은 공백이 없어 그대로 남습니다). 입력은 표기가 있는 원문이어도 됩니다. */
  function splitSentences(text) {
    const marks = [];
    const masked = String(text == null ? '' : text).trim().replace(MARKUP, (m) => {
      marks.push(m);
      return '\ue000' + (marks.length - 1) + '\ue001';
    });
    return masked
      .split(/(?<=[.?!])\s+/)
      .filter((p) => p.trim())
      .map((p) => p.replace(/\ue000(\d+)\ue001/g, (_, k) => marks[Number(k)]).trim());
  }

  /* ---------------------------------------------------------------- 시간 추정 */

  /** 읽는 시간 추정(초). 음성이 없을 때 자막 타이머와 목차 시간에 씁니다. */
  function estimateDuration(chars) {
    const n = isNum(chars) ? Math.max(0, chars) : 0;
    return Math.max(1, Math.round((n / CHARS_PER_SEC) * 100) / 100);
  }

  /** 문장 길이에 비례해 [start,end) 를 배분합니다. speakLens 가 있으면 발음 글자 수를, 없으면 표시 글자 수를 씁니다. */
  function distributeSentences(sentences, duration, speakLens) {
    const list = sentences.map((s) => (typeof s === 'string' ? s : s.text));
    if (!list.length) return [];
    const weights = list.map((t, i) => Math.max(1, (speakLens && speakLens[i]) || t.replace(/\s+/g, '').length));
    const total = weights.reduce((a, b) => a + b, 0);
    let acc = 0;
    return list.map((text, i) => {
      const start = (acc / total) * duration;
      acc += weights[i];
      const end = i === list.length - 1 ? duration : (acc / total) * duration;
      return { i, start: round2(start), end: round2(end), text };
    });
  }

  function round2(v) {
    return Math.round(v * 100) / 100;
  }

  /** 문장 시각표를 새 길이에 맞게 늘이거나 줄입니다(읽기 시간 타이머 모드에서 자막 속도를 맞출 때). */
  function scaleSentences(sentences, from, to) {
    if (!(from > 0) || !(to > 0)) return sentences.map((s) => ({ ...s }));
    const k = to / from;
    return sentences.map((s) => ({ ...s, start: round2(s.start * k), end: round2(s.end * k) }));
  }

  /** 시각 t(초)에 해당하는 문장 번호. 문장 사이의 틈에서는 직전 문장을 유지하고, 시작 전이면 0, 끝난 뒤면 마지막 문장. */
  function sentenceIndexAt(sentences, t) {
    const n = sentences.length;
    if (!n) return -1;
    if (!(t > sentences[0].start)) return 0;
    let lo = 0;
    let hi = n - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (sentences[mid].start <= t) lo = mid;
      else hi = mid - 1;
    }
    return lo;
  }

  /** 현재 문장 안에서의 진행률 0~1. */
  function sentenceProgress(sentences, i, t) {
    const s = sentences[i];
    if (!s) return 0;
    const len = s.end - s.start;
    return len > 0 ? clamp((t - s.start) / len, 0, 1) : 1;
  }

  /* ---------------------------------------------------------------- 해시·목차 */

  /** 해시 문자열(#s=23)에서 슬라이드 번호(1부터)를 읽어 0부터 시작하는 index 로 돌려줍니다. 잘못된 값은 null. */
  function parseHash(hash, count) {
    const m = /(?:^|[#&?;])s=(\d{1,4})(?:$|[&;])/.exec(String(hash || ''));
    if (!m) return null;
    const n = Number(m[1]);
    return n >= 1 && n <= count ? n - 1 : null;
  }

  function makeHash(index) {
    return '#s=' + (index + 1);
  }

  /** 시작 슬라이드: 딥링크 > 저장된 마지막 슬라이드 > 처음. */
  function initialIndex(hash, savedIndex, count) {
    const fromHash = parseHash(hash, count);
    if (fromHash != null) return { index: fromHash, source: 'hash' };
    if (Number.isInteger(savedIndex) && savedIndex > 0 && savedIndex < count) return { index: savedIndex, source: 'saved' };
    return { index: 0, source: 'default' };
  }

  /** 전체 타임라인(초)에서 슬라이드 번호(0부터). 이진 탐색. */
  function slideIndexAtTime(slides, t) {
    let lo = 0;
    let hi = slides.length - 1;
    if (hi < 0) return -1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (slides[mid].start <= t) lo = mid;
      else hi = mid - 1;
    }
    return lo;
  }

  /** 0~1 비율(진행 막대 위 위치)을 슬라이드 index 로. */
  function slideIndexAtFraction(slides, total, f) {
    return slideIndexAtTime(slides, clamp(f, 0, 1) * total);
  }

  function formatTime(sec) {
    const s = Math.max(0, Math.floor(isNum(sec) ? sec : 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const ss = s % 60;
    const pad = (v) => (v < 10 ? '0' + v : String(v));
    return h > 0 ? h + ':' + pad(m) + ':' + pad(ss) : m + ':' + pad(ss);
  }

  /** 스크린 리더용 길이: "5분 32초". */
  function spokenTime(sec) {
    const s = Math.max(0, Math.round(isNum(sec) ? sec : 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const ss = s % 60;
    const parts = [];
    if (h) parts.push(h + '시간');
    if (m) parts.push(m + '분');
    if (ss || !parts.length) parts.push(ss + '초');
    return parts.join(' ');
  }

  /* ---------------------------------------------------------------- 속도·설정 */

  function snapSpeed(v) {
    if (!isNum(v)) return 1;
    let best = SPEEDS[0];
    for (const s of SPEEDS) if (Math.abs(s - v) < Math.abs(best - v)) best = s;
    return best;
  }

  /** dir=+1/-1 로 한 단계 올리거나 내립니다(끝에서 멈춤). */
  function stepSpeed(cur, dir) {
    const i = SPEEDS.indexOf(snapSpeed(cur));
    return SPEEDS[clamp(i + dir, 0, SPEEDS.length - 1)];
  }

  /** 순환: 2배 다음은 0.75배. 속도 버튼 한 개로 모두 고를 수 있게 합니다. */
  function cycleSpeed(cur) {
    const i = SPEEDS.indexOf(snapSpeed(cur));
    return SPEEDS[(i + 1) % SPEEDS.length];
  }

  const DEFAULT_SETTINGS = {
    speed: 1,
    volume: 0.9,
    muted: false,
    captions: true,
    auto: true,
    last: 0,
    tab: 'script',
    dockCollapsed: false
  };

  /** localStorage 에서 읽은 값을 믿지 않고 항목별로 검사해 기본값과 합칩니다. */
  function sanitizeSettings(raw, count) {
    const out = { ...DEFAULT_SETTINGS };
    if (!raw || typeof raw !== 'object') return out;
    if (isNum(raw.speed)) out.speed = snapSpeed(raw.speed);
    if (isNum(raw.volume)) out.volume = clamp(raw.volume, 0, 1);
    if (typeof raw.muted === 'boolean') out.muted = raw.muted;
    if (typeof raw.captions === 'boolean') out.captions = raw.captions;
    if (typeof raw.auto === 'boolean') out.auto = raw.auto;
    if (Number.isInteger(raw.last) && raw.last >= 0 && (!count || raw.last < count)) out.last = raw.last;
    if (['script', 'chapters', 'settings'].includes(raw.tab)) out.tab = raw.tab;
    if (typeof raw.dockCollapsed === 'boolean') out.dockCollapsed = raw.dockCollapsed;
    return out;
  }

  /* ---------------------------------------------------------------- 재생 상태 기계 */

  /*
   * status
   *   idle      아직 "강의 시작"을 누르지 않음(소리는 사용자 동작 뒤에만 시작)
   *   loading   클립을 불러오는 중이거나 재생을 시작하는 중
   *   playing   재생 중(오디오 모드 또는 읽기 시간 타이머 모드)
   *   paused    일시정지(슬라이드가 끝난 뒤 자동 넘김이 꺼져 있을 때 포함)
   *   gap       클립이 끝나고 다음 슬라이드로 넘어가기 전 0.9초
   *   finished  마지막 슬라이드까지 끝남
   *
   * 모든 미디어 이벤트에는 token 이 붙습니다. 슬라이드가 바뀌면 token 이 올라가므로 늦게 도착한
   * 이전 슬라이드의 ended/error/timeupdate/gap 이벤트는 token 불일치로 버려집니다.
   */
  function createState(opts) {
    const o = opts || {};
    return {
      index: o.index || 0,
      token: 0,
      status: 'idle',
      started: false,
      wantPlay: false,
      time: 0,
      fallback: false,
      clipEnded: false,
      pendingAdvance: false,
      auto: o.auto !== false,
      speed: o.speed || 1,
      notice: null
    };
  }

  /** ctx: { count, hasAudio(i) → bool, fallbackDuration(i) → 초, gapMs } */
  function reduce(prev, ev, ctx) {
    const s = { ...prev };
    const fx = [];
    const last = ctx.count - 1;
    const gapMs = ctx.gapMs == null ? GAP_MS : ctx.gapMs;

    const enter = (index, play) => {
      s.index = clamp(index, 0, last);
      s.token = prev.token + 1;
      s.time = 0;
      s.clipEnded = false;
      s.pendingAdvance = false;
      s.notice = null;
      s.fallback = !ctx.hasAudio(s.index);
      if (s.fallback) s.notice = 'no-audio';
      s.wantPlay = play;
      if (play) {
        s.started = true;
        s.status = s.fallback ? 'playing' : 'loading';
      } else {
        s.status = s.started ? 'paused' : 'idle';
      }
      fx.push({ type: 'clearGap' });
      fx.push({ type: 'loadClip', index: s.index, token: s.token, autoplay: play && !s.fallback });
      if (s.index < last) fx.push({ type: 'preload', index: s.index + 1 });
      fx.push({ type: 'persist' });
    };

    const slideDone = () => {
      s.clipEnded = true;
      s.time = Math.max(s.time, 0);
      if (s.index >= last) {
        s.status = 'finished';
        s.wantPlay = false;
        fx.push({ type: 'pauseMedia' });
      } else if (s.auto) {
        s.status = 'gap';
        s.wantPlay = true;
        fx.push({ type: 'startGap', ms: gapMs, token: s.token });
      } else {
        s.status = 'paused';
        s.wantPlay = false;
      }
    };

    const matches = () => ev.token === prev.token;

    switch (ev.type) {
      case 'goto': {
        const play = ev.play === true || (ev.play !== false && prev.wantPlay && prev.started && prev.status !== 'finished');
        enter(ev.index, play);
        break;
      }
      case 'start':
        enter(ev.index == null ? prev.index : ev.index, true);
        break;
      case 'play': {
        if (!prev.started) {
          enter(prev.index, true);
        } else if (prev.status === 'finished') {
          enter(0, true);
        } else if (prev.status === 'paused' && (prev.pendingAdvance || prev.clipEnded) && prev.index < last) {
          // 슬라이드를 끝까지 들은 뒤(자동 넘김 꺼짐) 재생을 누르면 이어서 다음 슬라이드로 간다. 다시 듣기는 '다시' 버튼.
          enter(prev.index + 1, true);
        } else if (prev.status === 'paused') {
          s.wantPlay = true;
          s.notice = prev.notice === 'autoplay-blocked' ? null : prev.notice;
          s.status = s.fallback ? 'playing' : 'loading';
          if (!s.fallback) fx.push({ type: 'playMedia', token: s.token });
        }
        break;
      }
      case 'pause': {
        if (prev.status === 'playing' || prev.status === 'loading') {
          s.status = 'paused';
          s.wantPlay = false;
          fx.push({ type: 'pauseMedia' });
        } else if (prev.status === 'gap') {
          s.status = 'paused';
          s.wantPlay = false;
          s.pendingAdvance = true;
          fx.push({ type: 'clearGap' });
        }
        break;
      }
      case 'media-playing':
        if (matches() && prev.status === 'loading' && prev.wantPlay) s.status = 'playing';
        break;
      case 'media-waiting':
        if (matches() && prev.status === 'playing' && !prev.fallback) s.status = 'loading';
        break;
      case 'media-time':
        if (matches() && !prev.fallback && isNum(ev.t)) s.time = Math.max(0, ev.t);
        break;
      case 'media-ended':
        if (matches() && !prev.fallback && (prev.status === 'playing' || prev.status === 'loading')) {
          if (isNum(ev.t)) s.time = Math.max(prev.time, ev.t);
          slideDone();
        }
        break;
      case 'media-error':
        if (matches() && !prev.fallback && prev.status !== 'idle') {
          s.fallback = true;
          s.notice = 'clip-failed';
          s.status = prev.wantPlay ? 'playing' : 'paused';
          fx.push({ type: 'stopMedia' });
        }
        break;
      case 'play-rejected':
        if (matches()) {
          s.status = 'paused';
          s.wantPlay = false;
          s.notice = 'autoplay-blocked';
        }
        break;
      case 'tick':
        if (prev.fallback && prev.status === 'playing' && isNum(ev.dt) && ev.dt > 0) {
          const dur = ctx.fallbackDuration(prev.index);
          s.time = prev.time + ev.dt * prev.speed;
          if (s.time >= dur) {
            s.time = dur;
            slideDone();
          }
        }
        break;
      case 'gap-elapsed':
        if (matches() && prev.status === 'gap') enter(prev.index + 1, true);
        break;
      case 'seek': {
        if (!isNum(ev.t)) break;
        const dur = prev.fallback ? ctx.fallbackDuration(prev.index) : ev.duration;
        const t = clamp(ev.t, 0, isNum(dur) && dur > 0 ? dur : Infinity);
        s.time = t;
        s.pendingAdvance = false;
        if (prev.status === 'gap' || prev.status === 'finished' || prev.clipEnded) {
          // 끝난 슬라이드를 되감으면 그 자리에서 이어 재생하지 않고 일시정지 상태로 둔다
          s.clipEnded = false;
          if (prev.status === 'gap') fx.push({ type: 'clearGap' });
          s.status = 'paused';
          s.wantPlay = false;
        }
        fx.push({ type: 'seekMedia', t });
        break;
      }
      case 'set-auto':
        s.auto = !!ev.on;
        // 쉬는 시간 중에 자동 넘김을 끄면 그 자리에서 멈춘다
        if (!s.auto && prev.status === 'gap') {
          s.status = 'paused';
          s.wantPlay = false;
          fx.push({ type: 'clearGap' });
        }
        break;
      case 'set-speed':
        if (isNum(ev.v)) {
          s.speed = clamp(ev.v, 0.25, MAX_SPEED);
          fx.push({ type: 'setRate', v: s.speed });
        }
        break;
      default:
        break;
    }
    return { state: s, effects: fx };
  }

  return {
    CHARS_PER_SEC,
    GAP_MS,
    SPEEDS,
    MAX_SPEED,
    DEFAULT_SETTINGS,
    clamp,
    parseMarkup,
    splitSentences,
    estimateDuration,
    distributeSentences,
    scaleSentences,
    sentenceIndexAt,
    sentenceProgress,
    parseHash,
    makeHash,
    initialIndex,
    slideIndexAtTime,
    slideIndexAtFraction,
    formatTime,
    spokenTime,
    snapSpeed,
    stepSpeed,
    cycleSpeed,
    sanitizeSettings,
    createState,
    reduce
  };
});
