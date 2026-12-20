# R3 — Vite 위의 프레임워크 생태계 & Next.js → Vite 마이그레이션 (리서치 노트)

> 작성: v-r3 (리서치 에이전트) · 기준일 **2026-12-20** · 대상: 섹션 e(프레임워크), f(마이그레이션/의사결정), d(비교표 컬럼) 집필자
> 근거 태그: **[문서]** 공식/1차 URL을 열어 확인(확인일은 별도 표기가 없으면 2026-12-20, 출처는 §13의 `S번호`) · **[실측]** 직접 실행(스크래치 `files/v-r3/…`, 아래 `lab` 경로) · **[추정]/[미검증]** 근거가 약함
> 실측 환경: 2코어/16GB Linux VM, Node 24.22.3, npm 11.19.1. 다른 에이전트와 CPU를 공유하므로 **시간 수치는 벤치마크가 아니라 "동작 확인"** 용입니다.

---

## 0. 먼저 읽을 것 — 브리프 수치와 달라진 점 (집필 시 반드시 반영)

`VITE_BRIEF.md`의 기준(Next 16.4.x, React 19.2, RR v7)은 **2026-12-20 현재 낡았습니다.** npm 레지스트리 실측값:

| 패키지 | 브리프 | **현재(실측)** | 비고 |
|---|---|---|---|
| vite | 8.4.x | **8.4.4** (2026-12-15) | 일치 |
| next | 16.4.x | **16.5.3** | 16.2부터 Adapter API 안정 [문서 S17] |
| react | 19.2 | **19.3.1** | react.dev 헤더도 "React v 19.3" [문서 S14] |
| react-router / @react-router/dev | v7 | **8.5.5** | v8은 2026-06-17 출시, v7은 보안패치만 [문서 S1] |
| @tanstack/react-start | "RC?" | **1.170.1 (1.0 stable: 2026-10-13)** | [문서 S6] |
| @tanstack/react-router | – | 1.171.0 | |
| vike / vike-react | – | 0.5.1 / 0.6.35 | 0.x 이지만 "1.x.x 로 (아주) 오래 유지" 로드맵 명시 [문서 S51] |
| astro / @astrojs/react | – | **7.5.2** / 7.1.10 | Node ≥22.23.4 |
| waku | – | **1.0.0-rc.7** | 아직 stable 아님 |
| @vitejs/plugin-rsc | – | **0.5.41** | 0.x (실험적) |
| nitro / nitropack | – | 3.0.261211-rc / 2.14.0 | Nitro v3는 **RC** |
| @cloudflare/vite-plugin | – | 2.2.0 | |
| rwsdk (RedwoodSDK) | – | 1.7.6 | |
| vinext (Cloudflare) | – | **1.4.9** (MIT) | 1.0 은 2026-09-28 발표 [S29] |
| @vitejs/plugin-react / create-vite | – | 6.3.1 / 9.4.1 | |
| hono | – | 5.0.3 (Waku 스타터는 ^4.13 고정) | |

- [실측] `npm view <pkg> version` 2026-12-20, 스크래치 `files/v-r3/` 의 모든 스타터가 `vite@8.4.4` 로 해소됨(`npm ls vite`).
- **결론**: 섹션 e/f 는 "React Router **v8**", "Next.js **16.5**", "TanStack Start **1.x stable**" 로 쓰고, 브리프의 v7/16.4 는 "당시 기준" 각주로만 언급하세요.
- 같은 날 이 머신의 `create-react-router@8.5.5`, `@tanstack/cli`(구 `@tanstack/create-start` 는 deprecated), `@batijs/cli`(Vike 스캐폴더, create-vike v702), `create-waku`, `create astro`, `create-vite --template rsc` 를 모두 실행했습니다(§2).

---

## 1. 지형도 한눈에

### 1.1 "Vite 위의 프레임워크" 분류 (작성자 평가·제안)

```
                  ┌────────────── 풀스택 React 프레임워크 ──────────────┐
 Vite 8 ──┬──► React Router v8 (framework mode)   : loader/action, SSR, (RSC=unstable)
 (Rolldown│──► TanStack Start 1.x                 : isomorphic 서버함수, Nitro 배포
 + Env API)──► Vike 0.5 (+vike-react)               : "프레임워크 조립 키트", 훅 기반
          │──► Waku 1.0-rc                        : RSC-퍼스트 미니멀
          │──► RedwoodSDK 1.x                     : Cloudflare 전용 RSC
          │──► vinext 1.0 (Cloudflare)            : Next.js API 재구현(호환 계층)
          ├──► Astro 7 (+@astrojs/react)          : 콘텐츠 중심, 아일랜드
          └──► @vitejs/plugin-rsc 0.5             : 프레임워크가 아닌 "RSC 빌드 기반"
                         ▲ 배포 계층: Nitro 3(nitro/vite) · @cloudflare/vite-plugin
```

- 공통점: 전부 Vite 의 **Environment API**(client / ssr / rsc 등 여러 환경을 한 번에 빌드)를 사용합니다. [실측] `react-router build` 는 "Using Vite Environment API" 를 출력, `plugin-rsc` 는 `dist/rsc|client|ssr` 3개 환경 빌드(§2.6). 공식 문서: https://vite.dev/guide/ssr (사이드바에 "Environment API → Frameworks / Runtimes") [문서 S44].
- 제외: SvelteKit·Nuxt·SolidStart 등 **비 React** 프레임워크는 이 문서 범위 밖이며, "Vite 위에서 동작하는 프레임워크 중 일부" 로 한 줄만 언급합니다(§2.8). [미검증: 개별 버전/상태는 이번에 조사하지 않음]

### 1.2 성숙도 요약표

| 프레임워크 | 버전(실측) | 상태 | 서버 렌더링 | RSC | 첫 출시/핵심 이벤트 |
|---|---|---|---|---|---|
| React Router | 8.5.5 | **stable** (v8: 2026-06-17) | SSR/SPA/pre-render | `unstable_` (실험) [S3] | Remix 와 통합(2024-12, v7) [S5] |
| TanStack Start | 1.170.1 | **stable 1.0 (2026-10-13)** | SSR/스트리밍/SPA/prerender | 실험적(`rsc.enabled`) [S11] | RC 이후 1.0, Vite 8 필수 [S7] |
| Vike | 0.5.1 | 0.x, "1.x 로 오래 유지" 선언 | SSR/SSG/SPA | 해당 없음(RSC 미지원 [추정]) | 유료 라이선스 키 정책 [S37] |
| Waku | 1.0.0-rc.7 | **RC** (공개 API 고정) [S39] | RSC 기반 SSR/SSG | **핵심 기능** | 1.0 RC 블로그 2026-08-25 [S39] |
| Astro | 7.5.2 | stable | 정적 기본 + on-demand | 아님(아일랜드) | 2026-01 Cloudflare 가 팀 인수 [S36] |
| @vitejs/plugin-rsc | 0.5.41 | **0.x 실험** | 프레임워크가 구현 | 기반 레이어 | React Router/Waku/RedwoodSDK 의 기반 [S49] |
| Nitro | 3.0.261211-rc | **v3 RC** (v2 `nitropack` 2.14 stable) | 서버 런타임 | 해당 없음 | TanStack Start 의 배포 계층 [S10,S33] |
| vinext | (1.0) | 1.0 (2026-09-28) | Next 호환 | RSC 지원 | Cloudflare 제작 [S29] |
| RedwoodSDK | 1.7.6 | 1.x | SSR | RSC | Cloudflare Workers 전용 [S43] |

- [실측] 위 버전은 `npm view`. 상태 열은 각 공식 페이지 인용(S번호).

### 1.3 주목할 "구조적 사건" (2026) — 모두 [문서]

| 날짜 | 사건 | 의미 | 출처 |
|---|---|---|---|
| 2026-01-16 | Cloudflare 가 Astro 팀 인수 ("Astro remains open source") | Astro 의 배포 1순위가 Cloudflare 로 기울 가능성 [추정] | S36 |
| 2026-06-04 | **VoidZero(Vite·Rolldown·Oxc·Vitest·Vite+)가 Cloudflare 에 합류**, "MIT 유지" 명시 | Vite 의 소유 구조 변화. 라이선스는 MIT 유지 선언 | S35 |
| 2026-06-17 | React Router v8 | v7 future flag 들을 기본값화, Node 22+/Vite 7+ | S1 |
| 2026-09-28 | **vinext 1.0** (Cloudflare) | Next API 를 Vite 위에 재구현 — "마이그레이션 최단 경로" 후보 | S29 |
| 2026-09-28 | Vite+ 1.0, **유료 계획 철회, MIT** | 라이선스 리스크 감소 | S47 |
| 2026-10-13 | TanStack Start 1.0 | "Vite/Rsbuild 선택, Nitro 로 배포" | S6 |
| 2026-11-10 | **Vite 개발서버 RCE CVE-2026-140097** (실제 악용 중) | `--host` 노출 금지 (§9) | S20 |

> 집필 주의: "Cloudflare 가 Vite·Astro·vinext·TanStack 호스팅 파트너를 모두 쥐고 있다" 는 **관찰**은 사실(위 표)이지만 "의도" 해석은 [추정] 입니다. 본문에서는 사실만 쓰고 해석은 "작성자 평가"로 분리하세요.

---

## 2. 프레임워크별 상세 (스타터를 실제 설치·빌드·실행)

> 공통 실행 로그: `files/v-r3/devcheck.sh` (dev 서버 기동 → `/` 첫 200 응답까지 시간). 모든 스타터 `GET /` 가 **200** 이었습니다 [실측].

### 2.1 React Router v8 — framework mode (`@react-router/dev`)

**한 줄 정의**: Remix v2 의 후계. "React Router is our React meta-framework"(Remix 팀) [문서 S1]. 3가지 모드(declarative / data / framework) 중 **framework mode 가 Next.js 마이그레이션 대상** 으로 문서에 명시됨 [문서 S2: reactrouter.com/start/modes].

**제공 기능**
| 영역 | 내용 | 근거 |
|---|---|---|
| 라우팅 | `app/routes.ts` 에 **코드로 선언**(file-based 는 `@react-router/fs-routes` 선택) | [실측 `rr-lab/app/routes.ts`] |
| 데이터 로딩 | route 별 `loader`(GET) / `action`(POST), 액션 후 **자동 revalidate** | [실측 `rr-lab`] |
| SSR | `react-router.config.ts` 의 `ssr: true`(기본). `false` = SPA 모드 | [실측 `rr/react-router.config.ts`] |
| API 라우트 | "resource route": 컴포넌트 없이 `loader` 가 `Response` 반환 | [실측 `api.books.ts`] |
| 미들웨어 | v8 에서 `v8_middleware` future flag 가 기본값 | [문서 S1] |
| RSC | **unstable** — `unstable_reactRouterRSC` 플러그인 + `@vitejs/plugin-rsc` peer | [문서 S3] |
| 번들 분할 | `splitRouteModules` 최상위 옵션(기본 on, v8) | [문서 S1] |
| 타입 | `react-router typegen` 이 `./+types/<route>` 생성 → `Route.LoaderArgs` 등 | [실측: typegen && tsc 통과] |

