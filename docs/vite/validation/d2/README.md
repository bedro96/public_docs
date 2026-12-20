# validation/d2 — probes behind deck section d2 (slides d12–d23)

Small, repeatable probes that turn the "Next.js 16 vs Vite" claims on slides d12–d22 from `[문서]` into `[실측]`.
Results are written to `results/*.json`. Nothing here modifies the apps in `validation/` except `bench-self` (legacy, see below), which edits and restores one source file per HMR sample exactly like `validation/bench`.

```bash
cd validation/d2
npm ci                       # vite 8.4.4, tailwindcss + @tailwindcss/vite, vite-imagetools, @fontsource-variable/inter (+ sharp via imagetools)
node probe-config.mjs        # d12: resolved Vite defaults (base, outDir, assetsInlineLimit, minify, target, port, tsconfigPaths)
node probe-alias.mjs         # d13: '@/lib/greet' with tsconfig paths only / resolve.tsconfigPaths / resolve.alias, in build AND dev
node probe-css.mjs           # d14: CSS Modules hashing + Tailwind v4 via @tailwindcss/vite (no postcss/tailwind config files)
node probe-assets.mjs        # d15: asset inlining, hashed names, vite-imagetools ?w=300&format=webp, @fontsource woff2 emit
node probe-size.mjs          # d20/d22: entry JS raw/gzip (zlib 9) of the existing vite-spa build
```

| probe | what it shows (Vite 8.4.4, Node 24.22.3) |
|---|---|
| config | `base '/'`, `outDir 'dist'`, `assetsInlineLimit 4096`, `minify 'oxc'`, `cssCodeSplit true`, `manifest false`, dev port 5173, `resolve.tsconfigPaths false` |
| alias | A (tsconfig paths only): `vite build` **succeeds**, dev transform **fails** ("Failed to resolve import"). B (`resolve.tsconfigPaths: true`) and C (`resolve.alias`): both succeed |
| css | CSS Modules class hashed (`_card_<hash>_1`); Tailwind utilities used are generated, unused ones absent; no `postcss.config` / `tailwind.config` needed |
| assets | 201 B PNG inlined as data URI, 814,193 B PNG emitted with hash, imagetools webp (w=300) 12,064 B, `@fontsource-variable/inter` → 7 hashed woff2 |
| size | vite-spa entry JS 326,801 B raw / 101,221 B gzip |

## bench-self (legacy, size fallback only)

`bench-self/` ran the **same** `validation/bench/bench.mjs` (symlinked) for the three Vite apps with its own `apps.json`
(ports 3211–3213) and wrote `results/bench-<app>.json` here, back when the validation benchmark files were not yet
available. These files are **not a timing source for the deck**: they were taken with `--max-load=999` on a shared
2-vCPU machine (load1 ≈ 13–20), so their times are contaminated. The deck (slides d19, d20, d22, d23) reads only
`validation/results/bench-summary.json`; `summarize.mjs` falls back to the **bytes** in `d2/results/bench-<app>.json`
(deterministic, load-independent) when `validation/results/bench-<app>.json` has no `size`.

How the deck gets its numbers:

```bash
node validation/bench/summarize.mjs                      # defaults: --max-load=4 --min-runs=3 (also: --results= --out= --quiet)
cd deck && node build.js --only d2                       # d2.js re-runs summarize.mjs itself if any bench-*.json is newer
```

A repetition counts only if it has no `error` and its start `load1` ≤ the gate; a metric needs ≥ `--min-runs` valid
repetitions, otherwise the deck prints `미측정`. Do not generalize: small app, one machine.
