/* 영어 단어 퀴즈 — 순수 로직 (DOM 없음).
 * 같은 파일을 두 곳에서 씁니다: 1) `node --test`가 require 하고, 2) build.py가 english-quiz.html 안에 그대로 넣습니다.
 * 그래서 브라우저 전용 API는 `globalThis` 로만, 그것도 있을 때만 씁니다. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.EQLogic = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  /* ───────── 묶음(폴더) 이름 → 드롭다운 라벨 ───────── */
  const FOLDER_RE = /^day(\d+)_(\d+)$/;

  /** `day3_4` → {key:"day3_4", a:3, b:4, label:"Day3 and 4"}; 형식이 다르면 null. */
  function parseSetFolder(name) {
    const m = FOLDER_RE.exec(String(name));
    if (!m) return null;
    const a = parseInt(m[1], 10);
    const b = parseInt(m[2], 10);
    return { key: String(name), a, b, label: `Day${a} and ${b}` };
  }

  /** 숫자 순서(day10이 day3 뒤에 오도록)로 정렬한 새 배열. */
  function sortSets(sets) {
    return sets.slice().sort((x, y) => x.a - y.a || x.b - y.b || (x.key < y.key ? -1 : x.key > y.key ? 1 : 0));
  }

  /* ───────── 무작위 ───────── */
  function shuffle(arr, rng) {
    const r = rng || Math.random;
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(r() * (i + 1));
      const t = a[i];
      a[i] = a[j];
      a[j] = t;
    }
    return a;
  }

  /* ───────── 뜻 비교 ───────── */
  const tokenCache = new Map(); // 같은 뜻 문자열을 수천 번 비교하므로 결과를 기억해 둔다(돌려주는 배열은 읽기만 한다)
  /** "(날짜·시간 등을) 정하다" → ["정하다"]. 괄호 설명, 공백, 쉼표로 이어 붙은 여러 뜻을 걷어 낸 '뜻 낱말'들. */
  function meaningTokens(text) {
    const key = String(text == null ? "" : text);
    const hit = tokenCache.get(key);
    if (hit) return hit;
    const raw = key.normalize("NFC");
    let stripped = raw.replace(/[(（][^)）]*[)）]/g, "");
    if (!stripped.replace(/[\s,;·、/~～…]+/g, "")) stripped = raw.replace(/[()（）]/g, ""); // 괄호뿐인 뜻은 괄호만 벗겨 비교
    const tokens = Object.freeze(
      stripped
        .split(/[,;·、/]/)
        .map((t) => t.replace(/[\s~～…!?.]+/g, ""))
        .filter(Boolean)
    );
    if (tokenCache.size > 5000) tokenCache.clear();
    tokenCache.set(key, tokens);
    return tokens;
  }

  function escapeRe(s) {
    return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  /** 지문(text)에 영어 단어 en이 낱말로 들어 있는지(대소문자 무시). */
  function containsWord(text, en) {
    if (!en) return false;
    return new RegExp("(^|[^A-Za-z])" + escapeRe(en) + "($|[^A-Za-z])", "i").test(text);
  }

  /* ───────── 데이터 정리 ───────── */
  const BLANK_RE = /_{4,}/;
  const str = (v) => (typeof v === "string" ? v.trim() : "");

  /**
   * words.json / cloze.json 원본을 퀴즈가 쓰기 좋게 정리한다. 이상한 항목은 버리고 issues에 이유를 적는다(죽지 않는다).
   * 반환: {words, byId, cloze: Map(wordId → {text,before,after,ko,exclude:Set}), issues:[string]}
   */
  function prepareSet(rawWords, rawCloze) {
    const issues = [];
    const words = [];
    const byId = new Map();
    const enSeen = new Map();
    (Array.isArray(rawWords) ? rawWords : []).forEach((w, i) => {
      const id = w && str(w.id);
      const en = w && str(w.en);
      if (!id || !en) {
        issues.push(`words[${i}]: id 또는 en이 없어 건너뜀`);
        return;
      }
      if (byId.has(id)) {
        issues.push(`words: id 중복 ${id} (처음 것만 씀)`);
        return;
      }
      const meanings = (Array.isArray(w.meanings) ? w.meanings : []).map(str).filter(Boolean);
      const word = { id, en, pos: str(w.pos), meanings, example_en: str(w.example_en), example_ko: str(w.example_ko) };
      const low = en.toLowerCase();
      if (enSeen.has(low)) issues.push(`words: 같은 철자 ${en} (${enSeen.get(low)}, ${id})`);
      else enSeen.set(low, id);
      if (!meanings.length) issues.push(`words: ${id} 뜻이 비어 있음 (뜻 문제에는 안 나옴)`);
      words.push(word);
      byId.set(id, word);
    });

    const cloze = new Map();
    (Array.isArray(rawCloze) ? rawCloze : []).forEach((c, i) => {
      const id = c && str(c.word);
      const text = c && typeof c.text === "string" ? c.text.trim() : "";
      if (!id || !byId.has(id)) {
        issues.push(`cloze[${i}]: words.json에 없는 단어 id (${id || "없음"}) — 건너뜀`);
        return;
      }
      if (cloze.has(id)) {
        issues.push(`cloze: ${id} 지문이 두 개 (처음 것만 씀)`);
        return;
      }
      const blanks = text.match(new RegExp(BLANK_RE.source, "g")) || [];
      if (blanks.length !== 1) {
        issues.push(`cloze: ${id} 빈칸(____)이 ${blanks.length}곳이라 건너뜀`);
        return;
      }
      const [before, after] = text.split(BLANK_RE);
      const exclude = new Set();
      (Array.isArray(c.exclude) ? c.exclude : []).forEach((x) => {
        if (typeof x === "string" && byId.has(x)) exclude.add(x);
        else issues.push(`cloze: ${id}의 exclude에 없는 id (${x})`);
      });
      if (containsWord(text, byId.get(id).en)) issues.push(`cloze: ${id} 지문에 정답 단어가 그대로 보임`);
      cloze.set(id, { text, before, after, ko: str(c.ko), exclude });
    });
    return { words, byId, cloze, issues };
  }

  /* ───────── 보기(오답) 규칙 — SCHEMA 4 ───────── */
  /** 같은 철자는 한 번만, 정답 단어 자신은 뺀 오답 후보 중 pred를 통과한 것. */
  function collectDistractors(words, answer, pred) {
    const seen = new Set([answer.en.toLowerCase()]);
    const out = [];
    for (const w of words) {
      if (w.id === answer.id) continue;
      const low = w.en.toLowerCase();
      if (seen.has(low)) continue;
      if (!pred(w)) continue;
      seen.add(low);
      out.push(w);
    }
    return out;
  }

  /**
   * 두 단어가 '서로 비슷한 말'로 표시돼 있나? (빈칸 지문의 exclude를 양방향으로 본다)
   * a의 지문이 b를 exclude하거나, b의 지문이 a를 exclude하면 true.
   * 사람이 지문을 쓰다가 한쪽에만 적어 둔 경우가 많아서(예: previous↔former, vocation→task) 한쪽만 보면 놓친다.
   * clozeMap: prepareSet().cloze (Map: wordId → {exclude:Set}). 없으면 false.
   */
  function clozeExcludesPair(clozeMap, aId, bId) {
    if (!clozeMap || typeof clozeMap.get !== "function") return false;
    const a = clozeMap.get(aId);
    const b = clozeMap.get(bId);
    return !!((a && a.exclude && a.exclude.has(bId)) || (b && b.exclude && b.exclude.has(aId)));
  }

  /**
   * 뜻 문제: ① 물어보는 뜻(sense)과 같은 한국어 뜻을 가진 단어, ② 정답과 '비슷한 말'로 표시된 단어
   * (exclude, 양방향 — 한국어 뜻 낱말이 달라도 previous/former처럼 뜻이 겹치는 것)는 오답이 될 수 없다.
   */
  function meaningDistractors(words, answer, sense, clozeMap) {
    return collectDistractors(
      words,
      answer,
      (w) => !clozeExcludesPair(clozeMap, answer.id, w.id) && !w.meanings.some((m) => meaningTokens(m).some((t) => sense.tokens.includes(t)))
    );
  }

  /** 빈칸 문제: exclude에 든 단어와, 지문에 이미 낱말로 보이는 단어는 오답이 될 수 없다. */
  function clozeDistractors(words, answer, cz) {
    return collectDistractors(words, answer, (w) => !cz.exclude.has(w.id) && !containsWord(cz.text, w.en));
  }

  const OPTION_COUNT = 5;
  const NEED = OPTION_COUNT - 1;

  /** 단어마다 '뜻 문제로 낼 수 있나 / 빈칸 문제로 낼 수 있나'를 계산한다. */
  function analyzeSet(prepared) {
    const meaning = new Map(); // id → [{text,tokens,pool}] (오답 후보가 충분한 뜻만)
    const clozeOk = new Map(); // id → {cz,pool}
    for (const w of prepared.words) {
      const senses = [];
      for (const text of w.meanings) {
        const tokens = meaningTokens(text);
        if (!tokens.length) continue;
        const sense = { text, tokens };
        const pool = meaningDistractors(prepared.words, w, sense, prepared.cloze);
        if (pool.length >= NEED) senses.push({ text, tokens, pool });
      }
      if (senses.length) meaning.set(w.id, senses);
      const cz = prepared.cloze.get(w.id);
      if (cz) {
        const pool = clozeDistractors(prepared.words, w, cz);
        if (pool.length >= NEED) clozeOk.set(w.id, { cz, pool });
      }
    }
    return { meaning, cloze: clozeOk };
  }

  /** 뜻 문제 단어 m개, 빈칸 문제 단어 c개를 서로 겹치지 않게 뽑는다. 불가능하면 null. */
  function pickDisjoint(meaningIds, clozeIds, m, c, rng) {
    const inM = new Set(meaningIds);
    const inC = new Set(clozeIds);
    for (let t = 0; t < 40; t++) {
      const cl = shuffle(clozeIds, rng).slice(0, c);
      if (cl.length < c) break;
      const used = new Set(cl);
      const me = shuffle(meaningIds.filter((id) => !used.has(id)), rng).slice(0, m);
      if (me.length === m) return { meaning: me, cloze: cl };
    }
    // 무작위로 안 맞으면(한쪽에만 되는 단어가 많을 때) 한쪽에만 되는 단어를 먼저 배정하는 방법으로 확실히 찾는다.
    const cOnly = shuffle(clozeIds.filter((id) => !inM.has(id)), rng);
    const mOnly = shuffle(meaningIds.filter((id) => !inC.has(id)), rng);
    const both = shuffle(clozeIds.filter((id) => inM.has(id)), rng);
    const x = Math.min(cOnly.length, c);
    const y = Math.min(mOnly.length, m);
    if (c - x + (m - y) > both.length) return null;
    return { cloze: cOnly.slice(0, x).concat(both.slice(0, c - x)), meaning: mOnly.slice(0, y).concat(both.slice(c - x, c - x + m - y)) };
  }

  function shapeWord(w) {
    return { id: w.id, en: w.en, pos: w.pos, meanings: w.meanings.slice(), example_en: w.example_en, example_ko: w.example_ko };
  }

  function makeOptions(answer, pool, rng) {
    const picked = shuffle(pool, rng).slice(0, NEED);
    const options = shuffle([answer].concat(picked), rng).map((w) => ({ id: w.id, en: w.en }));
    return { options, answerIndex: options.findIndex((o) => o.id === answer.id) };
  }

  /**
   * 한 판(10문제)을 만든다. 1~5번 뜻→영어, 6~10번 빈칸→영어. 보기는 항상 5개.
   * 성공: {ok:true, questions:[...]} / 실패: {ok:false, code, message, counts} — 던지지 않는다.
   * opts: {rng, meaningCount=5, clozeCount=5}
   */
  function buildGame(prepared, opts) {
    const o = opts || {};
    const rng = o.rng || Math.random;
    const nM = o.meaningCount == null ? 5 : o.meaningCount;
    const nC = o.clozeCount == null ? 5 : o.clozeCount;
    const an = analyzeSet(prepared);
    const counts = { words: prepared.words.length, meaning: an.meaning.size, cloze: an.cloze.size, need: nM + nC };
    const fail = (code) => ({
      ok: false,
      code,
      counts,
      message: `이 묶음은 아직 퀴즈를 만들 수 없어요. 문제로 쓸 수 있는 단어가 부족해요 (단어 ${counts.words}개, 뜻 문제 ${counts.meaning}개·빈칸 문제 ${counts.cloze}개 가능, 서로 다른 단어 ${counts.need}개가 필요해요). 부모님께 알려 주세요.`,
    });
    if (counts.words < nM + nC) return fail("too-few-words");
    const pick = pickDisjoint([...an.meaning.keys()], [...an.cloze.keys()], nM, nC, rng);
    if (!pick) return fail("not-enough-usable");

    const questions = [];
    for (const id of pick.meaning) {
      const w = prepared.byId.get(id);
      const sense = shuffle(an.meaning.get(id), rng)[0];
      const { options, answerIndex } = makeOptions(w, sense.pool, rng);
      questions.push({ type: "meaning", wordId: id, sense: sense.text, options, answerIndex, word: shapeWord(w) });
    }
    for (const id of pick.cloze) {
      const w = prepared.byId.get(id);
      const { cz, pool } = an.cloze.get(id);
      const { options, answerIndex } = makeOptions(w, pool, rng);
      questions.push({ type: "cloze", wordId: id, text: cz.text, before: cz.before, after: cz.after, ko: cz.ko, options, answerIndex, word: shapeWord(w) });
    }
    questions.forEach((q, i) => { q.n = i + 1; });
    return { ok: true, questions, counts };
  }

  /* ───────── 별명 · 시간 ───────── */
  const NICK_MAX = 12;

  /** 앞뒤 공백 제거·연속 공백 하나로·NFC. 1~12글자(코드포인트 기준). */
  function cleanNickname(raw) {
    const v = String(raw == null ? "" : raw).normalize("NFC").replace(/\s+/g, " ").trim();
    const len = Array.from(v).length;
    if (!len) return { ok: false, reason: "empty", message: "별명을 적어 주세요." };
    if (len > NICK_MAX) return { ok: false, reason: "long", message: `별명은 ${NICK_MAX}글자까지예요.` };
    if (/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e]/.test(v)) return { ok: false, reason: "chars", message: "쓸 수 없는 글자가 들어 있어요." };
    return { ok: true, value: v };
  }

  const pad2 = (n) => String(n).padStart(2, "0");

  /** 밀리초 → 한국 시간(UTC+9, 서머타임 없음) 'YYYY-MM-DD HH:mm'. */
  function formatKST(ms) {
    const d = new Date(ms + 9 * 3600 * 1000);
    return `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())} ${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}`;
  }

  /** 부모님이 친 날짜·시간을 'YYYY-MM-DD HH:mm'로 맞춘다 ('T', '/', '.', 한 자리 월·일·시 허용). 이상하면 null. */
  function normalizeDateTime(input) {
    const s = String(input == null ? "" : input).trim().replace(/[T\s]+/, " ").replace(/\s+/g, " ");
    const m = /^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2}) (\d{1,2}):(\d{2})$/.exec(s);
    if (!m) return null;
    const [Y, M, D, h, mi] = m.slice(1).map(Number);
    if (M < 1 || M > 12 || h > 23 || mi > 59 || D < 1) return null;
    const dim = new Date(Date.UTC(Y, M, 0)).getUTCDate();
    if (D > dim) return null;
    return `${Y}-${pad2(M)}-${pad2(D)} ${pad2(h)}:${pad2(mi)}`;
  }

  /* ───────── SHA-256 (crypto.subtle이 없을 때를 위한 순수 JS) ───────── */
  const K = new Uint32Array([
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
  ]);

  function sha256Pure(bytes) {
    const len = bytes.length;
    const total = (((len + 9 + 63) >> 6) << 6);
    const buf = new Uint8Array(total);
    buf.set(bytes);
    buf[len] = 0x80;
    const dv = new DataView(buf.buffer);
    dv.setUint32(total - 8, Math.floor((len * 8) / 0x100000000), false);
    dv.setUint32(total - 4, (len * 8) >>> 0, false);
    const H = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
    const W = new Uint32Array(64);
    const rotr = (x, n) => (x >>> n) | (x << (32 - n));
    for (let off = 0; off < total; off += 64) {
      for (let i = 0; i < 16; i++) W[i] = dv.getUint32(off + i * 4, false);
      for (let i = 16; i < 64; i++) {
        const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3);
        const s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10);
        W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, h] = H;
      for (let i = 0; i < 64; i++) {
        const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const ch = (e & f) ^ (~e & g);
        const t1 = (h + S1 + ch + K[i] + W[i]) >>> 0;
        const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const maj = (a & b) ^ (a & c) ^ (b & c);
        const t2 = (S0 + maj) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; H[5] += f; H[6] += g; H[7] += h;
    }
    const out = new Uint8Array(32);
    const odv = new DataView(out.buffer);
    for (let i = 0; i < 8; i++) odv.setUint32(i * 4, H[i], false);
    return out;
  }

  /** 문자열의 SHA-256(32바이트). crypto.subtle이 있으면 그걸, 없으면 순수 JS를 쓴다. 결과는 같다. */
  async function sha256(text) {
    const data = new TextEncoder().encode(text);
    const c = typeof globalThis !== "undefined" ? globalThis.crypto : null;
    if (c && c.subtle && typeof c.subtle.digest === "function") {
      try {
        return new Uint8Array(await c.subtle.digest("SHA-256", data));
      } catch (e) { /* 안전하지 않은 주소 등에서 막히면 아래 순수 JS로 */ }
    }
    return sha256Pure(data);
  }

  /* ───────── 쿠폰 일련번호 RBX-AAAA-BBBB-CCCC-DDDD ───────── */
  // 헷갈리는 0/O/1/I가 없는 32글자(24 글자 + 숫자 2~9). 32라서 바이트 & 31이 치우침 없이 고르다.
  const ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  // 이 값은 페이지 안에 그대로 들어 있어서, 마음먹고 소스를 읽는 사람은 가짜 번호를 만들 수 있다(가족 쿠폰이라 괜찮다고 본 선택).
  const SALT = "eq-family-coupon/v1/robux100";
  const SERIAL_RE = /^RBX-([A-Z2-9]{4})-([A-Z2-9]{4})-([A-Z2-9]{4})-([A-Z2-9]{4})$/;

  function randomBytes(n) {
    const out = new Uint8Array(n);
    const c = typeof globalThis !== "undefined" ? globalThis.crypto : null;
    if (c && typeof c.getRandomValues === "function") c.getRandomValues(out);
    else for (let i = 0; i < n; i++) out[i] = Math.floor(Math.random() * 256); // crypto가 없는 아주 낡은 환경
    return out;
  }

  const toChars = (bytes) => Array.from(bytes, (b) => ALPHABET[b & 31]).join("");

  /** D 네 글자: SHA-256(SALT + A+B+C + 별명 + 'YYYY-MM-DD HH:mm')의 앞 4바이트. abc는 하이픈 없는 12글자. */
  async function checksumChars(abc, nickname, at) {
    const digest = await sha256(SALT + abc + nickname + at);
    return toChars(digest.subarray(0, 4));
  }

  /** 새 쿠폰 번호. nickname은 cleanNickname을 거친 값, at은 'YYYY-MM-DD HH:mm'. random(n)은 테스트용으로 바꿀 수 있다. */
  async function makeSerial(nickname, at, random) {
    const abc = toChars((random || randomBytes)(12));
    const d = await checksumChars(abc, nickname, at);
    return `RBX-${abc.slice(0, 4)}-${abc.slice(4, 8)}-${abc.slice(8, 12)}-${d}`;
  }

  /** 'rbx 1234…' 처럼 소문자·공백·하이픈 없음도 받아서 'RBX-XXXX-XXXX-XXXX-XXXX'로. 아니면 null. */
  function normalizeSerial(input) {
    const s = String(input == null ? "" : input).toUpperCase().replace(/[\s\-_]+/g, "");
    if (!/^RBX[A-Z2-9]{16}$/.test(s)) return null;
    const b = s.slice(3);
    return `RBX-${b.slice(0, 4)}-${b.slice(4, 8)}-${b.slice(8, 12)}-${b.slice(12, 16)}`;
  }

  /** 부모님 확인: 번호·별명·날짜시간으로 D 글자를 다시 계산해 본다. {ok, reason, message} */
  async function verifySerial(serialInput, nicknameInput, dateTimeInput) {
    const serial = normalizeSerial(serialInput);
    if (!serial) return { ok: false, reason: "format", message: "일련번호 모양이 달라요. RBX-XXXX-XXXX-XXXX-XXXX 처럼 적어 주세요." };
    const nick = cleanNickname(nicknameInput);
    if (!nick.ok) return { ok: false, reason: "nick", message: "별명을 팝업에 적힌 그대로 적어 주세요." };
    const at = normalizeDateTime(dateTimeInput);
    if (!at) return { ok: false, reason: "datetime", message: "날짜·시간은 2026-12-17 23:40 처럼 적어 주세요." };
    const m = SERIAL_RE.exec(serial);
    const abc = m[1] + m[2] + m[3];
    const d = await checksumChars(abc, nick.value, at);
    if (d !== m[4]) return { ok: false, reason: "mismatch", message: "맞지 않는 쿠폰이에요. 별명과 날짜·시간이 팝업에 나온 것과 똑같은지 확인해 주세요." };
    return { ok: true, reason: "ok", message: "맞는 쿠폰이에요!", serial, nickname: nick.value, at };
  }

  /* ───────── 저장소: '접근 오류'와 '깨진 값'을 따로 다룬다 ─────────
   * getStorage: () => Storage (예: () => window.localStorage). 접근만 해도 던지는 브라우저가 있어(사생활 보호 모드·쿠키 차단)
   * 가져오는 것까지 try 안에서 한다. 던지지 않는다.
   *  - 접근 오류(꺼내기·넣기·지우기가 던짐, 넣은 값이 읽히지 않음): store.broken = true. 이번 방문 동안만 메모리에 기억한다.
   *  - 깨진 값(JSON이 아님, 또는 isValid가 거부): 저장소는 멀쩡하니 그 키 하나만 지우고 null을 돌려준다. 이후 저장은 그대로 된다. */
  function createStore(getStorage) {
    const store = {
      broken: false,
      resets: [], // 깨져서 지운 키들(디버그·테스트용)
      storage() {
        try {
          const s = getStorage();
          if (!s) throw new Error("no storage");
          return s;
        } catch (e) {
          store.broken = true;
          return null;
        }
      },
      get(key, isValid) {
        const ls = store.storage();
        if (!ls) return null;
        let raw;
        try {
          raw = ls.getItem(key);
        } catch (e) {
          store.broken = true;
          return null;
        }
        if (raw == null || raw === "") return null;
        let value;
        let valid = true;
        try {
          value = JSON.parse(raw);
          if (typeof isValid === "function" && !isValid(value)) valid = false;
        } catch (e) {
          valid = false;
        }
        if (valid) return value;
        store.resets.push(key);
        try {
          ls.removeItem(key);
        } catch (e) {
          store.broken = true;
        }
        return null;
      },
      /** 성공하면 true. 넣은 뒤 다시 읽어 같은지 확인한다(조용히 안 저장되는 환경 대비). */
      set(key, value) {
        const ls = store.storage();
        if (!ls) return false;
        try {
          const text = JSON.stringify(value);
          ls.setItem(key, text);
          if (ls.getItem(key) !== text) throw new Error("not stored");
          return true;
        } catch (e) {
          store.broken = true;
          return false;
        }
      },
    };
    return store;
  }

  /* ───────── 기록 (이 기기에서 100 로벅스를 받은 기록, 최근 20개) ───────── */
  const MAX_RECORDS = 20;

  /** localStorage에서 읽은 값(믿을 수 없음)을 모양이 맞는 기록만 남겨 최대 20개로. */
  function sanitizeRecords(list) {
    if (!Array.isArray(list)) return [];
    const out = [];
    for (const r of list) {
      if (!r || typeof r !== "object") continue;
      const nick = typeof r.nick === "string" ? r.nick : "";
      const at = typeof r.at === "string" ? r.at : "";
      if (!nick || !at || !normalizeSerial(r.serial)) continue;
      out.push({
        nick: nick.slice(0, 40),
        at: at.slice(0, 16),
        setKey: typeof r.setKey === "string" ? r.setKey.slice(0, 40) : "",
        setLabel: typeof r.setLabel === "string" ? r.setLabel.slice(0, 40) : "",
        score: Number.isFinite(r.score) ? r.score : 0,
        serial: normalizeSerial(r.serial),
      });
      if (out.length >= MAX_RECORDS) break;
    }
    return out;
  }

  /** 새 기록을 맨 앞에 넣고 20개만 남긴 새 배열. */
  function addRecord(records, rec) {
    return [rec].concat(records).slice(0, MAX_RECORDS);
  }

  function bannerText(rec) {
    return `🎉 ${rec.nick}님이 ${rec.at}에 100 로벅스를 받았어요!`;
  }

  const EMPTY_BANNER = "아직 100 로벅스를 받은 친구가 없어요. 9개 이상 맞히면 여기에 이름이 날아다녀요!";
  const PASS_SCORE = 9;

  return {
    OPTION_COUNT, PASS_SCORE, NICK_MAX, MAX_RECORDS, ALPHABET, SALT, EMPTY_BANNER,
    parseSetFolder, sortSets, shuffle, meaningTokens, containsWord, prepareSet, analyzeSet, buildGame,
    meaningDistractors, clozeDistractors, clozeExcludesPair,
    cleanNickname, formatKST, normalizeDateTime,
    sha256Pure, sha256, makeSerial, normalizeSerial, verifySerial, checksumChars,
    sanitizeRecords, addRecord, bannerText, createStore,
  };
});
