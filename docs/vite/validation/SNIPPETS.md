# SNIPPETS: candidate slide topic → file:line → verified

"Verified" = the behaviour is asserted by a `verify.mjs` / `checks/*.mjs` run recorded in `results/` (checks: `results/checks.json`).
Line numbers refer to the files as committed; paths are relative to `validation/`. `yes` = reproduced here with the pinned
versions; `no` = shown as code only, not executed or not asserted; `partial` = see note.

## Vite apps

| Candidate slide topic | File:line | Verified |
|---|---|---|
| Plugin that starts an API next to the dev server (`configureServer` / `configurePreviewServer`) | `vite-spa/vite.config.ts:21`, `:24` | yes (vite-spa verify) |
| Dev/preview proxy `/api` | `vite-spa/vite.config.ts:30-35` | yes |
| `build.manifest: true` | `vite-spa/vite.config.ts:36` | yes (`dist/.vite/manifest.json`) |
| React Router library mode `createBrowserRouter` | `vite-spa/src/router.tsx:1`, `:16` | yes |
| Lazy route via `lazy: () => import()` (own chunk `Admin-*.js`) | `vite-spa/src/router.tsx:26` | yes |
| `import.meta.glob` with `query:'?raw'` (one chunk per matched file) | `vite-spa/src/pages/About.tsx:4` | yes |
| TanStack Query provider | `vite-spa/src/main.tsx:8-14` | yes |
| Only `VITE_*` inlined; server-only canary absent from `dist` | `vite-spa/.env`, `vite-spa/verify.mjs` (grepDir) | yes |
| SSR: Vite in middleware mode, `appType:'custom'` | `vite-ssr/server.js:24-25` | yes |
| SSR: Environment API runner replaces `ssrLoadModule` | `vite-ssr/server.js:35-37` | yes (dev e2e, no warning) |
| `future.removeSsrLoadModule: 'warn'` | `vite-ssr/vite.config.ts:7` | yes (warning text captured in `checks/j`) |
| SSR streaming `renderToPipeableStream` + `onShellReady` | `vite-ssr/src/entry-server.tsx:2`, `:22`, `:28` | yes (chunks at ~92/237/241 ms) |
| Static handler/router + serialised hydration data | `vite-ssr/src/entry-server.tsx:3`, `:9`, `:20` | yes |
| `hydrateRoot` | `vite-ssr/src/entry-client.tsx:2`, `:11` | yes (no console errors) |
| Build scripts `--ssrManifest` / `--ssr <entry>` | `vite-ssr/package.json` (`build:client`, `build:server`) | yes |
| React Router framework mode plugin `reactRouter()` | `vite-rr7/vite.config.ts:1`, `:7` | yes |
| Native tsconfig paths `resolve.tsconfigPaths: true` | `vite-rr7/vite.config.ts:8` | yes |
| Route table (`layout`, `route`, resource routes) | `vite-rr7/app/routes.ts:1-8` | yes |
| `loader` returning an un-awaited promise + `<Await>` (streamed block) | `vite-rr7/app/routes/book.tsx:10`, `:55` | yes (shell, then related list about 55 to 80 ms later across runs) |
| Route `middleware` guard (302 for documents, `SingleFetchRedirect` for client navigations) | `vite-rr7/app/routes/admin.tsx:5-11` | yes |
| `.data` single-fetch endpoint | `vite-rr7/verify.mjs` (`/books/3.data`, `/admin.data`) | yes |
| Resource route (no default export) | `vite-rr7/app/routes/api.books.ts` | yes |
| `.env` is not read by `react-router-serve` (runtime env needed) | `vite-rr7/app/routes/api.config.ts`, `verify.mjs` | yes |
| Dev html has no `/@vite/client` tag in framework mode (own inline module script + `virtual:react-router/inject-hmr-runtime`) | `vite-rr7/verify.mjs` dev section | yes |
| TanStack Start plugin order `tanstackStart()` then `viteReact()` | `vite-tanstack-start/vite.config.ts:2`, `:10` | yes (`results/vite-tanstack-start.json`) |
| `createServerFn` (GET / POST, `.validator`, `.handler`) | `vite-tanstack-start/src/server/fns.ts:7-23` | yes |
| `beforeLoad` + `redirect` guard (HTTP 307) | `vite-tanstack-start/src/routes/admin.tsx:5-6` | yes |
| Server route `server.handlers.GET` | `vite-tanstack-start/src/routes/api.books.ts:6` | yes |
| `vite build` output is a Web `fetch` handler (`dist/server/server.js`) hosted by hand-written Node code | `vite-tanstack-start/server.mjs` | yes |
| `rsc()` + `react()` plugins, one `rollupOptions.input.index` per environment (`rsc` / `ssr` / `client`) | `vite-rsc/vite.config.ts:6`, `:28-70` | yes (dev + build + preview) |
| `'use client'` boundary (Client Component hydrated, only ~220 kB browser JS) | `vite-rsc/src/LikeButton.tsx:1` | yes |
| `'use server'` action used as `<form action={fn.bind(null,id)}>` (works with and without JS) | `vite-rsc/src/actions.ts:1`, `vite-rsc/src/root.tsx:75` | yes |
| Server Component reads server-only data; data absent from the browser bundle | `vite-rsc/src/root.tsx:46-60`, `vite-rsc/src/books.ts` | yes |
| RSC entry: `renderToReadableStream` → Flight, `loadModule('ssr','index')` hand-off | `vite-rsc/src/framework/entry.rsc.tsx:86`, `:102` | yes |
| SSR entry: `createFromReadableStream` + `react-dom/server.edge` + `injectRSCPayload` | `vite-rsc/src/framework/entry.ssr.tsx:7-8`, `:29`, `:69` | yes |
| Browser entry: `hydrateRoot` from embedded payload, `setServerCallback` | `vite-rsc/src/framework/entry.browser.tsx:51`, `:77` | yes |
| `<path>_.rsc` and `x-rsc-action` are the *starter's* conventions, not plugin API | `vite-rsc/src/framework/request.tsx:4-5` | yes (flight payload fetched) |
| No standalone prod server: `vite preview` hosts `{ fetch }` from `dist/rsc/index.js` | `vite-rsc/package.json` (`start`) | yes (limitation documented) |

