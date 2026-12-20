// Probe 3 - d14: CSS Modules + Tailwind CSS v4 through Vite's single CSS pipeline.
// EXPECTED: (1) `*.module.css` gives hashed class names, import returns the map, unused classes are NOT
// tree-shaken from the CSS file; (2) Tailwind v4 needs only `@tailwindcss/vite` + `@import 'tailwindcss'` (no
// postcss config, no tailwind.config.js) and emits only the utilities found in index.html; (3) both land in
// ONE hashed css asset. All numbers are from a 2-file fixture - they show the mechanism, not a benchmark.
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import { build } from 'vite'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, 'fixture-css')
const outDir = join(here, '.work', 'dist-css')
rmSync(outDir, { recursive: true, force: true })

await build({ root, configFile: false, logLevel: 'silent', plugins: [tailwindcss()], build: { outDir, emptyOutDir: true } })

const assets = readdirSync(join(outDir, 'assets'))
const cssFiles = assets.filter((f) => f.endsWith('.css'))
const css = cssFiles.map((f) => readFileSync(join(outDir, 'assets', f), 'utf8')).join('\n')
const js = readFileSync(join(outDir, 'assets', assets.find((f) => f.endsWith('.js'))), 'utf8')
const moduleClass = css.match(/\._card_[A-Za-z0-9_]+/)?.[0] ?? null
const out = {
  cssFiles,
  cssBytes: cssFiles.reduce((n, f) => n + statSync(join(outDir, 'assets', f)).size, 0),
  hashedModuleClass: moduleClass,
  unusedModuleClassKept: /\._unused_/.test(css),
  tailwindUtilitiesPresent: ['.p-4', '.text-2xl', '.font-bold', '.text-indigo-600'].map((c) => [c, css.includes(c)]),
  tailwindUnusedUtilityAbsent: !css.includes('.text-red-500'),
  jsMapsModuleClass: moduleClass ? js.includes(moduleClass.slice(1)) : false,
  configFilesNeeded: 'none (no postcss.config / tailwind.config)',
}
console.log(JSON.stringify(out, null, 2))
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'css.json'), JSON.stringify(out, null, 2) + '\n')
rmSync(outDir, { recursive: true, force: true })
