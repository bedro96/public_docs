#!/usr/bin/env node
/* Vite 강의 페이지 빌드: 대본·슬라이드·음성 매니페스트를 한 덩어리 JSON 으로 합쳐 vite-lecture.html 에 심습니다.

   사용법 (이 폴더에서)
     node build.mjs                      실제 내용(이 폴더)을 엄격하게 검사하고 vite-lecture.html 을 만듭니다.
                                         슬라이드 이미지·썸네일·대본·음성 클립·매니페스트 항목이 하나라도 없거나 오래되었으면 실패합니다.
     node build.mjs --allow-missing      빠진 것은 경고로 넘기고 읽기 시간(글자 수 ÷ 6.8초) 추정치로 채웁니다(estimated:true).
     node build.mjs --root DIR --out FILE   다른 폴더의 내용으로 시험용 페이지를 만듭니다(재생기 코드·글꼴은 항상 이 폴더 것).
     node build.mjs --check              검사만 하고 파일은 쓰지 않습니다.
     node build.mjs --no-font-rebuild    손글씨 글꼴 부분집합에 없는 글자가 있어도 assets/ 를 다시 만들지 않습니다(시험용).

   "오래된 클립"의 기준은 tools/narrate.py 와 같습니다: audio/manifest.json 의 슬라이드별 hash == sha1(voice + 발음 대본). */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import Core from './core.js';

export const ENGINE_DIR = path.dirname(fileURLToPath(import.meta.url));
export const VOICE = 'ko-KR-Haena:MAI-Voice-2';
export const META = {
  title: 'Vite 완전 가이드 강의',
  subtitle: 'Next.js 개발자를 위한 기술 문서',
  credit: 'Microsoft Korea STU',
  downloads: [
    { label: '강의 슬라이드 (PPTX · 89장)', href: '../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx' },
    { label: '참고문헌 슬라이드 (PPTX · 16장)', href: '../Vite_Guide_References_KO.pptx' }
  ]
};

/* ------------------------------------------------------------------ 순수 함수(시험 대상) */

export const sha1 = (text) => crypto.createHash('sha1').update(text, 'utf8').digest('hex');

/** tools/lecture_common.sha1_hex(voice, speak) 와 같은 값. */
export const clipHash = (speak, voice = VOICE) => sha1(voice + speak);

const pad = (n, width) => String(n).padStart(width, '0');

/** part1, part2, part10 처럼 숫자가 들어간 파일 이름을 사람이 기대하는 순서로. */
export function naturalSort(names) {
  return [...names].sort((a, b) => a.localeCompare(b, 'en', { numeric: true }));
}

const hasMp3Sync = (head) => head.length >= 3 && ((head[0] === 0x49 && head[1] === 0x44 && head[2] === 0x33) || (head[0] === 0xff && (head[1] & 0xe0) === 0xe0));
const hasWebpMagic = (head) => head.length >= 12 && head.toString('latin1', 0, 4) === 'RIFF' && head.toString('latin1', 8, 12) === 'WEBP';

/** 개요의 section 값으로 장(chapter)을 만듭니다: 같은 section 이 이어지는 구간이 한 장. 빈 section 은 맨 앞 '표지', 맨 뒤 '마무리'. */
export function chapterLabels(outline) {
  const last = outline.length - 1;
  let prev = '';
  return outline.map((o, i) => {
    let label = String(o.section || '').replace(/\s+/g, ' ').trim();
    if (!label) label = i === 0 ? '표지' : i === last ? '마무리' : prev;
    prev = label;
    return label;
  });
}

/** slides: [{n,title,start,duration,section}] → 장 목록(번호 범위와 시간 범위). start/duration 은 초. */
export function buildChapters(slides, labels) {
  const chapters = [];
  slides.forEach((s, i) => {
    const label = labels[i];
    let ch = chapters[chapters.length - 1];
    if (!ch || ch.title !== label) {
      ch = { id: 'ch' + (chapters.length + 1), title: label, first: i, last: i, from: s.n, to: s.n, start: s.start, end: s.start + s.duration };
      chapters.push(ch);
    }
    ch.last = i;
    ch.to = s.n;
    ch.end = round3(s.start + s.duration);
  });
  chapters.forEach((c) => {
    c.start = round3(c.start);
    c.end = round3(c.end);
  });
  return chapters;
}

const round3 = (v) => Math.round(v * 1000) / 1000;