**실제 스타터 구성** [실측 `files/v-r3/rr/`]
```ts
// vite.config.ts
export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: { tsconfigPaths: true },
});
// react-router.config.ts
export default { ssr: true } satisfies Config;
```
- scripts: `react-router dev | build`, `react-router-serve ./build/server/index.js`, `react-router typegen && tsc`.
- 빌드 결과: `build/client` + `build/server/index.js`. `react-router build` 벽시계 **9.4 s**(client 1.64 s, ssr 0.72 s) — 번들 `entry.client` 222 kB(gzip 69 kB). [실측]
- 스타터 `Dockerfile`: `node:24-alpine` 멀티스테이지 + `react-router-serve`. [실측]

**Bookshelf 라우트 정의와 loader/action** [실측 `rr-lab/`, `react-router typegen && tsc` 통과, `build` 후 `react-router-serve` 로 curl]
```ts
// app/routes.ts
import { type RouteConfig, index, route } from "@react-router/dev/routes";
export default [
  index("routes/home.tsx"),
  route("books/:id", "routes/book.tsx"),
  route("api/books", "routes/api.books.ts"),
  route("admin", "routes/admin.tsx"),
  route("login", "routes/login.tsx"),
] satisfies RouteConfig;
```
```tsx
// app/routes/book.tsx  (서버 전용 코드는 *.server.ts 로 격리)
import { Form, data } from "react-router";
import type { Route } from "./+types/book";
import { addReview, getBook } from "~/lib/books.server";

export async function loader({ params }: Route.LoaderArgs) {
  const book = await getBook(params.id);
  if (!book) throw data("Not found", { status: 404 });
  return { book };
}
export async function action({ params, request }: Route.ActionArgs) {
  const form = await request.formData();
  await addReview(params.id, String(form.get("text")));
  return null; // 액션 후 loader 자동 재실행
}
export function meta({ loaderData }: Route.MetaArgs) {          // v8: `data` 파라미터 제거 → loaderData
  return [{ title: `${loaderData.book.title} - Bookshelf` }];
}
export default function BookPage({ loaderData }: Route.ComponentProps) { /* <Form method="post"> */ }
```
실행 결과 [실측]: `/books/99` → **404**, `/admin`(쿠키 없음) → **302 → /login**, `/api/books` → JSON, `POST /books/1` 후 리뷰가 목록에 반영.

**v8 에서 달라진 점(공식)** [문서 S1]: Node 22.22+, React 19.2.7+, Vite 7+, ESM only; `react-router-dom` 제거; Cloudflare dev proxy 제거(→ `@cloudflare/vite-plugin`); `meta` 의 `data` 인자 제거; 주 버전 연 1회 주기 선언; v6/Remix v2 EOL, v7 은 보안패치.

**배포 스토리** [문서 S4]: 공식 템플릿 = Node+Docker, Docker 커스텀 서버(express), Docker+Postgres(Drizzle); Vercel/Cloudflare/Netlify/EdgeOne 는 **각 벤더가 유지하는 템플릿**. 정적 호스팅은 `ssr:false`. Next 의 "Vercel 이 가장 매끈" 과 달리 **1급 벤더가 없고 여러 벤더가 따로 관리**.

**Next 와의 거리**: 모델이 정반대 — Next(서버 컴포넌트 기본·서버가 데이터 소유) vs RR(route module 의 loader/action, 컴포넌트는 기본 isomorphic). RSC 는 아직 `unstable`. 공식 문서가 Next 마이그레이션을 framework mode 의 용도로 언급 [S2].
**주된 트레이드오프**: 안정적이고 단순하지만 *캐시(`use cache`), PPR, 이미지/폰트 최적화, ISR 같은 플랫폼급 기능은 없음* — 직접 구성.

---

### 2.2 TanStack Start (1.170.1, **1.0 stable 2026-10-13**)

- [문서 S6] 발표문: "Next.js 가 RSC 를 프레임워크 원시로 거는 큰 도박을 할 때…", RSC 는 "시간을 많이 썼다"고 서술하며 서버 컴포넌트를 **기본이 아닌 옵트인** 으로 둠. 배포는 "Vite + Nitro 를 쓰라는 조언" 덕에 어댑터를 직접 유지하지 않음.
- [문서 S7 InfoQ 2026-12] Vite 사용 시 **Vite 8 필요**(Rsbuild 도 지원), `nitro-v2-vite-plugin` 제거 → `nitro/vite`, `.inputValidator` → `.validator`, `useSession` 퇴역. 팀 자체 벤치 "SSR 처리량 5.5×"는 **벤더 주장**; Platformatic 의 "Start 가 RR 보다 25% 앞, Next 는 1,000 rps 에서 어려움"은 **제3자지만 호스팅 이해관계자** → §7 에서 라벨링.

**스캐폴드** [실측 `files/v-r3/ts-start/`]
```
npx @tanstack/cli create ts-start --framework React --no-examples --non-interactive --yes --no-git --deployment nitro
```
```ts
// vite.config.ts (스타터 그대로)
plugins: [devtools(), nitro({ rollupConfig: { external: [/^@sentry\//] } }),
          tailwindcss(), tanstackStart(), viteReact()]
```
- `src/router.tsx` → `getRouter()`, `src/routes/__root.tsx` → `shellComponent` + `<HeadContent/>` + `<Scripts/>`, `routeTree.gen.ts` 자동 생성. 스타터는 `nitro 3.0.260610-beta` 와 TS `^6.0.2` 를 **고정**.
- 빌드 **3.7 s**, 로그에 `[nitro] preset: node-server`, 산출물 `.output/server/index.mjs` + `.output/public`; 실행 `node .output/server/index.mjs`. 빌드 중 `@tanstack/react-router` 의 `"use client"` MODULE_LEVEL_DIRECTIVE 경고(Rolldown) 출력. [실측]

**Bookshelf 구현** [실측 `ts-start/src`]
```ts
// src/lib/books.functions.ts — 서버 함수 (isomorphic 호출, 서버에서만 실행)
export const fetchBook = createServerFn()
  .validator((id: string) => id)
  .handler(async ({ data: id }) => getBook(id))
export const postReview = createServerFn({ method: 'POST' })
  .validator((d: { id: string; text: string }) => d)
  .handler(async ({ data }) => { await addReview(data.id, data.text); return { ok: true } })
export const readSession = createServerFn().handler(async () => {
  const cookie = getRequestHeader('cookie') ?? ''           // '@tanstack/react-start/server'
  return { session: /(?:^|;\s*)session=([^;]+)/.exec(cookie)?.[1] ?? null }
})
```
```tsx
// src/routes/books.$id.tsx — 파일 라우트
export const Route = createFileRoute('/books/$id')({
  loader: async ({ params }) => { const b = await fetchBook({ data: params.id }); if (!b) throw notFound(); return b },
  head: ({ loaderData }) => ({ meta: [{ title: `${loaderData?.title} - Bookshelf` }] }),
  component: BookPage,                  // 제출 후 `await router.invalidate()`
})
// src/routes/admin.tsx — 가드
beforeLoad: async () => { const s = await readSession(); if (!s.session) throw redirect({ to: '/login' }); return s }
// src/routes/api.books.ts — 서버 라우트(API)
export const Route = createFileRoute('/api/books')({ server: { handlers: { GET: async () => Response.json(await listBooks()) } } })
```
실행 결과 [실측]: `/books/99` → 404, `/admin` → **307 → /login**, `/api/books` JSON; **`/_serverFn/x` 를 Origin 헤더 없이 호출 → 403**(CSRF 미들웨어 기본값). 서버함수 문서 [S9]: same-origin RPC, `createCsrfMiddleware`, `.functions.ts`/`.server.ts` 관례.

**기능/배포**: file routes, 타입 안전 search params, SSR + 스트리밍, SPA/prerender, `createMiddleware`(`src/start.ts`), 서버 라우트. 배포 타깃(`--deployment`): `cloudflare | netlify | nitro | railway | render | vercel`, 호스팅 문서는 `node-server`, `bun`, `appwrite-sites` 도 나열, **공식 파트너 = Cloudflare / Netlify / Railway** [문서 S10]. RSC: `tanstackStart({ rsc:{ enabled:true } })` + `@vitejs/plugin-rsc` — 문서 경고 "Server Components are experimental!" [문서 S11]; `@tanstack/react-start-rsc` 0.1.70(2026-12-05) [실측 npm].

**Next 와의 거리**: 서버 컴포넌트 없이도 서버 함수·SSR·스트리밍을 제공 → **"RSC 를 안 쓰는 Next 사용자"** 에게 가장 가까움. 공식 `migrate-from-next-js` 문서와 `examples/react/start-next-migration` 예제가 있고 `app/layout.tsx → src/routes/__root.tsx`, `generateStaticParams → prerender 설정`, `next/image → Unpic` 로 매핑 [문서 S8].
**트레이드오프**: 타입/라우팅 DX 최고 수준이지만 (1) 2026-05 TanStack npm **공급망 웜(§9)**, (2) 서버 컴포넌트·캐시 컴포넌트 부재, (3) Nitro v3 가 RC/beta — 스타터가 beta 에 고정된 점은 **배포 계층 성숙도 리스크**.

---

### 2.3 Vike 0.5.1 (+ `vike-react` 0.6.35)

- 정의: Vike 공식 Why 는 코어를 "an unopinionated, agnostic, and stable core" 로 설명하고, 나머지는 **확장(extensions)** 이 얇은 접착 코드로 채운다고 서술 [문서 S67 `vike.dev/why`, S38 `vike.dev/nextjs`]. (작성자 요약: 프레임워크를 "조립"하는 안정 코어)
- 스캐폴드 [실측 `vike-app/`]: `npx @batijs/cli vike-app --react --skip-git`. 옵션: `--cloudflare --vercel --netlify --aws --docker --telefunc --trpc --better-auth` 등, 서버는 `--hono`/`--express` 등을 골라야 프로덕션 서버가 생성됨(미선택 시 서버 없음). 스캐폴드가 `.agents/skills/vike/SKILL.md` 를 같이 생성.
```ts
// vite.config.ts
plugins: [vike(), react()]                  // @vitejs/plugin-react 와 병행
// pages/+config.ts
const config: Config = { title: "My Vike App", extends: [vikeReact] }
// pages/star-wars/@id/+data.ts — 라우트 파라미터 @id
export async function data(pageContext: PageContextServer) {
  const config = useConfig();                              // vike-react/useConfig
  const res = await fetch(`…/films/${pageContext.routeParams.id}.json`);
  const movie = await res.json();
  config({ title: movie.title });                          // <title> 설정
  return { movie };                                        // 클라이언트로 직렬화 → 최소화 권장
}
```
- 파일 규약("plus files"): `+Page.tsx`, `+Layout.tsx`, `+Head.tsx`, `+data.ts`, `+config.ts`, `+route.ts`, `+guard.ts`(후자는 [미검증: 공식 문서 미열람]) …  `pages/index/+Page.tsx` 등 [실측 파일 트리]. 빌드 **2.9 s** → `dist/client`, `dist/server/entry.mjs`. [실측]
- Vike CLI 는 Vite CLI 를 **대체**(`vike dev|build|preview`) [문서 `vike.dev/migration/cli`, 검색결과 열람].
- **라이선스 정책**(중요, 문서 S37): 코드는 MIT 이지만 **대규모 팀/기업은 라이선스 키를 구매해야 하고**(Large team/company), 소규모 팀은 키 없이 무료(원문: "Small team … 100% free and without any license key"), 경제적으로 어려우면 무료 접근 신청 가능(`vike.dev/free`). 소스가 MIT 라도 **조직 정책상 "키 정책 준수"가 요구될 수 있음** — 도입 전 법무 검토 항목.
- Next 와의 거리: Next 는 "닫힌 내부 라우팅/컴파일러 추상화", Vike 는 "열린 코어+훅" 이라는 것이 Vike 측 주장(**벤더 비교 — 자기 홍보**) [S38]. RSC 는 지원하지 않는 것으로 보임 [추정: 공식 RSC 문서를 못 찾음].
**트레이드오프**: 자유도·장기 안정성 ↔ **"어느 조각을 고를지" 직접 결정** + 커뮤니티 규모 작음(주간 다운로드 §8).

