# vite-spa: Bookshelf as a Vite 8 SPA

Vite 8.4.4 + React 19.2.9 + TypeScript 5.9.3 + `@vitejs/plugin-react` 6.3.1 + React Router 8.5.5 (library mode,
`createBrowserRouter`) + TanStack Query 5.108.9. The API is a tiny Hono 5 server started by a Vite plugin
(`configureServer` / `configurePreviewServer`) and reached through `server.proxy` / `preview.proxy` (`/api`).

| Item | Where |
|---|---|
| Routes `/`, `/books/:id`, `/about`, `/admin` (client guard) | `src/router.tsx` |
| Hono API (`GET /api/books`, `GET /api/books/:id`, `POST /api/books/:id/reviews`, `/api/config`) | `server/app.ts` |
| API started inside the Vite process + proxy | `vite.config.ts` |
| `VITE_APP_NAME` inlined, server-only `API_SECRET` (canary) never in `dist` | `.env`, `src/pages/*`, `verify.mjs` |
| CSS Module, image import, lazy route (`Admin`), `import.meta.glob` lazy markdown | `src/pages/`, `src/content/` |
| `build.manifest: true` | `vite.config.ts` |

## Run

```bash
npm ci
npm run dev        # http://localhost:5173 (API on 8787, proxied)
npm run build      # tsc --noEmit && vite build
npm run preview    # http://localhost:4173
node verify.mjs    # 43 checks, ports 5191 dev / 4191 preview / 8791 API, ~40 s
```

`verify.mjs` needs the shared Playwright helper (`../tools/e2e.py`, Python Playwright + `/usr/bin/google-chrome`, see
`../README.md`). Results land in `../results/vite-spa.json` and `../results/vite-spa.md`.

Expected: `vite-spa: 43/43 checks passed`. `dist/assets` after the build: `index-*.js` (about 327 kB, gzip 102 kB),
`Admin-*.js` (0.4 kB), `about-*.js`, `colophon-*.js` (tiny glob chunks), `cover-*.png`, `index-*.css`.
