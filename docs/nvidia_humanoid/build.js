"use strict";
// Builds nvidia-humanoid.pptx (Korean). Run: node build.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = __dirname;
const IMG = (n) => path.join(ROOT, "images", n + ".png");
const LABELS = fs.existsSync(path.join(ROOT, "labels.json"))
  ? JSON.parse(fs.readFileSync(path.join(ROOT, "labels.json"), "utf8"))
  : {};

const C = {
  bg: "F4F7EF",
  ink: "14202A",
  sub: "4A5A66",
  green: "76B900",
  greenInk: "3F6B00",
  card: "FFFFFF",
  dark: "11161B",
  amber: "C77700",
  line: "D5DDCB",
};
const FONT = "Malgun Gothic";
const SLIDE_W = 13.333;
const PANEL = { x: 7.95, y: 1.05, w: 4.9, h: 5.9 };
const LEFT = { x: 0.6, w: 7.0 };
const AUTHOR = "Microsoft Korea STU";

// Rough Korean-aware text width (hangul/CJK ~1em, others ~0.56em) for layout estimates.
function textLines(text, size, widthIn) {
  let em = 0;
  for (const ch of text) em += /[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]/.test(ch) ? 0.92 : 0.56;
  const lineIn = (em * size) / 72;
  return Math.max(1, Math.ceil((lineIn * 1.05) / widthIn));
}
const lineH = (size) => (size * 1.2 * 1.12) / 72;

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = AUTHOR;
pres.company = AUTHOR;
pres.title = "NVIDIA로 만드는 휴머노이드: 개발 환경 · 데이터 · 학습 · 배포";
let pageNo = 0;

function msLogo(slide) {
  const x0 = 11.25;
  const y0 = 0.3;
  const s = 0.115;
  const g = 0.02;
  const colors = ["F25022", "7FBA00", "00A4EF", "FFB900"];
  colors.forEach((col, i) => {
    slide.addShape(pres.shapes.RECTANGLE, {
      x: x0 + (i % 2) * (s + g),
      y: y0 + Math.floor(i / 2) * (s + g),
      w: s,
      h: s,
      fill: { color: col },
      line: { color: col, width: 0 },
    });
  });
  slide.addText("MICROSOFT", {
    x: x0 + 2 * s + g + 0.08,
    y: y0 - 0.02,
    w: 1.3,
    h: 0.27,
    margin: 0,
    fontFace: FONT,
    fontSize: 10,
    bold: true,
    charSpacing: 1.5,
    color: "5E5E5E",
    valign: "middle",
  });
}

function footer(slide, source) {
  slide.addText(source ? "출처: " + source : "", {
    x: LEFT.x,
    y: 7.05,
    w: 11.2,
    h: 0.3,
    margin: 0,
    fontFace: FONT,
    fontSize: 9,
    color: "6B7780",
    valign: "middle",
  });
  slide.addText(`${AUTHOR}  |  ${pageNo}`, {
    x: 9.9,
    y: 7.05,
    w: 2.95,
    h: 0.3,
    margin: 0,
    align: "right",
    fontFace: FONT,
    fontSize: 9,
    color: "6B7780",
    valign: "middle",
  });
}

function headline(slide, text, kicker) {
  slide.addText(kicker, {
    x: LEFT.x,
    y: 0.32,
    w: 6,
    h: 0.28,
    margin: 0,
    fontFace: FONT,
    fontSize: 12,
    bold: true,
    color: C.greenInk,
    charSpacing: 1,
  });
  slide.addText(text, {
    x: LEFT.x,
    y: 0.62,
    w: 10.2,
    h: 0.62,
    margin: 0,
    fontFace: FONT,
    fontSize: 28,
    bold: true,
    color: C.ink,
    valign: "middle",
  });
}

function panelImage(slide, key, alt) {
  slide.addImage({ path: IMG(key), x: PANEL.x, y: PANEL.y, w: PANEL.w, h: PANEL.h, altText: alt });
  for (const l of LABELS[key] || []) {
    slide.addText(l.text, {
      x: PANEL.x + l.x * PANEL.w,
      y: PANEL.y + l.y * PANEL.h,
      w: l.w * PANEL.w,
      h: l.h * PANEL.h,
      margin: 0,
      fontFace: FONT,
      fontSize: l.size || 12,
      bold: l.bold !== false,
      color: l.color || "FFFFFF",
      align: l.align || "left",
      valign: "middle",
      lineSpacingMultiple: 1.2,
      fit: "none",
    });
  }
}