/**
 * 입력(개요·대본·매니페스트·파일 확인 함수)을 재생기가 읽는 데이터로 합칩니다.
 *   inputs.outline        [{n,title,subtitle,section}]
 *   inputs.scripts        [{name, json}]    (content/script/part*.json)
 *   inputs.slidesManifest {count,width,height,files}|null
 *   inputs.audioManifest  {voice,total,slides:{"1":{file,duration,hash,sentences:[{i,start,end,text,hash?}]}}}|null
 *   inputs.files          { size(rel)→바이트|null, head(rel,n)→Buffer|null, sha256?(rel)→hex|null }
 * 반환: { data, problems:[{level:'error'|'warn', code, n?, msg}] }.  allowMissing 이면 빠진 것은 warn 이고 추정 시간으로 채웁니다.
 */
export function assemble(inputs, options = {}) {
  const allowMissing = !!options.allowMissing;
  const meta = { ...META, ...(options.meta || {}) };
  const problems = [];
  const add = (level, code, msg, n) => problems.push({ level, code, msg, ...(n ? { n } : {}) });
  const fatal = (code, msg, n) => add('error', code, msg, n);
  /** 빠져도 추정으로 이어 갈 수 있는 문제: 엄격 모드는 error, --allow-missing 은 warn. */
  const gap = (code, msg, n) => add(allowMissing ? 'warn' : 'error', code, msg, n);

  const { outline, scripts = [], slidesManifest = null, audioManifest = null, files } = inputs;

  if (!Array.isArray(outline) || !outline.length) {
    fatal('outline', 'content/outline.json 이 비어 있거나 배열이 아닙니다');
    return { data: null, problems };
  }
  const count = outline.length;
  outline.forEach((o, i) => {
    if (!o || o.n !== i + 1 || typeof o.title !== 'string' || !o.title.trim()) fatal('outline', `content/outline.json[${i}]: n 은 ${i + 1} 이어야 하고 title 이 필요합니다`);
  });
  if (problems.length) return { data: null, problems };
  const width = Math.max(2, String(count).length);
  const nn = (n) => pad(n, width);

  /* 대본 병합 */
  const script = new Map();
  for (const part of scripts) {
    const items = part.json && Array.isArray(part.json.slides) ? part.json.slides : null;
    if (!items) {
      fatal('script', `${part.name}: {"slides":[…]} 형식이 아닙니다`);
      continue;
    }
    items.forEach((it, k) => {
      const tag = `${part.name}[${k}]`;
      if (!it || !Number.isInteger(it.n) || typeof it.text !== 'string') return fatal('script', `${tag}: {"n": 정수, "text": 문자열} 이 필요합니다`);
      if (it.n < 1 || it.n > count) return fatal('script', `${tag}: 슬라이드 번호 ${it.n} 가 1..${count} 밖입니다`, it.n);
      if (script.has(it.n)) return fatal('script', `${tag}: 슬라이드 ${it.n} 이(가) 중복입니다(${script.get(it.n).part} 에도 있음)`, it.n);
      if (!it.text.trim()) return fatal('script', `${tag}: 빈 대본`, it.n);
      const parsed = Core.parseMarkup(it.text);
      if (!parsed.balanced) return fatal('script', `${tag}: {표시|발음} 표기의 괄호가 맞지 않습니다`, it.n);
      script.set(it.n, { part: part.name, raw: it.text, ...parsed });
    });
  }

  /* 슬라이드 이미지 */
  if (!slidesManifest) gap('slides-manifest', 'slides/manifest.json 이 없습니다');
  else {
    if (slidesManifest.count !== count) gap('slides-manifest', `slides/manifest.json count=${slidesManifest.count} 인데 개요는 ${count}장입니다`);
    if (Array.isArray(slidesManifest.files) && slidesManifest.files.length !== count) gap('slides-manifest', `slides/manifest.json files ${slidesManifest.files.length}개, 개요는 ${count}장입니다`);
  }
  if (audioManifest) {
    if (audioManifest.voice !== VOICE) fatal('audio-manifest', `audio/manifest.json voice=${audioManifest.voice} (기대: ${VOICE})`);
  } else gap('audio-manifest', 'audio/manifest.json 이 없습니다');

  /* 슬라이드별 */
  const slides = [];
  const labels = chapterLabels(outline);
  let cursor = 0;
  for (const o of outline) {
    const n = o.n;
    const rec = script.get(n);
    if (!rec) gap('script-missing', `슬라이드 ${n}: 대본(content/script/part*.json)이 없습니다`, n);
    const display = rec ? rec.display : '';
    const speak = rec ? rec.speak : '';

    const imgRel = `slides/${nn(n)}.webp`;
    const thumbRel = `slides/thumbs/${nn(n)}.webp`;
    let img = imgRel;
    let thumb = thumbRel;
    for (const [rel, key] of [[imgRel, 'image'], [thumbRel, 'thumb']]) {
      const size = files.size(rel);
      const bad = size == null ? '없습니다' : size < 200 ? `너무 작습니다(${size} B)` : !hasWebpMagic(files.head(rel, 12) || Buffer.alloc(0)) ? 'WebP 파일이 아닙니다' : '';
      if (bad) {
        gap(`${key}-missing`, `슬라이드 ${n}: ${rel} ${bad}`, n);
        if (key === 'image') img = null;
        else thumb = null;
      }
    }

    /* 음성 */
    let audio = null;
    let duration = null;
    let sentences = null;
    const entry = audioManifest && audioManifest.slides ? audioManifest.slides[String(n)] : null;
    const displaySentences = rec ? Core.splitSentences(rec.raw) : [];
    if (!entry) {
      if (audioManifest) gap('clip-missing', `슬라이드 ${n}: audio/manifest.json 에 항목이 없습니다`, n);
    } else {
      const fileRel = `audio/${entry.file || nn(n) + '.mp3'}`;
      const size = files.size(fileRel);
      let usable = true;
      if (size == null) {
        gap('clip-missing', `슬라이드 ${n}: ${fileRel} 파일이 없습니다`, n);
        usable = false;
      } else if (size < 1000 || !hasMp3Sync(files.head(fileRel, 3) || Buffer.alloc(0))) {
        gap('clip-invalid', `슬라이드 ${n}: ${fileRel} 이(가) 올바른 MP3 가 아닙니다(${size} B)`, n);
        usable = false;
      }
      if (usable && typeof files.sha256 === 'function') {
        if (!entry.sha256) {
          gap('clip-stale', `슬라이드 ${n}: 매니페스트 항목에 mp3 체크섬(sha256)이 없습니다 — tools/narrate.py --backfill-checksums 를 실행하세요`, n);
          usable = false;
        } else if (files.sha256(fileRel) !== entry.sha256) {
          gap('clip-invalid', `슬라이드 ${n}: ${fileRel} 의 내용이 매니페스트 체크섬과 다릅니다(다른 파일로 바뀌었거나 손상됨)`, n);
          usable = false;
        }
      }
      if (!(entry.duration > 0)) {
        gap('clip-invalid', `슬라이드 ${n}: 매니페스트 duration 이 올바르지 않습니다`, n);
        usable = false;
      }
      if (rec && usable) {
        const expected = clipHash(rec.speak, audioManifest.voice);
        if (!entry.hash) {
          gap('clip-stale', `슬라이드 ${n}: 매니페스트 항목에 hash 가 없어 클립이 최신인지 확인할 수 없습니다`, n);
          usable = false;
        } else if (entry.hash !== expected) {
          gap('clip-stale', `슬라이드 ${n}: 대본이 바뀌어 ${fileRel} 이(가) 오래되었습니다(hash 불일치) — tools/narrate.py 를 다시 실행하세요`, n);
          usable = false;
        } else {
          const have = (entry.sentences || []).map((s) => s.hash);
          const want = displaySentences.map((raw) => clipHash(Core.parseMarkup(raw).speak, audioManifest.voice));
          if (have.every(Boolean) && (have.length !== want.length || have.some((h, i) => h !== want[i]))) {
            gap('clip-stale', `슬라이드 ${n}: 문장 해시가 대본과 맞지 않습니다`, n);
            usable = false;
          }
        }
      }
      if (usable && size != null && size > 0) {
        const kbpsDuration = (size * 8) / 48000;
        if (Math.abs(kbpsDuration - entry.duration) > Math.max(2, entry.duration * 0.25)) add('warn', 'clip-length', `슬라이드 ${n}: MP3 크기로 본 길이(${kbpsDuration.toFixed(1)}초)와 매니페스트 duration(${entry.duration}초)이 많이 다릅니다`, n);
      }
      if (usable) {
        const raw = Array.isArray(entry.sentences) ? entry.sentences : [];
        const ok = raw.length > 0 && raw.every((s, i, a) => Number.isFinite(s.start) && Number.isFinite(s.end) && s.end >= s.start && s.start >= 0 && s.end <= entry.duration + 0.25 && (i === 0 || s.start >= a[i - 1].end - 0.01) && typeof s.text === 'string');
        if (!ok) {
          gap('clip-invalid', `슬라이드 ${n}: 매니페스트의 문장 시각표가 비었거나 올바르지 않습니다`, n);
        } else {
          audio = fileRel;
          duration = round3(entry.duration);
          sentences = raw.map((s, i) => ({ i, start: round3(s.start), end: round3(Math.min(s.end, duration)), text: s.text }));
          const joined = sentences.map((s) => s.text).join('').replace(/\s+/g, '');
          if (rec && joined !== display.replace(/\s+/g, '')) gap('clip-stale', `슬라이드 ${n}: 매니페스트 자막과 대본의 표시 글이 다릅니다 — tools/narrate.py 를 다시 실행하세요`, n);
        }
      }
    }

    const estimated = !audio;
    const chars = speak.length;
    if (estimated) {
      duration = rec ? Core.estimateDuration(chars) : 0;
      const lens = displaySentences.map((raw) => Core.parseMarkup(raw).speak.length);
      sentences = Core.distributeSentences(displaySentences.map((raw) => Core.parseMarkup(raw).display), duration, lens);
    }
    if (!rec) {
      // 대본이 없는 슬라이드(--allow-missing)는 제목만 보여 주고 5초 뒤 넘어갑니다
      duration = 5;
      sentences = [];
    }

    slides.push({
      n,
      title: o.title.replace(/\s+/g, ' ').trim(),
      subtitle: String(o.subtitle || '').replace(/\s+/g, ' ').trim(),
      chapter: 0,
      img,
      thumb,
      audio,
      start: round3(cursor),
      duration,
      estimated,
      chars,
      sentences
    });
    cursor += duration;
  }

  for (const n of script.keys()) if (n > count) fatal('script', `슬라이드 ${n}: 개요에 없는 번호`, n);

  const chapters = buildChapters(slides, labels);
  chapters.forEach((c, ci) => {
    for (let i = c.first; i <= c.last; i++) slides[i].chapter = ci;
  });

  const total = round3(cursor);
  if (audioManifest && Number.isFinite(audioManifest.total) && !slides.some((s) => s.estimated) && Math.abs(audioManifest.total - total) > 1) add('warn', 'manifest-total', `audio/manifest.json total=${audioManifest.total} 와 슬라이드 길이의 합 ${total} 가 다릅니다`);

  const estimatedCount = slides.filter((s) => s.estimated).length;
  const data = {
    version: 1,
    meta: {
      title: meta.title,
      subtitle: meta.subtitle,
      credit: meta.credit,
      voice: VOICE,
      gapMs: Core.GAP_MS,
      count,
      total,
      estimated: estimatedCount > 0,
      estimatedCount,
      downloads: meta.downloads.map((d) => ({ ...d })),
      width: slidesManifest && slidesManifest.width ? slidesManifest.width : 1920,
      height: slidesManifest && slidesManifest.height ? slidesManifest.height : 1080
    },
    chapters: chapters.map(({ id, title, first, last, from, to, start, end }) => ({ id, title, first, last, from, to, start, end })),
    slides
  };
  return { data, problems };
}

