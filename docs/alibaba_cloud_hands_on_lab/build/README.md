# 빌드 시스템 (build/)

`chapters/NN-*.md` 와 그 안에서 불러 쓰는 `labs/**` 코드 파일을 합쳐 **오프라인 단일 HTML** `alibaba-qwen-langchain-lab.html` 을 만듭니다. 네트워크·CDN·외부 글꼴·이미지가 없고, 엄격한 CSP(`default-src 'none'`, 인라인 스타일/스크립트는 sha256 해시)를 넣습니다. 같은 입력이면 결과 파일도 바이트 단위로 같습니다.

## 빌드

```bash
# 가상환경은 uv 로 한 번만 만듭니다 (verify_doc.py 를 쓰려면 playwright 도 설치합니다).
uv venv ~/.venvs/hanja-app
uv pip install --python ~/.venvs/hanja-app markdown-it-py mdit-py-plugins pygments PyYAML fonttools brotli playwright

# 어디서 실행해도 됩니다. 시스템 파이썬 대신 이 가상환경을 씁니다.
~/.venvs/hanja-app/bin/python build/build.py            # → ../alibaba-qwen-langchain-lab.html
~/.venvs/hanja-app/bin/python build/build.py --check    # 파일을 쓰지 않고 검사만
~/.venvs/hanja-app/bin/python build/verify_doc.py       # 브라우저(Playwright)로 결과 검증 → "N/N checks passed"
```

필요한 것: `markdown-it-py`, `mdit-py-plugins`, `pygments`, `PyYAML`, `fonttools`+`brotli`(제목 글꼴 부분 추출), Graphviz `dot`(`/usr/bin/dot`), 검증에는 Playwright + Chrome.

| 옵션 | 뜻 |
|---|---|
| `--check` | 검사만 합니다. 없는 파일, 모르는 지시문, 깨진 내부 링크, 중복 id, 닫히지 않은 상자, 빈 챕터를 `파일:줄: error:` 로 알려 주고 종료 코드 1 |
| `--root DIR` | 다른 폴더(`chapters/`, `labs/` 가 있는 곳)를 입력으로 씁니다. 이때는 `--out` 이 필수라서 실수로 진짜 결과를 덮어쓰지 않습니다 |
| `--out FILE` | 결과 파일 경로 |
| `--status FILE` | "검증 현황" 상자에 쓸 JSON (기본 `build/status.json`). 읽는 키는 `tests_passed`, `tests_total`, `checked_on` 세 개. 파일이 없으면 상자를 만들지 않고, 키가 빠졌거나 값이 이상하면(`0 <= passed <= total`, `total > 0`) 경고만 내고 상자를 생략합니다 |

시험용 샘플은 모든 문법을 한 번씩 씁니다. 결과는 저장소 밖에 만드세요.

```bash
~/.venvs/hanja-app/bin/python build/build.py --root build/sample --out $SCRATCH/sample.html
~/.venvs/hanja-app/bin/python build/verify_doc.py --sample $SCRATCH/dir     # 샘플을 두 번 빌드(결정성) + 브라우저 검증
```

오류가 하나라도 있으면 아무것도 쓰지 않습니다. 경고(`warning`)는 파일을 쓰되 알려 줍니다(예: dot 블록에 `%% alt:` 가 없음).

## 챕터 추가하기

1. `chapters/NN-slug.md` 를 만듭니다. 순서는 파일 이름 앞 숫자(`00`, `01`, …)로 정해지고, 같은 숫자가 둘이면 오류입니다.
2. 맨 위에 front matter 를 씁니다. 빠진 항목은 기본값을 쓰고 경고합니다.

   ```yaml
   ---
   title: 챕터 제목
   subtitle: 한 줄 부제
   minutes: 25          # 생략하면 분량으로 추정
   level: 입문          # 입문 | 중급 | 고급
   ---
   ```
