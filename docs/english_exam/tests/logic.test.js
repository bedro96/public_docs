"use strict";
// 순수 로직 테스트: `node --test tests/` (docs/english_exam 에서)
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const nodeCrypto = require("node:crypto");
const L = require("../logic.js");

const FIX = path.join(__dirname, "fixtures");
const loadSet = (key) => {
  const d = path.join(FIX, key, "data");
  return L.prepareSet(JSON.parse(fs.readFileSync(path.join(d, "words.json"), "utf8")), JSON.parse(fs.readFileSync(path.join(d, "cloze.json"), "utf8")));
};
// 씨앗이 같으면 같은 결과를 내는 작은 난수 생성기(mulberry32)
const seeded = (seed) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};
const PLAYABLE = ["day3_4", "day5_6", "day10_11"];

/* ───────── 라벨 · 정렬 ───────── */
test("parseSetFolder: day3_4 → 'Day3 and 4', 이상한 이름은 null", () => {
  assert.deepEqual(L.parseSetFolder("day3_4"), { key: "day3_4", a: 3, b: 4, label: "Day3 and 4" });
  assert.equal(L.parseSetFolder("day5_6").label, "Day5 and 6");
  assert.equal(L.parseSetFolder("day10_11").label, "Day10 and 11");
  assert.equal(L.parseSetFolder("day03_04").label, "Day3 and 4", "앞의 0은 지운다");
  for (const bad of ["day3", "Day3_4", "day3_4x", "day_3_4", "day3-4", "day3_4_5", "xday3_4", "", "source", "ocr"]) assert.equal(L.parseSetFolder(bad), null, bad);
});

test("sortSets: 숫자 순서(day10은 day7 뒤)", () => {
  const sets = ["day10_11", "day5_6", "day7_8", "day3_4", "day12_13"].map(L.parseSetFolder);
  assert.deepEqual(L.sortSets(sets).map((s) => s.label), ["Day3 and 4", "Day5 and 6", "Day7 and 8", "Day10 and 11", "Day12 and 13"]);
});

/* ───────── 뜻 비교 ───────── */
test("meaningTokens: 괄호 설명과 쉼표 뜻을 걷어 낸다", () => {
  assert.deepEqual(L.meaningTokens("(날짜·시간 등을) 정하다"), ["정하다"]);
  assert.deepEqual(L.meaningTokens("고치다"), ["고치다"]);
  assert.deepEqual(L.meaningTokens("고치다, 수리하다"), ["고치다", "수리하다"]);
  assert.deepEqual(L.meaningTokens("  고 치다 "), ["고치다"]);
  assert.deepEqual(L.meaningTokens("(동물의) 발"), ["발"]);
  assert.deepEqual(L.meaningTokens("(괄호뿐)"), ["괄호뿐"]);
  assert.deepEqual(L.meaningTokens(""), []);
  assert.deepEqual(L.meaningTokens(null), []);
});

test("containsWord: 낱말 단위로만 찾는다", () => {
  assert.equal(L.containsWord("He felt envious today.", "envious"), true);
  assert.equal(L.containsWord("ENVIOUS!", "envious"), true);
  assert.equal(L.containsWord("He felt unenvious.", "envious"), false);
  assert.equal(L.containsWord("a look after b", "look after"), true);
});

/* ───────── prepareSet ───────── */
test("prepareSet: 망가진 데이터에도 던지지 않고 issues에 이유를 남긴다", () => {
  const p = L.prepareSet(
    [{ id: "a", en: "cat", meanings: ["고양이"] }, { id: "a", en: "dup" }, { en: "noid" }, null, { id: "b", en: "dog", meanings: [] }, { id: "c", en: "Cat", meanings: ["고양이2"] }],
    [
      { word: "a", text: "I see a ____ and a ____.", ko: "x", exclude: [] },
      { word: "zzz", text: "A ____ b.", ko: "", exclude: [] },
      { word: "b", text: "No blank here.", ko: "", exclude: [] },
      { word: "c", text: "The Cat is a ____ cat.", ko: "고양이", exclude: ["nope", "a"] },
    ]
  );
  assert.deepEqual(p.words.map((w) => w.id), ["a", "b", "c"]);
  assert.equal(p.cloze.size, 1);
  assert.deepEqual([...p.cloze.get("c").exclude], ["a"]);
  const joined = p.issues.join("\n");
  for (const needle of ["id 중복 a", "id 또는 en이 없어", "뜻이 비어", "빈칸(____)이 2곳", "words.json에 없는 단어 id (zzz)", "빈칸(____)이 0곳", "exclude에 없는 id (nope)", "정답 단어가 그대로"]) {
    assert.ok(joined.includes(needle), "issues에 있어야 함: " + needle + "\n" + joined);
  }
  for (const junk of [null, undefined, {}, "x", 3]) assert.doesNotThrow(() => L.prepareSet(junk, junk));
});

test("prepareSet: 번들된 fixture는 문제 없이 읽힌다(이슈 0개)", () => {
  for (const key of PLAYABLE) assert.deepEqual(loadSet(key).issues.filter((s) => !s.includes("뜻 문제에는")), [], key);
});

