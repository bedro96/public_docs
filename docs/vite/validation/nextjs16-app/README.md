# Bookshelf — Next.js 16 (App Router) reference app

Canonical "Bookshelf" app of the Vite guide validation set, implemented with **Next.js 16.4.6**
(exact pin; the SPEC baseline is 16.4.x — `latest` was 16.5.3 when this was built), React 19.2, TypeScript,
Turbopack (default bundler), Cache Components (`cacheComponents: true`) and `proxy.ts`.

```bash
npm ci
cp .env.example .env.local   # then put any random string into APP_SECRET (server-only)
npm run dev                  # http://localhost:3000
npm run build && npm start   # production
./verify.sh                  # builds, starts, asserts everything, prints PASS/FAIL, writes ../results/nextjs16.*
```

`verify.sh` / `verify.mjs` use `playwright-core` from `../bench/node_modules` (run `npm ci` in `../bench` once) and the system Chrome
(`/usr/bin/google-chrome`, override with `CHROME_PATH`). Flags: `--skip-build`, `--skip-dev`, `--hmr-reps=N`, `--port`, `--dev-port`.
Results are written to `../results/nextjs16.{json,md}`, `nextjs16-*.log` and `nextjs16-next-tree.txt`.

## What it demonstrates

| Feature | File |
|---|---|
| Root layout, global CSS, CSS Module | `app/layout.tsx`, `app/globals.css`, `app/page.module.css` |
| Async Server Component list reading a data module | `app/page.tsx` + `lib/books.ts` |
| Dynamic route, async `params`, `generateStaticParams` | `app/books/[id]/page.tsx` |
| `'use client'` widget (like button) | `components/LikeButton.tsx` |
| Dynamic `import()` -> separate client chunk, loaded on click | `components/RatingHistogram.tsx` -> `lib/histogram.ts` |
| Server Action + `useActionState` + `updateTag` / `revalidateTag` | `app/actions.ts`, `components/ReviewForm.tsx` |
| `'use cache'` + `cacheLife` + `cacheTag` | `components/Reviews.tsx`, `components/RecentReviews.tsx` |
| Fully static page + `next/image` with a local file | `app/about/page.tsx`, `assets/shelf.png` |
| Route handler | `app/api/books/route.ts` |
| `proxy.ts` guarding `/admin` by cookie (-> `/login`) | `proxy.ts`, `app/admin`, `app/login`, `login`/`logout` actions |
| Env: `NEXT_PUBLIC_APP_NAME` inlined, `APP_SECRET` server-only | `.env`, `.env.example`, `lib/secret.ts` (`import 'server-only'`) |

## Cache Components: what `next build` required

1. Runtime data (`connection()`, `cookies()`) must be read inside a `<Suspense>` boundary: `RequestClock` on `/`, `AdminContent` on `/admin`.
   Without Suspense the build fails with the "Uncached data was accessed outside of `<Suspense>`" family of errors (see `../results/nextjs16.md`).
2. `/books/[id]` needs `generateStaticParams` (2 ids are prerendered, the rest become a dynamic hole / not-found UI).
3. Cached components use `'use cache'` + `cacheLife(...)` + `cacheTag(...)`; they are part of the prerendered (static) shell.
4. `partialPrefetching` is set explicitly in `next.config.ts` (leaving it unset logs a warning in 16.4).
5. Route segment configs (`dynamic`, `revalidate`, `fetchCache`, `dynamicParams`, `runtime`) are not used: with Cache Components they are replaced by
   `'use cache'` / `cacheLife` / Suspense (Next docs: `migrating-to-cache-components.md`, [문서]).

## Behaviours worth knowing (all measured, see results)

* `/books/999` (id not in `generateStaticParams`) returns **HTTP 200** with the not-found UI and `noindex`, because streaming started
  before `notFound()` ran (Next docs: `not-found.md`). Unknown paths such as `/does-not-exist` return a real 404.
* After `updateTag` the *Server Action response* shows the new review in place; the **first full-page request** afterwards may still be
  served from the stale prerendered shell once (`x-nextjs-postponed: 1`, `private, no-store`) while the route entry regenerates.
* `proxy.ts` runs on the Node.js runtime in Next 16 (`functions-config-manifest.json`: `"/_middleware": {"runtime": "nodejs"}`).
* Don't use Playwright `networkidle` on Next pages: stale `?_rsc=` prefetches may stay pending.

Data (`lib/books.ts`, `lib/reviews.ts`) is fictional and in-memory; nothing leaves the machine.
