# 상용 한자 박살내기

신문과 일상에서 자주 만나는 한자 **288자**를 지면 갈래 6개(정치·경제·사회·국제·과학·산업·생활·문화) × 6묶음 × 8자로 나눠,
글자마다 음과 뜻, 구성의 원리(부분 → 글자), 필순, 신문 낱말 3개, 연상을 담았다. 전개 방식은 [`../hanja/`](../hanja/) (한자 부수 박살내기)를 따랐다.

## 결과물

| 파일 | 내용 |
|---|---|
| `상용_한자_박살내기_KO_v1.pptx` / `.pdf` | 스마트폰용 세로(9:16) 책 |
| `hanja-common.html` | 인터넷 없이 열리는 한 파일 읽기 앱 (검색, 복습 카드, 익힘 기록, 신문 읽기, 낱말 모음) |

## 빌드

아래 명령은 이 폴더(`docs/hanja-common/`)에서 실행한다. Python 도구에는 Pillow, fontTools, brotli, Playwright가, 렌더에는 LibreOffice, Poppler, Noto CJK 글꼴이 필요하다.

```bash
python3 tools/build_base.py            # data/taxonomy.json + Unihan → data/facts.json (Unihan_*.txt 경로는 스크립트 참고)
python3 tools/validate_content.py      # data/content/*.json 검증 (36묶음, 오류 0건이어야 함)
python3 tools/gen_strokes.py --force   # 필순 그림 288장 (../hanja/data/raw/graphics.txt 사용)

(cd deck && npm ci && node build.js && ./render.sh ../상용_한자_박살내기_KO_v1.pptx out/img 40 \
  && cp out/img/상용_한자_박살내기_KO_v1.pdf ..)

python3 app/build_app.py                                  # hanja-common.html
python3 app/verify_app.py --artifacts /tmp/hanja-common   # 오프라인 브라우저 검증
```

본문을 고치면 검증 → 덱 → 앱 순서로 다시 빌드한다. 집필 규칙은 [`CONTENT_SPEC.md`](CONTENT_SPEC.md)에 있다.

## 데이터 출처와 가정

- **글자 선정**: 신문 지면에 자주 보이는 글자를 주제별로 고른 **편집 선정**이다. 빈도 통계 순위가 아니다.
- **음·부수·획수**: Unicode Unihan. **수준**: 교육부 기초한자 1800자(`../hanja/data/edu1800.json`).
- **필순**: [Make Me a Hanzi](https://github.com/skishore/makemeahanzi)(Arphic Public License). 중국(PRC) 필순 기준이라 한국 학교 필순·자형과 일부 다를 수 있다.
- **구성 원리·낱말**: AI가 작성하고 별도 AI 리뷰어가 사실을 점검했다. 사람의 감수는 거치지 않았으므로 중요한 곳은 옥편·표준국어대사전으로 확인한다.
- **신문 예문**: 실제 기사가 아닌 가상 문장이다.
- **표지·마지막 장 그림**: `../hanja/images/`의 MAI-Image-2.6-Flash 그림을 다시 썼다. 글자 페이지의 도해는 네이티브 도형이다.
- **글꼴**: Noto Serif CJK KR(SIL OFL 1.1) 부분 집합.