/* ───────── buildGame ───────── */
function assertGameValid(g, set, ctx) {
  assert.equal(g.ok, true, ctx);
  assert.equal(g.questions.length, 10, ctx);
  const enSet = new Set(set.words.map((w) => w.en));
  g.questions.forEach((q, i) => {
    assert.equal(q.n, i + 1, ctx);
    assert.equal(q.type, i < 5 ? "meaning" : "cloze", ctx + ` Q${i + 1} type`);
    assert.equal(q.options.length, 5, ctx + " 보기는 5개");
    assert.equal(new Set(q.options.map((o) => o.en.toLowerCase())).size, 5, ctx + " 보기 철자가 서로 달라야 함");
    assert.equal(new Set(q.options.map((o) => o.id)).size, 5, ctx);
    for (const o of q.options) assert.ok(enSet.has(o.en), ctx + " 보기는 이 묶음 단어에서만: " + o.en);
    assert.ok(q.answerIndex >= 0 && q.answerIndex < 5, ctx);
    assert.equal(q.options[q.answerIndex].id, q.wordId, ctx);
    assert.equal(q.options[q.answerIndex].en, set.byId.get(q.wordId).en, ctx);
    if (q.type === "meaning") {
      const w = set.byId.get(q.wordId);
      assert.ok(w.meanings.includes(q.sense), ctx + " 물어보는 뜻은 그 단어의 뜻 중 하나");
      const st = L.meaningTokens(q.sense);
      for (const o of q.options) {
        if (o.id === q.wordId) continue;
        assert.ok(!L.clozeExcludesPair(set.cloze, q.wordId, o.id), `${ctx} Q${q.n}: '비슷한 말'(exclude, 양방향)로 표시된 ${o.id}가 ${q.wordId}의 뜻 문제 오답으로 나옴`);
        const ow = set.byId.get(o.id);
        for (const m of ow.meanings) {
          for (const t of L.meaningTokens(m)) assert.ok(!st.includes(t), `${ctx} Q${q.n}: 오답 ${o.en}의 뜻 '${m}'이 물어본 뜻 '${q.sense}'와 같다`);
        }
      }
    } else {
      const cz = set.cloze.get(q.wordId);
      assert.ok(cz, ctx);
      assert.equal(q.text, cz.text, ctx);
      assert.equal(q.before + "____" + q.after, cz.text.replace(/_{4,}/, "____"), ctx);
      for (const o of q.options) {
        if (o.id === q.wordId) continue;
        assert.ok(!cz.exclude.has(o.id), `${ctx} Q${q.n}: exclude 단어 ${o.id}가 오답으로 나옴`);
        assert.ok(!L.containsWord(cz.text, o.en), `${ctx} Q${q.n}: 지문에 보이는 단어 ${o.en}가 오답으로 나옴`);
      }
    }
  });
  const ids = g.questions.map((q) => q.wordId);
  assert.equal(new Set(ids).size, 10, ctx + " 문제 단어 10개가 서로 달라야 함(뜻 5 + 빈칸 5 겹침 없음)");
}

test("buildGame: 모든 fixture 묶음에서 300판 — 개수·중복·보기·exclude·뜻 규칙", () => {
  for (const key of PLAYABLE) {
    const set = loadSet(key);
    for (let seed = 1; seed <= 300; seed++) assertGameValid(L.buildGame(set, { rng: seeded(seed) }), set, `${key} seed=${seed}`);
  }
});

test("buildGame: 기본 난수(Math.random)로도 유효", () => {
  const set = loadSet("day3_4");
  for (let i = 0; i < 100; i++) assertGameValid(L.buildGame(set), set, "Math.random #" + i);
});

test("buildGame: 같은 씨앗은 같은 판, 다른 씨앗은 다른 판", () => {
  const set = loadSet("day3_4");
  const sig = (g) => g.questions.map((q) => `${q.wordId}|${q.sense || ""}|${q.options.map((o) => o.id).join(",")}`).join("/");
  assert.equal(sig(L.buildGame(set, { rng: seeded(7) })), sig(L.buildGame(set, { rng: seeded(7) })));
  const sigs = new Set();
  for (let s = 1; s <= 30; s++) sigs.add(sig(L.buildGame(set, { rng: seeded(s) })));
  assert.ok(sigs.size >= 28, "30판 중 거의 모두 달라야 함: " + sigs.size);
  // 어느 단어가 뜻 문제/빈칸 문제로 나오는지도 판마다 달라진다
  const meaningSets = new Set();
  for (let s = 1; s <= 30; s++) meaningSets.add(L.buildGame(set, { rng: seeded(s) }).questions.slice(0, 5).map((q) => q.wordId).sort().join());
  assert.ok(meaningSets.size > 10);
});

test("뜻 문제: 다의어(fix)는 판마다 다른 뜻으로 나온다", () => {
  const set = loadSet("day3_4");
  const senses = new Set();
  for (let s = 1; s <= 600; s++) {
    for (const q of L.buildGame(set, { rng: seeded(s) }).questions) if (q.type === "meaning" && q.wordId === "d4-03-fix") senses.add(q.sense);
  }
  assert.deepEqual([...senses].sort(), ["(날짜·시간 등을) 정하다", "결정하다", "고정시키다", "고치다"].sort());
});

