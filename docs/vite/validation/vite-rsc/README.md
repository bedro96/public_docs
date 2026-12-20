# vite-rsc — React Server Components on Vite 8 (`@vitejs/plugin-rsc`)

Minimal "Bookshelf" on **Vite 8.4.4 + `@vitejs/plugin-rsc` 0.5.41 + React 19.2.9** (no framework).
Status: **works in dev and in production** (`vite build` + `vite preview`), see [Verified](#verified).

```bash
npm install
npm run dev        # http://localhost:5591   (RSC HMR)
npm run build      # 5 steps, builds the rsc, ssr and client environments
npm start          # vite preview on http://localhost:5592
npm run verify     # build + preview + dev + Playwright (needs Python Playwright + google-chrome, see ../README.md)
```

## What the plugin gives you vs. what you write

`@vitejs/plugin-rsc` is a **bundler plugin, not a framework**. It does the module transforms
(`'use client'` → client reference proxies, `'use server'` → server references), the three-environment
build graph and the dev/preview request handler. It does **not** ship a router, a document, or a request
protocol. Those are the `src/framework/*` files, which I copied unchanged from the official starter
(`packages/plugin-rsc/examples/starter` in `vitejs/vite-plugin-react`, `main` branch, fetched during the run; the npm
tarball contains no examples):

| Environment | Entry (hand-written / copied) | Responsibility |
|---|---|---|
| `rsc` | `src/framework/entry.rsc.tsx` (122 lines) | Imports `Root`, serialises it to the Flight stream (`renderToReadableStream`), handles server actions (`decodeReply`, `loadServerAction`, `decodeAction`, `decodeFormState`), default-exports `{ fetch }`. |
| `ssr` | `src/framework/entry.ssr.tsx` (76 lines) | Deserialises Flight (`createFromReadableStream`) and renders HTML with `react-dom/server.edge`; injects the Flight payload into the HTML with `rsc-html-stream`. |
| `client` | `src/framework/entry.browser.tsx` (138 lines) | `hydrateRoot` from the embedded payload, `setServerCallback` (server actions as fetch calls), `createFromFetch` for refetch. |

The rsc → ssr hand-off inside one process is `import.meta.viteRsc.loadModule('ssr', 'index')`; `request.tsx` defines the
framework convention (`<path>_.rsc` = give me the Flight payload, `x-rsc-action` header = server action id).
`vite.config.ts` only declares the three `build.rollupOptions.input.index` entries and `rsc()` + `react()`.

My own code (the part a deck example should show): `src/root.tsx` (Server Components: layout, hand-rolled
`pathname` routing, list, detail, About), `src/LikeButton.tsx` (`'use client'`), `src/actions.ts` (`'use server'`),
`src/books.ts` (server-only data), `src/BookCard.module.css` (CSS Module used from a Server Component), `src/index.css`.

## Verified

`node verify.mjs` → results in `../results/vite-rsc.json` (+ `.md`). Highlights:

- the build produces `dist/rsc`, `dist/ssr`, `dist/client`; the book data (`The Pragmatic Bundler`) exists only in `dist/rsc`, never in `dist/client`;
- the server action body (`formData.get`, `author`) is absent from the client bundle: the browser only has a reference;
- the server secret in `.env` (`API_SECRET`) is in no output file; `VITE_APP_NAME` is inlined into the **server** bundle;
- `GET /books/3_.rsc` returns `text/x-component` (the Flight payload), `GET /books/3` returns SSR HTML with the payload embedded;
- the server action works **without JavaScript** (plain `<form>` POST with `$ACTION_*` hidden fields → re-rendered HTML) and **with JavaScript** (fetch RSC payload, same document, no reload);
- the Client Component hydrates (Like counter), no console errors;
- dev: editing a Server Component changes the next response without restarting the server.

## Honest limitations

- **No standalone production server.** `vite preview` is the host. `dist/rsc/index.js` default-exports `{ fetch }`
  (a Web handler), so a real deployment needs its own Node/edge adapter. Not written here.
- **No client-side routing.** Links are plain `<a>`: each navigation is a full document request. The starter refetches the
  whole `Root` tree; segment-level RSC navigation is something a framework (React Router RSC mode, Waku, ...) adds.
- Unknown URLs render a "not found" paragraph with status **200** (the starter's `entry.ssr` has no status plumbing for this).
- Rolldown warns `[INEFFECTIVE_DYNAMIC_IMPORT] src/actions.ts ... \0virtual:vite-rsc/server-references` (the plugin's virtual module
  imports the action file dynamically while `root.tsx` imports it statically). Harmless here.
- `dist/` is about 2 MB because the SSR build bundles react-dom unminified (1.36 MB); the browser bundle is 219.6 kB (69 kB gzip).
- `src/framework/*` follows the starter at the time of writing (plugin 0.5.41); the plugin's API is still `0.x` and may change.
- React is pinned at 19.2.9 (matches the Next.js app); the starter itself asks for `^19.3.1`. 19.2.9 works with plugin 0.5.41.
- Not tested: edge/Cloudflare hosting, multi-instance deployments (action ids across builds), caching strategies.
