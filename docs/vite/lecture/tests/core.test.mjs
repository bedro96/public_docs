import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import Core from '../core.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');

/* ------------------------------------------------------------------ 대본 표기·문장 */

test('parseMarkup: 자막은 표시, 음성은 발음, 공백은 정리', () => {
  const r = Core.parseMarkup('이제 {Next.js 16|넥스트 제이에스 십육}이 기본입니다.\n  좋습니다. ');
  assert.equal(r.display, '이제 Next.js 16이 기본입니다. 좋습니다.');
  assert.equal(r.speak, '이제 넥스트 제이에스 십육이 기본입니다. 좋습니다.');
  assert.equal(r.balanced, true);
});

test('parseMarkup: 괄호가 맞지 않으면 balanced=false', () => {
  assert.equal(Core.parseMarkup('{HMR|에이치엠알').balanced, false);
  assert.equal(Core.parseMarkup('끝}').balanced, false);
  assert.equal(Core.parseMarkup('a | b').balanced, false);
});

test('splitSentences: 표기 묶음 안의 마침표와 소수점은 자르지 않는다', () => {
  const out = Core.splitSentences('버전은 {8.4.4|팔 점 사 점 사}입니다. 그리고 {a. b|에이 비} 입니다! 맞나요? 네.');
  assert.deepEqual(out, ['버전은 {8.4.4|팔 점 사 점 사}입니다.', '그리고 {a. b|에이 비} 입니다!', '맞나요?', '네.']);
  assert.deepEqual(Core.splitSentences('3.14는 파이입니다.'), ['3.14는 파이입니다.']);
  assert.deepEqual(Core.splitSentences('   '), []);
});

test('실제 대본: tools/lecture_common.py 와 문장·표시·발음·해시가 같다', (t) => {
  const py = path.join(ROOT, 'tools', 'lecture_common.py');
  if (!fs.existsSync(py) || !fs.existsSync(path.join(ROOT, 'content', 'script'))) return t.skip('tools 또는 대본이 없습니다');
  const code = [
    'import json,sys',
    `sys.path.insert(0, ${JSON.stringify(path.join(ROOT, 'tools'))})`,
    'import lecture_common as lc',
    'out=[]',
    `import glob`,
    `for f in sorted(glob.glob(${JSON.stringify(path.join(ROOT, 'content', 'script', 'part*.json'))})):`,
    '    for it in json.load(open(f,encoding="utf-8"))["slides"]:',
    '        s=lc.build_slide(it["n"], it["text"])',
    '        out.append({"n":it["n"],"text":it["text"],"speak":s.speak,"hash":s.hash,"sentences":[{"raw":x.raw,"display":x.display,"hash":x.hash} for x in s.sentences]})',
    'print(json.dumps(out,ensure_ascii=False))'
  ].join('\n');
  const r = spawnSync('python3', ['-c', code], { encoding: 'utf8', env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } });
  if (r.status !== 0) return t.skip('python3 로 tools 를 불러오지 못했습니다: ' + String(r.stderr).split('\n').filter(Boolean).pop());
  const rows = JSON.parse(r.stdout);
  assert.ok(rows.length > 0);
  for (const row of rows) {
    const p = Core.parseMarkup(row.text);
    assert.equal(p.speak, row.speak, `슬라이드 ${row.n} speak`);
    assert.equal(sha1Voice(p.speak), row.hash, `슬라이드 ${row.n} hash`);
    const js = Core.splitSentences(row.text);
    assert.deepEqual(js, row.sentences.map((x) => x.raw), `슬라이드 ${row.n} 문장 나누기`);
    js.forEach((raw, i) => {
      const sp = Core.parseMarkup(raw);
      assert.equal(sp.display, row.sentences[i].display, `슬라이드 ${row.n}-${i} display`);
      assert.equal(sha1Voice(sp.speak), row.sentences[i].hash, `슬라이드 ${row.n}-${i} hash`);
    });
  }
});

function sha1Voice(speak) {
  return crypto.createHash('sha1').update('ko-KR-Haena:MAI-Voice-2' + speak, 'utf8').digest('hex');
}

/* ------------------------------------------------------------------ 시간 */

