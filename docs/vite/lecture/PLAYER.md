# 강의 재생기 (vite-lecture.html)

칠판 위에 pptx 슬라이드 이미지를 붙여 놓고, MAI-Voice-2 음성과 문장 단위 자막을 맞춰 재생하는 **단일 HTML** 재생기입니다.
외부 요청이 없습니다(CDN·원격 글꼴 없음). 슬라이드 `slides/NN.webp`, 썸네일 `slides/thumbs/NN.webp`, 음성 `audio/NN.mp3` 는 상대 경로로 필요할 때만 불러옵니다.

## 파일

| 파일 | 역할 |
|---|---|
| `template.html` · `style.css` | 화면 뼈대와 디자인 (칠판 · 나무 틀 · 분필 받침대 조작부) |
| `core.js` | 순수 함수: 대본 표기 `{표시\|발음}` 해석, 문장 나누기, 시간 추정, 재생 상태 기계 `reduce()` |
| `player.js` | 브라우저 셸: `<audio>`·타이머·DOM·키보드·localStorage 를 `reduce()` 의 effects 로 구동 |
| `build.mjs` | 데이터 조립·검증 후 위 파일과 글꼴·데이터를 `vite-lecture.html` 하나로 합침 |
| `assets/` | 손글씨 제목용 NanumPenScript 부분집합(`ChalkPen-subset.woff2`, SIL OFL — `OFL-NanumPenScript.txt`) |
| `tests/` | `node --test` 단위 테스트 (`core.test.mjs`, `build.test.mjs`) |

본문·자막은 시스템 한글 글꼴(Noto Sans CJK KR · 맑은 고딕 · Apple SD Gothic Neo)을 씁니다.

## 빌드

```bash
cd docs/vite/lecture
node build.mjs                    # 엄격: 빠지거나 오래된 것이 하나라도 있으면 실패하고 파일을 만들지 않음
node build.mjs --allow-missing    # 빠진 것은 경고, 읽기 시간(글자 수 ÷ 6.8초)으로 추정하고 estimated:true 표시
node build.mjs --root DIR --out FILE   # 다른 폴더의 내용으로 시험 빌드(재생기 코드·글꼴은 이 폴더 것)
node build.mjs --check            # 검사만(파일을 쓰지 않음)
node build.mjs --quiet            # 요약 출력 생략
node build.mjs --no-font-rebuild  # 글꼴 부분집합을 다시 만들지 않음(시험용)
```

입력: `content/outline.json`, `content/script/part*.json`(번호 순 병합), `slides/manifest.json`, `audio/manifest.json`.
`n` 중복·범위 밖·빈 대본·괄호 불균형은 `--allow-missing` 이어도 항상 오류입니다.

**오래된 클립 판정**은 `tools/narrate.py` 와 같습니다: 슬라이드 `hash == sha1(voice + 발음 대본)`(utf-8, voice 먼저, 구분자 없음), 문장 해시도 같은 식.
대본을 고친 뒤 `tools/narrate.py` 를 다시 돌리지 않으면 `clip-stale` 로 실패합니다. 대본 해석은 `tests/core.test.mjs` 가 `tools/lecture_common.py` 와 값을 맞춰 봅니다.

장(chapter)은 개요의 `section` 이 이어지는 구간입니다. 빈 section 은 첫 슬라이드 "표지", 마지막 슬라이드 "마무리"로 보여서 현재 데이터는 **10개**입니다(SPEC 의 "9개 section" + 표지/마무리 1장씩 분리).

### 글꼴 부분집합

제목·템플릿·플레이어에 새 글자가 생기면 `build.mjs` 가 `assets/subset_font.py` 를 자동으로 다시 돌립니다. 시스템 `python3` 에 brotli 가 없으면 `.woff`(~107 KB)가 만들어지므로, woff2(~84 KB)를 유지하려면 fonttools + brotli 가 있는 python 으로 직접 실행하세요.

```bash
python3 assets/subset_font.py --text-file assets/ChalkPen-subset.chars.txt --text "새 글자"
```

## 단축키

| 키 | 동작 |
|---|---|
| `Space` `K` | 재생 / 일시정지 |
| `←` `J` · `→` `L` | 이전 · 다음 슬라이드 |
| `Home` `End` | 처음 · 마지막 슬라이드 |
| `[` `]` | 속도 느리게 · 빠르게 (0.75–2배) |
| `M` · `C` · `A` | 음소거 · 자막 · 자동 넘김 |
| `G` · `P` | 슬라이드 목록 · 대본/목차 패널 |
| `F` · `?` · `Esc` | 전체 화면 · 도움말 · 닫기 |

