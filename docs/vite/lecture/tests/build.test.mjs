import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import Core from '../core.js';
import { assemble, buildChapters, chapterLabels, clipHash, naturalSort, neededChars, parseArgs, render, VOICE, ENGINE_DIR } from '../build.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const sha1 = (s) => crypto.createHash('sha1').update(s, 'utf8').digest('hex');

/* ------------------------------------------------------------------ 가짜 입력(메모리 안) */

const OUTLINE = [
  { n: 1, title: '표지', subtitle: '', section: '' },
  { n: 2, title: '첫 장면', subtitle: '부제', section: '개요' },
  { n: 3, title: '둘째 장면', subtitle: '', section: '개요' },
  { n: 4, title: '셋째 장면', subtitle: '', section: '구조' },
  { n: 5, title: '끝', subtitle: '', section: '' }
];
const TEXTS = {
  1: '안녕하세요. 시작합니다.',
  2: '이제 {Next.js 16|넥스트 제이에스 십육}을 봅니다. 두 번째 문장입니다.',
  3: '버전은 {8.4.4|팔 점 사 점 사}입니다.',
  4: '구조를 봅니다. 하나. 둘.',
  5: '감사합니다.'
};

const WEBP = Buffer.concat([Buffer.from('RIFF'), Buffer.from([0, 1, 0, 0]), Buffer.from('WEBP'), Buffer.alloc(400)]);
const MP3 = Buffer.concat([Buffer.from([0xff, 0xfb, 0x90, 0x00]), Buffer.alloc(2000)]);

function make({ texts = TEXTS, audio = true, hashOf = null, skipClip = [] } = {}) {
  const files = new Map();
  for (const o of OUTLINE) {
    files.set(`slides/${String(o.n).padStart(2, '0')}.webp`, WEBP);
    files.set(`slides/thumbs/${String(o.n).padStart(2, '0')}.webp`, WEBP);
  }
  const slides = {};
  for (const o of OUTLINE) {
    const text = texts[o.n];
    const sents = Core.splitSentences(text);
    let cur = 0.15;
    const entries = sents.map((raw, i) => {
      const p = Core.parseMarkup(raw);
      const e = { i, start: cur, end: cur + 2, text: p.display, hash: clipHash(p.speak) };
      cur += 2.3;
      return e;
    });
    const duration = cur + 0.2;
    const sp = Core.parseMarkup(text).speak;
    if (skipClip.includes(o.n)) continue;
    slides[String(o.n)] = { file: `${String(o.n).padStart(2, '0')}.mp3`, duration, sha256: crypto.createHash('sha256').update(MP3).digest('hex'), hash: hashOf ? hashOf(o.n, sp) : clipHash(sp), sentences: entries };
    files.set(`audio/${String(o.n).padStart(2, '0')}.mp3`, MP3);
  }
  return {
    outline: OUTLINE,
    scripts: [{ name: 'part1.json', json: { slides: Object.entries(texts).map(([n, text]) => ({ n: Number(n), text })) } }],
    slidesManifest: { count: 5, width: 1920, height: 1080, files: OUTLINE.map((o) => `${String(o.n).padStart(2, '0')}.webp`) },
    audioManifest: audio ? { version: 1, voice: VOICE, total: 0, slides } : null,
    files: { sha256: (rel) => (files.has(rel) ? crypto.createHash('sha256').update(files.get(rel)).digest('hex') : null), size: (rel) => (files.has(rel) ? files.get(rel).length : null), head: (rel, n) => (files.has(rel) ? files.get(rel).subarray(0, n) : null) },
    _files: files
  };
}
const codes = (r, level) => r.problems.filter((p) => !level || p.level === level).map((p) => p.code);

/* ------------------------------------------------------------------ 데이터 조립 */

