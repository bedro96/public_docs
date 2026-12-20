# checks: reproducible proofs of Vite 8.4 claims

Each script is standalone (`node a-on-demand-transform.mjs`) and prints `PASS`/`FAIL` lines plus a final
`<name>: N/N checks passed`. `bash run_all.sh` runs all eleven and writes `../results/checks.json` (pass/fail + captured
output) and `../results/checks.md`. Ports 5401 to 5412 (one per script).

Install: `npm ci` here (the `postinstall` also installs `fixture/`, the small app the scripts run against:
React 19.2.9, lodash-es 4.17.21, `.env` with `VITE_PUBLIC` and a `SECRET_KEY` canary). Vite is pinned to 8.4.4.

| Script | Claim proved | Key expected output |
|---|---|---|
| `a-on-demand-transform.mjs` | Dev server compiles a module only when it is requested | GET `/` transforms 0 source modules; `/src/main.ts` transforms only itself; `unused.ts` is never transformed (8 checks) |
| `b-url-shapes.mjs` | `/@vite/client`, `/@id/`, `/@fs/` and `/node_modules/.vite/deps/` shapes appear in served code | virtual id `\0virtual:demo` served as `/@id/__x00__virtual:demo`; outside-root file imported as `/@fs/<abs>` (7) |
| `c-prebundle.mjs` | Dependency pre-bundling writes `node_modules/.vite/deps` and rewrites bare imports | `react.js`, `lodash-es.js` (644 files into 1), `_metadata.json`; imports become `?v=<hash>`, `cache-control: immutable` (7) |
| `d-env-define.mjs` | Only `VITE_*` reach `import.meta.env`; `define` differs dev vs build | dev: `{BASE_URL,DEV,MODE,PROD,SSR,VITE_PUBLIC}`; build inlines `"1.2.3-demo"`, secret lookup becomes `void 0` (9) |
| `e-hmr.mjs` | HMR WebSocket frame sequence and `import.meta.hot.accept` boundaries | `connected`, then `update`/`js-update`; no accepter gives `full-reload`; HTML-linked CSS gives `css-update` (6) |
| `f-plugin-hooks.mjs` | Plugin hook order + virtual module | dev: config, configResolved, configureServer, buildStart, transformIndexHtml, transform, resolveId, load, handleHotUpdate; build has no server hooks (7) |
| `g-build-output.mjs` | Chunks, hashed names, preload, manifest | hashed entry/lazy/shared chunks, `__vite__mapDeps`, `.vite/manifest.json` with `dynamicImports` (14) |
| `h-chunking.mjs` | `manualChunks` vs the Rolldown option | real option: `build.rolldownOptions.output.codeSplitting.groups`; function `manualChunks` still works (type-level `@deprecated`); object form throws (6) |
| `i-fs-strict.mjs` | `server.fs.strict` | `/@fs/etc/passwd` returns 403; `strict:false` returns 200; `'extended'` fails earlier with `Denied ID` (9) |
| `j-environment-api.mjs` | Environment API | two runnable environments, `runner.import()`, per-environment `define` and module graph, `ssrLoadModule` warning via `future.removeSsrLoadModule` (10) |
| `k-target-minify.mjs` | Default target and minifier | `build.minify:'oxc'`; target resolves to `chrome111, edge111, firefox114, safari16.4, ios16.4`; SSR build not minified; Oxc lowers `?.` only at `es2015` (9) |

Gotcha found while writing (k): `resolveConfig(cfg, 'build')` without `'production', 'production'` sets
`process.env.NODE_ENV = 'development'` globally, so a later `build()` emits `react-jsx-dev-runtime`.