test("뜻 문제: 같은 한국어 뜻(fix↔repair '고치다')도, 비슷한 말로 표시된(exclude) 쌍도 오답으로 안 나온다 — 그래도 상관없는 단어는 나온다", () => {
  const set = loadSet("day3_4");
  // fixture에서 fix와 repair는 서로 exclude에 적혀 있다(같은 뜻 '고치다'도 가짐). adopt/essential은 어느 쪽 exclude에도 없다.
  let fixRepairTogether = 0, fixAskedAdoptShown = 0, repairAskedAdoptShown = 0, fixFixSenseAsked = 0;
  for (let s = 1; s <= 1500; s++) {
    for (const q of L.buildGame(set, { rng: seeded(s) }).questions) {
      if (q.type !== "meaning") continue;
      const ids = q.options.map((o) => o.id);
      if ((q.wordId === "d4-03-fix" && ids.includes("d4-04-repair")) || (q.wordId === "d4-04-repair" && ids.includes("d4-03-fix"))) fixRepairTogether++;
      if (q.wordId === "d4-03-fix") {
        fixFixSenseAsked++;
        if (ids.includes("d4-05-adopt")) fixAskedAdoptShown++;
      }
      if (q.wordId === "d4-04-repair" && ids.includes("d4-05-adopt")) repairAskedAdoptShown++;
    }
  }
  assert.equal(fixRepairTogether, 0);
  assert.ok(fixFixSenseAsked > 50, "fix 뜻 문제가 충분히 나와야 검증이 된다: " + fixFixSenseAsked);
  assert.ok(fixAskedAdoptShown > 0 && repairAskedAdoptShown > 0, "exclude에 없는 단어까지 과하게 빼면 안 된다");
});

/* ───────── 비슷한 말(exclude) — 양방향 ───────── */
// 한쪽 지문에만 적혀 있어도 서로 오답이 되면 안 된다. 실제 day3_4 데이터에서 QA가 찾은 쌍을 그대로 옮겼다.
//   previous ↔ former   (이전의 / 전의·과거의 — 한국어 낱말은 다르지만 뜻이 겹침)
//   vocation → career, task, craft   (task 쪽 지문에는 exclude가 없음 = 한쪽 방향만 적힌 경우)
function pairsSet() {
  const fillers = ["pen", "map", "sun", "tea", "box", "cup", "dog", "hat"].map((en, i) => ({ id: "f" + i, en, meanings: ["채움" + i] }));
  const words = [
    { id: "d4-previous", en: "previous", meanings: ["이전의", "바로 앞의"] },
    { id: "d4-former", en: "former", meanings: ["전의", "과거의"] },
    { id: "d4-vocation", en: "vocation", meanings: ["직업", "천직", "소명"] },
    { id: "d4-career", en: "career", meanings: ["경력", "직장 생활", "직업"] },
    { id: "d4-task", en: "task", meanings: ["일", "과업"] },
    { id: "d3-craft", en: "craft", meanings: ["공예(품)", "수공예", "정교하게 만들다"] },
  ].concat(fillers);
  const cz = (word, exclude) => ({ word, text: `A ____ sentence for ${word}.`, ko: "", exclude });
  const cloze = [
    cz("d4-previous", ["d4-former"]),
    cz("d4-former", ["d4-previous"]),
    cz("d4-vocation", ["d4-career", "d4-task", "d3-craft"]),
    cz("d4-career", ["d4-vocation"]),
    cz("d4-task", []), // task의 지문에는 아무것도 안 적혀 있다
    cz("d3-craft", []), // craft도
  ];
  return L.prepareSet(words, cloze);
}

test("clozeExcludesPair: 어느 쪽 지문에 적혀 있든 true, 상관없으면 false, 지도가 없어도 던지지 않는다", () => {
  const p = pairsSet();
  const yes = (a, b) => L.clozeExcludesPair(p.cloze, a, b);
  assert.equal(yes("d4-vocation", "d4-task"), true, "vocation의 exclude");
  assert.equal(yes("d4-task", "d4-vocation"), true, "순서를 바꿔도(task의 지문엔 없지만) 같다");
  assert.equal(yes("d3-craft", "d4-vocation"), true);
  assert.equal(yes("d4-previous", "d4-former"), true);
  assert.equal(yes("d4-former", "d4-previous"), true);
  assert.equal(yes("d4-task", "d3-craft"), false, "둘 다 서로를 적지 않았다");
  assert.equal(yes("d4-previous", "d4-career"), false);
  assert.equal(yes("d4-previous", "f0"), false);
  assert.equal(yes("nope", "d4-former"), false);
  assert.equal(L.clozeExcludesPair(null, "a", "b"), false);
  assert.equal(L.clozeExcludesPair(undefined, "a", "b"), false);
  assert.equal(L.clozeExcludesPair({}, "a", "b"), false);
});