test('완전한 입력: 문제 없음, 자막은 표시 글, 시간표는 매니페스트 그대로 누적', () => {
  const r = assemble(make());
  assert.deepEqual(r.problems.filter((p) => p.level === 'error'), []);
  const d = r.data;
  assert.equal(d.meta.count, 5);
  assert.equal(d.meta.estimated, false);
  assert.equal(d.meta.credit, 'Microsoft Korea STU');
  assert.deepEqual(d.meta.downloads.map((x) => x.href), ['../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx', '../Vite_Guide_References_KO.pptx']);
  const s2 = d.slides[1];
  assert.equal(s2.audio, 'audio/02.mp3');
  assert.equal(s2.img, 'slides/02.webp');
  assert.equal(s2.thumb, 'slides/thumbs/02.webp');
  assert.deepEqual(s2.sentences.map((x) => x.text), ['이제 Next.js 16을 봅니다.', '두 번째 문장입니다.']);
  assert.equal(s2.estimated, false);
  let acc = 0;
  d.slides.forEach((s) => {
    assert.equal(s.start, Math.round(acc * 1000) / 1000, `슬라이드 ${s.n} 시작`);
    acc += s.duration;
  });
  assert.equal(d.meta.total, Math.round(acc * 1000) / 1000);
});

test('장(chapter): section 이 이어지는 구간, 빈 section 은 표지·마무리, 번호/시간 범위', () => {
  assert.deepEqual(chapterLabels(OUTLINE), ['표지', '개요', '개요', '구조', '마무리']);
  const d = assemble(make()).data;
  assert.deepEqual(d.chapters.map((c) => [c.title, c.from, c.to, c.first, c.last]), [
    ['표지', 1, 1, 0, 0],
    ['개요', 2, 3, 1, 2],
    ['구조', 4, 4, 3, 3],
    ['마무리', 5, 5, 4, 4]
  ]);
  const c = d.chapters[1];
  assert.equal(c.start, d.slides[1].start);
  assert.equal(c.end, Math.round((d.slides[2].start + d.slides[2].duration) * 1000) / 1000);
  assert.equal(d.chapters[0].start, 0);
  assert.equal(d.chapters.at(-1).end, d.meta.total);
  d.slides.forEach((s) => assert.ok(s.start >= d.chapters[s.chapter].start - 1e-9 && s.start < d.chapters[s.chapter].end + 1e-9));
});

test('buildChapters: 같은 라벨이 떨어져 있으면 다른 장', () => {
  const slides = [1, 2, 3].map((n) => ({ n, start: (n - 1) * 10, duration: 10 }));
  const ch = buildChapters(slides, ['가', '나', '가']);
  assert.equal(ch.length, 3);
  assert.deepEqual(ch.map((c) => [c.start, c.end]), [[0, 10], [10, 20], [20, 30]]);
});

test('오래된 클립 검출: 슬라이드 해시가 대본과 다르면 엄격 모드는 오류, --allow-missing 은 경고 + 추정', () => {
  const stale = make({ hashOf: (n, sp) => (n === 3 ? clipHash(sp + '(수정 전)') : clipHash(sp)) });
  const strict = assemble(stale);
  assert.deepEqual(codes(strict, 'error'), ['clip-stale']);
  assert.equal(strict.problems.find((p) => p.code === 'clip-stale').n, 3);
  const lax = assemble(stale, { allowMissing: true });
  assert.deepEqual(codes(lax, 'error'), []);
  assert.ok(codes(lax, 'warn').includes('clip-stale'));
  const s3 = lax.data.slides[2];
  assert.equal(s3.audio, null);
  assert.equal(s3.estimated, true);
  assert.equal(s3.duration, Core.estimateDuration(Core.parseMarkup(TEXTS[3]).speak.length));
  assert.equal(lax.data.meta.estimatedCount, 1);
  assert.equal(lax.data.meta.estimated, true);
});

test('오래된 클립 검출: 대본이 바뀐 뒤(매니페스트는 옛 글) → 불일치', () => {
  const inputs = make();
  inputs.scripts[0].json.slides.find((s) => s.n === 4).text = '구조를 다시 봅니다. 하나. 둘.';
  assert.deepEqual(codes(assemble(inputs), 'error'), ['clip-stale']);
});