// A card: white box with a thick left edge, a 16pt title and 13pt body lines.
function card(slide, x, y, w, h, title, lines, opts = {}) {
  const accent = opts.accent || C.green;
  slide.addShape(pres.shapes.RECTANGLE, {
    x, y, w, h,
    fill: { color: C.card },
    line: { color: C.line, width: 0.75 },
    shadow: { type: "outer", color: "000000", blur: 6, offset: 1, angle: 90, opacity: 0.08 },
  });
  slide.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.08, h, fill: { color: accent }, line: { color: accent, width: 0 } });
  const runs = [];
  if (title) runs.push({ text: title, options: { bold: true, fontSize: 16, color: C.ink, breakLine: true, paraSpaceAfter: 3 } });
  lines.forEach((t, i) => {
    runs.push({
      text: t,
      options: {
        fontSize: 13,
        color: C.ink,
        breakLine: i < lines.length - 1,
        paraSpaceAfter: 2,
        bullet: opts.plain ? false : { indent: 14 },
      },
    });
  });
  slide.addText(runs, {
    x: x + 0.22, y: y + 0.08, w: w - 0.36, h: h - 0.16,
    margin: 0, fontFace: FONT, valign: "top", lineSpacingMultiple: 1.2, color: C.ink,
  });
}

function cardHeight(title, lines, w, plain) {
  const inner = w - 0.36 - (plain ? 0 : 0.2);
  let h = 0.12;
  if (title) h += lineH(16) * textLines(title, 16, w - 0.36) + 0.04;
  for (const t of lines) h += lineH(13) * textLines(t, 13, inner) + 0.03;
  return h + 0.08;
}

// Stack cards from y0; warn if they overflow the content area (bottom limit 6.9).
function cardStack(slide, y0, items, gap = 0.16, w = LEFT.w) {
  let y = y0;
  for (const it of items) {
    const h = cardHeight(it.title, it.lines, w, it.plain);
    card(slide, LEFT.x, y, w, h, it.title, it.lines, it);
    y += h + gap;
  }
  if (y - gap > 6.95) console.warn(`WARN slide ${pageNo}: cards end at ${(y - gap).toFixed(2)} in`);
  return y - gap;
}

function lead(slide, text, y = 1.38) {
  slide.addText(text, {
    x: LEFT.x, y, w: LEFT.w, h: 0.4, margin: 0, fontFace: FONT, fontSize: 16, bold: true,
    color: C.greenInk, valign: "middle", lineSpacingMultiple: 1.2,
  });
}

function table(slide, rows, colW, y0, header, rowH) {
  const hdr = header.map((t) => ({
    text: t,
    options: { bold: true, color: "FFFFFF", fill: { color: C.dark }, fontSize: 13, fontFace: FONT, valign: "middle", lineSpacingMultiple: 1.2 },
  }));
  const body = rows.map((r) =>
    r.map((t, ci) => ({
      text: t,
      options: {
        fontFace: FONT, fontSize: 13, color: C.ink, valign: "middle", bold: ci === 0, lineSpacingMultiple: 1.2,
        fill: { color: ci === 0 ? "E6EFD4" : C.card },
      },
    }))
  );
  slide.addTable([hdr, ...body], {
    x: LEFT.x, y: y0, w: LEFT.w, colW, rowH,
    border: { type: "solid", pt: 0.75, color: C.line },
    margin: [5, 8, 5, 8],
    lineSpacingMultiple: 1.2,
  });
}

// Dark takeaway strip at the bottom of the left column.
function summary(slide, text, y, h = 0.7) {
  slide.addShape(pres.shapes.RECTANGLE, { x: LEFT.x, y, w: LEFT.w, h, fill: { color: C.dark }, line: { color: C.dark, width: 0 } });
  slide.addShape(pres.shapes.RECTANGLE, { x: LEFT.x, y, w: 0.08, h, fill: { color: C.green }, line: { color: C.green, width: 0 } });
  slide.addText(text, {
    x: LEFT.x + 0.25, y, w: LEFT.w - 0.4, h, margin: 0, fontFace: FONT, fontSize: 14, bold: true,
    color: "FFFFFF", valign: "middle", lineSpacingMultiple: 1.2,
  });
}

