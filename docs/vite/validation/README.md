# Vite validation projects ("Bookshelf")

Runnable proofs for the Vite guide deck ("Vite 완전 가이드: Next.js 16 개발자를 위한 기술 문서"). Every project is the same small
**Bookshelf** app (12 books, detail page with reviews, a Like widget, a review mutation, an `/admin` page behind a cookie guard,
`VITE_APP_NAME` + a server-only secret canary), built five ways with **Vite 8.4.4**, plus `checks/` (eleven standalone scripts
that reproduce individual Vite claims). The Next.js 16 reference app lives in `nextjs16-app/` (another agent owns it and the
`bench/` harness; this folder only adds entries to `bench/apps.json`).

Everything is pinned exactly (`package.json`) and locked (`package-lock.json`). `node_modules`, `dist`, `build` are git-ignored.

## Projects

| Dir | What it is | Key versions | Verify | Result files |
|---|---|---|---|---|
| `vite-spa/` | Vite + React 19 + TS, React Router library mode (`createBrowserRouter`), TanStack Query, Hono API started by a plugin, CSS Module, image import, lazy route chunk, `import.meta.glob`, client-side `/admin` guard | vite 8.4.4, plugin-react 6.3.1, react-router 8.5.5 | `node verify.mjs` | `results/vite-spa.{json,md}` |
| `vite-ssr/` | Hand-rolled SSR: `createServer({middlewareMode, appType:'custom'})`, Environment API runner (`ssrLoadModule` replaced), `renderToPipeableStream` streaming, `hydrateRoot`, serialised data, prod `node server.js` | vite 8.4.4, express | `node verify.mjs` | `results/vite-ssr.{json,md}` |
| `vite-rr7/` | React Router **framework mode** (`@react-router/dev`): `routes.ts`, loaders/actions, middleware guard, resource routes, streaming via `<Await>`, `react-router-serve` | react-router **8.5.5** (see note) | `node verify.mjs` | `results/vite-rr7.{json,md}` |
| `vite-tanstack-start/` | TanStack Start: file routes, `createServerFn`, server route, `beforeLoad` guard, SSR build hosted by `server.mjs` | @tanstack/react-start 1.170.1 | `node verify.mjs` | `results/vite-tanstack-start.{json,md}` |
| `vite-rsc/` | `@vitejs/plugin-rsc` without a framework: Server Components, a Client Component, a server action, three environments | @vitejs/plugin-rsc 0.5.41 | `node verify.mjs` | `results/vite-rsc.{json,md}` |
| `checks/` | 11 standalone claim reproductions (a to k) | vite 8.4.4 | `bash run_all.sh` | `results/checks.{json,md}` |

Also written here: `SNIPPETS.md` (candidate slide topic → file:line → verified), `results/footprint.json` (install size and
package counts), `tools/` (shared verify helpers).

Note on naming: the directory is called `vite-rr7` because the brief said "React Router v7". The package that npm resolves as
latest is **react-router 8.5.5** (the v7 line stops at 7.x); the framework-mode API used here (`routes.ts`, `loader`, `action`,
`middleware`) is the same shape, and middleware is stable in 8.x. [실측]

## Prerequisites

- Node **>= 22.22** (tested on v24.22.3), npm 11. React Router 8 and `@vitejs/plugin-rsc` need a recent Node.
- Browser checks: Python 3 with Playwright and Google Chrome (`/usr/bin/google-chrome`; override with `CHROME_PATH`). The
  helper looks for the interpreter at `/home/azureuser/.venvs/hanja-app/bin/python` (override with `PYTHON=/path/to/python`).
  Without them only the browser (`prod browser: ...`, `dev browser: ...`) checks fail; the curl-level checks still run.
- No network is needed after `npm install`. No secrets are used; the "secret" is a canary string in a committed `.env`.

## Reproduce

```bash
cd vite-spa && npm ci && node verify.mjs        # repeat for vite-ssr, vite-rr7, vite-tanstack-start, vite-rsc
cd checks   && npm ci && bash run_all.sh        # writes ../results/checks.json and checks.md
```

`verify.mjs` builds the app, asserts on the build output (secret canary absent, chunk list, ...), starts production mode and
asserts with `fetch`, runs the shared browser test, then starts dev mode and repeats. It prints `PASS`/`FAIL` per check, writes
`results/<app>.json` and exits non-zero on any failure. Run the projects **one at a time**: ports are fixed per project and the
browser tests are timing-sensitive.

| Project | Prod port | Dev port | Bench port |
|---|---|---|---|
| vite-spa | 4191 (`vite preview`; API on 8791) | 5191 | 3201 |
| vite-ssr | 5291 | 5292 | 3202 |
| vite-rr7 | 5392 (+5393 for the run without `API_SECRET`) | 5391 | 3203 |
| vite-tanstack-start | 5492 | 5491 | 3204 |
| vite-rsc | 5592 (`vite preview`) | 5591 | 3205 |
| checks | 5401 to 5412 | | |

