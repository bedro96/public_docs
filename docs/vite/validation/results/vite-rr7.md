# vite-rr7: verification result

Source of truth: `vite-rr7.json` + `vite-rr7.verify.log`. **53/53 checks passed** on the final run (2026-12-20, Node v24.22.3),
Vite 8.4.4, `react-router` / `@react-router/dev` / `@react-router/serve` **8.5.5** (the directory keeps the name "rr7"; npm's latest is v8, the v7 line ended at 7.18.7), React 19.2.9. [실측]

## Build (`react-router build` = client + ssr environments)

```
client: 117 modules; build/client/assets/entry.client-BWVQKCGv.js 193.41 kB (gzip 60.87 kB), jsx-runtime 128.18 kB (shared React chunk),
        lib 10.22 kB, one chunk per route module (book 1.42, root 0.81, shell 0.79, home 0.67, about 0.38, login 0.37, admin 0.27 kB),
        resource routes api.book/api.books/api.config = 0.00 kB each, CSS: root 0.49 kB, home 0.36 kB, cover png 41.55 kB
ssr:    19 modules; build/server/index.js 23.99 kB (gzip 5.95 kB), server-build CSS 0.86 kB, manifest
```

- `loader`, `action` and `middleware` exports are removed from the client route chunks (assertion on chunk contents); book data and the secret never reach `build/client`.
- `react-router typegen && tsc --noEmit` passes (generated `Route.*` types).

## Behaviour (production, `react-router-serve ./build/server/index.js`)

| Check | Result |
|---|---|
| `GET /` SSR html, 12 rows without JS, state in `window.__reactRouterContext`, modulepreload + hashed entry | pass |
| Streaming: shell, then the related list from an un-awaited loader promise + `<Await>` | **3 chunks at 241 / 298 / 298 ms; late chunk 57 ms after the shell** (an earlier run: shell 137 ms, +82 ms) |
| Client navigations use the single-fetch endpoint `/books/3.data` (turbo-stream) | pass |
| `/admin` without cookie: 302 `/login` from **route middleware**; `/admin.data` returns `SingleFetchRedirect` for client navigations | pass |
| Resource routes `/api/books`, `/api/books/:id` return JSON, no HTML | pass |
| No-JS `<form method=post>` runs the `action`; the next SSR response shows the review; `POST /login` sets the cookie and redirects | pass |
| `API_SECRET` readable on the server through `process.env`, never in the client bundle; **`react-router-serve` does not load `.env`** (without exporting it the server sees `secretConfigured=false`) | pass |
| Unknown book: 404 status with the route ErrorBoundary | pass |

## Dev (`react-router dev`)

- The HTML has **no `/@vite/client` tag**: the framework injects its own inline module script (`virtual:react-router/inject-hmr-runtime`, per-route `/app/routes/*.tsx` imports).
- Route modules are served as native ESM by Vite; editing one changes the next SSR response without restart; the `/admin` middleware also works in dev.
- Browser (Playwright): Like x2, mutation, guard/login, no console errors in prod and dev. In dev Chrome aborts the lazy route-discovery fetch `/__manifest` when the test navigates mid-flight; `E2E_IGNORE_CONSOLE='Failed to fetch manifest patches'` is set for the dev browser run only.