function contentSlide({ kicker, title, source, notes, image, alt }) {
  const s = pres.addSlide();
  pageNo += 1;
  s.background = { color: C.bg };
  headline(s, title, kicker);
  msLogo(s);
  panelImage(s, image, alt);
  footer(s, source);
  if (notes) s.addNotes(notes);
  return s;
}

// ---------------------------------------------------------------- cover
{
  const s = pres.addSlide();
  pageNo += 1;
  s.background = { path: IMG("cover") };
  s.addImage({ path: IMG("cover"), x: 0, y: 0, w: SLIDE_W, h: 7.5, altText: "어두운 연구실에 서 있는 휴머노이드 로봇" });
  s.addImage({ path: IMG("shade"), x: 0, y: 0, w: SLIDE_W, h: 7.5, altText: "" });
  s.addText("NVIDIA PHYSICAL AI  ·  HUMANOID", {
    x: 0.8, y: 1.65, w: 7.2, h: 0.35, margin: 0, fontFace: FONT, fontSize: 14, bold: true,
    color: C.green, charSpacing: 3,
  });
  s.addText("NVIDIA로 만드는\n휴머노이드", {
    x: 0.8, y: 2.1, w: 7.4, h: 2.1, margin: 0, fontFace: FONT, fontSize: 48, bold: true,
    color: "FFFFFF", valign: "top", lineSpacingMultiple: 1.2,
  });
  s.addText("개발 환경 · 장비 · 데이터 · 학습 · 배포 한눈에 보기", {
    x: 0.8, y: 4.35, w: 7.2, h: 0.5, margin: 0, fontFace: FONT, fontSize: 18, color: "DDE6D0",
  });
  s.addText(`Prepared by ${AUTHOR}  |  2026.12`, {
    x: 0.8, y: 6.45, w: 7, h: 0.35, margin: 0, fontFace: FONT, fontSize: 12, color: "B9C4B0",
  });
  s.addNotes("표지. 배경 이미지는 MAI-Image-2.6-Flash로 생성했습니다.");
}

// ---------------------------------------------------------------- 2 pipeline
{
  const s = contentSlide({
    kicker: "OVERVIEW", title: "개발 파이프라인 한눈에 보기", image: "s02",
    alt: "수집, 증식·가공, 학습, 시뮬레이션 검증, 배포로 이어지는 5단계 흐름도",
    source: "NVIDIA Isaac GR00T 공식 페이지(nvidia.com/industries/robotics/isaac-groot)",
    notes: "GR00T 공식 페이지의 '시뮬레이션 구성 → 시연 수집 → 학습/post-training → 시뮬레이션 평가 → Jetson Thor 배포' 흐름을 5단계로 정리했습니다.",
  });
  lead(s, "데이터에서 배포까지, 하나의 흐름으로 이어져요");
  cardStack(s, 1.9, [
    { title: "1  수집", lines: ["원격조종 시연, 사람 영상, 시뮬레이션 합성 데이터를 모아요."] },
    { title: "2  증식 · 가공", lines: ["소량의 시연을 합성으로 늘리고, 학습용 형식으로 정리해요."] },
    { title: "3  학습", lines: ["Isaac Lab 강화학습, 또는 GR00T 모델 post-training을 해요."] },
    { title: "4  시뮬레이션 검증", lines: ["실제 로봇 전에 Isaac Sim에서 정책을 먼저 평가해요."] },
    { title: "5  배포", lines: ["정책을 Jetson Thor에 올려 로봇 안에서 실시간으로 제어해요."] },
  ].map((x) => ({ ...x, plain: true })), 0.13);
}