test("뜻 문제 오답 후보(pool): previous/former, vocation/career/task/craft는 어느 방향으로 물어도 서로 빠진다", () => {
  const p = pairsSet();
  const an = L.analyzeSet(p);
  const poolOf = (id) => an.meaning.get(id).flatMap((s) => s.pool.map((w) => w.id));
  const never = (a, b) => {
    assert.ok(!poolOf(a).includes(b), `${a} 문제에 ${b}가 오답 후보로 남아 있다`);
    assert.ok(!poolOf(b).includes(a), `${b} 문제에 ${a}가 오답 후보로 남아 있다`);
  };
  never("d4-previous", "d4-former");
  never("d4-vocation", "d4-career");
  never("d4-vocation", "d4-task");
  never("d4-vocation", "d3-craft");
  // 한쪽에만 적힌 쌍(task의 지문엔 vocation이 없다)도 task 문제에서 빠진다 — 이게 이번에 고친 부분
  assert.ok(!poolOf("d4-task").includes("d4-vocation"));
  assert.ok(!poolOf("d3-craft").includes("d4-vocation"));
  // 상관없는 단어는 그대로 남는다(과하게 빼지 않는다)
  assert.ok(poolOf("d4-previous").includes("d4-task") && poolOf("d4-previous").includes("d4-career") && poolOf("d4-previous").includes("f3"));
  assert.ok(poolOf("d4-task").includes("d3-craft") && poolOf("d4-task").includes("d4-career"));
  // 옛 규칙(한국어 뜻 낱말만 비교)이었다면 previous 문제에 former가 나올 수 있었다는 것도 확인: 낱말 겹침이 없다.
  const prev = p.byId.get("d4-previous");
  const former = p.byId.get("d4-former");
  const tokens = (w) => w.meanings.flatMap(L.meaningTokens);
  assert.equal(tokens(prev).filter((t) => tokens(former).includes(t)).length, 0);
  const legacy = L.meaningDistractors(p.words, prev, { text: "이전의", tokens: ["이전의"] }); // clozeMap 없이 = 옛 규칙
  assert.ok(legacy.some((w) => w.id === "d4-former"), "(옛 규칙이면 former가 나옴)");
});

test("뜻 문제 게임 전체: 위 쌍이 한 문제의 보기에 같이 나오는 일이 없다(합성 묶음, 4000판)", () => {
  const p = pairsSet();
  // 지문에 '비슷한 말'로 적힌 쌍만(career↔craft, task↔career 등은 어디에도 적혀 있지 않으니 같이 나와도 된다)
  const pairs = [["d4-previous", "d4-former"], ["d4-vocation", "d4-career"], ["d4-vocation", "d4-task"], ["d4-vocation", "d3-craft"]];
  let asked = 0, unrelatedTogether = 0;
  for (let s = 1; s <= 4000; s++) {
    const g = L.buildGame(p, { rng: seeded(s), meaningCount: 5, clozeCount: 5 });
    if (!g.ok) continue;
    for (const q of g.questions) {
      if (q.type !== "meaning") continue;
      const ids = q.options.map((o) => o.id);
      for (const [a, b] of pairs) {
        if (q.wordId !== a && q.wordId !== b) continue;
        asked++;
        const other = q.wordId === a ? b : a;
        assert.ok(!ids.includes(other), `${q.wordId} 문제(${q.sense})에 비슷한 말 ${other} 가 오답으로 나옴`);
      }
      if (q.wordId === "d4-task" && ids.includes("d4-career")) unrelatedTogether++;
    }
  }
  assert.ok(asked > 200, "검증할 문제가 충분히 나와야 한다: " + asked);
  assert.ok(unrelatedTogether > 0, "적혀 있지 않은 쌍(task/career)은 여전히 같이 나올 수 있어야 한다");
});

const REAL = path.join(__dirname, "..", "day3_4", "data");
test("실제 day3_4 데이터: 뜻 문제 보기에 비슷한 말(exclude, 양방향)이 같이 나오지 않는다 — previous/former, vocation/career/task 포함", { skip: !fs.existsSync(path.join(REAL, "cloze.json")) }, () => {
  const set = L.prepareSet(JSON.parse(fs.readFileSync(path.join(REAL, "words.json"), "utf8")), JSON.parse(fs.readFileSync(path.join(REAL, "cloze.json"), "utf8")));
  assert.deepEqual(set.issues.filter((s) => !s.includes("뜻 문제에는")), []);
  const id = (en) => set.words.find((w) => w.en === en).id;
  // 데이터에 정말 이 쌍들이 있는지(데이터가 바뀌어 테스트가 공허해지는 것 방지)
  for (const [a, b] of [["previous", "former"], ["vocation", "career"], ["vocation", "task"]]) assert.ok(L.clozeExcludesPair(set.cloze, id(a), id(b)), `${a}/${b}`);
  // 분석: 모든 단어가 여전히 뜻 문제로 낼 수 있어야(오답 후보가 4개 이상 남음)
  const an = L.analyzeSet(set);
  assert.equal(an.meaning.size, set.words.length, "뜻 문제를 낼 수 없게 된 단어가 생김");
  for (const [wid, senses] of an.meaning) {
    for (const s of senses) for (const w of s.pool) assert.ok(!L.clozeExcludesPair(set.cloze, wid, w.id), `${wid} 뜻 문제 후보에 ${w.id}`);
  }
  // 게임: 2000판
  const watch = new Set(["previous", "former", "vocation", "career", "task", "craft"].map(id));
  let watched = 0;
  for (let s = 1; s <= 2000; s++) {
    const g = L.buildGame(set, { rng: seeded(s) });
    assertGameValid(g, set, `real seed=${s}`);
    for (const q of g.questions) {
      if (q.type !== "meaning" || !watch.has(q.wordId)) continue;
      watched++;
      const ids = q.options.map((o) => o.id);
      for (const o of ids) if (o !== q.wordId) assert.ok(!L.clozeExcludesPair(set.cloze, q.wordId, o), `${q.wordId} / ${o}`);
    }
  }
  assert.ok(watched > 20, "관심 단어의 뜻 문제가 충분히 나와야 한다: " + watched);
});

