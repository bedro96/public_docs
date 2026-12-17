"use strict";
// 픽셀 그림 데이터 테스트: `node --test "tests/*.test.js"` (docs/english_exam 에서)
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../sprites.js");

const BODY_CHARS = new Set(["b", "d", "l", "a", "k"]); // 얼굴을 올려도 되는 칸(몸·윤곽)
const KNOWN = new Set([".", "k", "w", "p", "t", "y", "h", "b", "d", "l", "a", "e", "f", "s"]);
const isSquare = (rows) => Array.isArray(rows) && rows.length === S.SIZE && rows.every((r) => typeof r === "string" && r.length === S.SIZE);
const badChars = (rows) => rows.join("").split("").filter((ch) => !KNOWN.has(ch));

test("친구는 4종 이상, id·이름이 서로 다르다", () => {
  assert.ok(S.CREATURES.length >= 4, `친구 수 ${S.CREATURES.length}`);
  assert.equal(new Set(S.CREATURES.map((c) => c.id)).size, S.CREATURES.length);
  assert.equal(new Set(S.CREATURES.map((c) => c.name)).size, S.CREATURES.length);
  for (const c of S.CREATURES) {
    assert.ok(/^[a-z]+$/.test(c.id), c.id);
    assert.ok(c.name && c.name.length <= 4, `${c.id}: 이름이 짧고 귀엽게`);
    for (const k of ["b", "d", "l", "a"]) assert.match(c.colors[k], /^#[0-9a-f]{6}$/i, `${c.id}.colors.${k}`);
  }
});

test("모든 친구는 16×16, 아는 글자만 쓰고, 맨 윗줄은 비어 있다(폴짝 1칸 위로)", () => {
  for (const c of S.CREATURES) {
    assert.ok(isSquare(c.rows), `${c.id}: 16줄×16칸`);
    assert.deepEqual(badChars(c.rows), [], `${c.id}: 모르는 글자`);
    assert.equal(c.rows[0], ".".repeat(S.SIZE), `${c.id}: 맨 윗줄은 비어 있어야 폴짝이 잘리지 않는다`);
    assert.equal(c.rows[S.SIZE - 1], ".".repeat(S.SIZE), `${c.id}: 맨 아랫줄은 바닥 그림자 자리`);
    assert.ok(c.rows[S.SIZE - 2].replace(/\./g, "").length > 0, `${c.id}: 발이 바닥 그림자 바로 위에 닿는다`);
  }
});

test("표정(idle·happy·sad) × 두 프레임 모두 16×16이고, 눈·입이 몸 위에 얹힌다", () => {
  for (const c of S.CREATURES) {
    for (const expr of S.EXPRESSIONS) {
      for (const frame of [0, 1]) {
        const rows = S.composeCreature(c, expr, frame);
        assert.ok(isSquare(rows), `${c.id}/${expr}/${frame}`);
        assert.deepEqual(badChars(rows), [], `${c.id}/${expr}/${frame}: 모르는 글자`);
      }
      // 얼굴 칸은 원래 몸(또는 윤곽·얼굴 글자) 위에 그려져야 한다: 허공에 눈이 뜨면 안 된다
      for (const [x, y, ch] of S.facePixels(c, expr)) {
        if (ch === "p" || ch === "t") continue; // 볼터치·눈물은 몸 가장자리에 걸쳐도 된다
        assert.ok(BODY_CHARS.has(c.rows[y][x]), `${c.id}/${expr}: (${x},${y}) '${ch}' 가 몸 밖(${c.rows[y][x]})에 있다`);
      }
    }
    // happy/sad는 idle과 달라야 한다(색만이 아니라 모양으로도 구별)
    const idle = S.composeCreature(c, "idle", 0).join("");
    assert.notEqual(S.composeCreature(c, "happy", 0).join(""), idle, `${c.id}: happy == idle`);
    assert.notEqual(S.composeCreature(c, "sad", 0).join(""), idle, `${c.id}: sad == idle`);
    assert.notEqual(S.composeCreature(c, "sad", 0).join(""), S.composeCreature(c, "happy", 0).join(""), `${c.id}: sad == happy`);
  }
});

test("프레임 1은 프레임 0을 한 칸 위로 옮긴 것(2프레임 폴짝)", () => {
  for (const c of S.CREATURES) {
    const f0 = S.composeCreature(c, "happy", 0);
    const f1 = S.composeCreature(c, "happy", 1);
    assert.notDeepEqual(f0, f1);
    assert.deepEqual(f1.slice(0, S.SIZE - 1), f0.slice(1), `${c.id}: 한 칸 위로`);
    assert.equal(f1[S.SIZE - 1], ".".repeat(S.SIZE));
  }
});

test("그림자는 맨 아랫줄에만 있고 두 프레임이 같다", () => {
  const sh = S.shadowRows();
  assert.ok(isSquare(sh));
  sh.slice(0, S.SIZE - 1).forEach((r) => assert.equal(r, ".".repeat(S.SIZE)));
  assert.ok(sh[S.SIZE - 1].includes("s"));
  assert.deepEqual(badChars(sh), []);
});

test("알 키우기 0~10단계: 0~6은 알/껍데기 그림(16×16), 7 이상은 친구가 자란다", () => {
  assert.equal(S.MAX_STAGE, 10);
  const c = S.CREATURES[0];
  const seen = new Set();
  for (let stage = 0; stage <= 10; stage++) {
    for (const frame of [0, 1]) {
      const r = S.composeEggStage(stage, c, frame);
      if (stage >= 7) {
        assert.equal(r.kind, "pet", `단계 ${stage}`);
        assert.equal(r.rows, null);
      } else {
        assert.equal(r.kind, "egg", `단계 ${stage}`);
        assert.ok(isSquare(r.rows), `단계 ${stage}/${frame}`);
        assert.deepEqual(badChars(r.rows), [], `단계 ${stage}/${frame}: 모르는 글자`);
        if (frame === 0) seen.add(r.rows.join("|"));
      }
    }
  }
  assert.equal(seen.size, 7, "0~6단계 그림이 모두 서로 다르다");
  // 범위 밖은 0~10으로 눌러 담는다
  assert.equal(S.composeEggStage(-5, c, 0).rows.join(), S.composeEggStage(0, c, 0).rows.join());
  assert.equal(S.composeEggStage(99, c, 0).kind, "pet");
});

test("eggScale: 7~10단계에서 점점 커지고 10단계는 1", () => {
  const sc = [7, 8, 9, 10].map(S.eggScale);
  for (let i = 1; i < sc.length; i++) assert.ok(sc[i] > sc[i - 1], sc.join());
  assert.equal(sc[3], 1);
  assert.ok(sc[0] > 0 && sc[0] < 1);
});

test("toRuns: 가로로 이어진 같은 글자는 한 사각형, '.'은 건너뛴다", () => {
  assert.deepEqual(S.toRuns(["..kk.b", "bbb..."]), [
    { x: 2, y: 0, w: 2, ch: "k" },
    { x: 5, y: 0, w: 1, ch: "b" },
    { x: 0, y: 1, w: 3, ch: "b" },
  ]);
  assert.deepEqual(S.toRuns([]), []);
  assert.deepEqual(S.toRuns(["...."]), []);
});

test("colorsFor: 모든 글자에 색이 있다(친구 몸 글자 포함)", () => {
  for (const c of S.CREATURES) {
    const colors = S.colorsFor(c);
    const used = new Set();
    for (const expr of S.EXPRESSIONS) S.composeCreature(c, expr, 0).join("").split("").forEach((ch) => used.add(ch));
    for (const ch of used) if (ch !== ".") assert.ok(colors[ch], `${c.id}: '${ch}' 색 없음`);
  }
  const egg = S.colorsFor(null);
  assert.ok(egg.e && egg.k);
});

test("아이콘: 글자 지도가 같은 길이의 줄로 이뤄지고 색이 정의돼 있다", () => {
  for (const [name, rows] of Object.entries(S.ICONS)) {
    assert.ok(rows.length > 0, name);
    const w = rows[0].length;
    rows.forEach((r, i) => assert.equal(r.length, w, `${name} 줄 ${i}`));
    for (const ch of rows.join("")) if (ch !== ".") assert.ok(S.ICON_COLORS[ch], `${name}: '${ch}' 색 없음`);
  }
  for (const need of ["heart", "spark"]) assert.ok(S.ICONS[need], need);
});
