# validation/c — extra evidence for deck section c (Next.js 16 architecture)

Everything here runs against a **copy** of `../nextjs16-app` (Next.js **16.4.6**, the validation pin; npm `latest` was 16.5.3).
The copy lives in `.work/app` (gitignored, includes its own `node_modules` and `.env.local`), so the canonical app is never modified.

```bash
cd validation/c
node probe.mjs                       # build + `next start` + header/RSC/proxy probes   -> results/c-probe.{json,txt}, c-build.log
node traps.mjs                       # all traps, or: --only=webpack,stale,standalone,export,leak   -> results/c-traps.json, c-trap-*.log
```

`probe.mjs --skip-build` reuses an existing `.work/app/.next`; `traps.mjs --only=standalone --reuse-standalone` reuses an existing
`.next/standalone` (skips the ~6 min rebuild). An `--only` run of `traps.mjs` merges into the existing `c-traps.json`.
Delete `.work/` to re-copy the canonical app (the copy made for this run predates two small edits of `../nextjs16-app`:
`app/books/[id]/page.tsx` now wraps the body in `<Suspense>` and `app/actions.ts` lost one `revalidatePath` line; neither changes any value below).

## What each result proves

| Result file | Slide | Proves |
|---|---|---|
| `c-build.log` | c02, c04, c08 | real `▲ Next.js 16.4.6 (Turbopack)` header, route table with `○ ◐` and `ƒ Proxy (Middleware)` only (no `●`, no `ƒ` route) |
| `c-probe.json` (`RSC: 1`) | c03 | `/books/1` flight response: `text/x-component`, `s-maxage=60, stale-while-revalidate=3540`, `x-nextjs-cache: HIT`; `self.__next_f.push` in HTML; `books/1.segments/{_tree,_full}` on disk |
| `c-probe.json` (proxy) | c06 | `/admin` without cookie -> 307 `/login`; with cookie -> 200; functions-config manifest runtime for the proxy is `nodejs` |
| `c-probe.json` (route handler, action form) | c05, c07 | `GET /api/books` prerendered (`s-maxage=31536000`), `POST` -> 405; the `useActionState` form carries `$ACTION_REF_1`, `$ACTION_1:0/1`, `$ACTION_KEY` hidden inputs (not `$ACTION_ID_`) |
| `c-trap-webpack.log`, `c-traps.json#webpack`, `c-next-build-help.txt` | c02 | `next build --webpack` works and prints `(webpack)`; route table identical to Turbopack; `--turbopack` ("Builds using Turbopack.") is still listed next to `--webpack` in `next build --help` |
| `c-trap-stale-types*.log`, `c-traps.json#staleTypes` | c08 | a route created in `next dev` and deleted leaves `.next/dev/types/validator.ts` referencing it -> `next build` fails type check (exit 1); `rm -rf .next/dev` -> exit 0 |
| `c-trap-standalone.log`, `c-traps.json#standalone` | c08 | `output: 'standalone'` build succeeds (exit 0); `.next/standalone` has `server.js`/`node_modules`/`.next`/`.env` but **no `.next/static`**; `node server.js` serves `/about` (200) but the chunk request is **404** (`chunkBeforeCopy`); after copying `.next/static` in and **restarting** the server it is 200 (`chunkAfterCopyRestart`). An earlier run of this script (no restart step, result not kept) still got 404 right after the copy without a restart |
| `c-trap-export.log`, `c-traps.json#export` | c08 | `output: 'export'` + Cache Components + a GET route handler: build fails with `export const dynamic = "force-static"/export const revalidate not configured on route "/api/books"` |
| `c-trap-env-leak.log`, `c-traps.json#envLeak` | c08 (note) | a non-`NEXT_PUBLIC_` env var read in an SSR'd Client Component ends up in the prerendered HTML (`.next/server/app/leak.html`; route shown as `○ /leak`) while no `.next/static` file contains it |

## Rules followed

* The `APP_SECRET` value is **never printed or stored**; `traps.mjs` records only its length and booleans.
* `traps.mjs` restores `next.config.ts` and removes `app/leak`, `app/err1` and `components/LeakProbe.tsx` in a `finally` block.
* Timings (`wallMs`, `Compiled in …`) were taken on a heavily loaded shared VM (load average 20-28 on 2 vCPU): use them for ratios
  and relative order, not as absolute build times. R2 measured the same tiny app at 44 s cold / 2.9 s warm on a quiet machine.