// ---------------------------------------------------------------- 3 equipment
{
  const s = contentSlide({
    kicker: "EQUIPMENT", title: "장비 구성: 어디서 무엇을 하나요?", image: "s03",
    alt: "RTX 워크스테이션, 데이터센터 서버, Jetson Thor 로봇 컴퓨터, 원격조종 장비의 네 가지 장비 카드",
    source: "Isaac Sim 요구 사양 문서 6.1.0, NVIDIA/Isaac-GR00T README, GR00T-E2E-Reference-Workflow, NVIDIA 기술 블로그",
    notes: "Isaac Sim: 최소 RTX 4080(16GB), 권장 RTX 5080, 이상적 RTX PRO 6000 Blackwell(48GB). RT 코어가 없는 A100/H100은 미지원. GR00T 파인튜닝은 40GB 이상 VRAM 권장(H100·L40 노드), G1 예제는 RTX 6000 Ada 48GB 1장에서 20,000 스텝 약 2~3시간. Jetson Thor 사양은 NVIDIA 출시 자료를 인용한 2차 출처 기준입니다.",
  });
  table(s, [
    ["개발 · 시뮬레이션", "RTX 워크스테이션", "Isaac Sim은 RT 코어 GPU 필요(A100·H100 미지원). 최소 RTX 4080 16GB, 이상적 RTX PRO 6000 48GB, RAM 32~64GB"],
    ["학습", "데이터센터 GPU (H100·L40급)", "GR00T 파인튜닝은 VRAM 40GB 이상 권장. 예: RTX 6000 Ada 48GB 1장에서 20,000스텝 약 2~3시간(G1 예제)"],
    ["대규모 학습", "DGX · 클라우드 GPU", "여러 GPU 노드로 확장. 직접 구축하거나 클라우드로 빌려 써요"],
    ["로봇 탑재", "Jetson AGX Thor", "Blackwell GPU, 128GB 메모리, 40~130W 전력 범위"],
    ["데이터 수집", "XR 헤드셋 · 스페이스 마우스", "Apple Vision Pro로 손 동작을 Isaac Lab에 보내 시뮬레이션 로봇을 조종"],
  ], [1.35, 1.85, 3.8], 1.5, ["단계", "장비", "핵심 사양 · 근거"], [0.4, 0.85, 0.95, 0.65, 0.65, 0.8]);
  summary(s, "개발은 RTX, 학습은 큰 VRAM GPU, 로봇 안은 Thor로 나눠요", 6.2);
}

// ---------------------------------------------------------------- 4 data collection
{
  const s = contentSlide({
    kicker: "DATA", title: "데이터 수집: 세 가지 출처", image: "s04",
    alt: "원격조종, 사람 영상, 시뮬레이션 합성 세 출처가 하나의 학습 데이터베이스로 모이는 흐름도",
    source: "NVIDIA Isaac GR00T 공식 페이지, NVIDIA/Isaac-GR00T README, NVIDIA 기술 블로그(2025-03)",
    notes: "GR00T N1.7 사전학습에는 20K시간의 EgoScale 사람 영상이 포함되었다고 README에 적혀 있습니다. 초기에는 소량 원격조종 + 합성 증식이 현실적이라는 문장은 권장안(저자 의견)입니다.",
  });
  lead(s, "GR00T는 세 가지를 섞어서 학습해요");
  cardStack(s, 1.95, [
    { title: "원격조종 (텔레오퍼레이션)", lines: ["사람이 헤드셋·장갑으로 로봇 또는 시뮬레이션 속 디지털 트윈을 조작해 시연을 남겨요.", "양은 적지만 정밀하고 품질이 높아요."] },
    { title: "사람 영상", lines: ["사람의 행동 영상으로 세상 지식과 동작 패턴을 배워요.", "GR00T N1.7 사전학습에는 20K시간의 사람 영상이 들어가요."] },
    { title: "시뮬레이션 합성", lines: ["Isaac Sim · Lab에서 저렴하고 안전하게 대량으로 만들어요.", "현실과의 차이(sim-to-real)는 반드시 검증해야 해요."] },
  ]);
  s.addText("기록 대상: 카메라 영상 · 로봇 관절 상태 · 행동 · 언어 지시", {
    x: LEFT.x, y: 6.4, w: LEFT.w, h: 0.4, margin: 0, fontFace: FONT, fontSize: 13, color: C.sub, valign: "middle", lineSpacingMultiple: 1.2,
  });
}