3. 본문은 `##` 부터 씁니다(문서에서는 `h3` 가 됩니다). 맨 위 `#` 제목은 front matter 의 `title` 로 대신하므로 쓰지 않습니다. 마지막에 `## 정리`, `## 직접 해보기`.
4. `--check` 로 확인하고 빌드합니다. 템플릿·CSS·JS 는 고칠 필요가 없습니다.

## 지시문

한 줄에 하나, 앞뒤에 빈 줄. 코드 블록 안에서는 쓰지 않습니다. 경로는 `labs` 가 있는 루트 기준입니다.

```markdown
{{code: labs/ch03_models/01_hello.py | status=mock | title=OpenAI SDK로 Qwen 호출}}
{{code: labs/ch03_models/02_x.py | status=signature | lines=10-40 | title=핵심 부분만}}
{{code: labs/data/.env.example | status=illustrative | lang=bash}}
{{run: python labs/ch03_models/01_hello.py}}
{{output: 예시 출력
안녕하세요! 저는 Qwen 입니다.
}}

{{output:
실제로 실행해서 얻은 출력은 이렇게 (라벨 "출력")
}}
```

- `code` : 실제 파일을 읽어 넣습니다. 파일이 없으면 빌드 오류. `status=` 필수. `title=`(헤더 제목), `lines=a-b`(일부만, 줄 번호는 원래 파일 기준), `lang=`(확장자로 못 알아낼 때) 는 선택.
- `run` : 터미널 모양 명령 상자와 복사 버튼. 복사하면 `$` 없이 명령만 복사됩니다.
- `output` : 출력 상자. 여러 줄이면 `}}` 를 따로 한 줄에 씁니다. 첫 줄이 `예시 출력` 이면 "예시 출력" 라벨(점선 상자)이 붙고, 아니면 "출력" 입니다. 직접 만든 가짜 출력은 꼭 `예시 출력` 으로 시작하세요.

### 검증 배지 (SPEC §3)

| 배지 | 뜻 |
|---|---|
| `live` | 실제 Qwen 엔드포인트를 호출해 성공 |
| `mock` | 가짜 모델/가짜 HTTP 전송으로 오프라인 실행, 요청 형태까지 단언 |
| `signature` | import·시그니처만 확인, 실행하지 않음 |
| `illustrative` | 개념 설명용, 실행하지 않음 |

색만으로 구분하지 않도록 배지마다 아이콘과 글자가 다릅니다. 인쇄하면 `[mock]` 처럼 글자로 나옵니다. 맨 위 "이 실습서 사용법" 에 범례와 배지별 개수가 자동으로 들어갑니다.

### 상자(callout)

```markdown
> [!NOTE] 보충 설명        > [!TIP] 요령        > [!WARNING] 주의
> [!COST] 비용 관련        > [!KOREA] 한국 사용자 관련
```

첫 줄에 내용을 이어 쓰고, 여러 문단·목록은 `>` 줄로 이어 갑니다. 아이콘+라벨+색이 함께 쓰입니다.

### 다이어그램

````markdown
```dot
%% alt: 요청이 API 서버를 거쳐 모델에 도달하는 흐름
%% caption: 그림 1. 요청 흐름
digraph { rankdir=LR; client -> api -> model; }
```
````

빌드가 `dot -Tsvg` 로 인라인 SVG 를 만들고 색을 CSS 변수로 바꿔 밝은/어두운 테마를 따라가게 합니다. `%% alt:` 는 스크린리더용 설명입니다(없으면 노드 이름으로 대신하고 경고). 노드에 `fillcolor=orange`(또는 `blue`·`green`·`pink` 계열 이름)를 주면 강조색 4종 중 하나로 칠해집니다. dot 이 실패하면 빌드 실패. 글자 폭은 설치된 글꼴(Noto Sans CJK KR)에 따라 달라질 수 있습니다.