---

### 2.4 Astro 7.5.2 (+ `@astrojs/react` 7.1.10) — 아일랜드

- 개념 [문서 S41 islands]: 페이지는 정적 HTML, 상호작용이 필요한 부분만 **island** 로 하이드레이션. React 는 "UI 프레임워크 중 하나" 로 `astro add react`.
```astro
---  // src/pages/books.astro  [실측 astro-app]
import Like from '../components/Like.tsx';
const books = [{ id: '1', title: 'Dune' }, { id: '2', title: 'Neuromancer' }];
---
<ul>{books.map((b) => <li>{b.title} <Like client:visible /></li>)}</ul>
```
  빌드 산출 HTML: `<astro-island client="visible" component-url="/_astro/Like.*.js" renderer-url=…>` — `client:visible` 이면 뷰포트 진입 시에만 JS 로드 [실측, 빌드 2페이지].
- 기본은 **정적 출력**(`dist/index.html` + `_astro`). 서버 렌더링은 **어댑터**(Node/Vercel/Netlify/Cloudflare 공식) 추가 후 페이지별 opt-out [문서 S41 on-demand-rendering]. 기능 목록: Actions, Sessions, Route caching, Server islands, Content collections, i18n, View transitions (문서 사이드바).
- 2026-01-16 Cloudflare 에 팀 합류, "오픈소스 유지" [문서 S36]. Astro 6 부터 **dev 서버가 Vite 기반으로 재설계**(블로그 문구) [문서 S36].
- **Next 와의 거리**: 앱(대시보드, 인증, 상태 많은 SPA)이 아니라 **콘텐츠 사이트** 용. 서버 컴포넌트 개념 없음(React 는 island 안에서만). 따라서 "Next 앱 → Astro" 는 보통 **마케팅/문서/블로그 영역만** 분리할 때 적합. [작성자 평가]
**트레이드오프**: 극단적으로 적은 JS ↔ 페이지 간 공유 상태/라우팅은 직접 해결(아일랜드 간 상태 공유는 nanostores 등 별도) [추정].

---

### 2.5 Waku 1.0.0-rc.7 — RSC 퍼스트 미니멀

- 정의 [문서 S39, waku.gg]: "minimal React framework", RSC 기반, "공개 API 고정, unstable 은 명시" (RC 블로그). 위험 신호: 2026-09 rc.2 에서 "breaking: drop deprecated apis" [문서: openreplay 블로그 열람].
- 스타터 [실측 `waku-app/`, `create-waku --template 01_basic`]
```ts
// waku.config.ts
export default defineConfig({ vite: { plugins: [tailwindcss(), react(), babel({ presets: [reactCompilerPreset()] })] } });
// src/pages/index.tsx — async 서버 컴포넌트 + 렌더 모드
export default async function HomePage() { const data = await getData(); return (<div>…<Counter /></div>) }
export const getConfig = async () => ({ render: 'static' }) as const;
```
  `src/components/counter.tsx` 는 `'use client'`; `src/middleware/no-trailing-slash.ts` 는 **Hono 미들웨어**; 의존성: `hono ^4.13`, `react-server-dom-webpack ~19.3.1`.
- **직접 확장 실험** [실측 `waku-app` 에 추가, `waku build` 3.85 s, `waku start` 후 curl]:
```tsx
// src/pages/books/[id].tsx — 동적 세그먼트 + 인라인 서버 함수
export default async function BookPage({ id }: PageProps<'/books/[id]'>) {
  const book = books.find((b) => b.id === Number(id));
  if (!book) return <h1>404 Book not found</h1>;       // ← 상태코드는 여전히 200 (아래 참고)
  const addReview = async (text: string) => { 'use server'; reviews[book.id].push(text); };
  return (<div><title>{book.title}</title><h1>{book.title}</h1><ReviewForm addReview={addReview} /></div>);
}
export const getConfig = async () => ({ render: 'dynamic' }) as const;
// src/pages/_api/books.ts — API 라우트는 `_api` 폴더, 파일명이 곧 URL
export const GET = async () => Response.json(books);
```
  결과: `/books/1` 200 HTML, **`/books/99` 도 200**(JSX 로 404 문구를 렌더했을 뿐, 상태코드 제어는 별도 API 필요), **`GET /books` → JSON 200, `GET /api/books` → 404** (`_api/books.ts` 는 `/books` 로 노출 — `/api` 접두사가 **자동으로 붙지 않음**, README 의 `ApiContext<'/users/[id]'>` 예제와 일치). [실측 `waku-app`, README `node_modules/waku/README.md` L1132~]
- 빌드 산출: `dist/public`(정적, `RSC/` 포함), `dist/server`, `dist/serve-node.js`; SSG 실행 후 "static-only chunk prune" 로그. 기본 어댑터는 Node 이며 **Vercel/Netlify/Cloudflare 에서 빌드하면 자동 전환**, AWS Lambda/Deno/Bun 어댑터 별도 [문서 S40].
- 보안 이력: **CVE-2026-49455**(RSC 서버액션 디스패처가 Origin 검증 안 함 → CSRF, 1.0.0-beta.1 이전) [S26], **CVE-2026-49456**(`unstable_redirect` open redirect) [S25]. React2Shell 영향 목록에도 포함 [S24].
**Next 와의 거리**: 서버 컴포넌트·서버 액션은 Next 와 **가장 비슷한 멘탈 모델**, 하지만 캐싱 레이어/ISR/이미지/미들웨어 체계가 없음(미들웨어는 Hono). **트레이드오프**: 가장 순수한 RSC ↔ RC, 작은 커뮤니티(주간 10만), 상태코드·에러 처리 등 세부는 직접.

---

### 2.6 `@vitejs/plugin-rsc` 0.5.41 — Vite 공식 RSC 기반 (프레임워크 아님)

- 위치: `vitejs/vite-plugin-react` 모노레포의 `packages/plugin-rsc`. 공식 템플릿 = `npm create vite@latest -- --template rsc` (examples/starter). README 는 "React Router 가 공식 RSC 지원을 가지므로 `examples/react-router` 는 대체됨", 예제 `use-cache`, `ppr`, `ssg`, `no-ssr` 를 언급. [실측 `rsc-app/node_modules/@vitejs/plugin-rsc/README.md`, 문서 S49]
- **3개 환경**으로 동작 — 아래는 스타터 `vite.config.ts` [실측]:
```ts
export default defineConfig({
  plugins: [rsc(/* entries 단축 옵션 | serverHandler:false (예: @cloudflare/vite-plugin 사용 시) */), react()],
  environments: {
    rsc:    { build: { rollupOptions: { input: { index: './src/framework/entry.rsc.tsx'     } } } }, // react-server 조건, Flight 직렬화·서버함수
    ssr:    { build: { rollupOptions: { input: { index: './src/framework/entry.ssr.tsx'     } } } }, // Flight 역직렬화 + HTML SSR
    client: { build: { rollupOptions: { input: { index: './src/framework/entry.browser.tsx' } } } }, // hydrate, 서버함수 호출
  },
})
```
```tsx
// src/framework/entry.rsc.tsx (발췌)
import { renderToReadableStream, createTemporaryReferenceSet, decodeReply,
         loadServerAction, decodeAction, decodeFormState } from '@vitejs/plugin-rsc/rsc/server'
export default { fetch: handler }           // 기본 export 가 요청 핸들러
async function handler(request: Request) {
  // isAction → decodeReply → loadServerAction(id).apply(null,args) → returnValue
  // 그 후 renderToReadableStream({ root: <Root/>, returnValue, formState }) → ssr 환경의
  // import.meta.viteRsc.loadModule('ssr','index') 로 HTML 로 변환
}
// src/action.tsx → 'use server' + export async function updateServerCounter(change)
// src/client.tsx → 'use client'
```
- Flight 페이로드 확인 [실측]: `GET /_.rsc` → `I["…",[],"ClientCounter",1]`, `{"id":"…#updateServerCounter","bound":…}`.
- 빌드 **6.3 s**, 3개 환경 순차 빌드 → `dist/rsc`, `dist/client`, `dist/ssr`; 경고 `[INEFFECTIVE_DYNAMIC_IMPORT]` 1건. dev "첫 200" 10.6 s(콜드, 참고용). [실측]
- 해석(작성자 평가): 이 플러그인이 **React Router RSC, Waku, RedwoodSDK, TanStack Start RSC 의 공통 기반**이라 "Vite 위의 RSC = 이 플러그인의 성숙도" 입니다. 0.5.x 이므로 **RSC 지원 성숙도는 Next 보다 한 단계 아래**.
- 보안: React2Shell(CVE-2025-55182, CVSS 10)의 영향 패키지 목록에 `@vitejs/plugin-rsc`, `waku`, `rwsdk`, `react-router`(RSC 프리뷰) 가 포함됨 [문서 S23, S24].

---

### 2.7 Nitro (`nitro/vite`) — 배포 계층

- [문서 S33] "Nitro 를 Vite 플러그인으로 추가하면 **프론트 옆에 서버(API 라우트, SSR, 어디든 배포되는 프로덕션 빌드)** 가 생김". `vite dev` = 하나의 dev 서버(서버 코드는 격리 워커에서 실행 + 자동 리로드), `vite build` = client+server 를 `.output/` 하나로. "vite 플러그인 사용 시 `nitro dev` 보다 `vite dev` 를 쓰라".
```ts
import { nitro } from "nitro/vite";
export default defineConfig({ plugins: [nitro()] });   // serverDir 기본 false → "server" 지정해야 스캔
```
- 프리셋 [문서 S34]: 기본 출력 = **Node.js server**; CI 환경에서 **zero-config 자동 감지**: AWS Amplify, Azure, Cloudflare, Firebase App Hosting, Netlify, Stormkit, Vercel, Zeabur. 변경은 `NITRO_PRESET` / config / `--preset`.
- [실측] TanStack Start 스타터에서 `[nitro] preset: node-server` 로 빌드, `.output/server/index.mjs`.
- 버전: **v3 는 RC(3.0.261211-rc)**, v2(`nitropack 2.14`)는 stable. 다운로드: nitro 약 994만/주, nitropack 약 416만/주 [실측 §8] — Nuxt 가 nitropack 의존이라 대부분은 Nuxt 경유로 보임 [추정].
**트레이드오프**: 배포 어댑터를 직접 유지하지 않아도 됨 ↔ 프리셋별 런타임 차이(Workers vs Node)와 **v3 RC 의존**.

