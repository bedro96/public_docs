// Probe 5 - d20/d22: entry JS bytes of the existing vite-spa build (dist/index.html -> script/modulepreload JS), gzip = zlib level 9
// (same rule as validation/bench/bench.mjs). Read-only: does not rebuild anything.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { gzipSync } from 'node:zlib'

const here = dirname(fileURLToPath(import.meta.url))
const dist = join(here, '..', 'vite-spa', 'dist')
const html = readFileSync(join(dist, 'index.html'), 'utf8')
const refs = [...html.matchAll(/(?:src|href)="(\/assets\/[^"]+\.js)"/g)].map((m) => m[1])
const files = [...new Set(refs)].map((r) => {
  const buf = readFileSync(join(dist, r))
  return { file: r, raw: buf.length, gzip: gzipSync(buf, { level: 9 }).length }
})
const result = {
  app: 'vite-spa',
  files,
  rawTotal: files.reduce((a, f) => a + f.raw, 0),
  gzipTotal: files.reduce((a, f) => a + f.gzip, 0),
}
console.log(JSON.stringify(result, null, 2))
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'size.json'), JSON.stringify(result, null, 2) + '\n')