가로로 넓은 그림은 **줄이지 않고 스크롤**합니다. 빌드가 그림마다 "가장 작은 글자가 11px 이상으로 보이는 최소 폭"을 계산해 CSS 클래스(`dw-<px>`)로 넣고, 칸이 그보다 좁으면(휴대폰, 그리고 데스크톱의 아주 넓은 그림) 그림 상자가 옆으로 스크롤됩니다. 스크롤 상자는 키보드로 닿고(`tabindex=0`) 이름이 있으며(`aria-label`), 넘칠 때만 "↔ 옆으로 스크롤해서 전체 보기" 안내가 보입니다. 인쇄에서는 스크롤할 수 없으므로 쪽 너비에 맞춰 줄입니다(아주 넓은 그림은 종이에서 글자가 작아집니다).

### 인쇄(PDF)

코드·명령·출력 상자와 표는 인쇄할 때 잘리지 않고 줄바꿈합니다(`pre-wrap`, 긴 토큰은 아무 데서나 끊음). 어두운 테마로 보다가 인쇄해도 흰 종이에 검은 글자와 밝은 그림 색으로 나옵니다.

### 그 밖의 문법

- 표 : 가로 스크롤은 표 안에서만 생깁니다. 셀 안의 `|` 는 `\|`.
- 작업 목록 `- [ ]` / `- [x]`, 링크, 인라인 코드, `<kbd>`.
- 출처 표기 : `(출처: 공식 문서 · 확인일 2026-12-19)` 는 작은 글씨로 표시됩니다. `[^1]` 각주는 지원하지 않습니다.
- 다른 장으로 링크 : `[2장](02-korea-signup.md)`, `[가입](02-korea-signup.md#정리)` — 실제 파일 이름과 제목이 있어야 하고 없으면 오류입니다.
- 외부 링크는 `rel="noopener noreferrer"` 와 아이콘이 붙습니다. 외부 이미지·원시 HTML 은 허용하지 않습니다(`<!-- 주석 -->` 만 가능).
- 제목마다 안정적인 id(`ch03-제목-슬러그`)와 고정 링크가 생깁니다.

## 자동으로 만들어지는 것

- 머리말(제목, 기준일 2026-12-19, "Microsoft Korea STU"), "이 실습서 사용법"(배지 범례·준비물; 내용은 `build/howto.md`), 챕터 카드, 사이드바 목차(스크롤 위치 표시, 모바일에서는 서랍), 이전/다음 장 이동, 맨 위로, 제목·코드 파일 이름 검색(`/` 키).
- 맨 끝 "코드 색인" : 불러온 모든 코드 파일의 경로·장·배지·줄 수.
- "검증 현황" 상자 : `build/status.json` 이 있을 때만.

  ```json
  {"tests_passed": 120, "tests_total": 120, "checked_on": "2026-12-19"}
  ```

## 파일

| 파일 | 역할 |
|---|---|
| `build.py` | 전체 파이프라인, CSP 해시, 금지 토큰 검사 |
| `mdext.py` | Markdown 확장(지시문, 상자, 제목 id, 링크, 오류 위치 보고) |
| `codeblock.py` | Pygments 구문 강조 → 테마 변수용 클래스 |
| `dotsvg.py` | Graphviz → 테마를 따르는 SVG |
| `ui.py` | 아이콘, 배지, 상자 정의 |
| `template.html` · `style.css` · `app.js` | 껍데기, 디자인(밝음/어두움/인쇄), 동작(테마·복사·서랍·검색) |
| `howto.md` | "사용법" 패널 본문 |
| `verify_doc.py` | 브라우저 검증 |
| `sample/` | 시험용 가짜 챕터와 코드 (결과 문서에는 들어가지 않음) |

## 알아 둘 점

- 제목용 글꼴은 시스템에 있는 NanumSquare(OFL)에서 쓰는 글자만 뽑아 woff2 로 넣습니다(약 26KB). 파일이 없으면 시스템 한글 글꼴로 대신합니다.
- 본문·코드 글꼴은 시스템 글꼴(Pretendard / Apple SD Gothic Neo / Malgun Gothic / Noto Sans KR)이라서 기기마다 모양이 조금 다릅니다.
- 테마는 `localStorage`(`qwenlab-theme`)에 저장하고, 저장값이 없으면 `prefers-color-scheme` 을 따릅니다. 자바스크립트가 꺼져 있어도 글과 목차는 보입니다.
