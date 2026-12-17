#!/usr/bin/env node
"use strict";
/* 단어 묶음 데이터 점검 — `node check_data.js [--root <폴더>] [--strict]`
 * 각 dayA_B 폴더의 data/words.json, data/cloze.json 을 앱과 똑같은 규칙(logic.js)으로 읽어서,
 * 퀴즈가 만들어지는지, 건너뛰어지는 항목이 있는지 알려 준다. 데이터 파일은 고치지 않는다.
 * 종료 코드: 0 = 문제 없음, 1 = 퀴즈를 못 만드는 묶음이 있음(또는 --strict일 때 주의 항목이 있음), 2 = 사용법 오류. */
const fs = require("fs");
const path = require("path");
const L = require("./logic.js");

function discover(root) {
  const sets = [];
  const skipped = [];
  if (!fs.existsSync(root)) return { sets, skipped, missingRoot: true };
  for (const name of fs.readdirSync(root).sort()) {
    const info = L.parseSetFolder(name);
    if (!info || !fs.statSync(path.join(root, name)).isDirectory()) continue;
    const wp = path.join(root, name, "data", "words.json");
    const cp = path.join(root, name, "data", "cloze.json");
    const missing = [wp, cp].filter((p) => !fs.existsSync(p)).map((p) => path.basename(p));
    if (missing.length) {
      skipped.push({ key: name, why: `${missing.join(", ")} 없음` });
      continue;
    }
    try {
      sets.push(Object.assign({}, info, { words: JSON.parse(fs.readFileSync(wp, "utf8")), cloze: JSON.parse(fs.readFileSync(cp, "utf8")) }));
    } catch (e) {
      skipped.push({ key: name, why: `JSON을 읽지 못함: ${e.message}` });
    }
  }
  return { sets: L.sortSets(sets), skipped };
}

function report(set) {
  const prepared = L.prepareSet(set.words, set.cloze);
  const an = L.analyzeSet(prepared);
  const probe = L.buildGame(prepared);
  const notes = prepared.issues.slice();
  const noCloze = prepared.words.filter((w) => !prepared.cloze.has(w.id)).map((w) => w.id);
  if (noCloze.length) notes.push(`빈칸 지문이 없는 단어 ${noCloze.length}개: ${noCloze.slice(0, 8).join(", ")}${noCloze.length > 8 ? " …" : ""}`);
  const unusable = [...prepared.cloze.keys()].filter((id) => !an.cloze.has(id));
  if (unusable.length) notes.push(`보기 4개를 못 채워 빈칸 문제로 못 쓰는 지문: ${unusable.join(", ")}`);
  const thin = [...an.cloze].filter(([, v]) => v.pool.length < 8).map(([id, v]) => `${id}(${v.pool.length})`);
  if (thin.length) notes.push(`오답 후보가 8개 미만인 빈칸(exclude가 너무 넓은지 확인): ${thin.join(", ")}`);
  return { prepared, an, probe, notes };
}

function main(argv) {
  let root = __dirname;
  let strict = false;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--root") root = path.resolve(argv[++i] || "");
    else if (argv[i] === "--strict") strict = true;
    else {
      console.error("사용법: node check_data.js [--root <폴더>] [--strict]");
      return 2;
    }
  }
  const { sets, skipped, missingRoot } = discover(root);
  if (missingRoot) {
    console.error(`폴더가 없어요: ${root}`);
    return 2;
  }
  let code = 0;
  for (const s of skipped) console.log(`건너뜀  ${s.key}: ${s.why}`);
  if (!sets.length) console.log("퀴즈에 쓸 수 있는 묶음이 하나도 없어요.");
  for (const set of sets) {
    const r = report(set);
    const ok = r.probe.ok;
    console.log(`${ok ? "OK    " : "문제  "}${set.key} → "${set.label}"  단어 ${r.prepared.words.length}개, 지문 ${r.prepared.cloze.size}개, 뜻 문제 가능 ${r.an.meaning.size}개, 빈칸 문제 가능 ${r.an.cloze.size}개`);
    if (!ok) {
      console.log(`      ${r.probe.message}`);
      code = 1;
    }
    for (const n of r.notes) console.log(`      - ${n}`);
    if (strict && r.notes.length) code = 1;
  }
  return code;
}

if (require.main === module) process.exitCode = main(process.argv.slice(2));
module.exports = { discover, report };
