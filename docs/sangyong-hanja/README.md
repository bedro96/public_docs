# 상용 한자 박살내기 (sangyong-hanja)

신문을 읽는 사람이 낱말의 뜻을 **한자로 이해**하도록 돕는 세로형(모바일용) 학습서. [한자 부수 박살내기](../hanja/README.md)의 전개 방식을 따랐다.
신문·일상 한자 **384자**를 8갈래 × 8묶음 × 6자로 나누고, 글자마다 음과 뜻, 구성 원리(부품 그림), 신문 낱말 3개, 연상 요령을 담았다. 묶음마다 예시 신문 제목을 함께 푼다.

갈래: 정치 · 경제 · 사회 · 법과 사건 · 국제·안보 · 과학·기술 · 생활·문화 · 환경·재난

- 결과물: `상용_한자_박살내기_KO_v1.pptx` / `.pdf` (세로 5.625×10in), `sangyong-hanja.html` (오프라인 읽기 앱)
- 작성: Microsoft Korea STU

## 빌드

```bash
cd sangyong-hanja
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install pillow fonttools brotli playwright
/tmp/venv/bin/python tools/validate_content.py      # 64묶음, 오류 0건이어야 함
cd deck && npm ci && node build.js                  # ../상용_한자_박살내기_KO_v1.pptx
./render.sh ../상용_한자_박살내기_KO_v1.pptx         # PDF (LibreOffice, Noto CJK 필요)
cd ../app
/tmp/venv/bin/python build_app.py                   # ../sangyong-hanja.html (Noto Serif CJK KR 필요)
/tmp/venv/bin/python verify_app.py                  # 브라우저 검증
```

`app/build_app.py`는 글꼴·그림 처리 함수를 `../hanja/app/build_app.py`에서 가져오므로 `hanja` 폴더가 함께 있어야 한다.
데이터(`data/content/*.json`)를 고치면 PPTX, PDF, HTML을 모두 다시 만든다.

## 구조

| 경로 | 내용 |
|---|---|
| `CONTENT_SPEC.md` | 집필 규격(스키마·분량 제한) |
| `data/taxonomy.json` | 8갈래 64묶음의 글자 배치와 순서 |
| `data/facts.json` | 획수·부수·음·수준 — `tools/build_facts.py` |
| `data/content/{A..H}.json` | 갈래별 본문 |
| `tools/` | 사실 데이터 생성, 콘텐츠 검증(음·두음법칙·스키마) |
| `deck/` | pptxgenjs 빌더 |
| `app/` | 읽기 앱 소스, 빌드, 검증 |
| `images/` | 표지·마지막 쪽 그림(`../hanja`의 MAI 생성 그림 재사용) |

## 가정과 한계

- 글자 선정은 편집 판단이며 공식 빈도 통계가 아니다.
- 음·획수·부수는 Unicode Unihan, 수준은 교육부 기초한자 1800자 목록을 기준으로 했다.
- 유래는 설문해자 등에 바탕한 통설을 쉽게 풀어 쓴 것이며 학설이 갈리는 글자가 많다.
- 본문은 AI가 작성하고 AI 검토를 거쳤다. 사람의 감수는 받지 않았으므로 중요한 곳은 옥편과 사전으로 확인한다.
- 신문 제목 예시는 모두 지어낸 것이다.
- 이 저장소의 문서 규칙과 달리, 이번 빌드 환경에는 이미지 생성 모델이 없어 본문 삽화는 만들지 않고 PPT 도형 구성도로 대신했다.