test('오래된 클립 검출: 문장 해시만 다른 경우도 잡는다', () => {
  const inputs = make();
  inputs.audioManifest.slides['2'].sentences[1].hash = 'deadbeef';
  const r = assemble(inputs);
  assert.deepEqual(codes(r, 'error'), ['clip-stale']);
  assert.match(r.problems.find((p) => p.code === 'clip-stale').msg, /문장 해시/);
});

test('발음 표기만 바뀐 경우(표시는 같음)도 해시가 달라져 오래된 클립으로 본다', () => {
  assert.notEqual(clipHash(Core.parseMarkup('{HMR|에이치엠알}').speak), clipHash(Core.parseMarkup('{HMR|에이치 엠 알}').speak));
  assert.equal(clipHash('x'), sha1(VOICE + 'x'));
});

test('매니페스트 hash 가 없으면 최신 여부를 알 수 없으므로 오래된 것으로 취급', () => {
  const inputs = make();
  delete inputs.audioManifest.slides['1'].hash;
  assert.deepEqual(codes(assemble(inputs), 'error'), ['clip-stale']);
});

test('음성 매니페스트가 없으면 엄격 모드는 슬라이드마다 오류, --allow-missing 은 추정 시간으로 채운다', () => {
  const strict = assemble(make({ audio: false }));
  assert.ok(codes(strict, 'error').includes('audio-manifest'));
  const lax = assemble(make({ audio: false }), { allowMissing: true });
  assert.deepEqual(codes(lax, 'error'), []);
  assert.ok(lax.data.slides.every((s) => s.estimated && !s.audio));
  const s2 = lax.data.slides[1];
  assert.equal(s2.duration, Core.estimateDuration(Core.parseMarkup(TEXTS[2]).speak.length));
  assert.equal(s2.sentences.length, 2);
  assert.equal(s2.sentences.at(-1).end, s2.duration);
  assert.equal(lax.data.meta.estimatedCount, 5);
});

test('매니페스트에 항목이 없거나 mp3 파일이 없으면 오류', () => {
  assert.ok(codes(assemble(make({ skipClip: [4] })), 'error').includes('clip-missing'));
  const inputs = make();
  inputs._files.delete('audio/03.mp3');
  const r = assemble(inputs);
  assert.deepEqual(codes(r, 'error'), ['clip-missing']);
  assert.equal(r.problems.find((p) => p.level === 'error').n, 3);
});

test('깨진 mp3 는 거부한다', () => {
  const inputs = make();
  inputs._files.set('audio/02.mp3', Buffer.alloc(3000));
  assert.deepEqual(codes(assemble(inputs), 'error'), ['clip-invalid']);
});

test('mp3 체크섬: 다른 파일로 바뀌면 오류, 체크섬이 없어도 오류', () => {
  const inputs = make();
  assert.deepEqual(codes(assemble(inputs), 'error'), []);
  inputs._files.set('audio/01.mp3', Buffer.concat([MP3, Buffer.from([1])]));
  assert.deepEqual(codes(assemble(inputs), 'error'), ['clip-invalid']);
  delete inputs.audioManifest.slides['2'].sha256;
  assert.deepEqual(codes(assemble(inputs), 'error').sort(), ['clip-invalid', 'clip-stale']);
});

test('문장 시각표: 클립 길이를 넘거나 겹치면 오류, 자막 글이 다르면 오류', () => {
  const a = make();
  a.audioManifest.slides['2'].sentences[1].end = a.audioManifest.slides['2'].duration + 5;
  assert.deepEqual(codes(assemble(a), 'error'), ['clip-invalid']);
  const b = make();
  b.audioManifest.slides['2'].sentences[1].start = b.audioManifest.slides['2'].sentences[0].end - 1;
  assert.deepEqual(codes(assemble(b), 'error'), ['clip-invalid']);
  const c = make();
  c.audioManifest.slides['3'].sentences[0].text = '전혀 다른 자막';
  assert.deepEqual(codes(assemble(c), 'error'), ['clip-stale']);
});

