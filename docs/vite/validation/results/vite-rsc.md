# vite-rsc: verification result

Source of truth: `vite-rsc.json` + `vite-rsc.verify.log`. **36/36 checks passed**, 2026-12-20, Node v24.22.3,
Vite 8.4.4, `@vitejs/plugin-rsc` 0.5.41, React 19.2.9, `rsc-html-stream` 0.0.8. [실측]

## Build: five steps, three environments

`vite build` runs the environments in order (a first pass over rsc/ssr to discover client references, then rsc, client, ssr):

```
dist/rsc/index.js                    378.59 kB │ gzip: 79.23 kB   (+ assets/cover-*.png, assets/index-*.css 0.68 kB)
dist/client/assets/index-Bro72ngR.js 219.58 kB │ gzip: 69.12 kB   (+ entry.rsc-*.js 0.26 kB, css, png)
dist/ssr/index.js                  1,358.75 kB │ gzip: 275.66 kB   (react-dom/server.edge bundled, not minified)
[INEFFECTIVE_DYNAMIC_IMPORT] src/actions.ts is dynamically imported by \0virtual:vite-rsc/server-references but also statically imported by src/root.tsx
```

## What was asserted

| Claim | Result |
|---|---|
| Book data exists only in `dist/rsc`, none in `dist/client` | pass |
| Server action body (`formData.get`, `author`) not in the browser bundle | pass |
| `.env` server secret in no output file; `VITE_APP_NAME` inlined in the server bundle | pass |
| `GET /books/3_.rsc` returns `text/x-component` (Flight) | pass |
| `GET /books/3` returns SSR HTML with the Flight payload embedded and a hashed client entry | pass |
| Action form has `$ACTION_REF_0`, `$ACTION_0:0`, `$ACTION_0:1` hidden fields; no-JS POST re-renders with the new review | pass |
| Browser: Client Component hydrates (Like x2), server action adds a review in the **same document** (no reload), no console errors | pass (prod and dev) |
| Dev: editing a Server Component (`src/root.tsx`) shows in the next response without restart | pass |

Flight payload sample (`/books/3_.rsc`, first lines):

```
1:I["9b3f98c55e19",[],"LikeButton",1]
:HL["/assets/index-DYjv9028.css","style",{"crossOrigin":"anonymous"}]
2:{"id":"1b65654b4e6a#addReview","bound":"$@3"}
0:{"root":[[["$","link","css:/assets/index-DYjv9028.css", ...
```

`I[...]` is the client reference for `LikeButton` (module id, no chunks in this tiny app, export name); the server action travels as an id
(`<hash>#addReview`) with its bound argument (the book id) referenced as `$@3`. The function body never leaves the rsc environment.

## Limits

No standalone production server (`vite preview` hosts the default-exported `{ fetch }` of `dist/rsc/index.js`), no client-side router (every
link is a document request), 404 pages answer 200. See `vite-rsc/README.md`.