// ---------------------------------------------------------------- 5 augmentation
{
  const s = contentSlide({
    kicker: "PROCESSING", title: "데이터 증식 · 가공 방법", image: "s05",
    alt: "소량 시연이 여러 궤적으로 늘어나고, 영상이 보강된 뒤 데이터셋으로 정리되는 4단계 흐름도",
    source: "NVIDIA 기술 블로그 'Building a Synthetic Motion Generation Pipeline for Humanoid Robot Learning'(2025-03), Isaac-GR00T README",
    notes: "78만 개 궤적, 6.5천 시간 분량, 11시간, 실제 데이터만 쓴 경우 대비 40% 향상은 NVIDIA 블로그(developer.nvidia.com/blog/building-a-synthetic-motion-generation-pipeline-for-humanoid-robot-learning)가 GR00T N1 초기 구성요소로 보고한 벤더 수치입니다. 독립 검증된 값이 아닙니다. GR00T 학습 데이터는 meta/modality.json이 필요한 LeRobot v2 변형입니다(github.com/NVIDIA/Isaac-GR00T).",
  });
  cardStack(s, 1.5, [
    { title: "1  소량 시연 녹화", lines: ["Isaac Lab 안의 디지털 트윈을 원격조종해서 시연을 기록해요."] },
    { title: "2  GR00T-Mimic으로 궤적 증식", lines: ["시연을 바탕으로 물리적으로 그럴듯한 합성 궤적을 대량으로 만들어요."] },
    { title: "3  Cosmos Transfer로 영상 보강", lines: ["장면을 더 사실적이고 다양하게 바꿔 시각적 차이를 줄여요."] },
    { title: "4  LeRobot 형식으로 정리", lines: ["영상 · 상태 · 행동 · 언어를 묶어요. GR00T는 modality.json이 필요한 LeRobot v2 변형을 써요."] },
  ].map((x) => ({ ...x, plain: true })), 0.14);
  // vendor-reported stat strip
  s.addShape(pres.shapes.RECTANGLE, { x: LEFT.x, y: 5.82, w: LEFT.w, h: 1.05, fill: { color: C.dark }, line: { color: C.dark, width: 0 } });
  s.addText([
    { text: "78만 개", options: { fontSize: 28, bold: true, color: C.green } },
    { text: "  합성 궤적을 11시간에 생성 (6.5천 시간 분량)", options: { fontSize: 13, color: "FFFFFF", breakLine: true } },
    { text: "실제 데이터만 쓴 경우보다 GR00T N1 40% 향상 (NVIDIA 보고)", options: { fontSize: 12, color: "C9D3BF" } },
  ], { x: LEFT.x + 0.2, y: 5.84, w: LEFT.w - 0.4, h: 1.01, margin: 0, fontFace: FONT, valign: "middle", lineSpacingMultiple: 1.2 });
}

// ---------------------------------------------------------------- 6 training
{
  const s = contentSlide({
    kicker: "TRAINING", title: "학습 방식: 강화학습 vs 모방학습", image: "s06",
    alt: "시뮬레이션에서 강화학습 경로와 모방학습·VLA 경로로 갈라졌다가 하나의 로봇 정책으로 합쳐지는 흐름도",
    source: "NVIDIA/Isaac-GR00T README, GR00T-E2E-Reference-Workflow, Isaac Lab 문서",
    notes: "E2E 레퍼런스 워크플로의 Unitree G1 예제는 Pink IK·AGILE로 기록한 데이터를 사용합니다. 분업(보행 RL + 조작 GR00T)은 예시이며 모든 구성이 그렇지는 않습니다.",
  });
  table(s, [
    ["핵심 도구", "Isaac Lab (Isaac Sim 기반)", "GR00T N1.7 (3B 파라미터 VLA)"],
    ["학습 방법", "수천 개 환경을 GPU로 병렬 실행하며 시행착오", "시연을 따라 하도록 파인튜닝 (post-training)"],
    ["입력", "로봇 관측값 (학습 신호: 보상)", "영상 + 언어 지시 + 로봇 상태"],
    ["출력", "관절 제어 행동", "연속 행동 묶음(action chunk)"],
    ["잘 맞는 일", "보행, 균형, 전신 제어", "손 조작, 여러 단계 작업"],
    ["주의", "보상 설계가 핵심", "VRAM 40GB 이상 GPU 권장"],
  ], [1.3, 2.8, 2.9], 1.5, ["", "강화학습 (RL)", "모방학습 · VLA"], [0.4, 0.55, 0.8, 0.55, 0.55, 0.55, 0.55]);
  summary(s, "두 방식을 나눠 쓰는 구성도 있어요. 예: 보행은 RL 정책, 손 조작은 GR00T (G1 레퍼런스 워크플로)", 5.75, 0.95);
}