/* ------------------------------------------------------------------ 글꼴 */

/** 데이터·템플릿·재생기에서 손글씨 글꼴이 그려야 할 글자 집합(한글 음절 + ASCII). */
export function neededChars(parts) {
  const set = new Set();
  for (let c = 0x20; c < 0x7f; c++) set.add(String.fromCharCode(c));
  for (const text of parts) for (const ch of String(text)) if (/[\uac00-\ud7a3·–—…→×“”‘’]/.test(ch)) set.add(ch);
  return set;
}

/* ------------------------------------------------------------------ 입출력 */

export function readInputs(root) {
  const read = (rel) => {
    try {
      return JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
    } catch (e) {
      return e.code === 'ENOENT' ? null : { __error: `${rel}: ${e.message}` };
    }
  };
  const outline = read('content/outline.json');
  const scriptDir = path.join(root, 'content', 'script');
  const scripts = fs.existsSync(scriptDir)
    ? naturalSort(fs.readdirSync(scriptDir).filter((f) => /^part.*\.json$/.test(f))).map((name) => ({ name, json: read(`content/script/${name}`) }))
    : [];
  const files = {
    size: (rel) => {
      try {
        return fs.statSync(path.join(root, rel)).size;
      } catch {
        return null;
      }
    },
    sha256: (rel) => {
      try {
        return crypto.createHash('sha256').update(fs.readFileSync(path.join(root, rel))).digest('hex');
      } catch {
        return null;
      }
    },
    head: (rel, n) => {
      try {
        const fd = fs.openSync(path.join(root, rel), 'r');
        const buf = Buffer.alloc(n);
        const got = fs.readSync(fd, buf, 0, n, 0);
        fs.closeSync(fd);
        return buf.subarray(0, got);
      } catch {
        return null;
      }
    }
  };
  return { outline, scripts, slidesManifest: read('slides/manifest.json'), audioManifest: read('audio/manifest.json'), files };
}