---

### 2.8 그 밖에 2026 년에 의미 있는 것들

| 이름 | 무엇 | 상태/근거 | 한 줄 평가 |
|---|---|---|---|
| **vinext** (Cloudflare) | Next.js **API 표면**을 Vite 플러그인으로 재구현(Pages+App Router, RSC, 서버액션, 미들웨어, 라우트 핸들러, ISR, `output:'export'`) | 2026-02 "AI 로 1주 만에" 실험 → **2026-09-28 1.0**; 격차: `use cache`/PPR 부분 구현, 빌드타임 이미지·폰트 최적화 미완 [S29,S30]. OpenNext 는 "더 오래되고 성숙" 이라고 README 가 직접 명시 [S30] | Next 앱을 **거의 그대로** 옮기는 최단 경로 후보지만 *호환 계층* 이므로 격차 검증 필수 |
| **RedwoodSDK** (`rwsdk` 1.7.6) | Cloudflare 전용 "SSR+RSC+서버함수+realtime" Vite 플러그인 | [문서 S43] Workers 가이드 | 배포 종속(Workers) 수용 시 선택 |
| **Hono + Vite SSR** | `@cloudflare/vite-plugin` 이 Worker 를 별도 Vite 환경으로 실행(workerd) | [문서 S48] "Start/RR v8 에서는 Worker 가 SSR 에 쓰임" | "프레임워크 없이" 직접 구성하는 가장 얇은 길 |
| SvelteKit / Nuxt / SolidStart | 비 React, Vite 기반 | 한 줄만 언급 [미검증] | 범위 밖 |

- vinext 사용 시 `vinext check`(호환성 점검), `vinext init`, `cloudflare.config.ts`(wrangler 설정 대체) [문서 Cloudflare 마이그레이션 가이드, S29 내 링크 확인 — 검색 결과 열람]. **주의**: Cloudflare 가이드의 "next dev/build 는 마이그레이션 후에도 계속 동작" — **비파괴적 도입** 가능.
- 평가: vinext 는 "Next → Vite" 질문의 **세 번째 선택지**(① RR/Start/Vike 로 *재작성*, ② Next 유지, ③ vinext 로 *호환 이전*). 집필자는 §10 의사결정에 반영하세요.

---

## 3. Next.js 16.5 대비 기능 매트릭스 (≥8 측면)

> 읽는 법: ✅ 1급 지원 / ◐ 부분·직접 구성 / ✗ 없음 / ? 확인 못 함. 근거는 §2 의 [실측]·[문서]. "Next" 열은 Next 공식 문서 지식 + 이번 `lab-next` 실측.
> 이 표는 **작성자 평가·제안**(공정 비교 목적). 어느 칸도 "우열"이 아니라 "내장 vs 직접 구성" 입니다.

| 측면 | Next 16.5 | React Router v8 | TanStack Start 1.x | Vike 0.5 | Waku rc | Astro 7 |
|---|---|---|---|---|---|---|
| 라우팅 | 파일 기반 `app/` | **코드 선언** `app/routes.ts` [실측](fs-routes 선택) | 파일 기반 + `routeTree.gen.ts` [실측] | "plus files" 폴더 [실측] | 파일 기반 `src/pages` [실측] | 파일 기반 `src/pages` [실측] |
| 데이터 로딩 | async 서버 컴포넌트·`fetch` | route `loader` [실측] | route `loader` + `createServerFn` [실측] | `+data.ts` [실측] | async 서버 컴포넌트 [실측] | frontmatter 에서 데이터 준비 [실측] |
| 변이(mutation) | Server Actions `"use server"` | route `action` + `<Form>` [실측] | `createServerFn({method:'POST'})` [실측] | Telefunc/tRPC 옵션 [실측: 스캐폴드 플래그] | `'use server'` 인라인 [실측] | Actions [문서 S41 사이드바] |
| SSR/스트리밍 | ✅ | ✅ SSR (스트리밍 지원 [미검증]) | ✅ SSR+스트리밍 [문서 S6] | ✅ SSR/SSG/SPA | ✅ | on-demand + server islands [문서] |
| **RSC** | ✅ stable(가장 완전, react.dev) [S12] | ◐ `unstable_` [S3] | ◐ experimental [S11] | ✗ [추정] | ✅(핵심) rc | ✗ (island 모델) |
| API 라우트 | `route.ts` [실측] | resource route [실측] | `server.handlers` [실측] | 서버(Hono/Express) 선택 [실측] | `_api/*.ts` [실측] | endpoints [문서 사이드바] |
| 미들웨어 | `proxy.ts`(구 middleware) [실측] | v8 middleware(기본) [S1] | `createMiddleware`/`start.ts` [문서 S8] | 서버 미들웨어 | Hono 미들웨어 [실측] | middleware [문서 사이드바] |
| 캐싱/ISR | `use cache`·ISR·PPR | ✗ (HTTP 헤더로 직접) [추정] | ✗ (loader 캐시 옵션·Query 로 직접) [추정] | ✗ | `render: static/dynamic` 슬라이스 [실측] | Route caching [문서 사이드바] |
| 이미지 | `next/image` 내장 | ✗ | Unpic 로 대체 [S8] | ✗ | ✗ | ✅ Images [문서 사이드바] |
| 폰트 | `next/font` | ✗ | ✗ | ✗ | ✗ | Fonts [문서 사이드바] |
| 메타데이터 | `metadata`/`generateMetadata` [실측] | `meta()` [실측] | `head()` [실측] | `+Head`/`useConfig` [실측] | JSX `<title>` [실측] | `<head>` 직접 |
| 정적 export/prerender | `output:'export'`, `generateStaticParams` | `prerender()` [실측 §4.4] | prerender 설정 [S8] | SSG/prerender [문서] | `staticPaths` [실측] | **기본값** [실측] |
| i18n 라우팅 | 내장 지침 | 라이브러리 | 라이브러리 | 가이드 존재 [문서 사이드바] | 라이브러리 | 내장 [문서 사이드바] |
| 배포 | Vercel 최적 + **Adapter API stable(16.2)** [S17] | 벤더별 템플릿 [S4] | Nitro/Cloudflare/Netlify/Railway [S10] | 스캐폴드 플래그 [실측] | 어댑터 자동 전환 [S40] | 공식 어댑터 4종 [S41] |
| 타입 안전 | `typedRoutes` 선택 | typegen [실측] | 라우트 타입 자동 [실측] | ◐ | typegen [실측 `pages.gen.ts`] | ◐ |
| 성숙도 신호 | 주간 9,622만 다운로드 [§8] | 8,578만 | 1,807만 | 15.8만 | 10.4만 | 1,426만 |

**읽기 요약(작성자 평가)**
1. "RSC + 캐시 + 이미지 + 폰트 + ISR" 전부를 한 프레임워크에서 얻는 것은 **Next 뿐** 입니다(vinext 는 호환 계층이므로 별도).
2. Vite 쪽은 **"필요한 것만 조립"** 모델 — 그 값은 *선택 비용* 입니다.
3. RSC 가 필요 없다면 Start/RR 이 가장 가깝고, RSC 가 필요하면 아직 Next 가 안전(Vite 쪽 RSC 는 전부 pre-stable, §9.2).

---

## 4. Next.js → Vite 마이그레이션 플레이북

### 4.1 먼저 "얼마나 어려운 앱인지" 분류 (작성자 평가)

| 신호(코드 검색) | 난이도 | 이유 |
|---|---|---|
| `"use client"` 만 있고 서버 컴포넌트 데이터 fetch 가 얕음 | 쉬움 | loader/serverFn 로 이동 |
| `async` 서버 컴포넌트가 곳곳에서 DB 호출 | 중간 | 컴포넌트 → loader 로 **데이터 소유권 이동** 필요 |
| `"use cache"`/`unstable_cache`/PPR/`revalidateTag` | **어려움** | 대응 기능이 프레임워크 밖(직접 구성 or vinext) |
| `next/image` 대량 + 자동 최적화 의존 | 중간 | Unpic/Cloudflare Images/직접 `<img srcset>` |
| `middleware`/`proxy.ts` 로 인증·라우팅 | 중간 | loader 가드로 분산(중앙 필터 상실) |
| Pages Router 잔존 | 중간~쉬움 | 오히려 loader 모델과 비슷 |

### 4.2 권장 순서 (공식 TanStack 문서 흐름 + 실측 교훈 통합)

| 단계 | 할 일 | 검증 방법 |
|---|---|---|
| 0 | 인벤토리: 라우트 수, RSC/서버액션/`use cache`/ISR/`next/*` import 수 (`grep -r "from \"next/"`) | 표로 정리 |
| 1 | **목표 선택**: ① RR v8 ② TanStack Start ③ Vike ④ vinext(호환) ⑤ Next 유지 — §10 | 의사결정표 |
| 2 | 비파괴 병행: 별도 브랜치에 새 프레임워크 스캐폴드, 공유 로직(`lib/`)만 이동. vinext 는 **기존 next 설정을 건드리지 않고** 병행 가능 [문서 S30] | 두 빌드가 동시에 통과 |
| 3 | 라우팅/레이아웃 이식(§4.3 표) | 라우트별 200/404/302 비교 |
| 4 | **데이터 소유권 이동**: async 컴포넌트 → loader/serverFn | 렌더 HTML diff |
| 5 | 변이: Server Action → action/serverFn, `revalidatePath` → 자동/`invalidate` | POST 후 목록 반영 |
| 6 | 인증/가드: `proxy.ts` → loader 가드(**권한 검사를 데이터 근처에 두기**: Next 12월 보안릴리스도 같은 권고 [S18]) | 쿠키 없음 → 302/307 |
| 7 | env/비밀값(§4.5 함정), 이미지·폰트·메타 | 프로덕션 빌드에서 값 길이/노출 확인 |
| 8 | 배포 타깃 결정(Node+Docker / Cloudflare / Vercel / Netlify) | 스테이징 |

### 4.3 API 매핑표 (24행)

> 열: **Next 16** → **React Router v8 / TanStack Start**. "검증" 열: [실측]=`lab-next`·`rr-lab`·`ts-start` 에서 실행, [문서]=공식 문서 열람, [추정]=일반 지식(미열람).

