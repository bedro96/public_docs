# vite-spa: verification result

Source of truth: `vite-spa.json` (written by `vite-spa/verify.mjs`). **43/43 checks passed**, 2026-12-20, Node v24.22.3,
Vite 8.4.4, @vitejs/plugin-react 6.3.1, React 19.2.9, react-router 8.5.5 (library mode), Hono 5.0.3. [실측]

## Build (`vite build`, 7.9 s wall on a loaded 2-CPU VM)

`dist/assets` (4 JS chunks, 1 CSS, 1 image; `build.manifest: true` also writes `dist/.vite/manifest.json`):

| File | Bytes | Why it exists |
|---|---|---|
| `index-D6GmCRAt.js` | 326,801 | entry chunk (React, React Router, TanStack Query, app) |
| `Admin-DHhRL_jg.js` | 375 | `lazy: () => import('./pages/Admin.tsx')` route chunk |
| `about-D4wQTrcy.js` | 251 | `import.meta.glob('../content/*.md', { query: '?raw' })` lazy entry |
| `colophon-CLjPKLWr.js` | 93 | second `import.meta.glob` match (one chunk per file) |
| `cover-BgdRU4ac.png` | 41,555 | `import cover from '../assets/cover.png'` (hashed asset URL) |
| `index-DN3da0JZ.css` | 860 | extracted CSS (global + CSS Module) |

## Env handling

- `VITE_APP_NAME` is inlined in `index.html` and the entry chunk.
- The server-only secret (`API_SECRET`, canary value in `.env`) appears in **no** file of `dist`, and the key name is not referenced either.
- The API process (Hono, started by a plugin in `configureServer` and `configurePreviewServer`) does see the secret; the browser never does.

## Behaviour

- `vite preview` serves the SPA fallback (`/books/3` returns `index.html`), proxies `/api` to the Hono server, POST review returns 201 and persists.
- Dev: `index.html` gets `/@vite/client`, `/src/main.tsx` is served as unbundled ESM, bare imports are rewritten to pre-bundled deps, modules get `import.meta.hot`, dev cold start was about 290 ms to ready.
- Browser (Playwright, system Chrome): 12 rows, detail route, Like x2, review mutation, `/admin` guard redirects to `/login`, login sets `bookshelf_session`, no console errors, in preview and in dev.