test('estimateDuration: 글자 수 ÷ 6.8초, 최소 1초', () => {
  assert.equal(Core.estimateDuration(68), 10);
  assert.equal(Core.estimateDuration(0), 1);
  assert.equal(Core.estimateDuration(NaN), 1);
  assert.equal(Core.estimateDuration(100), 14.71);
});

test('distributeSentences: 길이에 비례, 끝은 전체 길이에 딱 맞음, 틈 없음', () => {
  const d = Core.distributeSentences(['가나다라', '가나', '가나다라마바'], 12, [4, 2, 6]);
  assert.deepEqual(d.map((s) => [s.start, s.end]), [[0, 4], [4, 6], [6, 12]]);
  assert.equal(d.at(-1).end, 12);
  for (let i = 1; i < d.length; i++) assert.equal(d[i].start, d[i - 1].end);
  assert.deepEqual(Core.distributeSentences([], 5), []);
});

test('scaleSentences: 새 길이에 맞게 비례 조정, 길이가 잘못되면 복사만', () => {
  const s = [{ i: 0, start: 0, end: 2, text: 'a' }, { i: 1, start: 2, end: 4, text: 'b' }];
  const out = Core.scaleSentences(s, 4, 8);
  assert.deepEqual(out.map((x) => [x.start, x.end]), [[0, 4], [4, 8]]);
  assert.deepEqual(Core.scaleSentences(s, 0, 8), s);
  assert.notEqual(Core.scaleSentences(s, 0, 8)[0], s[0]);
});

test('sentenceIndexAt: 시작 전 0, 틈에서는 직전 문장 유지, 끝난 뒤 마지막', () => {
  const s = [{ start: 0.15, end: 2 }, { start: 2.3, end: 4 }, { start: 4.3, end: 6 }];
  assert.equal(Core.sentenceIndexAt(s, 0), 0);
  assert.equal(Core.sentenceIndexAt(s, 1.9), 0);
  assert.equal(Core.sentenceIndexAt(s, 2.1), 0, '문장 사이 틈');
  assert.equal(Core.sentenceIndexAt(s, 2.3), 1);
  assert.equal(Core.sentenceIndexAt(s, 5.9), 2);
  assert.equal(Core.sentenceIndexAt(s, 99), 2);
  assert.equal(Core.sentenceIndexAt([], 3), -1);
  assert.equal(Core.sentenceProgress(s, 1, 3.15), 0.5);
  assert.equal(Core.sentenceProgress(s, 1, 99), 1);
  assert.equal(Core.sentenceProgress(s, 9, 1), 0);
});

test('formatTime / spokenTime', () => {
  assert.equal(Core.formatTime(0), '0:00');
  assert.equal(Core.formatTime(65.9), '1:05');
  assert.equal(Core.formatTime(3725), '1:02:05');
  assert.equal(Core.formatTime(-4), '0:00');
  assert.equal(Core.spokenTime(332), '5분 32초');
  assert.equal(Core.spokenTime(3600), '1시간');
  assert.equal(Core.spokenTime(0), '0초');
});

/* ------------------------------------------------------------------ 딥링크·타임라인 */

test('parseHash / initialIndex: 딥링크 > 저장된 위치 > 처음', () => {
  assert.equal(Core.parseHash('#s=23', 89), 22);
  assert.equal(Core.parseHash('#foo=1&s=89', 89), 88);
  assert.equal(Core.parseHash('#s=90', 89), null);
  assert.equal(Core.parseHash('#s=0', 89), null);
  assert.equal(Core.parseHash('#s=abc', 89), null);
  assert.equal(Core.parseHash('', 89), null);
  assert.equal(Core.makeHash(22), '#s=23');
  assert.deepEqual(Core.initialIndex('#s=5', 30, 89), { index: 4, source: 'hash' });
  assert.deepEqual(Core.initialIndex('', 30, 89), { index: 30, source: 'saved' });
  assert.deepEqual(Core.initialIndex('', 500, 89), { index: 0, source: 'default' });
  assert.deepEqual(Core.initialIndex('#nope', null, 89), { index: 0, source: 'default' });
});

