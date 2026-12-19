/* Qwen Lab handbook: theme, copy, drawer, scroll-spy, search. No libraries, no network, no inline styles (CSP). */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'qwenlab-theme';
  root.classList.add('js');

  function readTheme() {
    try { var v = localStorage.getItem(KEY); return v === 'light' || v === 'dark' ? v : null; } catch (e) { return null; }
  }
  function systemDark() { return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches); }
  // Runs in <head> before first paint, so there is no light flash for dark-theme readers.
  root.setAttribute('data-theme', readTheme() || (systemDark() ? 'dark' : 'light'));

  function ready(fn) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn); else fn();
  }

  ready(function () {
    var $ = function (s, c) { return (c || document).querySelector(s); };
    var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };
    var live = $('#live');
    function say(msg) {
      if (!live) return;
      live.textContent = '';
      window.setTimeout(function () { live.textContent = msg; }, 30);
    }

    /* ---------- theme ---------- */
    function syncThemeButtons() {
      var dark = root.getAttribute('data-theme') === 'dark';
      $$('[data-theme-toggle]').forEach(function (b) { b.setAttribute('aria-pressed', dark ? 'true' : 'false'); });
    }
    $$('[data-theme-toggle]').forEach(function (b) {
      b.addEventListener('click', function () {
        var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        root.setAttribute('data-theme', next);
        try { localStorage.setItem(KEY, next); } catch (e) { /* private mode: keep for this page only */ }
        syncThemeButtons();
        say(next === 'dark' ? '어두운 테마로 바꿨습니다' : '밝은 테마로 바꿨습니다');
      });
    });
    if (window.matchMedia) {
      var mqDark = window.matchMedia('(prefers-color-scheme: dark)');
      var onSys = function () { if (!readTheme()) { root.setAttribute('data-theme', mqDark.matches ? 'dark' : 'light'); syncThemeButtons(); } };
      if (mqDark.addEventListener) mqDark.addEventListener('change', onSys);
    }
    syncThemeButtons();

    /* ---------- copy ---------- */
    function legacyCopy(text) {
      return new Promise(function (resolve, reject) {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.className = 'sr';
        document.body.appendChild(ta);
        ta.select();
        var ok = false;
        try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
        document.body.removeChild(ta);
        if (ok) resolve(); else reject(new Error('copy failed'));
      });
    }
    function copyText(text) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        return navigator.clipboard.writeText(text).catch(function () { return legacyCopy(text); });
      }
      return legacyCopy(text);
    }
    function sourceOf(btn) {
      var box = btn.closest('[data-copy-root]');
      if (!box) return '';
      var lines = $$('.l', box);
      if (lines.length) return lines.map(function (l) { return l.textContent; }).join('\n');
      var pre = $('pre', box);
      return pre ? pre.textContent.replace(/\n$/, '') : '';
    }
    $$('[data-copy]').forEach(function (btn) {
      var lbl = $('.t-lbl', btn);
      var idle = lbl ? lbl.textContent : '복사';
      var timer = 0;
      btn.addEventListener('click', function () {
        var what = btn.getAttribute('data-what') || '코드';
        copyText(sourceOf(btn)).then(function () {
          btn.classList.add('done');
          if (lbl) lbl.textContent = '복사됨';
          say(what + ' 복사됨');
        }, function () {
          if (lbl) lbl.textContent = '복사 실패';
          say('복사하지 못했습니다. 코드를 직접 선택해 복사하세요');
        }).then(function () {
          window.clearTimeout(timer);
          timer = window.setTimeout(function () { btn.classList.remove('done'); if (lbl) lbl.textContent = idle; }, 1800);
        });
      });
    });
    $$('[data-wrap]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var fig = btn.closest('.code');
        var on = !fig.classList.contains('wrap');
        fig.classList.toggle('wrap', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
        say(on ? '긴 줄을 줄바꿈합니다' : '긴 줄을 가로 스크롤로 봅니다');
      });
    });

    /* ---------- scroll regions are keyboard-focusable only while they really overflow ---------- */
    var scrollers = $$('.table-wrap, .code-body, .run-body, .out-body, .diagram-scroll');
    var fitQueued = false;
    function fitScrollers() {
      fitQueued = false;
      scrollers.forEach(function (el) {
        var overflow = el.scrollWidth > el.clientWidth + 1;
        if (overflow && !el.hasAttribute('tabindex')) el.setAttribute('tabindex', '0');
        else if (!overflow && el.hasAttribute('tabindex')) el.removeAttribute('tabindex');
        var fig = el.classList.contains('diagram-scroll') ? el.parentElement : null;
        if (fig) fig.classList.toggle('can-scroll', overflow);   /* shows the "스크롤" hint under the diagram */
      });
    }
    function queueFit() { if (!fitQueued) { fitQueued = true; window.requestAnimationFrame(fitScrollers); } }
    window.addEventListener('resize', queueFit);
    $$('[data-wrap]').forEach(function (b) { b.addEventListener('click', queueFit); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(queueFit);
    window.addEventListener('load', queueFit);
    fitScrollers();

    /* ---------- drawer (mobile) ---------- */
    var side = $('#side'), menuBtn = $('#menu-btn'), main = $('#main'), toTop = $('.to-top');
    var desk = window.matchMedia ? window.matchMedia('(min-width: 64rem)') : { matches: true };
    function setDrawer(open, focusBack) {
      if (!side || !menuBtn) return;
      side.classList.toggle('open', open);
      document.body.classList.toggle('lock', open);
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      [main, toTop].forEach(function (el) { if (!el) return; if (open) el.setAttribute('inert', ''); else el.removeAttribute('inert'); });
      if (open) { var q = $('#q'); if (q) q.focus(); }
      else if (focusBack) menuBtn.focus();
    }
    if (menuBtn) menuBtn.addEventListener('click', function () { setDrawer(menuBtn.getAttribute('aria-expanded') !== 'true'); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && side && side.classList.contains('open')) { setDrawer(false, true); }
    });
    if (side) side.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#"]');
      if (a && !desk.matches) setDrawer(false);
    });
    if (desk.addEventListener) desk.addEventListener('change', function () { if (desk.matches) setDrawer(false); });

    /* ---------- scroll spy ---------- */
    var linkById = {};
    $$('.toc a[href^="#"]').forEach(function (a) { linkById[decodeURIComponent(a.getAttribute('href').slice(1))] = a; });
    var targets = [];
    $$('main [id]').forEach(function (el) {
      if (!linkById[el.id]) return;
      targets.push({ el: el, link: linkById[el.id], li: null });
    });
    targets.forEach(function (t) { t.li = t.link.closest('.toc-ch'); });
    var current = null, ticking = false;
    function topOf(t) { return t.el.getBoundingClientRect().top; }
    function spy() {
      ticking = false;
      if (!targets.length) return;
      var line = Math.min(160, window.innerHeight * 0.3), lo = 0, hi = targets.length - 1, found = -1;
      while (lo <= hi) {
        var mid = (lo + hi) >> 1;
        if (topOf(targets[mid]) <= line) { found = mid; lo = mid + 1; } else hi = mid - 1;
      }
      var t = found >= 0 ? targets[found] : null;
      if (t === current) return;
      current = t;
      $$('.toc [aria-current]').forEach(function (a) { a.removeAttribute('aria-current'); });
      $$('.toc-ch.is-active').forEach(function (li) { li.classList.remove('is-active'); });
      if (!t) return;
      t.link.setAttribute('aria-current', 'location');
      if (t.li) t.li.classList.add('is-active');
      if ((desk.matches || (side && side.classList.contains('open'))) && t.link.scrollIntoView) t.link.scrollIntoView({ block: 'nearest' });
    }
    function onScroll() {
      if (toTop) toTop.classList.toggle('show', window.scrollY > 700);
      if (!ticking) { ticking = true; window.requestAnimationFrame(spy); }
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    window.addEventListener('hashchange', onScroll);
    onScroll();

    /* ---------- search: headings + code file names ---------- */
    var q = $('#q'), results = $('#results'), toc = $('#toc'), index = null;
    function norm(s) { return String(s).normalize('NFC').toLowerCase(); }
    function buildIndex() {
      var items = [];
      $$('article.chapter').forEach(function (ch) {
        var ct = ch.getAttribute('data-title') || '';
        items.push({ kind: '장', text: ct, id: ch.id, where: '', hay: norm(ct + ' ' + (ch.getAttribute('data-sub') || '')) });
        $$('h3[id],h4[id],h5[id],h6[id]', ch).forEach(function (h) {
          items.push({ kind: '절', text: h.textContent, id: h.id, where: ct, hay: norm(h.textContent) });
        });
        $$('figure.code[data-path]', ch).forEach(function (f) {
          var p = f.getAttribute('data-path'), t = f.getAttribute('data-title') || '';
          items.push({ kind: '코드', text: p + (t ? ' · ' + t : ''), id: f.id, where: ct, hay: norm(p + ' ' + t) });
        });
      });
      $$('section.appendix h2[id], section.howto h2[id], section.chapter-cards h2[id]').forEach(function (h) {
        items.push({ kind: '부록', text: h.textContent, id: h.id, where: '', hay: norm(h.textContent) });
      });
      return items;
    }
    function search(term) {
      var parts = norm(term).split(/\s+/).filter(Boolean);
      if (!parts.length) return [];
      var hits = (index || (index = buildIndex())).filter(function (it) {
        return parts.every(function (p) { return it.hay.indexOf(p) !== -1; });
      });
      hits.sort(function (a, b) {
        var sa = a.hay.indexOf(parts[0]) === 0 ? 0 : 1, sb = b.hay.indexOf(parts[0]) === 0 ? 0 : 1;
        return sa - sb;
      });
      return hits.slice(0, 40);
    }
    function render(term) {
      if (!results || !toc) return;
      var hits = search(term);
      var active = term.trim().length > 0;
      results.hidden = !active;
      toc.hidden = active;
      while (results.firstChild) results.removeChild(results.firstChild);
      if (!active) return;
      if (!hits.length) {
        var li0 = document.createElement('li');
        li0.className = 'r-empty';
        li0.textContent = '검색 결과가 없습니다. 다른 낱말로 찾아 보세요.';
        results.appendChild(li0);
      }
      hits.forEach(function (it) {
        var li = document.createElement('li');
        var a = document.createElement('a');
        a.href = '#' + it.id;
        var k = document.createElement('span');
        k.className = 'r-kind';
        k.textContent = it.kind;
        a.appendChild(k);
        a.appendChild(document.createTextNode(it.text));
        if (it.where) {
          var w = document.createElement('span');
          w.className = 'r-where';
          w.textContent = it.where;
          a.appendChild(w);
        }
        li.appendChild(a);
        results.appendChild(li);
      });
      say(hits.length ? '검색 결과 ' + hits.length + '개' : '검색 결과 없음');
    }
    if (q) {
      q.addEventListener('input', function () { render(q.value); });
      q.addEventListener('keydown', function (e) {
        var first = results && $('a', results);
        if (e.key === 'Enter' && first) { e.preventDefault(); first.click(); }
        else if (e.key === 'ArrowDown' && first) { e.preventDefault(); first.focus(); }
        else if (e.key === 'Escape' && q.value) { e.stopPropagation(); q.value = ''; render(''); }
      });
    }
    if (results) results.addEventListener('keydown', function (e) {
      var a = e.target.closest && e.target.closest('a');
      if (!a) return;
      var links = $$('a', results), i = links.indexOf(a);
      if (e.key === 'ArrowDown' && links[i + 1]) { e.preventDefault(); links[i + 1].focus(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); (links[i - 1] || q).focus(); }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
      var tag = (document.activeElement && document.activeElement.tagName) || '';
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(tag) || (document.activeElement && document.activeElement.isContentEditable)) return;
      if (!q) return;
      e.preventDefault();
      if (!desk.matches) setDrawer(true); else q.focus();
    });
  });
})();