## Claims reproduced by `checks/`

| Candidate slide topic | File:line | Verified |
|---|---|---|
| Dev server transforms modules on demand (transform-hook counter, `moduleGraph`) | `checks/a-on-demand-transform.mjs` | yes |
| Plugin hook order in dev vs build + virtual module (25-line plugin) | `checks/f-plugin-hooks.mjs` | yes |
| `/@id/__x00__virtual:demo`, `/@fs/<abs>`, `/@vite/client` URL shapes | `checks/b-url-shapes.mjs:3`, `:18` | yes |
| Pre-bundling: `node_modules/.vite/deps/*.js?v=<hash>`, lodash-es 644 files → 1 | `checks/c-prebundle.mjs` | yes; `?v=` hash is the in-memory browserHash and differs from `_metadata.json` |
| `import.meta.env` = `{BASE_URL,DEV,MODE,PROD,SSR,VITE_*}`; `define` dev (runtime `/@vite/env`) vs build (inlined) | `checks/d-env-define.mjs` | yes |
| HMR frames `connected` → `update`(`js-update`) / `full-reload` / `css-update` | `checks/e-hmr.mjs:6-7`, `:56`, `:60` | yes |
| Hashed chunks, shared chunk, `__vite__mapDeps`, manifest | `checks/g-build-output.mjs` | yes |
| `modulepreload` appears only when the entry has static chunk imports | `checks/g-build-output.mjs`, `checks/h-chunking.mjs` | yes |
| `build.rolldownOptions.output.codeSplitting.groups` replaces `manualChunks` (function form still works; object form errors) | `checks/h-chunking.mjs:1-4` | yes |
| `server.fs.strict` → `/@fs/etc/passwd` 403; `'extended'` → `Denied ID` up front | `checks/i-fs-strict.mjs:2`, `:58` | yes |
| Environment API: runnable `ssr` + custom `edge` environment, per-env `define` | `checks/j-environment-api.mjs:6`, `:36` | yes |
| Default minifier `oxc`; target `baseline-widely-available` → chrome111/edge111/firefox114/safari16.4/ios16.4; SSR build unminified | `checks/k-target-minify.mjs:12-13` | yes |
| `?.`/`??` kept at default target, lowered with `target:'es2015'` | `checks/k-target-minify.mjs:24` | yes |
| Gotcha: `resolveConfig(...,'build')` w/o production args sets `NODE_ENV=development` | `checks/k-target-minify.mjs` | yes |
| `build.rollupOptions` still accepted as alias of `rolldownOptions` | `checks/h-chunking.mjs` | yes |
| Rolldown `INEFFECTIVE_DYNAMIC_IMPORT` warning on a static+dynamic import | `vite-ssr` build log (`results/vite-ssr.json` → `buildLog`) | yes |

## Next.js reference app (read-only; owned by the nextjs16-app agent)

See `nextjs16-app/README.md` ("What it demonstrates") and `results/nextjs16.md` for line-level evidence. Files, all `yes` per `results/nextjs16.md`:

| Candidate slide topic | File | Verified |
|---|---|---|
| `cacheComponents: true`, `partialPrefetching: true` | `nextjs16-app/next.config.ts` | yes |
| Async Server Component list | `nextjs16-app/app/page.tsx` | yes |
| `'use client'` widget | `nextjs16-app/components/LikeButton.tsx` | yes |
| Server Action + `updateTag` | `nextjs16-app/app/actions.ts` | yes |
| `proxy.ts` guarding `/admin` (307 → `/login`) | `nextjs16-app/proxy.ts` | yes |
| Route handler | `nextjs16-app/app/api/books/` | yes |