진행 막대는 클릭·드래그·방향키·`Home`/`End` 로 이동합니다. 주소 `#s=23` 은 23번 슬라이드에서 시작합니다. 설정(속도·음량·자막·자동 넘김·패널)과 마지막 위치는 `localStorage["vite-lecture:v1"]` 에 저장됩니다.

## 재생 동작

- 기준 시계는 `audio.currentTime`. 클립이 끝나면 0.9초 뒤 다음 슬라이드로 넘어가고, 자동 넘김을 끄면 슬라이드 끝에서 멈춥니다(재생을 누르면 다음으로).
- 슬라이드를 바꿀 때마다 토큰이 올라가며, 이전 슬라이드의 늦게 도착한 `ended`·`error`·타이머 이벤트는 버립니다.
- 오디오 오류·음성 없음 → 읽기 시간 타이머로 계속 진행하고 알림을 보입니다(가짜 소리·합성 효과음 없음).
- 다음 슬라이드의 이미지·음성을 미리 불러옵니다. `prefers-reduced-motion` 이면 모션을 끕니다.
- 화면: 가로 폭 ≥1180px 이고 높이 ≥620px 이면 대본·목차 패널이 옆에 붙고, 그 밖에는 서랍(≤720px 폭은 아래서 올라오는 시트)입니다.
- 내려받기: `../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx`, `../Vite_Guide_References_KO.pptx`(기본 빌드는 파일이 없으면 경고). 제작: Microsoft Korea STU. AI 합성 음성 안내문 포함.

## 시험용 훅 `window.__lecture`

```js
__lecture.ready          // true
__lecture.data           // 심어진 LECTURE_DATA
__lecture.state()        // {index, n, status, playing, time, globalTime, speed, auto, captions, muted, volume,
                         //  fallback, notice, token, sentence, sentences, veil, panel, dock, tab, failed}
__lecture.goto(n, {play})   // n: 1부터. play 생략 시 지금 상태 유지
__lecture.play() / pause()
__lecture.setSpeed(v)    // 0.25–16 (시험용). 2배 초과면 슬라이드 사이 쉬는 시간도 줄어듦. 저장하지 않음
__lecture.seek(t)        // 현재 슬라이드 안에서 t초로
__lecture.dispatch(evt)  // 상태 기계에 직접 이벤트(고급)
```

`status`: `idle | loading | playing | paused | gap | finished`.

## 시험

```bash
node --test            # tests/*.test.mjs (Node 20+; Node 24 에서는 `node --test tests/` 대신 이 형태)
```

`build.test.mjs` 는 메모리 입력으로 `assemble()` 을 시험하고, 임시 폴더는 `tests/.cli-*` 에 만들었다가 지웁니다.

### 실제 브라우저·미디어 검증 (`verify/`)

```bash
export VERIFY_OUT=DIR                                    # 스크린샷·보고서 폴더 (저장소 밖; 기본값 ~/.cache/vite-lecture-verify)
python3 verify/verify_media.py                           # ffprobe 길이·문장 오프셋·1920×1080 슬라이드·HTML 크기/경로/비밀값·재빌드 동일성 (~2분)
python3 verify/verify_browser.py --origin both           # 헤드리스 Chrome 1개: file:// 와 로컬 http.server(/vite/lecture/vite-lecture.html) 모두 (~9분/출처)
python3 verify/verify_browser.py --origin http --only load,playback,controls   # 일부 구역만 (구역: load playback controls failclip viewports motion full)
python3 verify/verify_browser.py --skip-full             # 89장 전체 자동 재생(16×, 멈추면 8×)을 빼면 구역당 ~4분
```

Python 3.12 + playwright + 시스템 Chrome 이 필요합니다. 외부 요청은 호스트 해석·프록시 차단과 요청 감시로 막고, 하나라도 있으면 실패합니다.
`build.mjs` 가 글꼴 부분집합을 다시 만들어야 할 때(제목·템플릿·`player.js` 에 새 글자가 생김) brotli 가 있는 python 으로 돌려야 woff2 가 유지됩니다(위 「글꼴 부분집합」).