test('슬라이드 이미지·썸네일이 없거나 WebP 가 아니면 오류(--allow-missing 은 경고, 이미지 null)', () => {
  const inputs = make();
  inputs._files.delete('slides/04.webp');
  inputs._files.set('slides/thumbs/05.webp', Buffer.alloc(500));
  const r = assemble(inputs);
  assert.deepEqual(codes(r, 'error').sort(), ['image-missing', 'thumb-missing']);
  const lax = assemble(inputs, { allowMissing: true });
  assert.equal(lax.data.slides[3].img, null);
  assert.equal(lax.data.slides[4].thumb, null);
  assert.deepEqual(codes(lax, 'error'), []);
});

test('대본 오류는 --allow-missing 이어도 항상 오류: 중복·범위 밖·빈 본문·괄호', () => {
  const dup = make();
  dup.scripts.push({ name: 'part2.json', json: { slides: [{ n: 2, text: '또 있음.' }] } });
  assert.ok(codes(assemble(dup, { allowMissing: true }), 'error').includes('script'));
  const oob = make();
  oob.scripts[0].json.slides.push({ n: 6, text: '범위 밖.' });
  assert.ok(assemble(oob, { allowMissing: true }).problems.some((p) => p.level === 'error' && /1\.\.5/.test(p.msg)));
  const empty = make();
  empty.scripts[0].json.slides[0].text = '   ';
  assert.ok(assemble(empty, { allowMissing: true }).problems.some((p) => p.level === 'error' && /빈 대본/.test(p.msg)));
  const bad = make();
  bad.scripts[0].json.slides[0].text = '{HMR|에이치엠알 이 깨짐.';
  assert.ok(assemble(bad, { allowMissing: true }).problems.some((p) => p.level === 'error' && /괄호/.test(p.msg)));
  const shape = make();
  shape.scripts[0].json = { not: 'slides' };
  assert.ok(codes(assemble(shape, { allowMissing: true }), 'error').includes('script'));
});

test('대본이 없는 슬라이드: 엄격 모드는 오류, --allow-missing 은 제목만 5초', () => {
  const inputs = make();
  inputs.scripts[0].json.slides = inputs.scripts[0].json.slides.filter((s) => s.n !== 3);
  assert.ok(codes(assemble(inputs), 'error').includes('script-missing'));
  const lax = assemble(inputs, { allowMissing: true });
  assert.equal(lax.data.slides[2].duration, 5);
  assert.deepEqual(lax.data.slides[2].sentences, []);
});

test('음성 이름이 다르면 항상 오류, 개요가 잘못되면 데이터를 만들지 않는다', () => {
  const inputs = make();
  inputs.audioManifest.voice = 'other';
  assert.ok(codes(assemble(inputs, { allowMissing: true }), 'error').includes('audio-manifest'));
  const o = make();
  o.outline = [{ n: 1, title: 'a' }, { n: 3, title: 'b' }];
  const r = assemble(o);
  assert.equal(r.data, null);
  assert.ok(codes(r, 'error').includes('outline'));
  assert.equal(assemble({ outline: [], scripts: [], files: make().files }).data, null);
});

test('슬라이드 수가 slides/manifest.json 과 다르면 오류', () => {
  const inputs = make();
  inputs.slidesManifest.count = 89;
  assert.ok(codes(assemble(inputs), 'error').includes('slides-manifest'));
});

/* ------------------------------------------------------------------ 보조 함수 */

test('naturalSort / neededChars / parseArgs', () => {
  assert.deepEqual(naturalSort(['part10.json', 'part2.json', 'part1.json']), ['part1.json', 'part2.json', 'part10.json']);
  const set = neededChars(['가나 A·B', 'x→y 😀']);
  assert.ok(set.has('가') && set.has('·') && set.has('→') && set.has('A') && set.has(' '));
  assert.ok(!set.has('😀'));
  const o = parseArgs(['--root', 'x', '--allow-missing', '--check']);
  assert.equal(o.allowMissing, true);
  assert.equal(o.check, true);
  assert.equal(o.out, path.join(path.resolve('x'), 'vite-lecture.html'));
  assert.throws(() => parseArgs(['--nope']), /알 수 없는 옵션/);
});

