# 한자 부수 박살내기 (hanja)

214 강희자전 부수를 **뜻으로 묶어(몸·자연·동물·식물/음식·사물·색/수/기호)** 이해하며 한자 500자 → 3,000자로 확장하도록 돕는 세로형(모바일용) 학습서.
부수마다 유래, 변형, 가족 글자, 일상 낱말, 암기 요령(연상), 필순, 쓰임/수준 배지를 담았다.

- 결과물: `한자_부수_박살내기_KO_v1.pptx` (세로 5.625×10in, 휴대폰 보기용), `한자_부수_박살내기_KO_v1.pdf` (출퇴근용)
- 작성: Microsoft Korea STU

## 빌드

```bash
cd hanja
python3 tools/validate_content.py          # data/content/*.json 검증 (214개, 오류 0건이어야 함)
python3 tools/gen_strokes.py               # 필순 이미지 (images/strokes)
python3 tools/gen_images.py                # 표지/간지/부수별 삽화 (MAI-Image-2.6-Flash, 재개 가능)
cd deck && node build.js                   # ../한자_부수_박살내기_KO_v1.pptx (끝에 fix-portrait.js가 노트 페이지도 세로로 맞춤)
node fix-portrait.js ../한자_부수_박살내기_KO_v1.pptx   # 이미 만든 pptx만 고칠 때 (여러 번 실행해도 안전)
./render.sh ../한자_부수_박살내기_KO_v1.pptx out/img 0   # PDF만 (dpi 0)
```

`--allow-missing`(콘텐츠 일부만), `--only-groups A,B`, `--out file`, 환경변수 `CONTENT_DIR`로 부분 빌드가 가능하다.

## 읽기 앱 (`hanja-radicals.html`)

PPT·PDF와 같은 내용을 스마트폰에서 넘겨 읽도록 만든 **한 개짜리 오프라인 HTML**이다(약 13 MB, 인터넷 불필요).
서가(6갈래) → 소분류 → 부수 한 장(유래·변형·가족 글자·낱말·필순·연상), 글자·뜻·낱말 검색(예: `休` → 人), 복습 카드, 익힘·별표·읽던 곳 기록(브라우저 `localStorage`), 한지/먹 테마, 글자 크기, 목차, 가로 밀기·←/→ 키 이동을 지원한다.

```bash
cd hanja/app
~/.venvs/hanja-app/bin/python build_app.py     # ../hanja-radicals.html (Pillow, fontTools, brotli 필요: python3 -m venv --system-site-packages ~/.venvs/hanja-app && pip install brotli)
python3 verify_app.py --artifacts /tmp/hj      # Playwright 33건 (214쪽 전부 열기, 스와이프, 저장, 검색, 복습, 테마). 저장소 밖 경로만 허용
```

| 파일 | 내용 |
|---|---|
| `app/template.html`, `app.css`, `app.js` | 화면·동작. DOM은 `createElement`만 쓰고 `innerHTML`·`eval`·네트워크 요청이 없다 |
| `app/build_app.py` | `data/`와 `images/`를 읽어 그림은 WebP data URI, 글꼴은 Noto Serif CJK KR(OFL)에서 쓰는 글자만 골라 woff2로 넣고 CSP 해시를 계산해 한 파일로 묶는다 |
| `app/verify_app.py` | 오프라인 브라우저 검증 |

데이터(`data/content/*.json`)나 그림을 고치면 `build_app.py`를 다시 실행해야 한다. PPT 빌드(`deck/build.js`)와는 별개다.

## 구조

| 경로 | 내용 |
|---|---|
| `CONTENT_SPEC.md` | 집필 규격(스키마·분량 제한) |
| `data/taxonomy.json` | 1차 6그룹 / 2차 18소그룹 분류와 순서 |
| `data/radicals_base.json`, `edu1800.json` | 공개 데이터에서 만든 사실(획수, 수준) — `tools/build_base.py` |
| `data/content/*.json` | 8개 파일, 214 부수 본문 |
| `tools/` | 데이터 생성, 필순·삽화 생성, 콘텐츠 검증 |
| `deck/` | pptxgenjs 빌더 (`lib.js` 디자인·높이 추정, `radical.js` 쪽 나누기, `build.js` 전체 구성) |

## 데이터 출처와 가정

- 부수 목록·획수: Unicode Unihan (kTotalStrokes, 강희자전 부수 U+2F00 블록)
- 필순: makemeahanzi `graphics.txt` (Arphic Public License)
- 수준 배지: 교육부 기초한자 1800자(중학 900 / 고교 900) 표 — 3급/2급/1급은 기관마다 기준이 달라 쓰지 않았다.
- "서체의 순서"는 **필순(획 순서)**으로 해석했다.
- 유래는 설문해자 등에 바탕한 통설이며, 불확실한 것은 "~라는 설"로 표시했다. 삽화는 MAI-Image-2.6-Flash로 만든 상상 보조 그림이다.
- 한국 상용 정자 기준이며 일본 신자체·중국 간체는 쓰지 않았다.
- 콘텐츠는 AI 작가 8개 + rubber-duck 3개 리뷰어(사실 검증)를 거쳤다.