| # | Next 16 | React Router v8 | TanStack Start | 검증 |
|---|---|---|---|---|
| 1 | `next/link` `<Link href="/books/1">` | `<Link to="/books/1">` | `<Link to="/books/$id" params={{id}}>` (타입 안전) | [실측] |
| 2 | `useRouter()` (`next/navigation`) `push/replace` | `useNavigate()` | `useNavigate()` / `router.navigate` | [문서] RR·Start 일반 |
| 3 | `usePathname()` | `useLocation().pathname` | `useLocation()` / `useRouterState` | [추정] |
| 4 | `useSearchParams()` | `useSearchParams()` | 라우트 `validateSearch` + `Route.useSearch()` | [추정] |
| 5 | `useParams()` / `params: Promise<…>` | `params.id`(loader/컴포넌트 `Route.ComponentProps`) | `Route.useParams()` / loader `params` | [실측] (Next 는 `await params`) |
| 6 | `next/image` | 없음 → `<img>`/CDN 변환 | **Unpic** [S8] | [문서] Start |
| 7 | `next/font` | `@fontsource/*` CSS import | 동일 | [추정] |
| 8 | `metadata` / `generateMetadata` | `export function meta({loaderData})` | `head: ({loaderData}) => ({meta:[…]})` | [실측] |
| 9 | `next/head` (Pages) | `<title>` 직접 / `meta` | `<HeadContent/>` + `head` | [실측] root |
| 10 | `next/dynamic` | `React.lazy` + `<Suspense>` (라우트 단위 분할은 자동) | 동일, 라우트 코드분할 자동 | [추정] |
| 11 | Route Handler `app/api/x/route.ts` `GET` | **resource route**: 컴포넌트 없는 `loader` 가 `Response.json` | `server: { handlers: { GET } }` | [실측] |
| 12 | Server Action `"use server"` | route `action` + `<Form method="post">` | `createServerFn({method:'POST'}).handler` | [실측] |
| 13 | `revalidatePath()` / `revalidateTag()` | **액션 후 loader 자동 재실행** | `await router.invalidate()` | [실측] (태그 단위 캐시는 없음) |
| 14 | `proxy.ts` (구 `middleware.ts`) + `matcher` | route `loader` 에서 `throw redirect()` / v8 middleware | `beforeLoad` + `throw redirect()` / `createMiddleware` | [실측] (loader·beforeLoad) |
| 15 | `redirect()` / `permanentRedirect()` | `throw redirect("/login")` (실측 **302**) | `throw redirect({to})` (실측 **307**) | [실측] — 상태코드 차이 주의 |
| 16 | `notFound()` | `throw data("Not found", {status:404})` | `throw notFound()` | [실측] |
| 17 | `cookies()` / `headers()` | `request.headers.get("cookie")` (loader/action 인자) | `getRequestHeader('cookie')` (`@tanstack/react-start/server`) | [실측] |
| 18 | `process.env.NEXT_PUBLIC_X` | `import.meta.env.VITE_X` | `import.meta.env.VITE_X` | [실측] 빌드 시 인라인 |
| 19 | `process.env.SECRET`(서버) | `process.env` **는 `.env` 를 자동 로드하지 않음**(§4.5) | 동일 | [실측] |
| 20 | `generateStaticParams` | `react-router.config.ts` `prerender()` | prerender 설정 [S8] | [실측] RR |
| 21 | ISR `revalidate = 60` | 없음 → `Cache-Control: s-maxage, stale-while-revalidate` + CDN | 동일 | [추정] (vinext 는 ISR 제공 [S29]) |
| 22 | i18n routing (`i18n` config / `[locale]`) | 라이브러리(react-i18next/Paraglide 등) + `:lang?` 세그먼트 | 동일 | [추정] |
| 23 | `next/script` | `<script>` 를 `links/scripts`·root 에 직접 | `head` 의 `scripts` | [추정] |
| 24 | `next/og`(`ImageResponse`) | 리소스 라우트 + `satori`/`@vercel/og` | 서버 라우트 + `satori` | [추정] |
| 25 | `layout.tsx` / `loading.tsx` / `error.tsx` | `root.tsx`+`<Outlet/>`, `HydrateFallback`, `ErrorBoundary` export | `__root.tsx`, `pendingComponent`, `errorComponent` | [추정] (`__root.tsx` 치환만 S8 로 확인) |
| 26 | `next.config.ts` `rewrites/redirects` | `vite.config.ts` `server.proxy`(dev)·호스팅 설정 | Nitro `routeRules` [추정] | [추정] |
| 27 | `next build` 출력(`.next/standalone`) | `build/server/index.js` + `react-router-serve` [실측] | `.output/server/index.mjs` (Nitro) [실측] | [실측] |

### 4.4 Before / After — 가장 흔한 6 패턴 (전부 `lab-next`/`rr-lab`/`ts-start` 에서 실제 빌드·실행)

**P1. 목록 + 링크 + 동적 라우트**
```tsx
// Next                                      // RR v8                                       // TanStack Start
<Link href={`/books/${b.id}`}>{b.title}</Link>  <Link to={`/books/${b.id}`}>{b.title}</Link>   <Link to="/books/$id" params={{ id: b.id }}>{b.title}</Link>
// app/books/[id]/page.tsx                    // routes.ts: route("books/:id", "routes/book.tsx")   // src/routes/books.$id.tsx
```
**P2. 서버 데이터 + 404** — Next: `async` 컴포넌트에서 `await params; notFound()`. RR/Start: `loader` 에서 `data(…,{status:404})` / `notFound()`. 결과 모두 **404** [실측].
```tsx
// Next
export default async function BookPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params; const book = await getBook(id); if (!book) notFound(); /* … */ }
// RR v8
export async function loader({ params }: Route.LoaderArgs) { const book = await getBook(params.id); if (!book) throw data("Not found", { status: 404 }); return { book }; }
```
**P3. 변이 후 갱신**
```tsx
// Next: 폼 + 서버 액션 + revalidatePath
async function add(fd: FormData) { "use server"; await addReview(id, String(fd.get("text"))); revalidatePath(`/books/${id}`); }
<form action={add}> … </form>
// RR v8: action 반환 후 loader 자동 재실행
export async function action({ params, request }: Route.ActionArgs) { await addReview(params.id, String((await request.formData()).get("text"))); return null; }
<Form method="post"> … </Form>
// Start: serverFn + 수동 invalidate
const postReview = createServerFn({ method: 'POST' }).validator(...).handler(async ({ data }) => { await addReview(data.id, data.text); return { ok: true } })
onSubmit → await postReview({ data:{ id, text } }); await router.invalidate()
```
RR 는 `POST /books/1` 후 목록에 반영 [실측], Next 도 동일 결과, Start 는 `invalidate` 가 **필수**(안 부르면 목록 stale).

**P4. API 라우트**
```ts
// Next app/api/books/route.ts        // RR routes/api.books.ts           // Start routes/api.books.ts
export async function GET() { return Response.json(await listBooks()) }  /  export async function loader() { return Response.json(await listBooks()) }  /  server:{handlers:{GET: async()=>Response.json(await listBooks())}}
```
**P5. `proxy.ts` 인증 가드**
```ts
// Next proxy.ts — 중앙 필터           // RR: 라우트별 loader — 분산
export function proxy(req: NextRequest) { if (!req.cookies.get("session")) return NextResponse.redirect(new URL("/login", req.url)) }
export const config = { matcher: "/admin/:path*" }
export async function loader({ request }) { /* cookie 파싱 */ if (!session) throw redirect("/login"); }
// Start: beforeLoad: async () => { const s = await readSession(); if (!s.session) throw redirect({ to: '/login' }); return s }
```
실측: Next **307**, RR **302**, Start **307**. → 리다이렉트 상태코드 테스트/SEO 기대값 점검. 또한 Next 12월 보안 릴리스는 "Proxy 만 믿지 말고 데이터 근처에서 인가"를 권고 [S18] — **loader 분산 모델은 이 권고와 방향이 같음**(작성자 평가).
**P6. 메타데이터 + 환경변수**
```tsx
// Next: export async function generateMetadata({ params }) { …; return { title: `${book.title} - Bookshelf` } }   //  process.env.NEXT_PUBLIC_APP_NAME
// RR : export function meta({ loaderData }: Route.MetaArgs) { return [{ title: `${loaderData.book.title} - Bookshelf` }] }   //  import.meta.env.VITE_APP_NAME
// Start: head: ({ loaderData }) => ({ meta: [{ title: `${loaderData?.title} - Bookshelf` }] })
```
`VITE_APP_NAME` 은 **빌드 때 인라인되어 "Bookshelf" 로 렌더** [실측 RR].

**P7(보너스). `generateStaticParams` → prerender** [실측 `rr-lab/react-router.config.ts`]
```ts
export default { ssr: true,
  async prerender() { const books = await listBooks(); return ["/", ...books.map((b) => `/books/${b.id}`)]; } } satisfies Config;
```
`react-router build` 가 `Prerender (html): /books/1 -> build/client/books/1/index.html` 과 `.data` 파일을 출력, 빌드 2.1 s. [실측]

### 4.5 실측으로 확인한 마이그레이션 함정

| # | 함정 | 증거 | 대처 |
|---|---|---|---|
| 1 | **서버 비밀값 `.env` 가 `process.env` 로 안 들어옴.** Next 는 `.env` 를 서버 `process.env` 에 로드(길이 14)하지만 RR/Start 프로덕션은 **0** | [실측] RR prod `API_SECRET` 길이 0, Start `.output` 도 0 | 호스트의 실제 환경변수로 주입(`API_SECRET=… react-router-serve` → 길이 10 [실측]) 또는 `node --env-file=.env …` → 길이 14 [실측]. dev 서버 동작은 별도 확인 필요 [미검증] |
| 2 | `VITE_` 접두사 변수는 **클라이언트 번들에 인라인** (비밀 넣으면 노출) | [실측] 렌더된 HTML 에 값 | 비밀은 절대 `VITE_` 금지 |
| 3 | 리다이렉트 상태코드가 다름(307 vs 302) | [실측] §4.4 P5 | 테스트 기대값 조정 |
| 4 | 서버 전용 모듈이 클라이언트 번들로 새는 문제 → `*.server.ts` / `*.functions.ts` 관례 | RR: `.server` 접미사, Start: `.functions.ts`/`.server.ts` [S9] | 규약 준수 + 번들 확인 |
| 5 | Start 의 서버함수는 **Origin 없는 호출을 403** 으로 차단 | [실측] `/_serverFn/x` → 403 | 외부 클라이언트(cURL/모바일)에 서버함수를 노출하지 말고 서버 라우트 사용 |
| 6 | Next `params`/`cookies()` 는 `await` 필요, RR/Start 는 동기 인자 | [실측] 코드 비교 | 기계적 치환 시 `await` 제거 |
| 7 | Waku: 404 문구를 JSX 로만 렌더하면 **상태코드 200**, API 는 `/api` 접두사 **자동 없음** | [실측] `waku-app` | `_api/` 이름 설계 / not-found API 확인 |
| 8 | 빌드 시간: Next 45 s(랩) vs RR 9.4 s(스타터) / Start 3.7 s(랩) — **조건이 서로 다름, 신뢰 한계** | [실측] 이 머신 | §7 참고, 일반화 금지 |

