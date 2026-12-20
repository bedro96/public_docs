# Vite 완전 가이드 — Next.js 16 개발자를 위한 기술 문서

Next.js(App Router)를 이미 잘 아는 개발자를 위한 Vite 기술 문서입니다. **Vite 8 (Rolldown + Oxc)** 의 동작 원리, **Next.js 16** 과의 코드 수준 비교, Vite 위에서 Next.js 같은 앱을 만드는 방법, 마이그레이션과 선택 기준을 다룹니다. 한국어 + 영어 기술 용어, 작성 Microsoft Korea STU, 기준일 2026-12-20.

- **문서**: [`Vite_Guide_for_Nextjs_Developers_KO_v1.pptx`](Vite_Guide_for_Nextjs_Developers_KO_v1.pptx) (약 100장: 개요 → Vite 아키텍처 → Next.js 16 아키텍처 → 코드 비교 → Vite 위의 프레임워크 → 마이그레이션 → 치트시트 → 참고문헌)
- 모든 슬라이드에 근거 태그가 있습니다: **[문서]** 공식 문서 · **[실측]** 이 저장소에서 실행 · **[추정]** 해석 · **[미검증]** 확인 못 함.

| 경로 | 내용 |
|---|---|
| `SPEC.md` | 작성 계약 (청중, 정확성 원칙, 섹션 계획) |
| `research/` | 조사 노트 (Vite 8, Next.js 16, 프레임워크 생태계·마이그레이션) — 출처와 확인일 포함 |
| `validation/` | **코드 검증**: 같은 "Bookshelf" 앱을 Next.js 16 / Vite SPA / Vite SSR / React Router v8 framework mode / TanStack Start / plugin-rsc 로 구현, 각 `verify` 스크립트, 주장 재현 `checks/`, `bench/` 하네스, 결과 `results/` |
| `deck/` | pptx 빌드 (pptxgenjs `build.js`, `sections/*.js`, `lib.js`), 이미지 프롬프트 `prompts/`, 생성 이미지 `images/` (MAI-Image-2.6-Flash), `qa_check.py` |

## 재현

```bash
cd validation && cat README.md                      # 환경과 순서 (Node ≥ 22, npm)
cd nextjs16-app && npm ci && ./verify.sh            # 앱별 검증 (vite-spa, vite-ssr, vite-rr7 … 동일)
cd ../checks && ./run_all.sh                        # Vite 8.4 동작 주장 재현
cd ../../deck && npm ci && node build.js            # pptx 다시 만들기 (이미지는 images/ 에 포함)
python3 qa_check.py ../Vite_Guide_for_Nextjs_Developers_KO_v1.pptx
```

## 알아 둘 점

- 성능 수치는 **작은 앱 한 개**의 결과이고, 이 문서를 만든 2-vCPU VM 은 다른 작업과 공유되어 **벽시계 시간(dev 시작·HMR)은 미측정**으로 두었습니다. 빌드 CPU 시간과 번들 크기만 실었으며, 한가한 머신에서 `validation/bench` 를 다시 돌려 채울 수 있습니다.
- 버전: Vite 8.4.4, Next.js 16.4.6 (npm 최신 16.5.3), React 19.2.9, React Router 8.5.5, TanStack Start 1.0. 모델·가격이 아닌 소프트웨어 버전이므로 쓰기 전에 `npm view` 로 다시 확인하세요.
- `node_modules`, `.next`, `dist` 는 커밋하지 않습니다 (`.gitignore`).