// ---------------------------------------------------------------- 7 packages
{
  const s = contentSlide({
    kicker: "PACKAGES", title: "NVIDIA가 제공하는 패키지", image: "s07",
    alt: "시뮬레이션, 물리 엔진, 영상 생성, 로봇 모델, 온보드 칩으로 이루어진 다섯 층의 소프트웨어 스택",
    source: "NVIDIA Isaac GR00T·Isaac Sim 공식 문서, NVIDIA 개발자 블로그(Newton, Cosmos 3)",
    notes: "Newton: developer.nvidia.com/blog/announcing-newton-an-open-source-physics-engine-for-robotics-simulation (NVIDIA·Google DeepMind·Disney Research 공동 개발). Cosmos 3: developer.nvidia.com/blog/develop-physical-ai-reasoning-world-and-action-models-with-nvidia-cosmos-3 (추론·월드 생성·행동 생성을 결합). Isaac ROS: developer.nvidia.com/isaac/ros.",
  });
  cardStack(s, 1.5, [
    { title: "Isaac Sim · Isaac Lab", lines: ["시뮬레이터(Omniverse · OpenUSD 기반)와 병렬 강화·모방학습 프레임워크예요."], plain: true },
    { title: "Newton", lines: ["NVIDIA · Google DeepMind · Disney Research가 만든 오픈소스 물리 엔진이에요."], plain: true },
    { title: "Cosmos", lines: ["월드 파운데이션 모델로 합성 영상 생성(Transfer)과 장면 추론(Reason)을 맡아요. Cosmos 3는 추론 · 월드 생성 · 행동 생성을 하나로 묶었어요."], plain: true },
    { title: "Isaac GR00T", lines: ["로봇 파운데이션 모델(N1.7), 전신 제어, 데이터 파이프라인이에요."], plain: true },
    { title: "Isaac ROS · TensorRT · Jetson Thor", lines: ["ROS 2 가속 패키지, 추론 최적화, 로봇 탑재 컴퓨터예요."], plain: true },
  ], 0.12);
}

// ---------------------------------------------------------------- 8 deployment
{
  const s = contentSlide({
    kicker: "DEPLOY", title: "배포: 로봇 안에서 실시간 추론", image: "s08",
    alt: "학습된 모델이 최적화를 거쳐 Jetson Thor에 올라가 휴머노이드를 제어하고 피드백을 받는 흐름도",
    source: "NVIDIA/Isaac-GR00T README(벤치마크), NVIDIA Isaac GR00T 공식 페이지, NVIDIA Jetson Thor 제품 페이지",
    notes: "GR00T N1.7 README(github.com/NVIDIA/Isaac-GR00T, scripts/deployment/README.md 벤치마크): ~28 Hz는 Jetson AGX Thor의 최적화된 혼합 NVFP4, MAXN, jetson_clocks 조건, ~40 Hz는 RTX PRO 6000 Blackwell Server Edition의 다른 TensorRT 구성이며, 둘 다 batch-1 LIBERO 정책 호출 벤치마크입니다. 로봇 제어 루프 주파수를 보장하는 값이 아닙니다. 공식 페이지에는 TensorRT NVFP4로 25 Hz 가이드가 있습니다. Thor 사양은 NVIDIA 제품 페이지(nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor)입니다. 비상정지·안전 구역 확인 후 단계적 실기 테스트는 권장안(저자 의견)입니다.",
  });
  const stats = [["~28 Hz", "Jetson AGX Thor\n(NVFP4, MAXN)"], ["~40 Hz", "RTX PRO 6000 서버\n(TensorRT)"], ["128 GB", "Jetson AGX Thor\n메모리"]];
  stats.forEach((st, i) => {
    const w = 2.2;
    const x = LEFT.x + i * (w + 0.2);
    s.addShape(pres.shapes.RECTANGLE, { x, y: 1.5, w, h: 1.5, fill: { color: C.dark }, line: { color: C.dark, width: 0 } });
    s.addText(st[0], { x, y: 1.58, w, h: 0.7, margin: 0, align: "center", valign: "middle", fontFace: FONT, fontSize: 28, bold: true, color: C.green });
    s.addText(st[1], { x, y: 2.28, w, h: 0.65, margin: 0, align: "center", valign: "top", fontFace: FONT, fontSize: 12, color: "DDE6D0", lineSpacingMultiple: 1.2 });
  });
  cardStack(s, 3.25, [
    { title: "배포 순서", lines: ["학습된 정책을 TensorRT로 최적화한 뒤 Jetson Thor에 올려요.", "추론에는 VRAM 16GB 이상 GPU가 필요해요 (RTX 4090 · L40 · H100 · Jetson Thor · DGX Spark 등)."] },
    { title: "권장 안전 절차", lines: ["동작 전에 비상정지와 안전 구역부터 확인하고, 시뮬레이션 평가 후 실기를 소규모로 테스트하세요."], accent: C.amber },
  ]);
}