### 4.6 `next build` 시간 vs 대안 — 내가 잰 것 (신뢰 한계 명시)

| 프로젝트 | 빌드 벽시계 | dev 첫 200 (콜드) | 비고 (측정 대상) |
|---|---|---|---|
| `lab-next` Next 16.5.3 (Turbopack) | **45 s** | 13.9 s | Bookshelf 5라우트 + `ƒ Proxy (Middleware)` — **라우트가 추가된 랩**(스타터 아님) |
| `rr` React Router 8.5.5 **클린 스타터** | 9.4 s | 2.9 s | client 1.64 s + ssr 0.72 s (이후 `rr-lab` prerender 포함 재빌드는 2.1 s — 캐시 영향 [추정]) |
| `ts-start` TanStack Start 1.170.1 | 3.7 s | 17.4 s | Bookshelf 라우트 포함 랩, dev 는 첫 요청에서 deps 최적화 포함 |
| `vike-app` | 2.9 s | 3.0 s | 클린 스타터 |
| `waku-app` | 3.8 s | 13.1 s | 스타터(+books 라우트 추가 후 재빌드도 3.85 s) |
| `astro-app` | (정적, 별도 측정 안 함) | 18.8 s | 클린 스타터 + React island |
| `rsc-app` (plugin-rsc) | 6.3 s | 10.6 s | 클린 스타터, 3환경 빌드 |

> **경고(필수 표기)**: 2코어 VM, 다른 에이전트와 CPU 공유, 1회 측정, 스타터 규모. dev "첫 200" 은 *첫 컴파일·의존성 최적화 포함* 이라 프레임워크 간 순위로 쓰면 안 됩니다. 이 표는 "빌드 파이프라인이 **동작함**" 의 증거일 뿐, §7 의 제3자 측정이 비교 근거입니다.

---

## 5. 공식·준공식 마이그레이션 가이드 조사 (b)

| 가이드 | 방향 | 날짜 | 핵심 내용 | 출처 |
|---|---|---|---|---|
| **Next.js 공식 "How to migrate from Vite to Next.js"** | Vite → **Next** | 16 문서 `lastUpdated: 2026-09-28` (15 판은 2025-04-15) | "Why Switch?": ① SPA 초기 로딩 느림 ② 자동 코드분할 부재 ③ 네트워크 워터폴. 흐름: Vite SPA 를 먼저 Next 에서 SPA 로 구동한 뒤 점진 전환 | S15, S16 |
| **TanStack Start "Migrate from Next.js"** | **Next → Start** | 문서 최신판 | 단계별 이전 + `examples/react/start-next-migration`; 라우트 매핑표(`app/layout.tsx → src/routes/__root.tsx`), `generateStaticParams → prerender`, `next/image → Unpic`, 서버함수 `createServerFn` 로 대체. 에이전트용 스킬 `migrate-from-nextjs` 도 레지스트리에 존재 | S8, S57 |
| **React Router "Picking a Mode"** | Next → RR(framework) | 문서 | framework mode 항목에 "migrating from Next.js" 언급. **전용 'Next 에서 이전' 가이드는 찾지 못함** [미검증: 검색 한계] | S2 |
| **Vike "Next.js Comparison"** | 비교 | 문서 | 구조/배포/캐싱 차이를 Vike 관점에서 서술 (자사 홍보 성격). 전용 이전 가이드 미확인 [미검증] | S38 |
| **Vite 공식 문서** | — | v8.4.2 사이드바 | SSR 가이드, Backend Integration, **Environment API → Frameworks/Runtimes**. **"Next 에서 이전" 가이드는 없음**(사이드바 목록 확인) | S44 |
| **Cloudflare "Migrate Next.js from Vercel to Workers with vinext"** | Next → **vinext** | 문서 | `app/`, `pages/`, `next.config.*` 유지, `npx vinext check`, `vinext init`(캐시/이미지 선택 플래그), `cloudflare.config.ts`; next/image 는 optimizer 없으면 원본 URL 렌더 + `/_next/image` 400 | S50 |
| 커뮤니티 | Next → RR7 / Start | 2026-08 등 | fonghehe 블로그(RR7 framework mode), devencyclopedia(Start; 구식 `vinxi` 언급 → 낡음) | S58, S59 |

- 작성자 평가: **공식 마이그레이션 문서는 "Next → TanStack Start" 와 "Next → vinext" 두 개뿐**이고, 가장 큰 공식 후원자(React 팀)가 추천하는 RR 은 전용 가이드가 없습니다. 섹션 f 는 이 사실을 그대로 쓰되 "문서 부재 = 비추천" 으로 해석하지 마세요.

---

## 6. React 팀의 입장 (c) — react.dev 실제 문구 (2026-12-20 fetch)

| 출처 | 내용 | 해석 |
|---|---|---|
| `react.dev/learn/creating-a-react-app` [S12] | "we recommend starting with a framework"; 권장 프레임워크 = **Next.js (App Router), React Router (v7), Expo**. "Other frameworks" 목록: **TanStack Start (Beta)**, RedwoodSDK 등. "Full-stack frameworks do not require a server"(CSR/SPA/SSG 가능). Next App Router 는 RSC 의 "most complete implementation" | **react.dev 는 최신 릴리스보다 뒤처져 있음**: RR 은 이미 v8(2026-06), Start 는 이미 1.0 stable(2026-10-13) [실측 비교] |
| `react.dev/blog/2025/02/14/sunsetting-create-react-app` [S14] | "deprecating Create React App for new apps, and encouraging existing apps to migrate to a framework, or to migrate to a build tool like Vite, Parcel, or RSBuild" — CRA 는 "no active maintainers" | **CRA → Vite 는 React 팀이 공식 허용한 경로** |
| `react.dev/learn/build-a-react-app-from-scratch` [S13] | 프레임워크가 맞지 않을 때 빌드 도구 **Vite, Parcel, Rsbuild** 가이드. "Vite is already being used … in … React Router" | Vite 는 "프레임워크가 아닌 빌드 도구" 위치 |

- 사실 정리(작성자 평가): React 팀은 **Next.js 와 React Router 를 모두 1급 권장**(둘 중 RR 은 Vite 기반), Vite 단독은 "프레임워크가 부적합할 때". 그러므로 "Vite 로 가면 React 공식 권장에서 벗어난다" 는 **틀린 서술**이고, "Vite 단독 SPA" 와 "Vite 기반 프레임워크(RR)" 를 구분해 써야 합니다.
- react.dev 헤더가 **"React v 19.3"** 이므로 React 최신은 19.3.x [S14 열람 시 확인].

---

## 7. Next 16 (Turbopack) vs Vite 8 — 제3자 측정/벤더 주장 (d)

### 7.1 출처별 라벨 (벤더 vs 독립 구분은 필수)

| 라벨 | 출처 | 비교 대상(버전) | 결과 | 방법론·편향 메모 |
|---|---|---|---|---|
| **독립(재현 가능, 가장 신뢰)** | FocusReactive "Vite vs Next.js in 2026" [S42] | Vite **8.2.1** + TanStack Router vs Next **16.3.1**(Turbopack 기본), 같은 "Shoply" 앱, Tailwind 4.3.3, React 19.2.8 | 300페이지 규모: **dev 시작 2.9 s vs 4.6 s**, **HMR 258 ms vs 264 ms(오차 범위)**, 프로덕션 빌드 **비슷**(저자: "어느 쪽이 빠른지는 당신 하드웨어/코드로 재라"). 작은 앱(초기 측정): dev 3.5 s vs 5.8 s, 깊은 lazy 컴포넌트 HMR 60 ms vs 111~157 ms, 빌드 3.5 s vs 8.3 s(콜드)/4.9 s(웜) | Ryzen 5 5600H/16 GB, 5회 이상 반복·중앙값·A/B 교차, 스캐폴더 기본값(TS 6.0.3 vs 5.9.3, **React Compiler 는 Next 쪽만 기본 활성** — 저자가 직접 밝힘), 소스·raw JSON 공개. 컨설팅사 글이라 Vite SPA vs Next 는 SPA 구조 차이(초기 JS 크기)도 함께 다룸 |
| 벤더(Cloudflare, 호환 계층) | vinext 벤치 [S32], 블로그 [S31] | Next vs **vinext**(Vite) | dev 콜드: **Next 1.61 s vs vinext 14.23 s(vinext 가 더 느림)**; 빌드 3.55 s vs 2.25 s; gzip 185.6 kB vs 157.9 kB. 2월 블로그: "빌드 최대 4×, 번들 57% 작음"(Vite 7/Rollup 4.64 s = 1.6×) | 자사 제품. **블로그가 직접 밝힌 조건**: Next 쪽 TypeScript 검사·ESLint 끄고 `force-dynamic` 사용 → "번들러 속도만" 측정 |
| 벤더(Vercel) | Next 16 릴리스 노트(검색 발췌, 원문 미열람) | Turbopack vs **webpack** | "빌드 2~5×, Fast Refresh 최대 5~10×", "시작 최대 76.7%/Fast Refresh 96.3% 향상" | **webpack 대비** 수치 — Vite 와의 비교가 아님. 원문 미열람 [미검증] |
| 개인 블로그(방법론 불명) | w.prince.sh [S52], kunalganglani [S53], codebumble [S54], techsy [S64], empire-ui [S66], nicolaschiong [S65] | 제각각 | 예: prince.sh 작은 앱 dev 콜드 **183 ms vs 1.31 s**, HMR **18 ms vs 247 ms**, 빌드 4.76 s vs 9.18 s; codebumble: Rspack 1.36 s vs Vite 6.50 s(콜드), Rolldown 1.61 s/19k 모듈, "Linear 46 s → 6 s" | 하드웨어·버전·반복 횟수 미검증. **참고만**. "Linear 46→6 s"는 Rolldown 프로젝트의 주장으로 보임 [추정] |
| 저신뢰 | dev.to/apollo_ag [S56], sachinsharma.dev [S55] | "Vite 6", 12만 모듈 합성 | 극단적 격차 | 합성/AI 생성 가능성(근거 없는 수치) — **인용 금지** |
| **[실측] 본 조사** | §4.6 | Next 16.5.3 / RR 8.5.5 / Start 1.170.1 … | Next 랩 빌드 45 s vs 3.7~9.4 s | 2코어 공유 VM, 1회, 대상 조건 다름 → **순위용 아님** |

### 7.2 종합(작성자 평가·제안)
1. **일관된 사실**: Vite 는 *작은 앱의 dev 시작/콜드 빌드* 에서 앞서고, **규모가 커질수록(300페이지) HMR·빌드 격차는 소멸** (FocusReactive). Turbopack 이 격차를 크게 좁혔다.
2. "Vite 가 10배 빠르다" 류 수치는 대부분 **webpack 시절 비교** 이거나 방법론이 불투명 — 문서에 쓰지 마세요.
3. **속도 때문에 마이그레이션하는 것은 근거가 약함.** 근거가 되는 것은 ① 배포 종속(Vercel 외) ② RSC/캐시 복잡도 회피 ③ 번들 구조 통제.
4. 벤더 숫자는 반드시 "(벤더 주장)" 라벨, 독립 숫자는 "(제3자, 2026-08, Vite 8.2.1/Next 16.3.1)" 처럼 **버전·시점 병기**.