test('slideIndexAtTime / slideIndexAtFraction', () => {
  const slides = [{ start: 0 }, { start: 10 }, { start: 25 }, { start: 40 }];
  assert.equal(Core.slideIndexAtTime(slides, 0), 0);
  assert.equal(Core.slideIndexAtTime(slides, 9.99), 0);
  assert.equal(Core.slideIndexAtTime(slides, 10), 1);
  assert.equal(Core.slideIndexAtTime(slides, 999), 3);
  assert.equal(Core.slideIndexAtFraction(slides, 50, 0.5), 2);
  assert.equal(Core.slideIndexAtFraction(slides, 50, 2), 3);
  assert.equal(Core.slideIndexAtFraction(slides, 50, -1), 0);
  assert.equal(Core.slideIndexAtTime([], 3), -1);
});

/* ------------------------------------------------------------------ 속도·설정 */

test('속도: 0.75~2 단계, 끝에서 멈춤, 순환', () => {
  assert.deepEqual(Core.SPEEDS, [0.75, 1, 1.25, 1.5, 1.75, 2]);
  assert.equal(Core.snapSpeed(1.4), 1.5);
  assert.equal(Core.snapSpeed(9), 2);
  assert.equal(Core.snapSpeed('x'), 1);
  assert.equal(Core.stepSpeed(2, 1), 2);
  assert.equal(Core.stepSpeed(0.75, -1), 0.75);
  assert.equal(Core.stepSpeed(1, 1), 1.25);
  assert.equal(Core.cycleSpeed(2), 0.75);
  assert.equal(Core.cycleSpeed(1), 1.25);
});

test('sanitizeSettings: 믿지 않고 항목별로 고친다', () => {
  assert.deepEqual(Core.sanitizeSettings(null, 89), Core.DEFAULT_SETTINGS);
  const s = Core.sanitizeSettings({ speed: 1.6, volume: 7, muted: 'yes', captions: false, auto: false, last: 200, tab: 'x', dockCollapsed: true }, 89);
  assert.equal(s.speed, 1.5);
  assert.equal(s.volume, 1);
  assert.equal(s.muted, false);
  assert.equal(s.captions, false);
  assert.equal(s.auto, false);
  assert.equal(s.last, 0);
  assert.equal(s.tab, 'script');
  assert.equal(s.dockCollapsed, true);
  assert.equal(Core.sanitizeSettings({ last: 12 }, 89).last, 12);
});

/* ------------------------------------------------------------------ 재생 상태 기계 */

const CTX = { count: 5, hasAudio: () => true, fallbackDuration: () => 10, gapMs: 900 };

function run(state, events, ctx = CTX) {
  let s = state;
  const all = [];
  for (const ev of events) {
    const r = Core.reduce(s, ev, ctx);
    s = r.state;
    all.push(...r.effects);
  }
  return { s, fx: all };
}
const types = (fx) => fx.map((f) => f.type);

test('start: 첫 재생은 loading 이고 clip 을 불러와 자동 재생, 다음 슬라이드를 미리 받는다', () => {
  const { s, fx } = run(Core.createState(), [{ type: 'start' }]);
  assert.equal(s.status, 'loading');
  assert.equal(s.token, 1);
  assert.deepEqual(fx.find((f) => f.type === 'loadClip'), { type: 'loadClip', index: 0, token: 1, autoplay: true });
  assert.deepEqual(fx.find((f) => f.type === 'preload'), { type: 'preload', index: 1 });
  assert.ok(types(fx).includes('persist'));
  const playing = run(s, [{ type: 'media-playing', token: 1 }]).s;
  assert.equal(playing.status, 'playing');
});

test('goto: 재생 중이면 계속 재생, 멈춰 있으면 멈춘 채 이동, 시작 전이면 idle', () => {
  const playing = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }]).s;
  const a = run(playing, [{ type: 'goto', index: 3 }]).s;
  assert.equal(a.index, 3);
  assert.equal(a.status, 'loading');
  assert.equal(a.token, 2);
  const paused = run(playing, [{ type: 'pause' }, { type: 'goto', index: 2 }]).s;
  assert.equal(paused.status, 'paused');
  assert.equal(paused.index, 2);
  const idle = run(Core.createState(), [{ type: 'goto', index: 4 }]).s;
  assert.equal(idle.status, 'idle');
  assert.equal(idle.index, 4);
  const edge = run(Core.createState(), [{ type: 'goto', index: 99 }]).s;
  assert.equal(edge.index, 4);
});