test("빈칸 문제: exclude 단어(fix↔repair)는 상대 지문의 오답으로 절대 안 나온다", () => {
  const set = loadSet("day3_4");
  let seen = 0, otherShown = 0;
  for (let s = 1; s <= 1500; s++) {
    for (const q of L.buildGame(set, { rng: seeded(s) }).questions) {
      if (q.type !== "cloze") continue;
      const ids = q.options.map((o) => o.id);
      if (q.wordId === "d4-04-repair") { seen++; assert.ok(!ids.includes("d4-03-fix")); }
      if (q.wordId === "d4-03-fix") { seen++; assert.ok(!ids.includes("d4-04-repair")); }
      // exclude가 비어 있는 단어의 지문에서는 둘 다 오답으로 나올 수 있다
      if (q.wordId === "d4-05-adopt" && ids.includes("d4-03-fix")) otherShown++;
    }
  }
  assert.ok(seen > 50, "fix/repair 빈칸 문제가 충분히 나와야 검증이 된다: " + seen);
  assert.ok(otherShown > 0);
});

test("빈칸 문제: 지문에 이미 보이는 단어는 오답에서 빠진다", () => {
  const p = L.prepareSet(
    "abcdefghijk".split("").map((c, i) => ({ id: "w" + i, en: "word" + c, meanings: ["뜻" + c] })).concat([{ id: "cat", en: "cat", meanings: ["고양이"] }, { id: "dog", en: "dog", meanings: ["개"] }]),
    [{ word: "w0", text: "The cat and the dog saw a ____ near the wordb.", ko: "", exclude: [] }]
  );
  const an = L.analyzeSet(p);
  const pool = an.cloze.get("w0").pool.map((w) => w.en);
  assert.ok(!pool.includes("cat") && !pool.includes("dog") && !pool.includes("wordb"));
  assert.ok(pool.includes("wordc"));
});

test("buildGame: 단어가 모자라면 던지지 않고 이유와 함께 실패한다(day7_8은 6개뿐)", () => {
  const g = L.buildGame(loadSet("day7_8"), { rng: seeded(1) });
  assert.equal(g.ok, false);
  assert.equal(g.code, "too-few-words");
  assert.match(g.message, /단어 6개/);
  assert.match(g.message, /부모님/);
  assert.equal(g.counts.words, 6);
  for (const junk of [L.prepareSet([], []), L.prepareSet(null, null), L.prepareSet([{ id: "a", en: "x" }], [])]) {
    const r = L.buildGame(junk);
    assert.equal(r.ok, false);
    assert.equal(typeof r.message, "string");
  }
});

test("buildGame: 단어는 많아도 쓸 수 있는 문제가 모자라면 'not-enough-usable'", () => {
  // 12개 단어가 모두 같은 뜻 → 뜻 문제의 오답 후보가 없다. 지문도 없음.
  const words = Array.from({ length: 12 }, (_, i) => ({ id: "w" + i, en: "w" + String.fromCharCode(97 + i), meanings: ["같은뜻"] }));
  const g = L.buildGame(L.prepareSet(words, []));
  assert.equal(g.ok, false);
  assert.equal(g.code, "not-enough-usable");
  assert.equal(g.counts.meaning, 0);
});

test("buildGame: 뜻 전용/빈칸 전용 단어가 섞여도(까다로운 배정) 유효한 판을 만든다", () => {
  // 단어 12개: 4개는 뜻만(지문 없음), 4개는 빈칸만(뜻 없음), 4개는 둘 다 → 한쪽에만 되는 단어를 먼저 넣어야 풀린다.
  const words = [];
  const cloze = [];
  const mk = (id, en, meanings, withCloze) => {
    words.push({ id, en, meanings });
    if (withCloze) cloze.push({ word: id, text: `This story needs a ____ today, not tomorrow ${id}.`, ko: "", exclude: [] });
  };
  for (let i = 0; i < 4; i++) mk("m" + i, "mono" + String.fromCharCode(97 + i), ["뜻m" + i], false);
  for (let i = 0; i < 4; i++) mk("c" + i, "clo" + String.fromCharCode(97 + i), [], true);
  for (let i = 0; i < 4; i++) mk("b" + i, "both" + String.fromCharCode(97 + i), ["뜻b" + i], true);
  const set = L.prepareSet(words, cloze);
  for (let s = 1; s <= 200; s++) {
    const g = L.buildGame(set, { rng: seeded(s) });
    assert.equal(g.ok, true, "seed " + s);
    assert.equal(new Set(g.questions.map((q) => q.wordId)).size, 10);
    for (const q of g.questions) {
      if (q.type === "meaning") assert.ok(set.byId.get(q.wordId).meanings.length);
      else assert.ok(set.cloze.has(q.wordId));
    }
  }
});