test('render: 모든 토큰이 한 번씩 치환되고 데이터의 < 는 이스케이프된다', () => {
  const d = assemble(make()).data;
  d.slides[0].title = '</script><b>';
  const html = render(d, { css: '' });
  assert.ok(!/%%|\/\*__[A-Z]+__\*\//.test(html));
  assert.ok(!html.includes('</script><b>'));
  assert.ok(html.includes('window.LECTURE_DATA = '));
  assert.equal((html.match(/<\/script>/g) || []).length, (fs.readFileSync(path.join(ENGINE_DIR, 'template.html'), 'utf8').match(/<\/script>/g) || []).length);
});

/* ------------------------------------------------------------------ 실행 파일(CLI) */

function writeTree(root, inputs) {
  const put = (rel, data) => {
    const f = path.join(root, rel);
    fs.mkdirSync(path.dirname(f), { recursive: true });
    fs.writeFileSync(f, data);
  };
  put('content/outline.json', JSON.stringify(inputs.outline));
  inputs.scripts.forEach((p) => put(`content/script/${p.name}`, JSON.stringify(p.json)));
  put('slides/manifest.json', JSON.stringify(inputs.slidesManifest));
  if (inputs.audioManifest) put('audio/manifest.json', JSON.stringify(inputs.audioManifest));
  for (const [rel, buf] of inputs._files) put(rel, buf);
}

function cli(args) {
  return spawnSync(process.execPath, [path.join(ENGINE_DIR, 'build.mjs'), '--no-font-rebuild', ...args], { encoding: 'utf8' });
}

test('CLI: 없는 폴더는 실패하고 출력 파일을 만들지 않는다', () => {
  const out = path.join(HERE, '.cli-never.html');
  const r = cli(['--root', path.join(HERE, 'no-such-dir'), '--out', out]);
  assert.notEqual(r.status, 0);
  assert.ok(!fs.existsSync(out));
  assert.match(r.stderr, /outline\.json/);
});

test('CLI: 완전한 폴더는 빌드되고, 오래된 클립이 하나라도 있으면 실패, --allow-missing 은 통과', (t) => {
  const root = path.join(HERE, `.cli-${process.pid}`);
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  writeTree(root, make());
  const out = path.join(root, 'vite-lecture.html');
  const ok = cli(['--root', root, '--out', out, '--quiet']);
  assert.equal(ok.status, 0, ok.stderr);
  const html = fs.readFileSync(out, 'utf8');
  assert.ok(html.includes('window.LECTURE_DATA'));
  assert.ok(Buffer.byteLength(html) < 1_500_000);
  fs.rmSync(out);

  const staleTree = make({ hashOf: (n, sp) => (n === 2 ? clipHash(sp + 'x') : clipHash(sp)) });
  writeTree(root, staleTree);
  const bad = cli(['--root', root, '--out', out]);
  assert.equal(bad.status, 1);
  assert.match(bad.stderr, /clip-stale/);
  assert.match(bad.stderr, /슬라이드 2/);
  assert.ok(!fs.existsSync(out), '실패하면 파일을 쓰지 않는다');
  const lax = cli(['--root', root, '--out', out, '--allow-missing', '--quiet']);
  assert.equal(lax.status, 0, lax.stderr);
  assert.ok(fs.existsSync(out));
  assert.match(lax.stderr, /경고 \[clip-stale\]/);
  const data = JSON.parse(/window\.LECTURE_DATA = (.*);<\/script>/.exec(fs.readFileSync(out, 'utf8'))[1]);
  assert.equal(data.slides[1].estimated, true);
  assert.equal(data.slides[0].estimated, false);
});
