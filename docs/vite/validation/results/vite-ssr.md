# vite-ssr: verification result

Source of truth: `vite-ssr.json` (written by `vite-ssr/verify.mjs`). **45/45 checks passed**, 2026-12-20, Node v24.22.3,
Vite 8.4.4, React 19.2.9, react-router 8.5.5 (`createStaticHandler` / `StaticRouterProvider`), Express 5.3.0. [실측]

## Build (two `vite build` invocations)

```
> vite build --outDir dist/client --ssrManifest
dist/client/index.html                   0.42 kB
dist/client/.vite/ssr-manifest.json      4.45 kB
dist/client/assets/cover-BgdRU4ac.png   41.55 kB
dist/client/assets/index-DN3da0JZ.css    0.86 kB
dist/client/assets/index-CZbbH8_Z.js   290.03 kB │ gzip: 91.95 kB
> vite build --outDir dist/server --ssr src/entry-server.tsx
dist/server/entry-server.js  13.09 kB │ gzip: 4.43 kB
[INEFFECTIVE_DYNAMIC_IMPORT] src/server/books.ts is dynamically imported by src/lib/data.ts but also statically imported by src/server/api.ts ...
```

- Server data (book titles) is absent from `dist/client`, present in `dist/server`; the secret value is in neither (`process.env` at runtime).
- The `INEFFECTIVE_DYNAMIC_IMPORT` warning is Rolldown's; it appears because `lib/data.ts` dynamically imports a module the server entry also imports statically.

## Streaming proof (`renderToPipeableStream`, `onShellReady`)

Chunk arrival measured over HTTP on a book detail page (production, `node server.js`): **3 chunks at 92 ms, 237 ms and 241 ms**.
Chunk 1 is the shell with the Suspense fallback, chunk 2 (`<div hidden id="S:0">`) carries the late "related books" list, chunk 3 closes the document. Delta between shell and late chunk: 149 ms (150 ms artificial latency in the data function).

## Dev (Environment API)

- `server.js` uses `createServer({ server: { middlewareMode: true }, appType: 'custom' })` and `server.environments.ssr.runner.import('/src/entry-server.tsx')`
  (replaces the old `server.ssrLoadModule`); `future.removeSsrLoadModule: 'warn'` is set and **no deprecation warning is logged**, because the code no longer calls it.
- `transformIndexHtml` injects `/@vite/client` and the React Refresh preamble; client modules are served by the Vite middleware.
- Editing an SSR module changes the next response without a restart.

## Production behaviour

SSR HTML has 12 rows without JS, hydration state is serialised, `/books/3` renders title and 2 reviews in HTML, unknown book returns 404,
`/admin` without cookie returns 302 `/login` (server guard), a no-JS `<form method=post>` runs the action and returns 302,
the new review is in the next SSR response; Playwright (Like x2, mutation, guard) passes in prod and dev with no console errors.
