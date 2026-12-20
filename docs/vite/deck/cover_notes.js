module.exports = {
  tagline: "빠른 피드백 루프는 도구의 선택이 아니라 구조의 결과입니다.",
  cover: "표지. 이 문서는 Next.js 를 이미 잘 아는 개발자를 위해 Vite 를 처음부터 끝까지 설명합니다. Vite 8 (Rolldown + Oxc) 의 동작 원리, Next.js 16 과의 코드 수준 비교, Vite 위에서 Next.js 같은 풀스택 앱을 만드는 방법(React Router framework mode(v8), TanStack Start, SSR/RSC 직접 구성), 마이그레이션과 선택 기준을 다룹니다. 코드 발췌는 이 저장소의 vite/validation 에서 실제로 빌드·실행한 파일에서 가져왔습니다. 문서 예시나 의사코드는 따로 표시했고, 확인 수준은 슬라이드마다 [실측]/[문서]/[추정]/[미검증] 태그로 구분했습니다.",
  ending: "마무리. 핵심 세 가지: (1) Vite 는 dev server 와 번들러를 갖춘 빌드 도구이고 Next.js 는 라우팅·렌더링·캐시·서버 런타임까지 포함한 프레임워크입니다. 비교 대상은 같은 층위가 아닙니다. (2) Vite 위의 프레임워크(React Router v8, TanStack Start, Vike 등)를 얹으면 Next.js 와 같은 층위로 비교할 수 있으며 각 선택에는 얻는 것과 직접 책임져야 하는 것이 있습니다. (3) 마이그레이션은 한 번에 하지 말고 라우트 단위로 나누며, 선택 기준은 팀의 서버 역량·배포 환경·캐시 요구입니다.",
};