const jsonForHtml = (obj) => JSON.stringify(obj).replaceAll('<', '\\u003c').replaceAll('\u2028', '\\u2028').replaceAll('\u2029', '\\u2029');
const readText = (rel) => fs.readFileSync(path.join(ENGINE_DIR, rel), 'utf8');

function loadFont(chars, rebuild = true) {
  const dir = path.join(ENGINE_DIR, 'assets');
  const charsFile = path.join(dir, 'ChalkPen-subset.chars.txt');
  const covered = () => new Set(fs.existsSync(charsFile) ? [...fs.readFileSync(charsFile, 'utf8')] : []);
  let have = covered();
  let missing = [...chars].filter((c) => !have.has(c));
  let note = '';
  if (rebuild && (missing.length || (!fs.existsSync(path.join(dir, 'ChalkPen-subset.woff2')) && !fs.existsSync(path.join(dir, 'ChalkPen-subset.woff'))))) {
    const need = [...new Set([...chars, ...have])].sort().join('');
    const r = spawnSync('python3', [path.join(dir, 'subset_font.py'), '--text', need], { encoding: 'utf8' });
    if (r.status === 0) {
      have = covered();
      missing = [...chars].filter((c) => !have.has(c));
      note = '손글씨 글꼴 부분집합을 다시 만들었습니다';
    } else {
      note = '손글씨 글꼴 부분집합을 다시 만들지 못했습니다(python3 + fonttools 필요): ' + String(r.stderr || r.error || '').split('\n').filter(Boolean).slice(-1)[0];
    }
  }
  for (const [ext, mime, fmt] of [['woff2', 'font/woff2', 'woff2'], ['woff', 'font/woff', 'woff']]) {
    const file = path.join(dir, `ChalkPen-subset.${ext}`);
    if (fs.existsSync(file)) {
      const b64 = fs.readFileSync(file).toString('base64');
      return { css: `@font-face{font-family:ChalkPen;src:url(data:${mime};base64,${b64}) format('${fmt}');font-weight:400;font-style:normal;font-display:swap;}\n`, bytes: fs.statSync(file).size, missing, note };
    }
  }
  return { css: '', bytes: 0, missing, note: note || '손글씨 글꼴 파일이 없습니다' };
}

