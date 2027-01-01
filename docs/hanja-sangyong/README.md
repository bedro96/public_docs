# 상용 한자 박살내기 (hanja-sangyong)

신문을 읽는 사람을 위해 **교육부 한문교육용 기초한자 1,800자(핵심)와 신문에 자주 나오는 확장 1,200자, 모두 3,000자**를 신문 지면(정치·행정, 경제·산업, 사회·법, 국제·안보, 문화·교육, 과학·기술·환경, 건강·의료, 생활·인물, 수·시간·방향·정도, 행위·상태) 10개로 나누고, 다시 **404개 묶음**(핵심 232 + 확장 172, 묶음당 대개 6~10자)으로 엮어 외우기 쉽게 만든 세로형(모바일용) 학습서.
글자마다 한자·훈음, 배지(중학/고교 또는 **확장**+한국어문회 급수·획수·부수·구성 유형), **구성 원리**, 뜻·음 부분 표시, 신문 낱말 2개와 기사 문장, 연상, 헷갈리는 글자 구별을 담았다. 서술 방식은 [`../hanja`](../hanja/README.md)(한자 부수 박살내기)를 따른다.

- 결과물: `상용한자_박살내기_KO_v1.pptx`(세로 5.625×10in, 약 2,700쪽, 17 MB), `hanja-sangyong.html`(오프라인 읽기 앱, 약 4.2 MB)
- 작성: Microsoft Korea STU

## 가정과 한계

- **핵심 1,800자** = 교육부 한문교육용 기초한자(중학 900 + 고교 900). **확장 1,200자**는 한국어문회 급수표(`rycont/hanja-grade-dataset`, 3급 이하·2급·1급)에서 1,800자와 인명 전용자를 뺀 뒤 점수(常用漢字 포함 3점 + 급수 2점 + 유니코드 사용빈도 최대 1점, 신문 낱말 수작업 선정자는 가산)로 골랐다(`tools/select_ext.py`, 결과 `data/ext_selection.json`). **신문 말뭉치로 빈도를 직접 재지는 못했으므로 위 점수는 대리 지표**이며, 鉀·罹처럼 한자로는 드물게 쓰이는 1급 글자도 들어 있다. 신문 낱말과 기사 문장은 집필 단계에서 고른 예시이고 실제 기사가 아니다.
- **배지·링크**: 확장 글자는 카드에 주홍색 `확장` 배지와 급수 칩이 붙는다. 구성·뜻·음 부분, 낱말, 연상, 헷갈리는 글자에 나온 한자는 그 글자 카드로 넘어가는 링크다(앱은 `#/c/<글자>`, 덱은 슬라이드 링크, `deck/check-links.py`로 검사).
- 훈은 한 단어로 줄였고, 교육부 표와 한국어문회 표가 다른 글자(漫, 烈 등)는 교육부 표를 따랐다. 隷·携는 교육부 1,800자 표기(정자가 아닌 통용 자형)를 그대로 썼다.
- 구성 원리는 설문해자 등에 바탕한 통설이며 불확실한 것은 "~설"로 표시했다. 고전 투의 글자(余, 汝, 矣, 兮 등)는 고전 용례로 표시했다.
- 중국 간체·일본 신자체·이체자는 본문에 쓰지 않는다(`tools/validate_content.py`가 검사). 없는 글꼴 글자는 말로 풀어 썼다.
- 삽화 12장은 MAI-Image-2.6-Flash로 만든 분위기 그림이다.
- 확장 글자 중 일부는 신문에서 한글로 적는 낱말(예: 칼륨)이거나 지명·인명에 주로 쓰여 낱말이 얇다. 구성 원리는 ~설이 많다.
- 실제 PowerPoint와 휴대폰 실기 렌더링은 확인하지 않았고 LibreOffice(약 11% 촘촘하게 나옴)와 헤드리스 브라우저로 검증했다.

## 빌드

```bash
cd docs/hanja-sangyong
python3 tools/select_ext.py                 # data/ext_selection.json (확장 1,200자; data/raw/grade.csv 필요)
python3 tools/build_base.py                 # data/chars_base.json (3,000자; Unihan, makemeahanzi, 교육부 1,800자, 급수표; data/raw는 커밋하지 않음)
python3 tools/check_bundles.py              # 404묶음·3,000자·33배치 점검
python3 tools/validate_content.py --all --complete   # data/content/W01..W33.json (오류 0건이어야 함)
python3 tools/check_readings.py data/content/*.json  # 두음법칙·독음 경고(참고용, 오탐 있음)
python3 tools/test_validators.py            # 검증기 단위 시험
python3 tools/gen_images.py                 # 삽화 (MAI-Image-2.6-Flash, 재개 가능)
cd deck && node build.js                    # ../상용한자_박살내기_KO_v1.pptx (약 2분)
cd ../app && ~/.venvs/hanja-app/bin/python build_app.py --strict   # ../hanja-sangyong.html (약 3분; Pillow, fontTools, brotli 필요)
~/.venvs/hanja-app/bin/python verify_app.py --artifacts /tmp/hjsy --strict   # 브라우저 검증 144건 (산출물은 저장소 밖에 저장)
```

`node build.js`에는 `--only-desks pol,eco`, `--out 파일`을 쓸 수 있다. `--help`를 넣어도 책이 만들어지므로 쓰지 말 것.
전체 2,700쪽을 LibreOffice로 한 번에 그리면 9분·6 GB 넘게 든다. `deck/render.sh 책.pptx 출력폴더 60 1-40`처럼 쪽 범위만 그릴 것.

## 구조

| 경로 | 내용 |
|---|---|
| `CONTENT_SPEC.md` | 집필 규격(스키마·분량·금지 자형) |
| `data/chars_base.json` | 3,000자의 사실(획수, 부수, 수준·급수, 표준 음) |
| `data/bundles.json`, `batches.json` | 10개 지면·404묶음(`tier` core/ext), 집필 33배치 |
| `data/content/W01..W33.json` | 본문(W01–W19 핵심, W20–W33 확장) |
| `tools/` | 데이터 생성, 검증기, 독음 검사, 삽화 생성, 한 글자 확인(`char_card.py`) |
| `deck/` | pptxgenjs 빌더, `render.sh` |
| `app/` | 한 파일짜리 읽기 앱 빌더·검증기 |
| `images/` | 표지·간지 삽화 |

## 데이터 출처

- 획수·부수·음: Unicode Unihan. 글자 모양 구성 정보: makemeahanzi(Arphic Public License) — 사실 정보만 커밋하고 영어 힌트 문장은 `data/raw/`(git 제외)에만 둔다.
- 수준: 교육부 한문교육용 기초한자 1,800자 표. 확장 글자의 급수: 한국어문회 급수표 공개 데이터(`data/raw/grade.csv`, git 제외, 소속 여부만 커밋).
- 앱 글꼴: Noto Serif CJK KR(OFL)에서 쓰는 글자만 woff2로 넣었다.