// ---------------------------------------------------------------- 9 getting started
{
  const s = contentSlide({
    kicker: "GET STARTED", title: "시작 순서와 유의사항", image: "s09",
    alt: "다운로드, 보행 학습, 데이터 학습, 배포 네 단계로 올라가는 계단 그림",
    source: "Isaac Sim 요구 사양, NVIDIA/Isaac-GR00T README(라이선스), NVIDIA Research(GR00T 2)",
    notes: "GR00T 2는 NVIDIA Research 페이지(research.nvidia.com/labs/gear/gr00t-2)에 소개된 연구 발표이며, 코드 공개 여부는 해당 페이지에서 확인하세요. 설치 전 각 공식 문서에서 현재 버전과 요구 사양을 확인하세요.",
  });
  cardStack(s, 1.5, [
    { title: "시작 순서", lines: ["RTX PC에 Isaac Sim · Isaac Lab 설치", "휴머노이드 예제로 보행 RL 학습", "내 데이터로 GR00T post-training", "시뮬레이션 검증 후 Jetson Thor 배포"] },
    { title: "유의사항", accent: C.amber, lines: [
      "버전이 빠르게 바뀌어요(GR00T N1.7 공개, GR00T 2 연구 발표, Cosmos 3 발표). 설치 전 공식 문서를 확인하세요.",
      "Isaac Sim은 RT 코어 GPU가 필수라서 A100 · H100만으로는 시뮬레이션이 안 돼요.",
      "모델 가중치 라이선스(NVIDIA Open Model License)와 Hugging Face 접근 권한을 확인하세요.",
    ] },
  ], 0.2);
}

// ---------------------------------------------------------------- ending
{
  const s = pres.addSlide();
  pageNo += 1;
  s.background = { path: IMG("ending") };
  s.addImage({ path: IMG("ending"), x: 0, y: 0, w: SLIDE_W, h: 7.5, altText: "초록빛 구슬을 향해 손을 뻗는 로봇 손" });
  s.addImage({ path: IMG("shade"), x: 0, y: 0, w: SLIDE_W, h: 7.5, altText: "" });
  s.addText("감사합니다", {
    x: 0.8, y: 2.7, w: 6, h: 1.1, margin: 0, fontFace: FONT, fontSize: 48, bold: true, color: "FFFFFF", valign: "middle",
  });
  s.addText("NVIDIA 휴머노이드 개발 환경 정리", {
    x: 0.8, y: 3.9, w: 6, h: 0.5, margin: 0, fontFace: FONT, fontSize: 18, color: "DDE6D0",
  });
  s.addText(`Prepared by ${AUTHOR}`, {
    x: 0.8, y: 6.45, w: 6, h: 0.35, margin: 0, fontFace: FONT, fontSize: 12, color: "B9C4B0",
  });
}

pres.writeFile({ fileName: path.join(ROOT, "nvidia-humanoid.pptx") }).then((f) => console.log("wrote", f));