export function render(data, font) {
  let html = readText('template.html');
  const parts = [
    ['%%TITLE%%', `${data.meta.title} — ${data.meta.subtitle}`],
    ['/*__STYLES__*/', font.css + readText('style.css')],
    ['/*__CORE__*/', readText('core.js')],
    ['/*__DATA__*/', `window.LECTURE_DATA = ${jsonForHtml(data)};`],
    ['/*__PLAYER__*/', readText('player.js')]
  ];
  for (const [token, replacement] of parts) {
    if (html.split(token).length !== 2) throw new Error(`template.html 에 ${token} 이(가) 정확히 한 번 있어야 합니다`);
    html = html.replace(token, () => replacement);
  }
  if (/\/\*__[A-Z]+__\*\//.test(html) || html.includes('%%')) throw new Error('치환되지 않은 토큰이 남았습니다');
  return html;
}

export function parseArgs(argv) {
  const o = { root: ENGINE_DIR, out: null, allowMissing: false, check: false, quiet: false, help: false, fontRebuild: true };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--root') o.root = path.resolve(argv[++i] || '');
    else if (a === '--out') o.out = path.resolve(argv[++i] || '');
    else if (a === '--allow-missing') o.allowMissing = true;
    else if (a === '--check') o.check = true;
    else if (a === '--quiet') o.quiet = true;
    else if (a === '--no-font-rebuild') o.fontRebuild = false;
    else if (a === '--help' || a === '-h') o.help = true;
    else throw new Error(`알 수 없는 옵션: ${a}`);
  }
  if (!o.out) o.out = path.join(o.root, 'vite-lecture.html');
  return o;
}