---

## 8. 채택 지표 — npm 주간 다운로드 (2026-12-12 ~ 12-18, `api.npmjs.org/downloads/point/last-week`) [실측]

| 패키지 | 주간 다운로드 | 주의 |
|---|---|---|
| vite | **322,824,744** | 전이 의존(Vitest, Astro, Nuxt, SvelteKit, Storybook 등)·CI 설치 포함. VoidZero 는 2026-06 에 "주 1억 이상" 이라 밝혔음 [S35] → 반년 사이 증가폭이 큼(원인 미분석) |
| next | 96,225,500 | |
| react-router | 85,781,654 | **라이브러리 모드(declarative/data) 사용자 포함** — framework mode 사용자 수 아님 |
| @tanstack/react-router | 34,990,382 | |
| @tanstack/react-start | 18,071,673 | |
| astro | 14,257,748 | |
| @astrojs/react | 4,164,658 | |
| @cloudflare/vite-plugin | 14,466,718 | |
| @vitejs/plugin-rsc | 3,396,748 | 0.x 인데 주 340만 — React Router/Waku 등의 전이 의존 [추정] |
| nitro / nitropack | 9,939,190 / 4,158,264 | nitropack 는 Nuxt 경유가 대부분 [추정] |
| hono | 128,186,083 | 전이 의존 다수(예: Waku 스타터, MCP SDK 등 [추정]) |
| @remix-run/react (구 Remix) | 987,407 | v2 EOL 이후 잔존 |
| vike / vike-react | 158,242 / 71,704 | |
| waku | 104,431 | |
| rwsdk | 15,285 | |

- 해석 지침: **다운로드 ≠ 프로덕션 사용자 수.** 비교 문장 예: "주간 다운로드는 vite 가 next 의 약 3.4배이나, vite 는 다른 도구의 전이 의존이라 직접 비교 불가". Start(1,807만)는 RR(8,578만)의 약 21% 이지만 RR 에는 framework 외 모드가 섞임.
- 같은 날 npm: `vinext` 1.4.9 (MIT) [실측 `npm view`].

---

## 9. 위험 (f)

### 9.1 생태계 파편화 (작성자 평가)
- Vite 위 React 풀스택 선택지가 **RR / Start / Vike / Waku / RedwoodSDK / vinext / Astro** 로 갈려 있고, 각자 라우팅·데이터·서버함수 API 가 **서로 비호환**. 한 번 고르면 갈아타기 비용이 큼.
- 완화 요인: 공통 기반(Vite Environment API, Nitro, `@cloudflare/vite-plugin`, `@vitejs/plugin-rsc`) 덕에 배포·RSC 계층은 수렴 중.
- 반대로 Next 쪽 위험: 보안 릴리스가 빈번(2026 년 5·7·9·10·12 월), Vercel 외 배포는 **Adapter API(16.2 안정)** 와 OpenNext 에 의존 [S17].

### 9.2 Vite 위의 RSC 성숙도 (표) — 가장 중요한 경고

| 프레임워크/레이어 | RSC 상태 | 증거 |
|---|---|---|
| Next.js 16.5 | **stable**, "most complete implementation" | S12 |
| `@vitejs/plugin-rsc` | **0.5.41 (0.x)** | npm [실측], README 의 대체 예제 언급 S49 |
| React Router v8 | **`unstable`/experimental**, "minor/patch 에서도 breaking 가능" | S3 문서 경고 원문 |
| TanStack Start | **experimental**("The API may see refinements") | S11 |
| Waku | **1.0.0-rc.7** (공개 API 고정, 일부 `unstable_`) | npm, S39 |
| RedwoodSDK | 1.7.6 — RSC 사용(Workers 전용) | S43 |
| vinext | RSC 지원, 단 `use cache`/PPR **부분 구현** | S30 |

→ 결론: **RSC 가 필수 요구면 Vite 쪽은 "실험적 채택"** 을 전제로 해야 합니다(작성자 평가). 한편 Start 는 RSC 없이도 stable 로 출시되었고, 이는 "RSC 없는 길" 이 1급임을 뜻함.

### 9.3 2026 보안 권고 (프레임워크별)

| 대상 | 식별자 | 요지 | 출처 |
|---|---|---|---|
| **Vite** | **CVE-2026-140097 (Critical)** | 네트워크 노출된 dev 서버(`--host`/`server.host`)에서 **RCE + 파일 읽기**. 2026-11-10 공개, **실제 악용 확인**(Beazley Labs 2026-12-10). 패치: 8.3.7 / 8.2.5 / 8.1.7 / 7.3.8 / 6.4.6 | S20 + Beazley BSL-A1264(검색 열람) |
| Vite | CVE-2026-39363 | dev 서버 WebSocket 으로 임의 파일 읽기(8.0.0~8.0.4 등) | GHSA-p9ff-h696-f583 (검색 열람) |
| **TanStack** | **CVE-2026-45321** | 2026-05-11 **npm 공급망 웜**: 42 개 `@tanstack/*` 패키지 84 개 악성 버전, GitHub Actions OIDC "Pwn Request"+캐시 포이즈닝 연쇄 | S21 |
| TanStack Start | CVE-2026-102989 (CVSS 9.3) | 서버함수 응답에서 **반사형 XSS**. react-start ≥1.143.12 <1.168.60 | S22 |
| **React Router** | CVE-2026-42211 / -139996 / -139995 / -53666 | 프로토타입 오염 연쇄 RCE(7.0~7.14.1) / turbo-stream 역직렬화 프로토타입 오염(7.0.0~7.18.4, 8.0.0~8.5.0, CVSS 7.4) / SSR 중 route manifest 경로 확장 DoS(7.18.5·8.5.1 수정) / SSR 오류 관련 XSS 유사 | Tenable·Armis·GitLab Advisory (검색 열람) |
| **Next.js** | 2026-05(13건, RSC CVE-2026-23870 포함) · 07 · 09 · **10-14**(Cache Components `use cache` RCE) · **12월** | 12월: **Proxy 우회** → "권한 검사를 데이터 근처에서" 권고. sharp/glibc CVE-2026-96889 | S18, S19, vercel changelog |
| **React RSC 전반** | CVE-2025-55182 "React2Shell" (CVSS **10**, 2025-12-03) | Flight 역직렬화 취약 → 영향: next, react-router(RSC 프리뷰), waku, `@parcel/rsc`, **`@vitejs/plugin-rsc`**, **rwsdk** | S23, S24, S60 |
| Waku | CVE-2026-49455 / -49456 | 서버액션 Origin 미검증 **CSRF** / `unstable_redirect` open redirect | S25, S26 |
| Astro | CVE-2026-27829 / -114128 / -126362 | 이미지 `inferSize` **SSRF** / JSX·MDX **XSS**(<7.3.2) / svelte 슬롯 XSS | S27, S28 |
| Nitro, Vike | — | 이번 검색에서 확인 못함 [미검증: "없음" 이 아님] | — |

- 현재 설치된 `vite@8.4.4` 는 CVE-2026-140097 패치 라인 목록(8.3.7 등)보다 **높은 8.4 라인**이라 영향 목록에 없다고 [추정]하지만, GHSA 의 정확한 patched 범위는 **재확인** 하세요(`npm audit`).
- 대응 원칙(문서화 필요): dev 서버를 **공용망에 노출 금지**, 서버함수/서버액션 엔드포인트는 CSRF·인가를 **함수 내부에서** 검증, 공급망(락파일·`npm ci`·provenance) 점검.
- 공정성 메모: 보안 권고 건수는 **사용자 수·감사 강도에 비례** — 건수 비교로 "어느 쪽이 안전" 을 결론내지 마세요.

### 9.4 라이선스·소유 구조

| 항목 | 사실 | 출처/검증 |
|---|---|---|
| 패키지 라이선스 | vite, next, react, react-router, @tanstack/react-start, vike, astro, waku, @vitejs/plugin-rsc, nitro, nitropack, rwsdk, @cloudflare/vite-plugin, vinext, hono — **모두 MIT** | [실측] `npm view <pkg> license` 2026-12-20 |
| VoidZero → Cloudflare (2026-06-04) | "Vite, Vitest, Rolldown, Oxc, Vite+ remain open-source and MIT-licensed" | S35 |
| Vite+ | 처음엔 기업 유료 계획 → **철회, 1.0(2026-09-28) MIT** | S47 |
| **Vike** | 코드는 MIT 이나 **대규모 팀/기업은 라이선스 키 구매 필요**(소규모 무료) | S37 — 법무 검토 권장 |
| Astro | Cloudflare 소속이 되었지만 오픈소스 유지 선언 | S36 |
| vinext | MIT(npm). Cloudflare 소유 — Workers 가 "가장 깊은 통합" 이라 **플랫폼 종속 유인** | S30 [작성자 평가] |

---

## 10. 의사결정 가이드 (작성자 평가·제안 — 섹션 f 초안)

| 상황 | 1순위 | 2순위 | 이유 |
|---|---|---|---|
| RSC·Server Actions·`use cache`·PPR 를 광범위하게 사용 | **Next 유지** (+ Adapter/OpenNext 로 배포 다변화) | vinext(호환 검증 후) | Vite 쪽 RSC 는 pre-stable (§9.2) |
| 서버 데이터 로딩 중심, RSC 필수 아님, 타입 안전 라우팅 중시 | **TanStack Start** | React Router v8 | stable 1.0, 서버함수, 공식 이전 문서 [S8] |
| React 팀 공식 권장 + loader/action 단순함 | **React Router v8 framework mode** | Start | react.dev 권장 [S12], 대규모 설치 기반 |
| Next 코드를 **거의 그대로** Cloudflare/타 플랫폼에 | **vinext**(비파괴 병행 평가) | OpenNext | `use cache`/PPR/이미지 격차 확인 필요 [S30] |
| 콘텐츠 중심 사이트(블로그/문서/마케팅) | **Astro** | Next 정적 export | 아일랜드로 JS 최소화 |
| SPA(로그인 뒤 앱), SEO 불필요 | **Vite + React 플러그인(프레임워크 없음)** + TanStack Router/RR data mode | — | CRA 후속 경로, react.dev 허용 [S14] |
| 프레임워크 선택지를 직접 조립하고 싶음 | Vike (+ 키 정책 검토) | Hono + Vite SSR | 자유도 ↔ 선택 비용 |
| Cloudflare Workers 전용 | RedwoodSDK / vinext / Start(Cloudflare 파트너) | Astro | `@cloudflare/vite-plugin` 통합 |
| "속도 때문에" 옮기려는 중 | **재검토** | — | 대규모에서 격차 소멸(§7) |

---

## 11. 집필자 체크리스트

