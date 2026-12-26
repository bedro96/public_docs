# Vite 완전 가이드 — Next.js 16 개발자를 위한 기술 문서

Next.js(App Router)를 이미 잘 아는 개발자를 위한 Vite 기술 문서입니다. **Vite 8 (Rolldown + Oxc)** 의 동작 원리, **Next.js 16** 과의 코드 수준 비교, Vite 위에서 Next.js 같은 앱을 만드는 방법, 마이그레이션과 선택 기준을 다룹니다. 한국어 + 영어 기술 용어, 작성 Microsoft Korea STU, 기준일 2026-12-20.

- **문서 (v2, 권장)**: [`Vite_Guide_for_Nextjs_Developers_KO_v2.pptx`](Vite_Guide_for_Nextjs_Developers_KO_v2.pptx) — **89장**: 표지 → 개요 → Vite 아키텍처 → Next.js 16 아키텍처 → 코드 비교 → Vite 위의 프레임워크 → 마이그레이션 → 치트시트 → 마무리(89). 슬라이드 1–88 은 v1 과 동일하고 번호도 같으며, 참고문헌 16장을 뺀 것이 v2 입니다.
- **참고문헌**: [`Vite_Guide_References_KO.pptx`](Vite_Guide_References_KO.pptx) — 제목 슬라이드 1장 + 참고문헌 16장(총 17장). v1 의 89–104 쪽을 따로 떼어 낸 독립 문서입니다 (웹 주소는 클릭하면 열리고, 실측 항목은 이 저장소 경로).
- **원본 (v1)**: [`Vite_Guide_for_Nextjs_Developers_KO_v1.pptx`](Vite_Guide_for_Nextjs_Developers_KO_v1.pptx) — 처음 만든 105장 문서(= v2 + 참고문헌 16장 89–104 쪽). 그대로 보존하며 더 이상 수정하지 않습니다.
- **강의 (듣는 문서)**: [`lecture/`](lecture/) 폴더의 `vite-lecture.html` — v2 의 89장을 칠판 모양 플레이어로 보여 주며 **MAI-Voice-2**(`ko-KR-Haena:MAI-Voice-2`, AI 합성 음성)가 한국어로 설명하고 자동으로 다음 장으로 넘어가는 강의 페이지입니다. 슬라이드 이미지·음성·대본은 같은 폴더(`slides/`, `audio/`, `content/`)에서 불러오며 계약은 [`lecture/SPEC.md`](lecture/SPEC.md) 에 있습니다.
- 모든 슬라이드에 근거 태그가 있습니다: **[문서]** 공식 문서 · **[실측]** 이 저장소에서 실행 · **[추정]** 해석 · **[미검증]** 확인 못 함.

| 경로 | 내용 |
|---|---|
| `SPEC.md` | 작성 계약 (청중, 정확성 원칙, 섹션 계획) |
| `research/` | 조사 노트 (Vite 8, Next.js 16, 프레임워크 생태계·마이그레이션) — 출처와 확인일 포함 |
| `validation/` | **코드 검증**: 같은 "Bookshelf" 앱을 Next.js 16 / Vite SPA / Vite SSR / React Router v8 framework mode / TanStack Start / plugin-rsc 로 구현, 각 `verify` 스크립트, 주장 재현 `checks/`, `bench/` 하네스, 결과 `results/` |
| `deck/` | pptx 빌드 (pptxgenjs `build.js`, `sections/*.js`, `lib.js`), 이미지 프롬프트 `prompts/`, 생성 이미지 `images/` (MAI-Image-2.6-Flash), `qa_check.py`, 슬라이드 이미지 렌더 `tools/render_slides.py` |
| `lecture/` | 음성 강의: 플레이어(`vite-lecture.html`), 슬라이드 이미지 `slides/`, 음성 `audio/`, 대본 `content/`, 도구 `tools/`, 계약 `SPEC.md` |

## 재현

```bash
cd validation && cat README.md                      # 환경과 순서 (Node ≥ 22, npm)
cd nextjs16-app && npm ci && ./verify.sh            # 앱별 검증 (vite-spa, vite-ssr, vite-rr7 … 동일)
cd ../checks && ./run_all.sh                        # Vite 8.4 동작 주장 재현
cd ../../deck && npm ci
node build.js --exclude z --out ../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx   # v2: 89장
node build.js --only-refs --out ../Vite_Guide_References_KO.pptx                  # 참고문헌: 17장
node build.js --out /경로/v1_rebuild.pptx                                         # v1 (105장). --out 없이 실행하면 v1 파일을 덮어씁니다
python3 qa_check.py ../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx
python3 tools/render_slides.py ../Vite_Guide_for_Nextjs_Developers_KO_v2.pptx ../lecture/slides   # 강의용 이미지 (soffice, pdftoppm, Pillow 필요)
```

## 알아 둘 점

- 성능 수치는 **작은 앱 한 개**의 결과이고, 이 문서를 만든 2-vCPU VM 은 다른 작업과 공유되어 **벽시계 시간(dev 시작·HMR)은 미측정**으로 두었습니다. 빌드 CPU 시간과 번들 크기만 실었으며, 한가한 머신에서 `validation/bench` 를 다시 돌려 채울 수 있습니다.
- 버전: Vite 8.4.4, Next.js 16.4.6 (npm 최신 16.5.3), React 19.2.9, React Router 8.5.5, TanStack Start 1.0. 모델·가격이 아닌 소프트웨어 버전이므로 쓰기 전에 `npm view` 로 다시 확인하세요.
- `node_modules`, `.next`, `dist` 는 커밋하지 않습니다 (`.gitignore`).
