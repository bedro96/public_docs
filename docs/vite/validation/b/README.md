# validation/b — Vite 아키텍처 (section b) 실측 프로젝트

슬라이드 b02–b16 에 붙인 코드·출력은 모두 이 프로젝트에서 실제로 실행해 얻었습니다.

- 스택: vite 8.4.4 · @vitejs/plugin-react 6.3.1 · react 19.2.9 · lodash-es 4.18.1 · Node >= 22.22
- 앱: 작은 Bookshelf (lazy `Details`, CSS Modules, `?raw` markdown, `import.meta.glob`, 가상 module plugin `plugins/build-info.ts`)
- 실행: `npm ci && node run-all.mjs` (스크립트 01–10 을 차례로 실행하고 `results/*.txt` 를 다시 씁니다)

| 스크립트 | 결과 파일 | 슬라이드 |
|---|---|---|
| 01-dev-flow.mjs | results/01-dev-flow.txt | b02 b03 |
| 02-prebundle.mjs | results/02-prebundle.txt | b05 |
| 03-hmr.mjs | results/03-hmr.txt | b06 b07 |
| 04-hooks.mjs | results/04-hooks.txt | b08 b09 |
| 05-build.mjs | results/05-build.txt | b10 b11 |
| 06-env.mjs | results/06-env.txt | b12 |
| 07-assets.mjs | results/07-assets.txt | b13 |
| 08-environments.mjs | results/08-environments.txt | b14 b15 |
| 09-security.mjs | results/09-security.txt | b16 |
| 10-oxc.mjs | results/10-oxc.txt | b04 |
| (gh api / CISA KEV) | results/cve-2026-140097.txt | b16 |

주의: 빌드 시간·크기는 공유 VM 의 작은 앱 1개 값이므로 일반화하지 않습니다. CVE-2026-140097 의 PoC 는 실행하지 않았습니다(8.4.4 는 나열된 취약 범위 밖).