function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (e) {
    console.error(e.message);
    process.exit(2);
  }
  if (opts.help) {
    console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('*/')[0].replace(/^\/\* ?/, ''));
    return;
  }
  const log = (...a) => opts.quiet || console.log(...a);
  const inputs = readInputs(opts.root);
  const early = [];
  for (const [name, v] of [['outline', inputs.outline], ['slides/manifest.json', inputs.slidesManifest], ['audio/manifest.json', inputs.audioManifest]]) {
    if (v && v.__error) early.push({ level: 'error', code: 'json', msg: v.__error });
  }
  inputs.scripts.forEach((p) => {
    if (p.json && p.json.__error) early.push({ level: 'error', code: 'json', msg: p.json.__error }), (p.json = null);
  });
  if (inputs.outline == null) early.push({ level: 'error', code: 'outline', msg: `${path.join(opts.root, 'content/outline.json')} 이(가) 없습니다` });
  for (const k of ['slidesManifest', 'audioManifest']) if (inputs[k] && inputs[k].__error) inputs[k] = null;
  if (inputs.outline && inputs.outline.__error) inputs.outline = null;

  const { data, problems: found } = early.some((p) => p.code === 'outline') ? { data: null, problems: [] } : assemble(inputs, { allowMissing: opts.allowMissing });
  const problems = [...early, ...found];
  if (data && path.resolve(opts.root) === path.resolve(ENGINE_DIR)) {
    for (const d of data.meta.downloads || []) {
      if (!fs.existsSync(path.resolve(path.dirname(opts.out), d.href))) problems.push({ level: 'warn', code: 'download-missing', msg: `내려받기 링크 ${d.href} 파일이 없습니다 — 링크가 깨집니다` });
    }
  }
  const errors = problems.filter((p) => p.level === 'error');
  const warns = problems.filter((p) => p.level === 'warn');
  const show = (list, label) => {
    const limit = 40;
    list.slice(0, limit).forEach((p) => console.error(`${label} [${p.code}] ${p.msg}`));
    if (list.length > limit) console.error(`${label} … 그 밖에 ${list.length - limit}건`);
  };
  show(warns, '경고');
  if (errors.length || !data) {
    show(errors, '오류');
    console.error(`\n빌드 실패: 오류 ${errors.length}건, 경고 ${warns.length}건 — ${path.relative(process.cwd(), opts.out) || opts.out} 을(를) 만들지 않았습니다.`);
    console.error(opts.allowMissing ? '' : '(빠진 것을 추정 시간으로 채워 미리 보려면 --allow-missing)');
    process.exit(1);
  }

  const chars = neededChars([
    ...data.slides.flatMap((s) => [s.title, s.subtitle]),
    ...data.chapters.map((c) => c.title),
    data.meta.title,
    data.meta.subtitle,
    readText('template.html'),
    readText('player.js')
  ]);
  const font = loadFont(chars, opts.fontRebuild && !opts.check);
  if (font.note) log(font.note);
  if (font.missing.length) console.error(`경고 [font] 손글씨 글꼴에 없는 글자 ${font.missing.length}개(시스템 글꼴로 대신 그립니다): ${font.missing.join('')}`);

  const html = render(data, font);
  if (!opts.check) {
    fs.mkdirSync(path.dirname(opts.out), { recursive: true });
    fs.writeFileSync(opts.out, html);
  }
  const est = data.meta.estimatedCount;
  log(`${opts.check ? '검사 완료' : '빌드 완료'}: ${path.relative(process.cwd(), opts.out) || opts.out}`);
  log(`슬라이드 ${data.meta.count}장 · 장 ${data.chapters.length}개 · 총 ${(data.meta.total / 60).toFixed(1)}분${est ? ` (추정 시간 ${est}장 — 음성 없음/오래됨)` : ' (모두 실제 음성 길이)'}`);
  log(`HTML ${(Buffer.byteLength(html) / 1024).toFixed(0)} KiB (글꼴 ${(font.bytes / 1024).toFixed(0)} KiB, 데이터 ${(Buffer.byteLength(jsonForHtml(data)) / 1024).toFixed(0)} KiB) · 이미지와 음성은 상대 경로로 지연 로드`);
  if (warns.length) log(`경고 ${warns.length}건`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