The first line of each `verify.mjs` states its ports; the file is authoritative.

## Shared browser contract (`tools/e2e.py`)

All Bookshelf apps except `vite-rsc` expose the same `data-testid` values (`app-name`, `book-row` x12, `book-title`, `like`,
`reviews`, `review-form`, `login`, `admin-title`) and the same guard cookie (`bookshelf_session=demo`; `/admin` without it goes to
`/login`). `tools/e2e.py <base-url>` drives them with Playwright and prints `E2E_JSON`. `vite-rsc` has no login/admin and uses its
own `vite-rsc/e2e-rsc.py`. Environment knobs: `E2E_IGNORE_CONSOLE` (regex of console errors to ignore; used only for the
React Router dev run, where Chrome aborts the lazy `/__manifest` fetch on navigation), `E2E_NAV_TIMEOUT_MS` (default 90000).

## Expected durations

Measured on a 2-CPU VM that was shared with other agents (load average 20 to 27 for most of the session), so treat them as an upper
bound; an idle machine is probably 2 to 3 times faster [추정]:

| Step | Observed |
|---|---|
| `npm install` | spa/ssr about 1 min, rsc about 2 min, rr7 about 3 min, tanstack about 4 min |
| `vite build` (CPU-bound part) | spa 7.9 s, ssr about 2 s, rsc 5 environments about 25 s, tanstack about 18 s |
| `node verify.mjs` | spa/ssr 1 to 2 min, rsc 2 to 4 min, rr7 and tanstack 3 to 6 min |
| `checks/run_all.sh` | 2 to 4 min |

## Known flakiness (honest notes)

- Dev-mode browser checks cold-start every module and can exceed 30 s when the machine is saturated. The helper allows 90 s
  navigations and 30 s selector waits; a failure that disappears on re-run is load, not a bug (this happened once for TanStack dev).
- `react-router-serve` does not read `.env`; `vite-rr7/verify.mjs` passes `API_SECRET` through the process environment.
- Rolldown prints `[INEFFECTIVE_DYNAMIC_IMPORT]` for `vite-ssr` and `vite-rsc`; it is a warning, not a failure.

## Findings that matter for the deck

See `SNIPPETS.md` for exact file:line references. Short list, all reproduced here [실측]:
`build.rolldownOptions.output.codeSplitting.groups` replaces `manualChunks`; `ssrLoadModule` still works but
`future.removeSsrLoadModule` warns and `ssr.runner.import()` is the replacement; the default minifier is Oxc and the default
target resolves to chrome111/edge111/firefox114/safari16.4/ios16.4; `server.fs.strict` returns 403 for `/@fs/etc/passwd`;
framework-mode React Router and TanStack Start both compile loaders/server functions out of the browser bundle; `@vitejs/plugin-rsc`
is a plugin plus three entries you (or a framework) write, with no router and no production server.

## Benchmark protocol and results (2026-12-20)

`bench/bench.mjs` measures, per app, N=5 repetitions: cold `dev` start, HMR latency, production build (wall **and CPU time**), production
server start and bundle size. `bench/summarize.mjs` aggregates `results/bench-<app>.json` into `results/bench-summary.json`, which the deck
(`deck/sections/d2.js`, slides d19/d20/d22) reads at build time.

- **Shared machine.** This 2-vCPU VM ran an unrelated benchmark job at the same time (load average 8 to 18 during the final runs), so
  every **wall-clock** timing is inflated and not comparable; `summarize.mjs` marks wall timings whose start load exceeds `--max-load`
  (default 4) as "미측정" and the deck prints that instead of a number. An idle-machine run is the way to fill them in:
  `cd validation/bench && npm ci && for a in nextjs16-app vite-spa vite-ssr vite-rr7; do node bench.mjs $a --n=5; done && node summarize.mjs`.
- **Build CPU time** (`/usr/bin/time` user+sys of the whole build process tree) measures work done, not waiting, so it is reported even
  under load: Next.js 16.4.6 median 39.5 s (38.4 to 40.1) vs vite-spa 2.1 s, vite-ssr 2.4 s, vite-rr7 3.4 s (N=5 each) [실측]. The stacks
  do different work (Next.js also type-checks and prerenders; the Vite apps do neither), the app is tiny, and the result must not be
  generalised.
- **Bundle size** (JS gzip, entry route, deterministic): Next.js 178,396 B; vite-spa 101,221 B; vite-ssr 90,820 B; vite-rr7 106,725 B [실측].