test('pause / play: 일시정지와 이어서 재생', () => {
  let { s } = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-time', token: 1, t: 3.2 }]);
  const r = run(s, [{ type: 'pause' }]);
  assert.equal(r.s.status, 'paused');
  assert.equal(r.s.time, 3.2);
  assert.ok(types(r.fx).includes('pauseMedia'));
  const r2 = run(r.s, [{ type: 'play' }]);
  assert.equal(r2.s.status, 'loading');
  assert.ok(types(r2.fx).includes('playMedia'));
  assert.equal(r2.s.index, 0, '같은 슬라이드에서 이어 재생');
});

test('늦게 도착한 이전 슬라이드 이벤트(token 불일치)는 버린다', () => {
  const base = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'goto', index: 1 }, { type: 'media-playing', token: 2 }]).s;
  assert.equal(base.token, 2);
  for (const ev of [
    { type: 'media-ended', token: 1 },
    { type: 'media-error', token: 1 },
    { type: 'media-time', token: 1, t: 77 },
    { type: 'media-waiting', token: 1 },
    { type: 'media-playing', token: 1 },
    { type: 'gap-elapsed', token: 1 },
    { type: 'play-rejected', token: 1 }
  ]) {
    const r = Core.reduce(base, ev, CTX);
    assert.deepEqual(r.state, base, ev.type + ' 무시');
    assert.deepEqual(r.effects, []);
  }
});

test('클립이 끝나면 gap 0.9초 뒤 다음 슬라이드로, gap 이벤트가 두 번 와도 한 번만 넘어간다', () => {
  const playing = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }]).s;
  const r = run(playing, [{ type: 'media-ended', token: 1, t: 8 }]);
  assert.equal(r.s.status, 'gap');
  assert.deepEqual(r.fx.find((f) => f.type === 'startGap'), { type: 'startGap', ms: 900, token: 1 });
  const next = run(r.s, [{ type: 'gap-elapsed', token: 1 }]);
  assert.equal(next.s.index, 1);
  assert.equal(next.s.status, 'loading');
  assert.equal(next.s.token, 2);
  const dup = Core.reduce(next.s, { type: 'gap-elapsed', token: 1 }, CTX);
  assert.equal(dup.state.index, 1);
  assert.equal(dup.state.token, 2);
});

test('gap 중 일시정지하면 넘어가지 않고, 재생을 누르면 다음 슬라이드로 간다', () => {
  const gap = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-ended', token: 1 }]).s;
  const p = run(gap, [{ type: 'pause' }]);
  assert.equal(p.s.status, 'paused');
  assert.equal(p.s.pendingAdvance, true);
  assert.ok(types(p.fx).includes('clearGap'));
  assert.equal(Core.reduce(p.s, { type: 'gap-elapsed', token: 1 }, CTX).state.index, 0, '정지 후 늦은 gap 은 무시');
  const r = run(p.s, [{ type: 'play' }]);
  assert.equal(r.s.index, 1);
  assert.equal(r.s.status, 'loading');
});

