# validation/f: Next.js 16 → Vite (React Router v8) migration lab

Evidence for deck section **f (마이그레이션·선택)**. The "before" app is `../nextjs16-app` (Bookshelf, read-only);
the "after" app is `rr-lab/`, the same Bookshelf rewritten on React Router 8.5.5 (framework mode, `ssr: true`) + Vite 8.4.4.

## Reproduce

```bash
cd validation/f
npm ci                      # exact pins in package.json / package-lock.json
node inventory.mjs          # next/* usage of the Next app          -> results/inventory.json
node codemod.mjs            # regex codemod: AUTO 9 / MANUAL 12     -> results/codemod.json
node verify.mjs             # build + tsc + HTTP + Chrome checks    -> results/verify.json (37/37)
node pitfalls/run.mjs       # six pitfalls, one change per case     -> results/pitfalls.json
node security_check.mjs     # GHSA / CISA KEV / Next advisories     -> results/security.json (needs `gh` auth + network)
```

Requirements: Node >= 22 (run with 24.x), Google Chrome at `/usr/bin/google-chrome`, Python with Playwright
(`PYTHON=/home/azureuser/.venvs/hanja-app/bin/python`, see `../tools/lib.mjs`). Timings were taken on a shared 2-core VM
and are single runs: do not generalize them.

## What is verified

| Area | Result |
|---|---|
| `inventory.mjs` | 19 source files, 8 route files, 17 `next/*` imports, 3 `use client`, 1 `use server`, 2 `use cache`, 3 env names |
| `codemod.mjs` | rules R1–R5; AUTO 9 files, MANUAL 12 files (layout, pages, actions, route handler, proxy, cache components, form) |
| `verify.mjs` (37/37) | build + typecheck; env inlining (`VITE_` only; `APP_SECRET` absent from both bundles); chunk splitting; CSS Modules; SSR HTML; `meta()`; **404 for unknown book (Next sample: 200)**; no-JS form POST; **302** guard redirect (Next proxy sample: 307); resource route + 405; Cache-Control; `<img>` URL; hooks lab in Chrome; action + automatic loader revalidation; HttpOnly login cookie |
| env finding | server `process.env.APP_SECRET`: `react-router-serve` without env file = **false**, with `node --env-file` = true, `react-router dev` = **true** (dev loads `.env`, prod does not) |
| `pitfalls/run.mjs` | P1 top-level `window` crashes the SSR server at start; P2/P2b env + `.server` boundary; P3 CSS order flips with import order; P4 `@/` alias: Vite 8.4.4 reads tsconfig `paths` without an option but fails when no tsconfig is in the build context; P5 dev≠prod env; P6 `__dirname` in an ESM server bundle (`require('node:crypto')` is shimmed by the bundler and works) |
| `security_check.mjs` | GHSA-p4f5-76q4-ffq7 = CVE-2026-140097 (Vite dev server RCE, only when exposed with `--host`; patched 8.3.7/8.2.5/8.1.7/7.3.8/6.4.6); CISA KEV added 2026-12-11; Next.js 2026 advisory counts and the 2026-12-15 security release (fixed in 16.5.2 / 15.5.31) |

## Not verified ([미검증])

Large-app (hundreds of routes) migration time/performance; `use cache` equivalent behavior under load; deployment to
Vercel/Netlify/Cloudflare with React Router or TanStack Start; vinext on a real app; `next/font`, `generateStaticParams`
(`prerender()`) and ISR regeneration (only the `Cache-Control` header is verified).

## Layout

- `rr-lab/` hand-completed React Router app (codemod output + manual routes); `build/`, `.react-router/` are git-ignored.
- `results/` JSON evidence cited by `deck/refs/f.json`.
- `pitfalls/.work/` is created and removed by `pitfalls/run.mjs`.
