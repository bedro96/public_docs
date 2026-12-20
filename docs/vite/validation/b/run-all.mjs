// Runs every capture in order; each script writes validation/b/results/<name>.txt
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import { here } from './lib.mjs'

const scripts = fs.readdirSync(here).filter((f) => /^\d\d-.*\.mjs$/.test(f)).sort()
for (const s of scripts) {
  const t = performance.now()
  const r = spawnSync(process.execPath, [s], { cwd: here, encoding: 'utf8' })
  console.log(`${r.status === 0 ? 'ok  ' : 'FAIL'} ${s} (${Math.round(performance.now() - t)} ms)`)
  if (r.status !== 0) console.log((r.stderr || '').split('\n').slice(0, 6).join('\n'))
}
