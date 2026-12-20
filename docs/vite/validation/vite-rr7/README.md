# vite-rr7: Bookshelf in React Router framework mode

The directory is called `vite-rr7` because the deck says "React Router v7 framework mode", but **the installed
latest is React Router 8.5.5** (`react-router`, `@react-router/dev`, `@react-router/node`, `@react-router/serve`;
v7 line ends at 7.18.7). Everything here is the v8 API; route middleware is stable in v8 (it was
`future.v8_middleware` in late v7). Vite 8.4.4, React 19.2.9, TypeScript 5.9.3.

| Item | Where |
|---|---|
| `@react-router/dev/vite` plugin (`reactRouter()`) + `resolve.tsconfigPaths: true` | `vite.config.ts` |
| SSR on (`ssr: true`) | `react-router.config.ts` |
| Route table: `layout`, `index`, `route` + resource routes | `app/routes.ts` |
| Document shell (`Layout`, `Meta`, `Links`, `Scripts`) + `ErrorBoundary` | `app/root.tsx` |
| `loader` (+ streamed promise via `Await`) / `action` / `Form` | `app/routes/book.tsx` |
| `/admin` guard with route `middleware` (302 for documents, `SingleFetchRedirect` for client navigation) | `app/routes/admin.tsx` |
| Cookie login action (`redirect` + `Set-Cookie`, works without JS) | `app/routes/login.tsx` |
| Resource routes (no default export): `/api/books`, `/api/books/:id`, `/api/config` | `app/routes/api.*.ts` |
| Server-only modules (`*.server.ts`, never bundled for the browser) | `app/lib/*.server.ts` |
| Env: `VITE_APP_NAME` inlined; `API_SECRET` read via `process.env` at runtime | `.env`, `app/routes/api.config.ts` |

## Run

```bash
npm ci
npm run dev        # react-router dev --port 5391
npm run typecheck  # react-router typegen && tsc --noEmit (generated `./+types/*` Route types)
npm run build      # build/client (hashed assets) + build/server/index.js
npm start          # react-router-serve ./build/server/index.js  (PORT env, default 3000)
node verify.mjs    # 53 checks, ports 5391 dev / 5392 + 5393 prod, ~2 min
```

Things worth knowing (all verified by `verify.mjs`):

* Each route module becomes one client chunk (`home-*.js`, `book-*.js`, ...); `loader`, `action` and `middleware` are removed
  from them. Resource routes emit 0 kB client chunks.
* Client navigations call the "single fetch" endpoint `/<path>.data` (turbo-stream), so `/admin.data` returns a
  `SingleFetchRedirect` when the middleware rejects.
* `react-router-serve` does **not** read `.env`: without `API_SECRET` in the process environment `/api/config` reports
  `secretConfigured:false`. Vite only reads `.env` for build-time `VITE_*` inlining.
* In dev there is no `index.html` (no `/@vite/client` script tag in the HTML): the framework writes its own inline
  module script that imports `/@id/__x00__virtual:react-router/inject-hmr-runtime` and one `/app/routes/*.tsx` module per matched route.
* Dev-only flake: Chrome can abort React Router's lazy route-discovery fetch (`/__manifest`) when the test navigates, which logs
  `Failed to fetch manifest patches`. The dev e2e run filters this message via `E2E_IGNORE_CONSOLE`.
