# vite-ssr: hand-rolled SSR with Vite 8 (no framework)

Express 5.3.0 + Vite 8.4.4 in **middleware mode** (`appType: 'custom'`), React 19.2.9, React Router 8.5.5
(`createStaticHandler` / `createStaticRouter` / `StaticRouterProvider`), streaming with `renderToPipeableStream`,
hydration with `hydrateRoot`.

| Item | Where |
|---|---|
| Server: `createServer({ server: { middlewareMode: true, hmr: { server } }, appType: 'custom' })` | `server.js` |
| Environment API runner replacing `ssrLoadModule` (`isRunnableDevEnvironment` + `ssr.runner.import`) | `server.js` `loadEntry()` |
| `future: { removeSsrLoadModule: 'warn' }` | `vite.config.ts` |
| Server entry (`renderToPipeableStream`, `onShellReady`, Suspense related list) | `src/entry-server.tsx` |
| Client entry (`hydrateRoot`, `window.__staticRouterHydrationData`) | `src/entry-client.tsx` |
| Routes `/`, `/books/:id`, `/about`, `/login`, `/admin` (server-side guard: 302 to `/login`) | `src/routes.tsx` |
| Server data fetching serialised to the client | `src/lib/data.ts`, `src/server/books.ts` |
| `index.html` template with `<!--ssr-outlet-->` placeholder | `index.html` |

## Run

```bash
npm ci
npm run dev                 # node server.js, dev mode: Vite middleware + SSR via runner.import, HMR on the same port
npm run build               # vite build --ssrManifest (dist/client) + vite build --ssr src/entry-server.tsx (dist/server)
npm start                   # NODE_ENV=production node server.js
node verify.mjs             # 45 checks, ports 5291 prod / 5292 dev, ~30 s
```

`vite build` warns `[INEFFECTIVE_DYNAMIC_IMPORT]` (Rolldown): a module that is both statically and dynamically
imported cannot be split. Expected, not a failure.

Streaming evidence (from `verify.mjs`, `/books/3`): the first chunk (shell with the Suspense fallback) arrives about
90 ms after the request, the related-books chunk about 240 ms. See `../results/vite-ssr.json` (`streaming`).