/* ───────── 별명 · 시간 ───────── */
test("cleanNickname: 1~12글자, 공백 정리, 코드포인트 기준, NFC", () => {
  assert.deepEqual(L.cleanNickname("  민수  "), { ok: true, value: "민수" });
  assert.equal(L.cleanNickname("a   b").value, "a b");
  assert.equal(L.cleanNickname("").ok, false);
  assert.equal(L.cleanNickname("   ").reason, "empty");
  assert.equal(L.cleanNickname(null).reason, "empty");
  assert.equal(L.cleanNickname("123456789012").ok, true);
  assert.equal(L.cleanNickname("1234567890123").reason, "long");
  assert.equal(L.cleanNickname("😀".repeat(12)).ok, true, "이모지는 한 글자로 센다");
  assert.equal(L.cleanNickname("😀".repeat(13)).ok, false);
  assert.equal(L.cleanNickname("a\u0000b").reason, "chars");
  assert.equal(L.cleanNickname("\u200b\u200b").reason, "chars");
  assert.equal(L.cleanNickname("한글".normalize("NFD")).value, "한글", "자모가 풀려 있어도 합친다");
  assert.equal(L.cleanNickname("<b>x</b>").ok, true, "HTML처럼 보여도 글자일 뿐(표시는 textContent로만)");
});

test("formatKST: 한국 시간(UTC+9)", () => {
  assert.equal(L.formatKST(Date.UTC(2026, 11, 17, 14, 40)), "2026-12-17 23:40");
  assert.equal(L.formatKST(Date.UTC(2026, 11, 31, 15, 30)), "2027-01-01 00:30");
  assert.equal(L.formatKST(Date.UTC(2026, 0, 5, 0, 5)), "2026-01-05 09:05");
  assert.equal(L.formatKST(Date.UTC(2024, 1, 29, 14, 59)), "2024-02-29 23:59");
  assert.match(L.formatKST(Date.now()), /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/);
});

test("normalizeDateTime: 부모님이 조금 다르게 적어도 받아 주되, 말이 안 되는 날짜는 거른다", () => {
  assert.equal(L.normalizeDateTime("2026-12-17 23:40"), "2026-12-17 23:40");
  assert.equal(L.normalizeDateTime(" 2026-12-17T23:40 "), "2026-12-17 23:40");
  assert.equal(L.normalizeDateTime("2026/1/5  9:05"), "2026-01-05 09:05");
  assert.equal(L.normalizeDateTime("2026.12.17 07:00"), "2026-12-17 07:00");
  for (const bad of ["2026-13-01 10:00", "2026-02-30 10:00", "2026-12-17 24:00", "2026-12-17 10:60", "2026-12-17", "23:40", "", null, "2026-12-00 10:00", "26-12-17 10:00"]) assert.equal(L.normalizeDateTime(bad), null, String(bad));
  assert.equal(L.normalizeDateTime("2028-02-29 10:00"), "2028-02-29 10:00");
  assert.equal(L.normalizeDateTime("2027-02-29 10:00"), null);
});

