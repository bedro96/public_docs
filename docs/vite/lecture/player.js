/* Vite 강의 재생기 — 화면·오디오 쪽(상태 계산은 core.js 의 reduce 가 맡습니다).
   마스터 시계는 <audio>.currentTime. 이벤트마다 슬라이드 token 을 달아, 슬라이드가 바뀐 뒤 늦게 도착한 이전 클립의 이벤트를 버립니다. */
(function () {
  'use strict';

  var Core = window.LectureCore;
  var DATA = window.LECTURE_DATA;
  var $ = function (id) { return document.getElementById(id); };

  if (!Core || !DATA || !DATA.slides || !DATA.slides.length) {
    var f = $('fatal');
    if (f) f.hidden = false;
    return;
  }

  var slides = DATA.slides;
  var chapters = DATA.chapters || [];
  var meta = DATA.meta || {};
  var count = slides.length;
  var lastSlide = count - 1;
  var totalTime = slides[lastSlide].start + slides[lastSlide].duration;
  var STORE_KEY = 'vite-lecture:v1';
  var LOAD_TIMEOUT_MS = 10000;
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var el = {};
  [
    'room', 'voice', 'stage', 'slide-title', 'slide-chapter', 'slide-count', 'slide-card', 'slide-thumb', 'slide-img',
    'slide-missing', 'slide-missing-title', 'notice', 'notice-text', 'captions', 'cap-dots', 'cap-text', 'veil', 'veil-title',
    'veil-sub', 'veil-start', 'veil-start-label', 'veil-restart', 'veil-links', 'veil-credit', 'lecture-title', 'lecture-sub',
    'btn-materials', 'btn-help', 'panel', 'panel-scrim', 'panel-close', 'script-list', 'chapter-list', 'chapters-hint',
    'speed-seg', 'set-volume', 'set-volume-out', 'set-captions', 'set-auto', 'set-mute', 'download-list', 'about-estimate',
    'about-credit', 't-elapsed', 't-total', 'seek', 'seek-fill', 'seek-marks', 'seek-tip', 'seek-tip-img', 'seek-tip-text',
    'btn-prev', 'btn-play', 'btn-next', 'btn-replay', 'play-use', 'play-label', 'status', 'btn-captions', 'btn-auto',
    'btn-speed', 'speed-label', 'btn-mute', 'mute-use', 'vol', 'btn-grid', 'btn-full', 'full-use', 'btn-panel',
    'grid-dialog', 'grid-body', 'grid-close', 'help-dialog', 'help-close'
  ].forEach(function (id) { el[id] = $(id); });
  var board = document.querySelector('.board');
  var audio = el.voice;

  /* ------------------------------------------------------------------ 저장소 */

  function loadSettings() {
    try {
      return Core.sanitizeSettings(JSON.parse(window.localStorage.getItem(STORE_KEY) || 'null'), count);
    } catch (e) {
      return Core.sanitizeSettings(null, count);
    }
  }

  var settings = loadSettings();
  var storeOk = true;

  function saveSettings() {
    if (!storeOk) return;
    settings.last = st.index;
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(settings));
    } catch (e) {
      storeOk = false;
    }
  }

  /* ------------------------------------------------------------------ 상태 */

  var start = Core.initialIndex(window.location.hash, settings.last, count);
  var st = Core.createState({ index: start.index, auto: settings.auto, speed: settings.speed });
  var failed = {}; // 실행 중 불러오기에 실패한 클립(슬라이드 index → true)
  var gapTimer = 0;
  var shownIndex = -1;
  var shownSentence = -2;
  var loadingSince = 0;
  var preloaded = [];
  var lastBeat = performance.now();
  var seekDrag = null;

  function hasAudio(i) {
    return !!slides[i].audio && !failed[i];
  }

  /** 슬라이드의 현재 시간표. 실행 중 클립이 실패해 읽기 시간으로 넘어갔다면 그 길이에 맞춰 문장 시각을 늘리거나 줄입니다. */
  var timingCache = {};
  function timing(i) {
    var s = slides[i];
    if (!failed[i]) return { duration: s.duration, sentences: s.sentences };
    if (!timingCache[i]) {
      var d = Core.estimateDuration(s.chars);
      timingCache[i] = { duration: d, sentences: Core.scaleSentences(s.sentences, s.duration, d) };
    }
    return timingCache[i];
  }

  function gapFor(speed) {
    // 시험용 배속(>2)에서는 쉬는 시간도 같은 비율로 줄여 전체 재생 시험이 끝나도록 한다
    return speed > 2 ? Math.max(40, Math.round((Core.GAP_MS * 2) / speed)) : Core.GAP_MS;
  }

  function ctx() {
    return {
      count: count,
      hasAudio: hasAudio,
      fallbackDuration: function (i) { return timing(i).duration; },
      gapMs: gapFor(st.speed)
    };
  }

  function dispatch(ev) {
    var r = Core.reduce(st, ev, ctx());
    var prev = st;
    st = r.state;
    if (st.notice === 'clip-failed' && prev.notice !== 'clip-failed' && !slides[st.index].estimated) {
      failed[st.index] = true;
      delete timingCache[st.index];
    }
    run(r.effects);
    render(prev);
  }

  /* ------------------------------------------------------------------ 효과 실행 */

  function run(effects) {
    for (var k = 0; k < effects.length; k++) {
      var e = effects[k];
      switch (e.type) {
        case 'clearGap':
          if (gapTimer) { clearTimeout(gapTimer); gapTimer = 0; }
          break;
        case 'loadClip': loadClip(e); break;
        case 'preload': preloadAround(e.index); break;
        case 'persist': saveSettings(); break;
        case 'playMedia': playMedia(e.token); break;
        case 'pauseMedia': audio.pause(); break;
        case 'stopMedia': stopMedia(); break;
        case 'seekMedia':
          if (!st.fallback && audio.getAttribute('src')) {
            try { audio.currentTime = e.t; } catch (err) { /* 메타데이터 전에는 무시 */ }
          }
          break;
        case 'setRate':
          audio.defaultPlaybackRate = e.v;
          audio.playbackRate = e.v;
          break;
        case 'startGap':
          if (gapTimer) clearTimeout(gapTimer);
          gapTimer = setTimeout(function (t) { return function () { gapTimer = 0; dispatch({ type: 'gap-elapsed', token: t }); }; }(e.token), e.ms);
          break;
        default: break;
      }
    }
  }

  function stopMedia() {
    audio.pause();
    audio.removeAttribute('src');
    try { audio.load(); } catch (e) { /* 무시 */ }
  }

  function loadClip(e) {
    var s = slides[e.index];
    audio.defaultPlaybackRate = st.speed;
    audio.playbackRate = st.speed;
    if (!hasAudio(e.index)) {
      stopMedia();
      return;
    }
    if (audio.getAttribute('src') !== s.audio) {
      audio.src = s.audio;
    } else {
      try { audio.currentTime = 0; } catch (err) { /* 무시 */ }
    }
    if (e.autoplay) playMedia(e.token);
    else audio.pause();
  }

  function playMedia(token) {
    var p;
    try { p = audio.play(); } catch (err) { p = null; }
    if (p && typeof p.catch === 'function') {
      p.catch(function (err) {
        if (!err || err.name === 'AbortError') return; // 곧바로 다른 클립을 불러오면서 중단된 것
        if (err.name === 'NotAllowedError') dispatch({ type: 'play-rejected', token: token });
        else dispatch({ type: 'media-error', token: token });
      });
    }
  }

  function preloadAround(index) {
    function keep(entry) {
      preloaded.push(entry);
      if (preloaded.length > 8) preloaded.shift();
    }
    var want = [index, index + 1, index - 1].filter(function (i) { return i >= 0 && i < count; });
    want.forEach(function (i) {
      var s = slides[i];
      var entry = preloaded.filter(function (p) { return p.i === i; })[0];
      var fresh = !entry;
      if (fresh) {
        entry = { i: i };
        if (s.img) { entry.img = new Image(); entry.img.decoding = 'async'; entry.img.src = s.img; }
      }
      // 이미지와 음성은 따로 기록합니다: 이미지만 받아 둔 슬라이드도 다음 차례가 되면 음성을 미리 받습니다.
      if (i === index + 1 && !entry.aud && s.audio && !failed[i]) {
        try { entry.aud = new Audio(); entry.aud.preload = 'auto'; entry.aud.src = s.audio; } catch (err) { /* 무시 */ }
      }
      if (fresh) keep(entry);
    });
  }

  /* ------------------------------------------------------------------ 오디오 이벤트 */

  function current() {
    return !st.fallback && audio.getAttribute('src') === slides[st.index].audio;
  }

  audio.addEventListener('playing', function () {
    if (current()) dispatch({ type: 'media-playing', token: st.token });
  });
  audio.addEventListener('waiting', function () {
    if (current()) dispatch({ type: 'media-waiting', token: st.token });
  });
  audio.addEventListener('timeupdate', function () {
    if (current() && st.status === 'playing') dispatch({ type: 'media-time', token: st.token, t: audio.currentTime });
  });
  audio.addEventListener('ended', function () {
    // 슬라이드를 바꾸기 직전에 큐에 들어간 이전 클립의 ended 는 audio.ended 가 거짓이라 버린다
    if (current() && audio.ended) dispatch({ type: 'media-ended', token: st.token, t: audio.currentTime });
  });
  audio.addEventListener('error', function () {
    if (current() && audio.error) dispatch({ type: 'media-error', token: st.token });
  });
  audio.addEventListener('pause', function () {
    // 이어폰·운영체제 미디어 키로 멈춘 경우(우리가 멈춘 경우는 이미 상태가 paused)
    if (current() && !audio.ended && st.status === 'playing') dispatch({ type: 'pause' });
  });

  setInterval(function () {
    var now = performance.now();
    var dt = Math.min(2.5, (now - lastBeat) / 1000);
    lastBeat = now;
    if (st.status === 'playing') {
      if (st.fallback) dispatch({ type: 'tick', dt: dt });
      else if (current()) dispatch({ type: 'media-time', token: st.token, t: audio.currentTime });
    } else if (st.status === 'loading') {
      if (!loadingSince) loadingSince = now;
      if (now - loadingSince > LOAD_TIMEOUT_MS) {
        loadingSince = 0;
        dispatch({ type: 'media-error', token: st.token });
      }
    }
    if (st.status !== 'loading') loadingSince = 0;
  }, 100);

  /* ------------------------------------------------------------------ 화면 */

  var NOTICES = {
    'no-audio': '이 슬라이드는 음성 파일이 없어, 자막을 읽기 시간(글자 수 ÷ 6.8초)에 맞춰 진행합니다.',
    'clip-failed': '음성 파일을 불러오지 못해, 자막을 읽기 시간(글자 수 ÷ 6.8초)에 맞춰 진행합니다.',
    'autoplay-blocked': '브라우저가 소리 재생을 막았습니다. 재생 버튼을 눌러 주세요.'
  };

  var STATUS = {
    idle: '대기 중 · 강의 시작을 눌러 주세요',
    loading: '불러오는 중',
    playing: '재생 중',
    paused: '일시정지',
    gap: '다음 슬라이드로 넘어가는 중',
    finished: '강의가 끝났습니다'
  };

  function chapterOf(i) {
    return chapters[slides[i].chapter] || { title: '', from: 1, to: count, start: 0, end: totalTime };
  }

  function isRunning() {
    return st.wantPlay && (st.status === 'playing' || st.status === 'loading' || st.status === 'gap');
  }

  function render(prev) {
    if (st.index !== shownIndex) renderSlide();
    renderTime();
    renderControls();
    renderVeil();
    renderNotice();
    if (prev && prev.status !== st.status && st.status === 'finished') saveSettings();
  }

  function setSrc(img, url) {
    if (url) { if (img.getAttribute('src') !== url) img.src = url; }
    else img.removeAttribute('src');
  }

  function renderSlide() {
    var i = st.index;
    var s = slides[i];
    var ch = chapterOf(i);
    var first = shownIndex < 0;
    shownIndex = i;
    shownSentence = -2;

    el['slide-title'].textContent = s.title;
    fitTitle();
    if (!first && !reduceMotion) {
      el['slide-title'].classList.remove('is-writing');
      void el['slide-title'].offsetWidth;
      el['slide-title'].classList.add('is-writing');
    }
    el['slide-chapter'].textContent = ch.title;
    el['slide-count'].textContent = s.n + ' / ' + count;
    document.title = s.n + '/' + count + ' ' + s.title + ' — ' + (meta.title || '');

    var full = el['slide-img'];
    full.classList.remove('is-ready');
    full.alt = '슬라이드 ' + s.n + '. ' + s.title;
    el['slide-missing'].hidden = !!s.img;
    el['slide-missing-title'].textContent = s.title;
    setSrc(el['slide-thumb'], s.thumb || s.img);
    if (s.img) {
      full.hidden = false;
      var want = i;
      full.onload = function () { if (shownIndex === want) full.classList.add('is-ready'); };
      full.onerror = function () {
        if (shownIndex !== want) return;
        full.hidden = true;
        el['slide-missing'].hidden = false;
      };
      setSrc(full, s.img);
      if (full.complete && full.naturalWidth) full.classList.add('is-ready');
    } else {
      full.hidden = true;
      setSrc(full, '');
    }

    buildScript();
    buildChapterList();
    buildDots();
    updateSeekA11y();
    try { window.history.replaceState(null, '', Core.makeHash(i)); } catch (e) { /* file:// 일부 환경 */ }
    updateMediaSession();
  }

  function fitTitle() {
    var t = el['slide-title'];
    t.style.removeProperty('--title-fs');
    var size = parseFloat(window.getComputedStyle(t).fontSize) || 32;
    var clipped = function () { return t.scrollWidth > t.clientWidth + 1 || t.scrollHeight > t.clientHeight + 1; };
    var guard = 0;
    while (clipped() && size > 24 && guard++ < 30) {
      size -= 1;
      t.style.setProperty('--title-fs', size + 'px');
    }
    t.title = clipped() ? t.textContent : '';
  }

  function fitCaption() {
    var t = el['cap-text'];
    t.style.removeProperty('--cap-fs');
    if (board && board.dataset.captions === 'off') return;
    var size = parseFloat(window.getComputedStyle(t).fontSize) || 20;
    var guard = 0;
    while (t.scrollHeight > t.clientHeight + 1 && size > 17 && guard++ < 14) {
      size -= 1;
      t.style.setProperty('--cap-fs', size + 'px');
    }
  }

  function buildDots() {
    var n = slides[st.index].sentences.length;
    var dots = el['cap-dots'];
    dots.textContent = '';
    for (var k = 0; k < n; k++) {
      var d = document.createElement('i');
      d.className = 'cap-dot';
      dots.appendChild(d);
    }
  }

  function buildScript() {
    var list = el['script-list'];
    var tm = timing(st.index);
    list.textContent = '';
    tm.sentences.forEach(function (sent, k) {
      var li = document.createElement('li');
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'sent';
      b.dataset.k = String(k);
      var time = document.createElement('span');
      time.className = 'sent-time';
      time.textContent = Core.formatTime(sent.start);
      b.appendChild(time);
      b.appendChild(document.createTextNode(sent.text));
      b.setAttribute('aria-label', (k + 1) + '번째 문장부터 듣기: ' + sent.text);
      li.appendChild(b);
      list.appendChild(li);
    });
  }

  var shownChapter = -1;
  function buildChapterList() {
    var cur = slides[st.index].chapter;
    var list = el['chapter-list'];
    if (!list.firstChild) {
      chapters.forEach(function (c, ci) {
        var li = document.createElement('li');
        li.dataset.ci = String(ci);
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'chap';
        b.dataset.ci = String(ci);
        var t = document.createElement('span');
        t.className = 'chap-title';
        t.textContent = c.title;
        var m = document.createElement('span');
        m.className = 'chap-meta';
        m.textContent = (c.from === c.to ? '슬라이드 ' + c.from : '슬라이드 ' + c.from + '–' + c.to) + ' · ' + Core.formatTime(c.start) + '–' + Core.formatTime(c.end);
        b.setAttribute('aria-label', c.title + ', 슬라이드 ' + c.from + '번부터 ' + c.to + '번, ' + Core.spokenTime(c.start) + '부터 ' + Core.spokenTime(c.end) + '까지. 누르면 이 장의 첫 슬라이드로 갑니다.');
        b.appendChild(t);
        b.appendChild(m);
        li.appendChild(b);
        list.appendChild(li);
      });
    }
    if (shownChapter !== cur) {
      var old = list.querySelector('.chap-slides');
      if (old) old.remove();
      Array.prototype.forEach.call(list.querySelectorAll('.chap'), function (b) {
        b.classList.toggle('is-now', Number(b.dataset.ci) === cur);
        if (Number(b.dataset.ci) === cur) b.setAttribute('aria-current', 'true');
        else b.removeAttribute('aria-current');
      });
      var host = list.children[cur];
      if (host) {
        var ul = document.createElement('ul');
        ul.className = 'chap-slides';
        for (var i = chapters[cur].first; i <= chapters[cur].last; i++) {
          var li = document.createElement('li');
          var b = document.createElement('button');
          b.type = 'button';
          b.className = 'chap-slide';
          b.dataset.i = String(i);
          b.innerHTML = '<b></b><span></span>';
          b.firstChild.textContent = String(slides[i].n);
          b.lastChild.textContent = slides[i].title;
          b.setAttribute('aria-label', slides[i].n + '번 슬라이드 ' + slides[i].title);
          li.appendChild(b);
          ul.appendChild(li);
        }
        host.appendChild(ul);
      }
      shownChapter = cur;
    }
    Array.prototype.forEach.call(list.querySelectorAll('.chap-slide'), function (b) {
      b.classList.toggle('is-now', Number(b.dataset.i) === st.index);
    });
  }

  function globalTime() {
    var s = slides[st.index];
    var tm = timing(st.index);
    var f = tm.duration > 0 ? Math.min(1, st.time / tm.duration) : 0;
    return s.start + f * s.duration;
  }

  var shownFrac = -1;
  function renderTime() {
    var tm = timing(st.index);
    var gt = globalTime();
    var frac = totalTime > 0 ? gt / totalTime : 0;
    if (!seekDrag && Math.abs(frac - shownFrac) > 0.00005) {
      shownFrac = frac;
      el.seek.style.setProperty('--f', String(frac));
    }
    el['t-elapsed'].textContent = Core.formatTime(gt);

    var k = Core.sentenceIndexAt(tm.sentences, st.time);
    var progress = k >= 0 ? Core.sentenceProgress(tm.sentences, k, st.time) : 0;
    el.captions.style.setProperty('--p', progress.toFixed(3));
    if (k !== shownSentence) {
      shownSentence = k;
      var sent = tm.sentences[k];
      var txt = el['cap-text'];
      txt.textContent = sent ? sent.text : '';
      if (!reduceMotion) {
        txt.classList.remove('is-fresh');
        void txt.offsetWidth;
        txt.classList.add('is-fresh');
      }
      fitCaption();
      Array.prototype.forEach.call(el['cap-dots'].children, function (d, di) {
        d.className = 'cap-dot' + (di < k ? ' is-past' : di === k ? ' is-now' : '');
      });
      var cur = null;
      Array.prototype.forEach.call(el['script-list'].querySelectorAll('.sent'), function (b, bi) {
        b.classList.toggle('is-now', bi === k);
        b.classList.toggle('is-past', bi < k);
        if (bi === k) { b.setAttribute('aria-current', 'true'); cur = b; } else b.removeAttribute('aria-current');
      });
      if (cur && panelVisible() && settings.tab === 'script' && st.status !== 'idle') cur.scrollIntoView({ block: 'nearest', behavior: reduceMotion ? 'auto' : 'smooth' });
    }
  }

  function updateSeekA11y() {
    var s = slides[st.index];
    var seek = el.seek;
    seek.setAttribute('aria-valuenow', String(s.n));
    seek.setAttribute('aria-valuetext', s.n + '번 슬라이드, ' + s.title + ', 강의 ' + Core.spokenTime(s.start) + ' 지점');
  }

  function renderControls() {
    var run_ = isRunning();
    el['play-use'].setAttribute('href', run_ ? '#i-pause' : '#i-play');
    el['play-label'].textContent = run_ ? '일시정지' : st.status === 'finished' ? '처음부터' : '재생';
    el['btn-play'].setAttribute('aria-label', run_ ? '일시정지 (Space)' : st.status === 'finished' ? '처음부터 다시 재생 (Space)' : '재생 (Space)');
    el['btn-prev'].setAttribute('aria-disabled', st.index === 0 ? 'true' : 'false');
    el['btn-next'].setAttribute('aria-disabled', st.index === lastSlide ? 'true' : 'false');

    el['btn-captions'].setAttribute('aria-pressed', String(settings.captions));
    el['set-captions'].setAttribute('aria-checked', String(settings.captions));
    el['btn-auto'].setAttribute('aria-pressed', String(st.auto));
    el['set-auto'].setAttribute('aria-checked', String(st.auto));
    el['set-mute'].setAttribute('aria-checked', String(settings.muted));
    board.dataset.captions = settings.captions ? 'on' : 'off';

    var sp = speedText(st.speed);
    el['speed-label'].textContent = sp + '×';
    el['btn-speed'].setAttribute('aria-label', '재생 속도 ' + sp + '배. 누르면 다음 속도로 바뀝니다');
    Array.prototype.forEach.call(el['speed-seg'].children, function (b) {
      b.setAttribute('aria-pressed', String(Number(b.dataset.v) === st.speed));
    });

    var muted = settings.muted || settings.volume === 0;
    el['mute-use'].setAttribute('href', muted ? '#i-mute' : '#i-volume');
    el['btn-mute'].setAttribute('aria-label', (muted ? '음소거 해제' : '음소거') + ' (M)');

    var text = st.index + 1 + '번 슬라이드 · ' + STATUS[st.status];
    if (el.status.textContent !== text) el.status.textContent = text;
    el['btn-prev'].title = st.index === 0 ? '첫 슬라이드입니다' : '이전 슬라이드 (←)';
    el['btn-next'].title = st.index === lastSlide ? '마지막 슬라이드입니다' : '다음 슬라이드 (→)';
  }

  function speedText(v) {
    return String(Math.round(v * 100) / 100);
  }

  var lastVeil = '';
  function renderVeil() {
    var mode = st.status === 'idle' ? 'start' : st.status === 'finished' ? 'end' : '';
    var sig = mode + ':' + (mode === 'start' ? st.index : '');
    if (sig === lastVeil) return;
    var first = !lastVeil;
    lastVeil = sig;
    if (!mode) {
      var focusInside = el.veil.contains(document.activeElement);
      el.veil.hidden = true;
      if (focusInside) el['btn-play'].focus({ preventScroll: true });
      return;
    }
    el.veil.hidden = false;
    var n = st.index + 1;
    var estimated = meta.estimated ? '약 ' : '';
    if (mode === 'start') {
      el['veil-title'].textContent = meta.title || '';
      el['veil-sub'].textContent = (meta.subtitle ? meta.subtitle + ' · ' : '') + '슬라이드 ' + count + '장 · ' + estimated + Core.spokenTime(totalTime);
      el['veil-start-label'].textContent = st.index === 0 ? '강의 시작' : (start.source === 'saved' && st.index === start.index ? '이어서 보기 · ' + n + '번 슬라이드' : n + '번 슬라이드부터 시작');
      el['veil-restart'].hidden = st.index === 0;
      el['veil-restart'].textContent = '처음부터 시작';
      el['veil-links'].hidden = true;
    } else {
      el['veil-title'].textContent = '강의가 끝났습니다';
      el['veil-sub'].textContent = '마지막 슬라이드까지 모두 재생했습니다. 다시 보거나 강의 자료를 받아 보세요.';
      el['veil-start-label'].textContent = '처음부터 다시 보기';
      el['veil-restart'].hidden = true;
      el['veil-links'].hidden = false;
    }
    el['veil-title'].style.animation = 'none';
    void el['veil-title'].offsetWidth;
    el['veil-title'].style.animation = '';
    if (first || mode === 'end') el['veil-start'].focus({ preventScroll: true });
  }

  function renderNotice() {
    var kind = st.notice === 'no-audio' && failed[st.index] ? 'clip-failed' : st.notice;
    var text = kind ? NOTICES[kind] : '';
    el.notice.hidden = !text;
    if (text && el['notice-text'].textContent !== text) el['notice-text'].textContent = text;
  }

  /* ------------------------------------------------------------------ 조작 */

  function gotoSlide(i, play) {
    var idx = Math.min(lastSlide, Math.max(0, i));
    dispatch({ type: 'goto', index: idx, play: play });
  }

  function togglePlay() {
    dispatch({ type: isRunning() ? 'pause' : 'play' });
  }

  function setSpeed(v) {
    dispatch({ type: 'set-speed', v: v });
    settings.speed = Core.snapSpeed(v);
    saveSettings();
  }

  function setAuto(on) {
    settings.auto = on;
    dispatch({ type: 'set-auto', on: on });
    saveSettings();
  }

  function setCaptions(on) {
    settings.captions = on;
    renderControls();
    if (on) { shownSentence = -2; renderTime(); }
    saveSettings();
  }

  function applyVolume() {
    audio.volume = settings.volume;
    audio.muted = settings.muted;
    var pct = Math.round(settings.volume * 100);
    el.vol.value = String(pct);
    el['set-volume'].value = String(pct);
    el.vol.style.setProperty('--fill', pct + '%');
    el['set-volume'].style.setProperty('--fill', pct + '%');
    el['set-volume-out'].textContent = pct + '%';
  }

  function setMuted(m) {
    settings.muted = m;
    applyVolume();
    renderControls();
    saveSettings();
  }

  function seekToSentence(k) {
    var tm = timing(st.index);
    var sent = tm.sentences[k];
    if (!sent) return;
    if (st.status === 'idle') dispatch({ type: 'start', index: st.index });
    dispatch({ type: 'seek', t: sent.start, duration: !st.fallback && isFinite(audio.duration) ? audio.duration : tm.duration });
    if (st.status === 'paused' || st.status === 'idle') dispatch({ type: 'play' });
  }

  el['btn-play'].addEventListener('click', togglePlay);
  el['btn-prev'].addEventListener('click', function () { if (st.index > 0) gotoSlide(st.index - 1); });
  el['btn-next'].addEventListener('click', function () { if (st.index < lastSlide) gotoSlide(st.index + 1); });
  el['btn-replay'].addEventListener('click', function () {
    delete failed[st.index];
    dispatch({ type: 'goto', index: st.index, play: true });
  });
  el['btn-captions'].addEventListener('click', function () { setCaptions(!settings.captions); });
  el['set-captions'].addEventListener('click', function () { setCaptions(!settings.captions); });
  el['btn-auto'].addEventListener('click', function () { setAuto(!st.auto); });
  el['set-auto'].addEventListener('click', function () { setAuto(!st.auto); });
  el['btn-speed'].addEventListener('click', function () { setSpeed(Core.cycleSpeed(st.speed)); });
  el['btn-mute'].addEventListener('click', function () {
    if (settings.volume === 0) { settings.volume = 0.5; settings.muted = false; applyVolume(); renderControls(); saveSettings(); }
    else setMuted(!settings.muted);
  });
  el['set-mute'].addEventListener('click', function () { setMuted(!settings.muted); });
  function onVolume(e) {
    settings.volume = Number(e.target.value) / 100;
    if (settings.volume > 0) settings.muted = false;
    applyVolume();
    renderControls();
    saveSettings();
  }
  el.vol.addEventListener('input', onVolume);
  el['set-volume'].addEventListener('input', onVolume);

  el['veil-start'].addEventListener('click', function () {
    if (st.status === 'finished') dispatch({ type: 'play' });
    else dispatch({ type: 'start', index: st.index });
  });
  el['veil-restart'].addEventListener('click', function () { dispatch({ type: 'start', index: 0 }); });

  el['script-list'].addEventListener('click', function (e) {
    var b = e.target.closest('.sent');
    if (b) seekToSentence(Number(b.dataset.k));
  });
  el['chapter-list'].addEventListener('click', function (e) {
    var s = e.target.closest('.chap-slide');
    if (s) { gotoSlide(Number(s.dataset.i), true); return; }
    var c = e.target.closest('.chap');
    if (c) gotoSlide(chapters[Number(c.dataset.ci)].first, true);
  });

  Core.SPEEDS.forEach(function (v) {
    var b = document.createElement('button');
    b.type = 'button';
    b.dataset.v = String(v);
    b.textContent = speedText(v) + '×';
    b.setAttribute('aria-label', '재생 속도 ' + speedText(v) + '배');
    b.addEventListener('click', function () { setSpeed(v); });
    el['speed-seg'].appendChild(b);
  });

  window.addEventListener('hashchange', function () {
    var i = Core.parseHash(window.location.hash, count);
    if (i != null && i !== st.index) gotoSlide(i);
  });

  /* ------------------------------------------------------------------ 진행 막대 */

  function buildSeekMarks() {
    var frag = document.createDocumentFragment();
    slides.forEach(function (s) {
      var t = document.createElement('i');
      t.className = 'tick';
      t.style.left = (s.start / totalTime) * 100 + '%';
      frag.appendChild(t);
    });
    chapters.forEach(function (c, ci) {
      if (ci === 0) return;
      var t = document.createElement('i');
      t.className = 'tick tick-chapter';
      t.style.left = (c.start / totalTime) * 100 + '%';
      frag.appendChild(t);
    });
    el['seek-marks'].appendChild(frag);
    el.seek.setAttribute('aria-valuemax', String(count));
    el['t-total'].textContent = (meta.estimated ? '약 ' : '') + Core.formatTime(totalTime);
  }

  function seekFraction(e) {
    var r = el.seek.getBoundingClientRect();
    return r.width > 0 ? Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) : 0;
  }

  function showTip(f) {
    var i = Core.slideIndexAtFraction(slides, totalTime, f);
    var s = slides[i];
    var tip = el['seek-tip'];
    tip.hidden = false;
    var w = tip.offsetWidth || 176;
    var barW = el.seek.clientWidth;
    var x = Math.min(barW - w, Math.max(0, f * barW - w / 2));
    tip.style.left = x + 'px';
    var thumb = s.thumb || s.img;
    if (thumb) { el['seek-tip-img'].hidden = false; setSrc(el['seek-tip-img'], thumb); } else el['seek-tip-img'].hidden = true;
    el['seek-tip-text'].textContent = s.n + '. ' + s.title + ' · ' + Core.formatTime(s.start);
    return i;
  }

  el.seek.addEventListener('pointerdown', function (e) {
    if (e.button !== undefined && e.button !== 0) return;
    e.preventDefault();
    el.seek.focus({ preventScroll: true });
    try { el.seek.setPointerCapture(e.pointerId); } catch (err) { /* 무시 */ }
    var f = seekFraction(e);
    seekDrag = { f: f, i: showTip(f) };
    el.seek.classList.add('is-drag');
    el.seek.style.setProperty('--f', String(f));
  });
  el.seek.addEventListener('pointermove', function (e) {
    var f = seekFraction(e);
    if (seekDrag) {
      seekDrag.f = f;
      seekDrag.i = showTip(f);
      el.seek.style.setProperty('--f', String(f));
    } else if (e.pointerType === 'mouse') {
      showTip(f);
    }
  });
  function endDrag(commit) {
    if (!seekDrag) return;
    var i = seekDrag.i;
    seekDrag = null;
    el.seek.classList.remove('is-drag');
    el['seek-tip'].hidden = true;
    shownFrac = -1;
    if (commit) gotoSlide(i);
    else renderTime();
  }
  el.seek.addEventListener('pointerup', function () { endDrag(true); });
  el.seek.addEventListener('pointercancel', function () { endDrag(false); });
  el.seek.addEventListener('pointerleave', function () { if (!seekDrag) el['seek-tip'].hidden = true; });
  el.seek.addEventListener('blur', function () { if (!seekDrag) el['seek-tip'].hidden = true; });

  /* ------------------------------------------------------------------ 패널·대화상자 */

  var dockMQ = window.matchMedia('(min-width: 1180px) and (min-height: 620px)');
  var panelOpen = false;

  function panelVisible() {
    return el.room.dataset.panel === 'open';
  }

  function applyDock() {
    var docked = dockMQ.matches;
    el.room.dataset.dock = docked ? 'docked' : 'drawer';
    panelOpen = docked ? !settings.dockCollapsed : false;
    syncPanel();
  }

  function syncPanel() {
    el.room.dataset.panel = panelOpen ? 'open' : 'closed';
    el['btn-panel'].setAttribute('aria-expanded', String(panelOpen));
    el['btn-panel'].setAttribute('aria-label', panelOpen ? '대본·목차 패널 닫기' : '대본·목차 패널 열기');
    var drawer = el.room.dataset.dock === 'drawer';
    el['panel-scrim'].hidden = !(drawer && panelOpen);
    el.panel.toggleAttribute('inert', drawer && !panelOpen);
    // 드로어가 열려 있으면 뒤쪽(스크림에 가려진) 컨트롤로 Tab 이 빠져나가지 않도록 막습니다.
    var modal = drawer && panelOpen;
    document.querySelectorAll('.skip-link, .top, .tray, .board-frame').forEach(function (n) { n.toggleAttribute('inert', modal); });
    if (modal && !el.panel.contains(document.activeElement)) {
      var tab = document.querySelector('.tab[aria-selected="true"]') || el['panel-close'];
      if (tab) tab.focus({ preventScroll: true });
    }
    if (panelOpen) { shownSentence = -2; renderTime(); }
  }

  function openPanel(tab, focus) {
    panelOpen = true;
    if (el.room.dataset.dock === 'docked') { settings.dockCollapsed = false; saveSettings(); }
    if (tab) showTab(tab, false);
    syncPanel();
    if (focus) {
      var t = document.querySelector('.tab[aria-selected="true"]');
      if (t) t.focus({ preventScroll: true });
    }
  }

  function closePanel() {
    var inside = el.panel.contains(document.activeElement);
    panelOpen = false;
    if (el.room.dataset.dock === 'docked') { settings.dockCollapsed = true; saveSettings(); }
    syncPanel();
    if (inside) el['btn-panel'].focus({ preventScroll: true });
  }

  function togglePanel() {
    if (panelOpen) closePanel();
    else openPanel(null, true);
  }

  function showTab(name, focus) {
    settings.tab = name;
    Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (t) {
      var on = t.dataset.tab === name;
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      if (on && focus) t.focus();
    });
    ['script', 'chapters', 'settings'].forEach(function (n) { $('pane-' + n).hidden = n !== name; });
    if (name === 'script') { shownSentence = -2; renderTime(); }
    saveSettings();
  }

  Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (t) {
    t.addEventListener('click', function () { showTab(t.dataset.tab, false); });
    t.addEventListener('keydown', function (e) {
      var order = ['script', 'chapters', 'settings'];
      var i = order.indexOf(t.dataset.tab);
      var next = e.key === 'ArrowRight' ? (i + 1) % 3 : e.key === 'ArrowLeft' ? (i + 2) % 3 : e.key === 'Home' ? 0 : e.key === 'End' ? 2 : -1;
      if (next < 0) return;
      e.preventDefault();
      showTab(order[next], true);
    });
  });

  el['btn-panel'].addEventListener('click', togglePanel);
  el['panel-close'].addEventListener('click', closePanel);
  el['panel-scrim'].addEventListener('click', closePanel);
  el['btn-materials'].addEventListener('click', function () { openPanel('settings', true); });
  if (dockMQ.addEventListener) dockMQ.addEventListener('change', applyDock);
  else dockMQ.addListener(applyDock);

  function openDialog(d) {
    if (d.open) return;
    if (typeof d.showModal === 'function') d.showModal();
    else d.setAttribute('open', '');
  }
  function closeDialog(d) {
    if (typeof d.close === 'function') d.close();
    else d.removeAttribute('open');
  }
  function anyDialogOpen() {
    return el['grid-dialog'].open || el['help-dialog'].open;
  }

  var gridBuilt = false;
  function buildGrid() {
    var body = el['grid-body'];
    body.textContent = '';
    chapters.forEach(function (c) {
      var h = document.createElement('h3');
      h.className = 'grid-chap';
      h.textContent = c.title + ' · 슬라이드 ' + (c.from === c.to ? c.from : c.from + '–' + c.to);
      var ul = document.createElement('ul');
      ul.className = 'thumbs';
      for (var i = c.first; i <= c.last; i++) {
        var s = slides[i];
        var li = document.createElement('li');
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'thumb';
        b.dataset.i = String(i);
        b.setAttribute('aria-label', s.n + '번 슬라이드 ' + s.title);
        var box = document.createElement('span');
        box.className = 'thumb-img';
        var url = s.thumb || s.img;
        if (url) {
          var im = document.createElement('img');
          im.loading = 'lazy';
          im.decoding = 'async';
          im.alt = '';
          im.src = url;
          box.appendChild(im);
        }
        var num = document.createElement('span');
        num.className = 'thumb-n';
        num.textContent = String(s.n);
        box.appendChild(num);
        var tt = document.createElement('span');
        tt.className = 'thumb-t';
        tt.textContent = s.title;
        b.appendChild(box);
        b.appendChild(tt);
        li.appendChild(b);
        ul.appendChild(li);
      }
      body.appendChild(h);
      body.appendChild(ul);
    });
    gridBuilt = true;
  }

  function openGrid() {
    if (!gridBuilt) buildGrid();
    Array.prototype.forEach.call(el['grid-body'].querySelectorAll('.thumb'), function (b) {
      var on = Number(b.dataset.i) === st.index;
      b.classList.toggle('is-now', on);
      if (on) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current');
    });
    openDialog(el['grid-dialog']);
    var cur = el['grid-body'].querySelector('.thumb.is-now');
    if (cur) { cur.focus({ preventScroll: true }); cur.scrollIntoView({ block: 'center' }); }
  }

  el['btn-grid'].addEventListener('click', openGrid);
  el['grid-close'].addEventListener('click', function () { closeDialog(el['grid-dialog']); });
  el['help-close'].addEventListener('click', function () { closeDialog(el['help-dialog']); });
  el['btn-help'].addEventListener('click', function () { openDialog(el['help-dialog']); });
  [el['grid-dialog'], el['help-dialog']].forEach(function (d) {
    d.addEventListener('click', function (e) { if (e.target === d) closeDialog(d); });
  });

  el['grid-body'].addEventListener('click', function (e) {
    var b = e.target.closest('.thumb');
    if (!b) return;
    closeDialog(el['grid-dialog']);
    gotoSlide(Number(b.dataset.i));
    el['btn-play'].focus({ preventScroll: true });
  });
  el['grid-body'].addEventListener('keydown', function (e) {
    var b = e.target.closest && e.target.closest('.thumb');
    if (!b) return;
    var all = Array.prototype.slice.call(el['grid-body'].querySelectorAll('.thumb'));
    var i = all.indexOf(b);
    var perRow = Math.max(1, Math.round(el['grid-body'].querySelector('.thumbs').clientWidth / (b.offsetWidth + 12)));
    var j = -1;
    if (e.key === 'ArrowRight') j = i + 1;
    else if (e.key === 'ArrowLeft') j = i - 1;
    else if (e.key === 'ArrowDown') j = i + perRow;
    else if (e.key === 'ArrowUp') j = i - perRow;
    else if (e.key === 'Home') j = 0;
    else if (e.key === 'End') j = all.length - 1;
    if (j < 0) return;
    e.preventDefault();
    j = Math.min(all.length - 1, Math.max(0, j));
    all[j].focus();
  });

  /* ------------------------------------------------------------------ 전체 화면 */

  var fsEnabled = !!(document.fullscreenEnabled || document.webkitFullscreenEnabled);
  function isFull() { return !!(document.fullscreenElement || document.webkitFullscreenElement); }
  function toggleFull() {
    if (!fsEnabled) return;
    var root = document.documentElement;
    try {
      var res = isFull()
        ? (document.exitFullscreen || document.webkitExitFullscreen).call(document)
        : (root.requestFullscreen || root.webkitRequestFullscreen).call(root);
      if (res && typeof res.catch === 'function') res.catch(function () { /* refused (iOS, iframes): not an error */ });
    } catch (e) { /* 무시 */ }
  }
  if (!fsEnabled) el['btn-full'].hidden = true;
  function onFull() {
    var on = isFull();
    el['full-use'].setAttribute('href', on ? '#i-unfull' : '#i-full');
    el['btn-full'].setAttribute('aria-pressed', String(on));
    el['btn-full'].setAttribute('aria-label', on ? '전체 화면 끝내기 (F)' : '전체 화면 (F)');
  }
  document.addEventListener('fullscreenchange', onFull);
  document.addEventListener('webkitfullscreenchange', onFull);
  el['btn-full'].addEventListener('click', toggleFull);

  /* ------------------------------------------------------------------ 키보드 */

  var KEY_BY_CODE = { KeyK: 'k', KeyJ: 'j', KeyL: 'l', KeyM: 'm', KeyC: 'c', KeyA: 'a', KeyG: 'g', KeyF: 'f', KeyP: 'p', BracketLeft: '[', BracketRight: ']' };

  document.addEventListener('keydown', function (e) {
    if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target;
    var tag = t && t.tagName;
    var isRange = tag === 'INPUT' && t.type === 'range';
    if ((tag === 'INPUT' && !isRange) || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
    var role = t && t.getAttribute ? t.getAttribute('role') : null;
    var key = e.key;
    if (e.code === 'Slash' && e.shiftKey) key = '?';
    else if (/^[a-z[\]?]$/i.test(key)) key = key.toLowerCase();
    else if (KEY_BY_CODE[e.code]) key = KEY_BY_CODE[e.code]; // 한글 자판 등에서는 물리 키 위치로 인식

    if (key === 'Escape') {
      if (!anyDialogOpen() && el.room.dataset.dock === 'drawer' && panelOpen) { e.preventDefault(); closePanel(); }
      return;
    }
    if (anyDialogOpen()) {
      if (key === 'g' && el['grid-dialog'].open) { e.preventDefault(); closeDialog(el['grid-dialog']); }
      else if (key === '?' && el['help-dialog'].open) { e.preventDefault(); closeDialog(el['help-dialog']); }
      return;
    }
    var nativeActivate = tag === 'BUTTON' || tag === 'A' || role === 'tab' || isRange;
    var arrowOwner = isRange || role === 'tab';

    switch (key) {
      case ' ':
        if (nativeActivate) return;
        e.preventDefault();
        togglePlay();
        break;
      case 'k': e.preventDefault(); togglePlay(); break;
      case 'ArrowLeft':
      case 'j':
        if (arrowOwner && key === 'ArrowLeft') return;
        e.preventDefault();
        if (st.index > 0) gotoSlide(st.index - 1);
        break;
      case 'ArrowRight':
      case 'l':
        if (arrowOwner && key === 'ArrowRight') return;
        e.preventDefault();
        if (st.index < lastSlide) gotoSlide(st.index + 1);
        break;
      case 'Home':
        if (arrowOwner) return;
        e.preventDefault();
        gotoSlide(0);
        break;
      case 'End':
        if (arrowOwner) return;
        e.preventDefault();
        gotoSlide(lastSlide);
        break;
      case '[': e.preventDefault(); setSpeed(Core.stepSpeed(st.speed, -1)); break;
      case ']': e.preventDefault(); setSpeed(Core.stepSpeed(st.speed, 1)); break;
      case 'm': e.preventDefault(); setMuted(!settings.muted); break;
      case 'c': e.preventDefault(); setCaptions(!settings.captions); break;
      case 'a': e.preventDefault(); setAuto(!st.auto); break;
      case 'g': e.preventDefault(); openGrid(); break;
      case 'f': e.preventDefault(); toggleFull(); break;
      case 'p': e.preventDefault(); togglePanel(); break;
      case '?': e.preventDefault(); openDialog(el['help-dialog']); break;
      default: break;
    }
  });

  /* ------------------------------------------------------------------ 미디어 세션 */

  function updateMediaSession() {
    if (!('mediaSession' in navigator) || typeof window.MediaMetadata !== 'function') return;
    try {
      var s = slides[st.index];
      navigator.mediaSession.metadata = new window.MediaMetadata({ title: s.n + '. ' + s.title, artist: meta.credit || '', album: meta.title || '' });
    } catch (e) { /* 무시 */ }
  }
  if ('mediaSession' in navigator) {
    var actions = {
      play: function () { if (!isRunning()) dispatch({ type: 'play' }); },
      pause: function () { if (isRunning()) dispatch({ type: 'pause' }); },
      previoustrack: function () { if (st.index > 0) gotoSlide(st.index - 1); },
      nexttrack: function () { if (st.index < lastSlide) gotoSlide(st.index + 1); }
    };
    Object.keys(actions).forEach(function (a) {
      try { navigator.mediaSession.setActionHandler(a, actions[a]); } catch (e) { /* 지원하지 않는 동작 */ }
    });
  }

  /* ------------------------------------------------------------------ 시작 */

  function buildStatic() {
    el['lecture-title'].textContent = meta.title || '';
    el['lecture-sub'].textContent = meta.subtitle || '';
    el['veil-credit'].textContent = (meta.credit || '') ? meta.credit + ' 제작' : '';
    el['about-credit'].textContent = meta.credit ? '제작: ' + meta.credit : '';
    el['about-estimate'].hidden = !meta.estimated;
    var downloads = meta.downloads || [];
    downloads.forEach(function (d) {
      var li = document.createElement('li');
      var a = document.createElement('a');
      a.className = 'dl';
      a.href = d.href;
      a.setAttribute('download', '');
      a.innerHTML = '<svg class="ico" aria-hidden="true"><use href="#i-download"/></svg><span><span class="dl-name"></span><small>PPTX 파일</small></span>';
      a.querySelector('.dl-name').textContent = d.label;
      a.setAttribute('aria-label', d.label + ' 내려받기 (PPTX)');
      li.appendChild(a);
      el['download-list'].appendChild(li);
      var l = document.createElement('a');
      l.className = 'btn-ghost';
      l.href = d.href;
      l.setAttribute('download', '');
      l.innerHTML = '<svg class="ico" aria-hidden="true"><use href="#i-download"/></svg><span></span>';
      l.lastChild.textContent = d.label;
      l.setAttribute('aria-label', d.label + ' 내려받기 (PPTX)');
      el['veil-links'].appendChild(l);
    });
  }

  buildStatic();
  buildSeekMarks();
  applyVolume();
  audio.defaultPlaybackRate = st.speed;
  audio.playbackRate = st.speed;
  showTab(settings.tab, false);
  applyDock();
  onFull();
  render(null);
  preloadAround(st.index);
  loadClip({ index: st.index, token: st.token, autoplay: false });

  if (window.ResizeObserver) {
    var raf = 0;
    new ResizeObserver(function () {
      if (raf) return;
      raf = requestAnimationFrame(function () { raf = 0; fitTitle(); fitCaption(); });
    }).observe(board);
  }
  window.addEventListener('pagehide', saveSettings);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { fitTitle(); });

  /* ------------------------------------------------------------------ 시험용 훅 */

  window.__lecture = {
    ready: true,
    data: DATA,
    state: function () {
      var tm = timing(st.index);
      return {
        index: st.index,
        n: slides[st.index].n,
        status: st.status,
        playing: isRunning(),
        time: st.time,
        globalTime: globalTime(),
        speed: st.speed,
        auto: st.auto,
        captions: settings.captions,
        muted: settings.muted,
        volume: settings.volume,
        fallback: st.fallback,
        notice: st.notice,
        token: st.token,
        sentence: Core.sentenceIndexAt(tm.sentences, st.time),
        sentences: tm.sentences.length,
        veil: !el.veil.hidden,
        panel: el.room.dataset.panel,
        dock: el.room.dataset.dock,
        tab: settings.tab,
        failed: Object.keys(failed).length
      };
    },
    goto: function (n, opts) { gotoSlide(n - 1, opts && opts.play != null ? !!opts.play : undefined); },
    play: function () { if (!isRunning()) dispatch({ type: 'play' }); },
    pause: function () { if (isRunning()) dispatch({ type: 'pause' }); },
    setSpeed: function (v) { dispatch({ type: 'set-speed', v: Math.min(Core.MAX_SPEED, Math.max(0.25, Number(v) || 1)) }); },
    seek: function (t) { dispatch({ type: 'seek', t: t, duration: !st.fallback && isFinite(audio.duration) ? audio.duration : timing(st.index).duration }); },
    dispatch: dispatch
  };
})();
