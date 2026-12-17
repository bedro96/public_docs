/* 픽셀 아트 데이터와 순수 합성 함수 (DOM 없음). 그리는 일은 app.js가 한다.
 * 같은 파일을 `node --test`(tests/sprites.test.js)가 require 하고, build.py가 HTML 안에 넣는다.
 *
 * 모든 그림은 16×16 칸 글자 지도다. 글자 하나가 칸 하나:
 *   . 비어 있음  k 윤곽선(진한 보라)  w 하양  p 볼터치  t 눈물  y 노랑  h 하트
 *   b 몸  d 그늘  l 밝은 곳  a 포인트(귀 속·부리·발)   e 알 껍데기  f 알 무늬 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.EQSprites = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const SIZE = 16;
  const INK = "#2b1d3a";
  const GLOBAL_COLORS = { k: INK, w: "#ffffff", p: "#ff8fb1", t: "#5cc8ff", y: "#ffd23f", h: "#ff4f81", e: "#fff4d6", s: "rgba(43,29,58,0.22)" };

  /* ───────── 친구들 (몸 그림 16줄 + 눈·입 자리) ───────── */
  const CREATURES = [
    {
      id: "blob", name: "몽글이", colors: { b: "#ff7eb6", d: "#e0508f", l: "#ffc6df", a: "#ff4f81" }, ey: 7, my: 10,
      rows: [
        "................",
        "......kkkk......",
        "....kkbbbbkk....",
        "...kbllbbbbbk...",
        "..kbllbbbbbbbk..",
        "..kbbbbbbbbbbk..",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        "..kdbbbbbbbbdk..",
        "..kddddddddddk..",
        "...kkkkkkkkkk...",
        "................",
      ],
    },
    {
      id: "cat", name: "냥이", colors: { b: "#ffab4d", d: "#e07b1f", l: "#ffe3b8", a: "#ff8fa3" }, ey: 7, my: 10,
      rows: [
        "................",
        "..kk........kk..",
        "..kakk....kkak..",
        "..kaabkkkkbaak..",
        "..kbbdbbbbbdbk..",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbllllbbbbk.",
        "..kbbllllllbbk..",
        "..kbbbbbbbbbbk..",
        "...kkkkkkkkkk...",
        "................",
      ],
    },
    {
      id: "chick", name: "삐약이", colors: { b: "#ffe066", d: "#f0b400", l: "#fff6b8", a: "#ff8a3d" }, ey: 7, my: 11, noMouth: true, cheekX: 3,
      rows: [
        "................",
        ".......kk.......",
        "......kbbk......",
        "....kkkbbkkk....",
        "...kbbbbbbbbk...",
        "..kbbbbbbbbbbk..",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kddbbbbbbbbddk.",
        ".kdbbbaaaabbbdk.",
        ".kbbbbbaabbbbbk.",
        ".kbbbbbbbbbbbbk.",
        "..kdbbbbbbbbdk..",
        "...kddddddddk...",
        "....kaakkkkaak..",
        "................",
      ],
    },
    {
      id: "bunny", name: "토토", colors: { b: "#f1e6ff", d: "#c3a8ec", l: "#ffffff", a: "#ff9ec4" }, ey: 8, my: 11,
      rows: [
        "................",
        "....kk....kk....",
        "...kaak..kaak...",
        "...kaak..kaak...",
        "...kaak..kaak...",
        "...kbbkkkkbbk...",
        "..kbbbbbbbbbbk..",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        "..kbbbbbbbbbbk..",
        "..kdbbbbbbbbdk..",
        "...kkkkkkkkkk...",
        "................",
      ],
    },
    {
      id: "dino", name: "콩룡이", colors: { b: "#6fd36f", d: "#3fa84a", l: "#d8f7ad", a: "#ffdf5e" }, ey: 6, my: 9,
      rows: [
        "................",
        "....k...k...k...",
        "...kak.kak.kak..",
        "..kbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbblllllllbbk.",
        ".kbbblllllllbbk.",
        "..kbblllllllbk..",
        "..kddddddddddk..",
        "...kkkkkkkkkk...",
        "................",
      ],
    },
    {
      id: "penguin", name: "뒤뚱이", colors: { b: "#4f74e3", d: "#344fb0", l: "#ffffff", a: "#ffb02e" }, ey: 6, my: 11, noMouth: true,
      rows: [
        "................",
        "......kkkk......",
        "....kkbbbbkk....",
        "...kbbbbbbbbk...",
        "..kbbbbbbbbbbk..",
        "..kbbbbbbbbbbk..",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbbbbbbbbbk.",
        ".kbbbbaaaabbbbk.",
        ".kbbbbbaabbbbbk.",
        ".kdbbllllllbbdk.",
        ".kdbllllllllbdk.",
        "..kdlllllllldk..",
        "..kddllllllddk..",
        "..kaakkkkkkaak..",
        "................",
      ],
    },
  ];

  /* ───────── 표정: 눈·입·볼 (눈 자리 ey, 입 자리 my 기준) ───────── */
  // 모든 그림이 같은 가로 위치(왼눈 x=4~5, 오른눈 x=10~11, 입 x=6~9)를 쓰므로 표정 조각은 한 벌이면 된다.
  const EXPRESSIONS = ["idle", "happy", "sad"];

  function facePixels(c, expr) {
    const ey = c.ey;
    const my = c.my;
    const px = [];
    const add = (x, y, ch) => px.push([x, y, ch]);
    const L = 4;
    const R = 10;
    if (expr === "happy") {
      // ^ ^ 웃는 눈, 활짝 웃는 입, 볼터치
      for (const x0 of [3, 10]) { add(x0, ey + 1, "k"); add(x0 + 1, ey, "k"); add(x0 + 2, ey + 1, "k"); }
      if (!c.noMouth) { for (let x = 6; x <= 9; x++) add(x, my, "k"); add(7, my + 1, "k"); add(8, my + 1, "k"); }
      const cx = c.cheekX == null ? 2 : c.cheekX;
      for (const x of [cx, cx + 1, 15 - cx - 1, 15 - cx]) add(x, ey + 2, "p");
    } else if (expr === "sad") {
      // 처진 눈 + 눈물, 아래로 굽은 입
      for (const x0 of [L, R]) { add(x0, ey, "k"); add(x0 + 1, ey, "k"); add(x0, ey + 1, "k"); add(x0 + 1, ey + 1, "k"); add(x0, ey, "w"); }
      add(L, ey + 2, "t"); add(L, ey + 3, "t"); add(R + 1, ey + 2, "t"); add(R + 1, ey + 3, "t");
      if (!c.noMouth) { add(6, my + 1, "k"); add(7, my, "k"); add(8, my, "k"); add(9, my + 1, "k"); }
    } else {
      // idle: 또랑또랑한 눈 + 작은 입
      for (const x0 of [L, R]) { add(x0, ey, "k"); add(x0 + 1, ey, "k"); add(x0, ey + 1, "k"); add(x0 + 1, ey + 1, "k"); add(x0, ey, "w"); }
      if (!c.noMouth) { add(7, my, "k"); add(8, my, "k"); }
    }
    return px;
  }

  const toGrid = (rows) => rows.map((r) => r.split(""));
  const fromGrid = (g) => g.map((r) => r.join(""));
  const blankRow = () => ".".repeat(SIZE);

  /** frame 1 = 한 칸 위로 폴짝(맨 윗줄은 비어 있어야 한다). */
  function shiftUp(g) {
    return g.slice(1).concat([blankRow().split("")]);
  }

  /** 친구 한 장면 → 16줄 문자열. expr: idle|happy|sad, frame: 0|1 */
  function composeCreature(c, expr, frame) {
    const g = toGrid(c.rows);
    for (const [x, y, ch] of facePixels(c, expr)) if (y >= 0 && y < SIZE && x >= 0 && x < SIZE) g[y][x] = ch;
    return fromGrid(frame === 1 ? shiftUp(g) : g);
  }

  /** 바닥 그림자(두 프레임 모두 같은 자리). */
  function shadowRows() {
    const r = blankRow().split("");
    for (let x = 3; x <= 12; x++) r[x] = "s";
    return Array.from({ length: SIZE }, (_, y) => (y === SIZE - 1 ? r.join("") : blankRow()));
  }

  /* ───────── 알 → 부화 ───────── */
  const EGG_ROWS = [
    "................",
    "......kkkk......",
    "....kkeeeekk....",
    "...keeeeeeeek...",
    "...keeeeeeeek...",
    "..keeeeeeeeeek..",
    "..keeeeeeeeeek..",
    "..keeeeeeeeeek..",
    ".keeeeeeeeeeeek.",
    ".keeeeeeeeeeeek.",
    ".keeeeeeeeeeeek.",
    ".keeeeeeeeeeeek.",
    "..keeeeeeeeeek..",
    "...kkeeeeeekk...",
    ".....kkkkkk.....",
    "................",
  ];
  // 알 무늬(친구 몸 색) — 너무 많으면 작은 화면에서 지저분해 보여서 세 군데만
  const EGG_SPOTS = [[5, 5], [6, 5], [10, 8], [11, 8], [4, 11], [5, 11], [9, 12]];
  // 금이 가는 순서(앞에서부터 단계마다 더 많이 보인다)
  const EGG_CRACK = [[7, 3], [7, 4], [8, 5], [7, 6], [6, 7], [7, 8], [8, 9], [9, 10]];
  const EGG_CRACK_BRANCH = [[9, 6], [10, 7], [5, 8]];
  const MAX_STAGE = 10;

  // 4단계: 알이 위아래로 갈라지고 틈 사이로 친구가 눈만 빼꼼 (b = 친구 몸 색)
  const STAGE4_ROWS = [
    "................",
    "......kkkk......",
    "....kkeeeekk....",
    "...keeeefeeek...",
    "...keeeeeeeek...",
    "..kekkekkekkek..",
    "..kbbbbbbbbbbk..",
    "..kbwkbbbbwkbk..",
    "..kbkkbbbbkkbk..",
    ".kkekkekkekkekk.",
    ".keeeeeeeeeeeek.",
    ".keeefeeeeeeeek.",
    "..keeeeeefeeek..",
    "...kkeeeeeekk...",
    ".....kkkkkk.....",
    "................",
  ];
  // 5·6단계: 친구가 껍데기 아랫부분에 앉아 있다 (5단계는 머리만 쏙, 6단계는 몸이 더 나옴)
  const SHELL5 = [".kkekkekkekkekk.", "..keeeeeefeeek..", "...kkeeeeeekk...", ".....kkkkkk....."];
  const SHELL6 = [".kkekkekkekkekk.", "...kkeeeeeekk...", ".....kkkkkk....."];

  function eggGrid(stage) {
    const g = toGrid(EGG_ROWS);
    for (const [x, y] of EGG_SPOTS) if (g[y][x] === "e") g[y][x] = "f";
    const n = stage <= 0 ? 0 : stage === 1 ? 2 : stage === 2 ? 5 : EGG_CRACK.length;
    for (let i = 0; i < n; i++) g[EGG_CRACK[i][1]][EGG_CRACK[i][0]] = "k";
    if (stage >= 3) for (const [x, y] of EGG_CRACK_BRANCH) g[y][x] = "k";
    return g;
  }

  function shiftDown(g, n) {
    let out = g;
    for (let i = 0; i < n; i++) out = [blankRow().split("")].concat(out.slice(0, -1));
    return out;
  }

  /**
   * 알 키우기 단계(0~10) 그림. 0~3 알(금이 늘어남), 4 금 사이로 눈이 빼꼼, 5 껍데기에서 머리가 쏙,
   * 6 껍데기에 앉은 아기, 7~10 친구가 점점 커짐(크기는 app.js가 eggScale로 정한다).
   * 반환 {rows:[16줄], kind:"egg"|"pet"} — kind가 "pet"이면 composeCreature를 쓰라는 뜻.
   */
  function composeEggStage(stage, c, frame) {
    const s = Math.max(0, Math.min(MAX_STAGE, stage | 0));
    if (s <= 3) {
      const g = eggGrid(s);
      return { kind: "egg", rows: fromGrid(frame === 1 && s === 3 ? shiftUp(g) : g) };
    }
    if (s === 4) {
      const g = toGrid(STAGE4_ROWS);
      return { kind: "egg", rows: fromGrid(frame === 1 ? shiftUp(g) : g) };
    }
    if (s === 5 || s === 6) {
      let g = toGrid(composeCreature(c, "idle", frame));
      if (s === 5) g = shiftDown(g, 9 - c.ey); // 눈이 껍데기 윗선 바로 위에 오도록
      const shell = s === 5 ? SHELL5 : SHELL6;
      const from = SIZE - 1 - shell.length;
      shell.forEach((r, i) => { g[from + i] = r.split(""); });
      g[SIZE - 1] = blankRow().split("");
      return { kind: "egg", rows: fromGrid(g) };
    }
    return { kind: "pet", rows: null };
  }

  /** 7~10단계에서 친구를 그리는 칸 크기(전체 72px 기준 비율). */
  function eggScale(stage) {
    return [0, 0, 0, 0, 0, 0, 0, 0.5, 0.65, 0.82, 1][Math.max(0, Math.min(MAX_STAGE, stage | 0))] || 1;
  }

  /* ───────── 작은 그림들(하트·별·확인·X·스피커…) ───────── */
  const ICONS = {
    heart: ["..hh.hh..", ".hhhhhhh.", ".hhhhhhh.", "..hhhhh..", "...hhh...", "....h...."],
    spark: ["....y....", "....y....", "..yyyyy..", "yyyyyyyyy", "..yyyyy..", "....y....", "....y...."],
    star: ["....y....", "...yyy...", "yyyyyyyyy", ".yyyyyyy.", "..yyyyy..", ".yyy.yyy.", ".yy...yy."],
    check: ["........k", ".......kk", "k.....kk.", "kk...kk..", ".kk.kk...", "..kkk....", "...k....."],
    cross: ["kk...kk", "kkk.kkk", ".kkkkk.", "..kkk..", ".kkkkk.", "kkk.kkk", "kk...kk"],
    speaker: ["...k....", "..kk..k.", "kkkk...k", "kkkk.k.k", "kkkk.k.k", "kkkk...k", "..kk..k.", "...k...."],
    muted: ["...k....", "..kk....", "kkkk.k.k", "kkkk..k.", "kkkk..k.", "kkkk.k.k", "..kk....", "...k...."],
    ticket: ["kkkkkkkkkk", "kyyyyyyyyk", "kyykyykyyk", "kyyyyyyyyk", "kyykyykyyk", "kyyyyyyyyk", "kkkkkkkkkk"],
    plane: [
      "..............kk..",
      ".............kwrk.",
      "............kwrrk.",
      "...kkkkkkkkkkwrrk.",
      "..kwwwwwwwwwwwwwk.",
      ".kwwcwcwcwwwwwwwwk",
      "kkkwwwwwwwwwwwkkk.",
      ".kk.kyyyyyyyyk....",
      "....kkkkkkkkkk....",
    ],
    rocket: [
      "..........kkkk.......",
      "......kkkkkwwwkk.....",
      "...kkkwwwwwwwwwkk....",
      ".kkwwwwwccwwwwwwkk.kk",
      "kwwwwwwwcccwwwwwwkkyk",
      ".kkwwwwwccwwwwwwkk.kk",
      "...kkkwwwwwwwwwkk....",
      "......kkkkkwwwkk.....",
      "..........kkkk.......",
    ],
  };
  const ICON_COLORS = { r: "#ff4f81", c: "#5cc8ff", w: "#ffffff", y: "#ffd23f", h: "#ff4f81", k: INK };

  /** 글자 지도 → [{x,y,w,ch}] 가로로 이어진 같은 글자를 한 사각형으로 합친다. */
  function toRuns(rows) {
    const out = [];
    rows.forEach((row, y) => {
      let x = 0;
      while (x < row.length) {
        const ch = row[x];
        if (ch === ".") { x++; continue; }
        let w = 1;
        while (x + w < row.length && row[x + w] === ch) w++;
        out.push({ x, y, w, ch });
        x += w;
      }
    });
    return out;
  }

  /** 친구(또는 알) 한 칸의 글자 → 색. */
  function colorsFor(c) {
    return Object.assign({}, GLOBAL_COLORS, c ? c.colors : {}, c ? { f: c.colors.b } : {});
  }

  return { SIZE, INK, GLOBAL_COLORS, CREATURES, EXPRESSIONS, EGG_ROWS, MAX_STAGE, ICONS, ICON_COLORS, facePixels, composeCreature, composeEggStage, eggScale, shadowRows, toRuns, colorsFor, shiftUp };
});