/* ───────── SHA-256 ───────── */
const hex = (u8) => Buffer.from(u8).toString("hex");
test("sha256Pure: 표준 시험값과 node crypto 결과가 같다(블록 경계 포함)", async () => {
  const enc = new TextEncoder();
  assert.equal(hex(L.sha256Pure(enc.encode(""))), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  assert.equal(hex(L.sha256Pure(enc.encode("abc"))), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert.equal(hex(L.sha256Pure(enc.encode("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"))), "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
  for (const n of [1, 54, 55, 56, 57, 63, 64, 65, 119, 120, 127, 128, 129, 1000]) {
    const s = "가a".repeat(n).slice(0, n * 2);
    const want = nodeCrypto.createHash("sha256").update(s, "utf8").digest("hex");
    assert.equal(hex(L.sha256Pure(enc.encode(s))), want, "len " + n);
    assert.equal(hex(await L.sha256(s)), want, "subtle len " + n);
  }
});

/* ───────── 쿠폰 일련번호 ───────── */
const AT = "2026-12-17 23:40";
const fixedRandom = (seed) => { const r = seeded(seed); return (n) => Uint8Array.from({ length: n }, () => Math.floor(r() * 256)); };

test("makeSerial: 형식 RBX-AAAA-BBBB-CCCC-DDDD, 헷갈리는 글자(0 O 1 I) 없음", async () => {
  assert.equal(L.ALPHABET.length, 32);
  for (const ch of "01OI") assert.ok(!L.ALPHABET.includes(ch));
  assert.equal(new Set(L.ALPHABET).size, 32);
  const seen = new Set();
  for (let i = 0; i < 300; i++) {
    const s = await L.makeSerial("민수", AT);
    assert.match(s, /^RBX-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}-[A-HJ-NP-Z2-9]{4}$/);
    assert.ok(!/[01OI]/.test(s.slice(4)), s);
    seen.add(s);
  }
  assert.equal(seen.size, 300, "무작위 A~C라 겹치지 않는다");
});

test("체크섬 D: SHA-256(salt + ABC + 별명 + 시각)의 앞 4바이트를 알파벳에 대응 — node crypto로 따로 계산해 비교", async () => {
  const s = await L.makeSerial("Mina", AT, fixedRandom(3));
  const [, a, b, c, d] = /^RBX-(\w{4})-(\w{4})-(\w{4})-(\w{4})$/.exec(s);
  const dig = nodeCrypto.createHash("sha256").update(L.SALT + a + b + c + "Mina" + AT, "utf8").digest();
  const want = Array.from(dig.subarray(0, 4), (x) => L.ALPHABET[x & 31]).join("");
  assert.equal(d, want);
});

test("verifySerial 왕복: 맞는 번호는 통과, 별명·시각·ABC·D 중 하나라도 다르면 실패", async () => {
  const nick = "민수";
  const s = await L.makeSerial(nick, AT, fixedRandom(11));
  const ok = await L.verifySerial(s, nick, AT);
  assert.equal(ok.ok, true);
  assert.equal(ok.serial, s);
  // 입력 표현이 달라도 같은 쿠폰
  assert.equal((await L.verifySerial(s.toLowerCase().replace(/-/g, " "), "  민수 ", "2026-12-17T23:40")).ok, true);
  assert.equal((await L.verifySerial(s.replace(/-/g, ""), nick, "2026/12/17 23:40")).ok, true);
  const bad = async (serial, n, at) => (await L.verifySerial(serial, n, at)).reason;
  assert.equal(await bad(s, "민수2", AT), "mismatch");
  assert.equal(await bad(s, "민", AT), "mismatch");
  assert.equal(await bad(s, nick, "2026-12-17 23:41"), "mismatch");
  assert.equal(await bad(s, nick, "2026-12-18 23:40"), "mismatch");
  // ABC 한 글자 바꾸기 / D 한 글자 바꾸기
  const flip = (ch) => L.ALPHABET[(L.ALPHABET.indexOf(ch) + 1) % 32];
  for (const pos of [4, 5, 9, 14, 15, 19, 20, 22]) {
    const t = s.slice(0, pos) + flip(s[pos]) + s.slice(pos + 1);
    assert.equal(await bad(t, nick, AT), "mismatch", "pos " + pos);
  }
  assert.equal(await bad("RBX-AAAA-BBBB-CCCC", nick, AT), "format");
  assert.equal(await bad("ABC-AAAA-BBBB-CCCC-DDDD", nick, AT), "format");
  assert.equal(await bad("RBX-AAA0-BBBB-CCCC-DDDD", nick, AT), "format", "0은 알파벳에 없다");
  assert.equal(await bad("", nick, AT), "format");
  assert.equal(await bad(s, "", AT), "nick");
  assert.equal(await bad(s, nick, "어제"), "datetime");
});

test("crypto.subtle이 없는 환경에서도 같은 번호가 나오고 검증된다(순수 JS 대체)", async () => {
  const withSubtle = await L.makeSerial("Mina", AT, fixedRandom(5));
  const desc = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { value: { getRandomValues: (a) => a }, configurable: true, writable: true });
  try {
    const noSubtle = await L.makeSerial("Mina", AT, fixedRandom(5));
    assert.equal(noSubtle, withSubtle);
    assert.equal((await L.verifySerial(withSubtle, "Mina", AT)).ok, true);
  } finally {
    if (desc) Object.defineProperty(globalThis, "crypto", desc);
    else delete globalThis.crypto;
  }
});

test("subtle이 있으나 실패해도(안전하지 않은 주소) 순수 JS로 이어진다", async () => {
  const want = await L.makeSerial("Mina", AT, fixedRandom(9));
  const desc = Object.getOwnPropertyDescriptor(globalThis, "crypto");
  Object.defineProperty(globalThis, "crypto", { value: { subtle: { digest: () => Promise.reject(new Error("denied")) } }, configurable: true, writable: true });
  try {
    assert.equal(await L.makeSerial("Mina", AT, fixedRandom(9)), want);
  } finally {
    if (desc) Object.defineProperty(globalThis, "crypto", desc);
  }
});

test("normalizeSerial", () => {
  assert.equal(L.normalizeSerial("rbx abcd efgh jklm npqr"), "RBX-ABCD-EFGH-JKLM-NPQR");
  assert.equal(L.normalizeSerial("RBXABCDEFGHJKLMNPQR"), "RBX-ABCD-EFGH-JKLM-NPQR");
  assert.equal(L.normalizeSerial("RBX-ABCD-EFGH-JKLM-NPQ"), null);
  assert.equal(L.normalizeSerial("RBX-ABCD-EFGH-JKLM-NPQ1"), null);
  assert.equal(L.normalizeSerial(undefined), null);
});

/* ───────── 기록 · 배너 ───────── */
test("기록: 최근 20개만, 새것이 앞, 이상한 값은 버린다", async () => {
  let recs = [];
  for (let i = 0; i < 25; i++) recs = L.addRecord(recs, { nick: "n" + i, at: AT, setKey: "day3_4", setLabel: "Day3 and 4", score: 9, serial: await L.makeSerial("n" + i, AT) });
  assert.equal(recs.length, 20);
  assert.equal(recs[0].nick, "n24");
  assert.equal(recs[19].nick, "n5");
  assert.equal(L.sanitizeRecords(recs).length, 20);
  assert.equal(L.sanitizeRecords(JSON.parse(JSON.stringify(recs.concat(recs)))).length, 20);
  const dirty = [null, 3, "x", {}, { nick: "a", at: AT, serial: "bad" }, { nick: "", at: AT, serial: recs[0].serial }, recs[0], { ...recs[1], score: "9" }];
  const clean = L.sanitizeRecords(dirty);
  assert.equal(clean.length, 2);
  assert.equal(clean[1].score, 0);
  assert.deepEqual(L.sanitizeRecords("x"), []);
  assert.deepEqual(L.sanitizeRecords(null), []);
});

test("bannerText / 빈 배너 문구는 정해진 형식", () => {
  assert.equal(L.bannerText({ nick: "민수", at: "2026-12-17 23:40" }), "🎉 민수님이 2026-12-17 23:40에 100 로벅스를 받았어요!");
  assert.equal(L.EMPTY_BANNER, "아직 100 로벅스를 받은 친구가 없어요. 9개 이상 맞히면 여기에 이름이 날아다녀요!");
  assert.equal(L.PASS_SCORE, 9);
});

/* ───────── 저장소: 접근 오류 vs 깨진 값 ───────── */
// 진짜 Storage처럼 동작하는 가짜. hooks로 getItem/setItem/removeItem을 일부러 망가뜨린다.
function fakeStorage(init, hooks) {
  const m = new Map(Object.entries(init || {}));
  const h = hooks || {};
  return {
    m,
    calls: [],
    getItem(k) { this.calls.push("get:" + k); if (h.get) return h.get(k, m); return m.has(k) ? m.get(k) : null; },
    setItem(k, v) { this.calls.push("set:" + k); if (h.set) return h.set(k, v, m); m.set(k, String(v)); },
    removeItem(k) { this.calls.push("remove:" + k); if (h.remove) return h.remove(k, m); m.delete(k); },
  };
}
const domErr = (name) => Object.assign(new Error(name), { name });

test("createStore: 보통은 저장하고 읽는다", () => {
  const ls = fakeStorage();
  const st = L.createStore(() => ls);
  assert.equal(st.get("a"), null);
  assert.equal(st.set("a", { x: [1, "가"] }), true);
  assert.deepEqual(st.get("a"), { x: [1, "가"] });
  assert.equal(st.broken, false);
  assert.deepEqual(st.resets, []);
});

test("createStore: 깨진 값(JSON이 아님)은 그 키만 지우고 null — 저장소는 계속 쓸 수 있다(broken 아님)", () => {
  const ls = fakeStorage({ "eq.records.v1": "[{not json", "eq.prefs.v1": '{"setKey":"day3_4"}' });
  const st = L.createStore(() => ls);
  assert.equal(st.get("eq.records.v1"), null);
  assert.equal(ls.m.has("eq.records.v1"), false, "깨진 키는 지워졌다");
  assert.equal(ls.m.has("eq.prefs.v1"), true, "다른 키는 건드리지 않는다");
  assert.equal(st.broken, false, "깨진 값은 접근 오류가 아니다");
  assert.deepEqual(st.resets, ["eq.records.v1"]);
  assert.equal(st.set("eq.records.v1", [1]), true, "그 뒤로도 저장이 된다");
  assert.deepEqual(st.get("eq.records.v1"), [1]);
  assert.deepEqual(st.get("eq.prefs.v1"), { setKey: "day3_4" });
});

test("createStore: JSON은 맞아도 모양이 틀리면(isValid 거부) 같은 방식으로 되돌린다", () => {
  const ls = fakeStorage({ r: '{"a":1}', p: "[1,2]", ok: "[1]" });
  const st = L.createStore(() => ls);
  assert.equal(st.get("r", Array.isArray), null);
  assert.equal(ls.m.has("r"), false);
  assert.equal(st.get("p", (v) => v && typeof v === "object" && !Array.isArray(v)), null);
  assert.deepEqual(st.get("ok", Array.isArray), [1]);
  assert.equal(st.broken, false);
  assert.deepEqual(st.resets, ["r", "p"]);
});

test("createStore: 접근 오류(getItem이 던짐)는 broken=true, 던지지 않고 null", () => {
  const ls = fakeStorage({}, { get: () => { throw domErr("SecurityError"); } });
  const st = L.createStore(() => ls);
  assert.equal(st.get("a"), null);
  assert.equal(st.broken, true);
  assert.deepEqual(st.resets, [], "접근 오류는 '깨진 값'으로 세지 않는다");
});

test("createStore: localStorage를 가져오는 것부터 던져도(사생활 보호·쿠키 차단) 던지지 않는다", () => {
  const st = L.createStore(() => { throw domErr("SecurityError"); });
  assert.equal(st.get("a"), null);
  assert.equal(st.set("a", 1), false);
  assert.equal(st.broken, true);
  const st2 = L.createStore(() => null);
  assert.equal(st2.set("a", 1), false);
  assert.equal(st2.broken, true);
});

test("createStore: 넣기가 실패하면(용량 초과) set은 false·broken=true, 이미 있던 값은 읽힌다", () => {
  const ls = fakeStorage({ keep: "[7]" }, { set: () => { throw domErr("QuotaExceededError"); } });
  const st = L.createStore(() => ls);
  assert.equal(st.set("a", 1), false);
  assert.equal(st.broken, true);
  assert.deepEqual(st.get("keep"), [7]);
});

test("createStore: 넣었다는데 다시 읽으면 다른 값(조용히 저장 안 됨)이어도 실패로 본다", () => {
  const ls = fakeStorage({}, { set: () => {} });
  const st = L.createStore(() => ls);
  assert.equal(st.set("a", { n: 1 }), false);
  assert.equal(st.broken, true);
});

test("createStore: 깨진 값을 지우다 removeItem이 던져도 null을 돌려주고 broken=true", () => {
  const ls = fakeStorage({ bad: "{{" }, { remove: () => { throw domErr("SecurityError"); } });
  const st = L.createStore(() => ls);
  assert.equal(st.get("bad"), null);
  assert.equal(st.broken, true);
  assert.deepEqual(st.resets, ["bad"]);
});