1. 버전은 **Next 16.5.3 / React 19.3.1 / Vite 8.4.4 / RR 8.5.5 / Start 1.170.1** 로 표기하고 브리프의 낡은 값은 쓰지 마세요(§0).
2. "React Router v7 framework mode" 라고 쓰면 오류 — **v8**(v7 은 보안 패치만).
3. react.dev 는 Start 를 "Beta" 로 적고 있음(낡음) — 인용 시 "2026-12-20 현재 문구" 라고 명시.
4. 속도 수치는 §7 라벨(독립/벤더/블로그/저신뢰)을 그대로 쓰고, **내 §4.6 표를 순위로 인용하지 마세요.**
5. `.env` 함정(§4.5-1)과 상태코드 307/302 차이는 **실측 근거가 있는 실용 팁** 이므로 슬라이드에 넣기 좋습니다.
6. RSC 문장에는 반드시 "Vite 쪽은 pre-stable" 을 병기.
7. 보안 슬라이드: **Vite 개발서버 RCE 가 실제 악용 중**(`--host` 금지)과 **TanStack 공급망 웜** 은 독자가 즉시 행동할 수 있는 항목.
8. Cloudflare 관련 사실(VoidZero 합류, Astro 인수, vinext, Start 공식 파트너)은 **사실만** 쓰고 의도 해석은 "작성자 평가" 로 분리.

## 12. [미검증]/한계 목록

- RR **dev** 서버에서의 `.env` → `process.env` 로딩 동작(프로덕션만 실측).
- RR streaming SSR 세부, Start 의 loader 캐시(`staleTime`) 문서, `next/font`·`next/script`·`next/og` 대응 라이브러리 선택(일반 지식 [추정]).
- Vike 의 RSC 지원 여부, `+guard.ts` 등 개별 API(공식 문서 미열람), Nitro/Vike 보안 이력.
- Vercel Next 16 릴리스 노트 원문(벤더 수치 인용만 검색 발췌), Next 5개 보안 릴리스의 개별 CVE 목록(요약만).
- Next 16 "Migrating from Vite" 문서의 전체 단계 — 상단 사유 목록만 확인.
- vinext 의 실제 마이그레이션(직접 실행 안 함), RedwoodSDK/Hono SSR 스캐폴드(직접 실행 안 함, 문서 열람만).
- `@tanstack/react-start-rsc` 0.1.70 코드 내부(설치 존재만 확인).
- 모든 [실측] 시간은 1회·공유 CPU·스타터 규모.
- FocusReactive 글(S42)에 있는 번들 크기 비교("2.6 MB vs 7 KB")는 조건(앱 구성)이 불명확해 이 문서에 **옮기지 않았음** [미검증].
- Next 5월/7월/9월 보안 릴리스(S71–S73)는 제목·날짜만 확인했고 본문 CVE 는 정독하지 않음.

---

## 13. 출처 (확인일 2026-12-20, 번호는 본문 `S번호`; 기계가독 사본은 `deck/refs/R3.json`)

| S | URL | 열람 방식 |
|---|---|---|
| 1 | https://remix.run/blog/react-router-v8.md | fetch |
| 2 | https://reactrouter.com/start/modes | fetch(+raw md) |
| 3 | https://reactrouter.com/how-to/react-server-components.md | fetch |
| 4 | https://reactrouter.com/start/framework/deploying.md | fetch |
| 5 | https://remix.run/blog/merging-remix-and-react-router | 검색 발췌 |
| 6 | https://tanstack.com/blog/tanstack-start-1-0 | fetch |
| 7 | https://www.infoq.com/news/2026/12/tanstack-start-v1-stable/ | fetch |
| 8 | https://tanstack.com/start/latest/docs/framework/react/migrate-from-next-js | fetch |
| 9 | https://tanstack.com/start/latest/docs/framework/react/guide/server-functions | fetch |
| 10 | https://tanstack.com/start/latest/docs/framework/react/guide/hosting.md | fetch |
| 11 | https://tanstack.com/start/latest/docs/framework/react/guide/server-components.md | fetch |
| 12 | https://react.dev/learn/creating-a-react-app | fetch |
| 13 | https://react.dev/learn/build-a-react-app-from-scratch | fetch |
| 14 | https://react.dev/blog/2025/02/14/sunsetting-create-react-app | fetch |
| 15 | https://nextjs.org/docs/app/guides/migrating/from-vite.md | fetch |
| 16 | https://nextjs.org/docs/15/app/guides/migrating/from-vite | fetch |
| 17 | https://nextjs.org/blog/nextjs-across-platforms | 검색 발췌 |
| 18 | https://nextjs.org/blog/december-2026-security-release | 검색 발췌 |
| 19 | https://nextjs.org/blog/nextjs-security-update-october-14-2026 | 검색 발췌 |
| 20 | https://github.com/advisories/GHSA-p4f5-76q4-ffq7 | 검색 발췌 |
| 21 | https://github.com/advisories/GHSA-g7cv-rxg3-hmpx | 검색 발췌 |
| 22 | https://github.com/advisories/GHSA-QX66-FV34-FJM8 | 검색 발췌 |
| 23 | https://ar.react.dev/blog/2025/12/03/critical-security-vulnerability-in-react-server-components | 검색 발췌(react.dev 미러) |
| 24 | https://tri.opswat.com/research-hub/vulnerability-anatomy/cve-2025-55182 | 검색 발췌 |
| 25 | https://github.com/advisories/GHSA-43fc-v873-qw85 | 검색 발췌 |
| 26 | https://cvefeed.io/vuln/detail/CVE-2026-49455 | 검색 발췌 |
| 27 | https://github.com/advisories/GHSA-cj9f-h6r6-4cx2 | 검색 발췌 |
| 28 | https://www.sentinelone.com/vulnerability-database/cve-2026-114128/ | 검색 발췌 |
| 29 | https://blog.cloudflare.com/vinext-nextjs-on-vite/ | fetch (2026-09-28) |
| 30 | https://github.com/cloudflare/vinext | fetch |
| 31 | https://blog.cloudflare.com/vinext/ | 검색 발췌 |
| 32 | https://vinext.dev/benchmarks | 검색 발췌 |
| 33 | https://v3.nitro.build/docs/vite | 검색 발췌 |
| 34 | https://v3.nitro.build/deploy | fetch |
| 35 | https://voidzero.dev/posts/voidzero-cloudflare | fetch (2026-06-04) |
| 36 | https://blog.cloudflare.com/astro-joins-cloudflare/ | 검색 발췌 (2026-01-16) |
| 37 | https://vike.dev/pricing | fetch+검색 발췌 |
| 38 | https://vike.dev/nextjs | 검색 발췌 |
| 39 | https://waku.gg/blog/waku-v1-rc | fetch(제목/날짜 2026-08-25) |
| 40 | https://waku.gg/guides/building-for-production | 검색 발췌 |
| 41 | https://docs.astro.build/en/guides/on-demand-rendering/ | fetch+검색 발췌 |
| 42 | https://focusreactive.com/blog/vite-vs-nextjs-when-to-use-which-an-honest-comparison/ | fetch |
| 43 | https://developers.cloudflare.com/workers/framework-guides/web-apps/redwoodsdk/ | 검색 발췌 |
| 44 | https://vite.dev/guide/ssr | fetch |
| 45 | https://api.npmjs.org/downloads/point/last-week/vite | API 호출(전 패키지) |
| 46 | https://registry.npmjs.org/ (`npm view`) | CLI |
| 47 | https://www.heise.de/en/news/Toolchain-for-web-development-Vite-becomes-open-source-11212433.html | 검색 발췌 |
| 48 | https://developers.cloudflare.com/workers/vite-plugin/reference/vite-environments/ | 검색 발췌 |
| 49 | https://github.com/vitejs/vite-plugin-react/tree/main/packages/plugin-rsc | 설치된 패키지의 README 열람 |
| 50 | https://developers.cloudflare.com/workers/static-assets/migration-guides/vercel-to-workers/nextjs/ | 검색 발췌 |
| 51 | https://vike.dev/blog/vike-server | 검색 발췌 ("1.x.x 로 오래 유지") |
| 52 | https://w.prince.sh/blog/nextjs-vs-vite-performance-comparison | 검색 발췌 |
| 53 | https://www.kunalganglani.com/blog/vite-turbopack-rspack-benchmark | 검색 발췌 |
| 54 | https://codebumble.net/insights/vite-8-rolldown-vs-rspack-2-turbopack-2026 | 검색 발췌 |
| 55 | https://sachinsharma.dev/blogs/nextjs-16-turbopack-vs-vite-6-bundler-benchmarks-2026 | 검색 발췌 |
| 56 | https://dev.to/apollo_ag/nextjs-vs-vite-in-2026-what-you-should-actually-use-4jbh | 검색 발췌 |
| 57 | https://tanstack.com/intent/registry/%2540tanstack%252Freact-start/migrate-from-nextjs | 검색 발췌 |
| 58 | https://fonghehe.github.io/blog/en/posts/2026/08/react-router-7-framework-mode.html | 검색 발췌 |
| 59 | https://devencyclopedia.com/blog/nextjs-to-tanstack-start-migration | 검색 발췌 |
| 60 | https://blog.qualys.com/product-tech/2025/12/10/react2shell-decoding-cve-2025-55182-the-silent-threat-in-react-server-components | 검색 발췌 |
| 64 | https://techsy.io/en/blog/turbopack-vs-webpack-vs-vite | 검색 발췌 |
| 65 | https://nicolaschiong.com/writing/vite-8-vs-turbopack-a-head-to-head-for-react-developers | 검색 발췌 |
| 66 | https://empire-ui.com/blog/vite-vs-turbopack-2026 | 검색 발췌 |
| 67 | https://vike.dev/why | 검색 발췌 |
| 61 | https://waku.gg/guides/cloudflare | 검색 발췌 |
| 62 | https://vike.dev/migration/cli | 검색 발췌 |
| 63 | https://labs.beazley.security/advisories/BSL-A1264 | 검색 발췌 (Vite RCE 악용) |
| 68 | https://www.tenable.com/cve/CVE-2026-42211 | 검색 발췌 (RR CVE) |
| 69 | https://cve.armis.com/CVE-2026-139996 | 검색 발췌 (RR CVE) |
| 70 | https://advisories.gitlab.com/npm/react-router/CVE-2026-139995/ | 검색 발췌 (RR CVE) |
| 71 | https://vercel.com/changelog/next-js-may-2026-security-release | 제목만 확인 |
| 72 | https://nextjs.org/blog/september-2026-security-release | 제목/날짜(2026-09-30)만 확인 |
| 73 | https://nextjs.org/blog/july-2026-security-release | 제목/날짜(2026-07-20)만 확인 |
| 74 | https://blog.openreplay.com/waku-react-server-components-without-nextjs/ | 제목만 확인 + 검색 발췌 |
| – | 로컬 실측 소스: `files/v-r3/{rr,rr-lab,lab-next,ts-start,vike-app,waku-app,astro-app,rsc-app}/`, 로그 `files/v-r3/logs/` | 직접 실행 |
