# vite-tanstack-start: Bookshelf with TanStack Start

TanStack Start on Vite 8.4.4: `@tanstack/react-start` 1.170.1 (npm `latest`), `@tanstack/react-router` 1.171.0,
React 19.2.9, `@vitejs/plugin-react` 6.3.1. It built and ran on the first real attempt; the only API surprise was
the server-function builder method name (`.validator`, not `.inputValidator`, in the installed
`@tanstack/start-client-core`).

| Item | Where |
|---|---|
| `tanstackStart()` then `viteReact()` (the plugin generates `src/routeTree.gen.ts`, gitignored) | `vite.config.ts` |
| `getRouter()` factory called per request on the server | `src/router.tsx` |
| File routes: `__root`, `index`, `books.$id`, `about`, `login`, `admin` | `src/routes/` |
| `createServerFn` for data (GET) and mutation (POST), cookie read/write | `src/server/fns.ts` |
| `beforeLoad` + `redirect` guard for `/admin` (HTTP 307 on documents) | `src/routes/admin.tsx` |
| Server route `/api/books` (`server.handlers.GET`) | `src/routes/api.books.ts` |
| Production host: Node `http` wrapper around the Web `fetch` handler + static files | `server.mjs` |

## Run

```bash
npm ci
npm run dev        # vite dev --port 5491
npm run build      # dist/client (hashed assets) + dist/server/server.js
npm start          # node server.mjs   (PORT env, default 3000)
node verify.mjs    # ports 5491 dev / 5492 prod, about 2 min on a loaded 2-vCPU machine
```

Notes (verified by `verify.mjs`):

* `vite build` produces two environments: `client` (`dist/client`, 172 modules) and `ssr` (`dist/server/server.js`).
  The SSR output is **not** a listening server: its default export is `{ fetch(request) }`, so you need a host
  (`server.mjs` here, about 30 lines; Nitro or another adapter is the packaged alternative: [미검증] not tried).
* The `createServerFn` handler bodies (and the book data) exist only in the server bundle; the client bundle contains an RPC stub.
* The login button needs JavaScript (server functions are fetch calls); the shared Playwright e2e covers it.
* Not implemented here (kept out for time): streamed/deferred related list, no-JS form fallback.
