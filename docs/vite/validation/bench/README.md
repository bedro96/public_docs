# bench — generic cold-start / HMR / build / size harness

One harness for every app in `validation/` (Next.js 16 and the Vite apps). Apps are described in
[`apps.json`](./apps.json); results land in `../results/bench-<app>.json`.

```bash
cd validation/bench
npm ci                              # playwright-core only; uses system Chrome (/usr/bin/google-chrome)
node bench.mjs --list               # apps; placeholders are marked
node bench.mjs nextjs16-app --n=5   # all phases, 5 repetitions
node bench.mjs vite-spa --only=build,size --n=3
```

Flags: `--n` repetitions (default 5) · `--max-load` load1 gate (default 3) · `--only=dev,build,start,size`
· `--hmr-edits` edits per dev session (default 3) · `--max-wait` seconds to wait for a quiet machine
· `--merge` keep the phases not re-run now from the existing `bench-<app>.json` (run phases separately).
`start`/`size` need a production build: run `build` first (a dev cold start only removes `cleanDev`, a build removes `cleanBuild`).
Requires Node >= 22 (`import.meta.dirname`). The app must be installed (`node_modules` present) and the
apps need a free `port`.

## `apps.json` entry

| key | meaning |
|---|---|
| `dir` | app directory, relative to `apps.json` |
| `devCmd` / `buildCmd` / `startCmd` | shell commands run in `dir` (`{port}` is substituted). `startCmd` is the *production* server (`next start`, `vite preview`, `node dist/server`...) |
| `port` | each app has its own port (3200 next, 3201.. vite apps) |
| `urls.entry` | page used for start / load / size checks |
| `urls.hmr` | page that shows the text from `hmrFind` |
| `hmrFile` / `hmrFind` | file to edit and a **unique visible text** in it. The harness appends a token after `hmrFind`, then waits for the token to appear in `document.body.innerText`, then restores the file |
| `cleanDev` / `cleanBuild` | directories removed before each cold dev start / each build |
| `outputDirs` | directories summed for "bytes on disk" |
| `todo` | `true` = placeholder; the harness refuses to run it. Remove the key once the commands are filled in |

## Metrics (what is measured, and when the clock stops)

| metric | definition |
|---|---|
| `devListenMs` | spawn dev server -> TCP port accepts connections |
| `devFirst200Ms` | spawn -> first HTTP 200 for `urls.entry` (the user-visible "cold dev start") |
| `firstPageLoadMs` | right after that, fresh browser context with empty HTTP cache: `goto(entry)` until the `load` event. Includes client-side on-demand transforms (Vite) |
| `secondPageLoadMs` | same, second fresh context (warm server) |
| `hmrFirstMs` / `hmrAllMs` | file write -> new text visible in the open page (MutationObserver in the page, epoch clock). `reloaded` is recorded when the page did a full reload instead of a hot update |
| `buildWallMs` | wall time of `buildCmd` after removing `cleanBuild` |
| `startListenMs` / `startFirst200Ms` | production server spawn -> port open / first 200 |
| `size` | files referenced by the HTML of `urls.entry` (script src, stylesheet, modulepreload, preload as=script/style), fetched uncompressed; gzip is zlib level 9. Inline `<script>` bytes (e.g. the Next.js RSC payload) are reported separately |

Each timing reports `median`, `min`, `max`, `n` (and `all`). Cold dev start starts with the tool cache removed
(`cleanDev`) but with `node_modules` installed (**install time is not measured**).

## Fairness rules

* `waitForQuiet` blocks each repetition until the 1-minute load average is <= `--max-load` (default 3);
  if it never gets there within `--max-wait`, the run goes ahead and a note is added to `loadWarnings`.
  Every run records `load1Start` / `load1End`. **Re-run if `loadWarnings` is not empty or any load1 > 3.**
* Only one app is benchmarked at a time; no other benchmark / build of yours may run in parallel.
* The machine, Node, OS, CPU and package versions are written to `system` and `install`
  (node_modules MiB, package count from the lockfile, file count).
* Headless system Chrome, one browser reused; every page load uses a *new context* (cold HTTP cache).
* Do not use `waitUntil: 'networkidle'` for Next.js pages: stale `?_rsc=` prefetches can stay pending
  and block it (see `results/nextjs16.md`). The harness only waits for `load`.

Raw tool logs go to `.logs/` (git-ignored).