test('마지막 슬라이드가 끝나면 finished, 재생은 처음부터', () => {
  const last = run(Core.createState({ index: 4 }), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-ended', token: 1 }]);
  assert.equal(last.s.status, 'finished');
  assert.ok(types(last.fx).includes('pauseMedia'));
  assert.ok(!types(last.fx).includes('startGap'));
  const again = run(last.s, [{ type: 'play' }]).s;
  assert.equal(again.index, 0);
  assert.equal(again.status, 'loading');
});

test('자동 넘김을 끄면 끝에서 멈추고, 재생을 누르면 다음 슬라이드로 이어간다', () => {
  const off = run(Core.createState({ auto: false }), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-ended', token: 1 }]).s;
  assert.equal(off.status, 'paused');
  assert.equal(off.clipEnded, true);
  assert.equal(run(off, [{ type: 'play' }]).s.index, 1);
  assert.equal(run(off, [{ type: 'start', index: 0 }]).s.index, 0, '다시 듣기');
});

test('set-auto: gap 중에 끄면 그 자리에서 멈춘다', () => {
  const gap = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-ended', token: 1 }]).s;
  const r = run(gap, [{ type: 'set-auto', on: false }]);
  assert.equal(r.s.auto, false);
  assert.equal(r.s.status, 'paused');
  assert.ok(types(r.fx).includes('clearGap'));
});

test('음성 없는 슬라이드와 media-error: 읽기 시간 타이머(fallback)로 진행하고 알린다', () => {
  const noAudio = { ...CTX, hasAudio: (i) => i !== 1 };
  const at1 = run(Core.createState({ index: 1 }), [{ type: 'start' }], noAudio);
  assert.equal(at1.s.fallback, true);
  assert.equal(at1.s.status, 'playing');
  assert.equal(at1.s.notice, 'no-audio');
  assert.equal(at1.fx.find((f) => f.type === 'loadClip').autoplay, false);

  const playing = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }]).s;
  const failed = run(playing, [{ type: 'media-error', token: 1 }]);
  assert.equal(failed.s.fallback, true);
  assert.equal(failed.s.notice, 'clip-failed');
  assert.equal(failed.s.status, 'playing');
  assert.ok(types(failed.fx).includes('stopMedia'));
  const afterTick = run(failed.s, [{ type: 'tick', dt: 4 }]);
  assert.equal(afterTick.s.time, 4);
  assert.equal(afterTick.s.status, 'playing');
  const done = run(afterTick.s, [{ type: 'tick', dt: 7 }]);
  assert.equal(done.s.status, 'gap');
  assert.equal(done.s.time, 10);
  const sped = run(failed.s, [{ type: 'set-speed', v: 2 }, { type: 'tick', dt: 3 }]);
  assert.equal(sped.s.time, 6, '속도 배율이 타이머에도 적용된다');
  assert.equal(Core.reduce(playing, { type: 'tick', dt: 5 }, CTX).state.time, 0, '오디오 모드에서는 tick 을 쓰지 않는다');
});

test('autoplay 거부(play-rejected): 멈추고 안내를 띄우며 다시 누르면 알림이 사라진다', () => {
  const loading = run(Core.createState(), [{ type: 'start' }]).s;
  const rej = run(loading, [{ type: 'play-rejected', token: 1 }]).s;
  assert.equal(rej.status, 'paused');
  assert.equal(rej.notice, 'autoplay-blocked');
  const again = run(rej, [{ type: 'play' }]).s;
  assert.equal(again.notice, null);
});

test('seek: 시간을 범위로 고정하고, 끝난 슬라이드를 되감으면 멈춘 채 둔다', () => {
  const playing = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }]).s;
  const a = run(playing, [{ type: 'seek', t: 99, duration: 12 }]);
  assert.equal(a.s.time, 12);
  assert.deepEqual(a.fx.find((f) => f.type === 'seekMedia'), { type: 'seekMedia', t: 12 });
  assert.equal(run(playing, [{ type: 'seek', t: -5, duration: 12 }]).s.time, 0);
  assert.equal(run(playing, [{ type: 'seek', t: 'x', duration: 12 }]).s.time, 0);
  const ended = run(Core.createState(), [{ type: 'start' }, { type: 'media-playing', token: 1 }, { type: 'media-ended', token: 1, t: 12 }]).s;
  assert.equal(ended.status, 'gap');
  const rewound = run(ended, [{ type: 'seek', t: 2, duration: 12 }]);
  assert.equal(rewound.s.status, 'paused');
  assert.equal(rewound.s.clipEnded, false);
  assert.ok(types(rewound.fx).includes('clearGap'));
});

test('set-speed: 0.25~16 으로 고정(시험용 상한)하고 setRate 효과를 낸다', () => {
  const r = run(Core.createState(), [{ type: 'set-speed', v: 99 }]);
  assert.equal(r.s.speed, Core.MAX_SPEED);
  assert.deepEqual(r.fx, [{ type: 'setRate', v: 16 }]);
  assert.equal(run(Core.createState(), [{ type: 'set-speed', v: 0 }]).s.speed, 0.25);
  assert.equal(Core.reduce(Core.createState(), { type: 'set-speed', v: NaN }, CTX).state.speed, 1);
});

test('reduce 는 입력 상태를 바꾸지 않는다(순수)', () => {
  const s0 = Core.createState();
  const frozen = Object.freeze({ ...s0 });
  assert.doesNotThrow(() => Core.reduce(frozen, { type: 'start' }, CTX));
  assert.deepEqual(frozen, s0);
});
