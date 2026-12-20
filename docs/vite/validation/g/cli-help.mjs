// Section g (cheat-sheet) evidence: records `--help` of the INSTALLED vite and next, then asserts that every flag
// shown on slide g01 exists (and that the flags we say do NOT exist, do not).
// Usage: node cli-help.mjs      -> writes out/cli-help.txt, exit 1 on any FAIL
import { spawnSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'

const here = fileURLToPath(new URL('.', import.meta.url))
const vite = join(here, '..', 'checks', 'node_modules', 'vite', 'bin', 'vite.js')
const next = join(here, '..', 'nextjs16-app', 'node_modules', 'next', 'dist', 'bin', 'next')
const help = (bin, args) => {
  const r = spawnSync(process.execPath, [bin, ...args, '--help'], { encoding: 'utf8', env: { ...process.env, NEXT_TELEMETRY_DISABLED: '1', NO_COLOR: '1' } })
  return `$ ${args.join(' ') || '(root)'} --help\n${r.stdout}${r.stderr}`
}

const H = {
  vite: help(vite, []),
  'vite build': help(vite, ['build']),
  'vite preview': help(vite, ['preview']),
  'next': help(next, []),
  'next dev': help(next, ['dev']),
  'next build': help(next, ['build']),
  'next start': help(next, ['start']),
  'next typegen': help(next, ['typegen']),
}
mkdirSync(join(here, 'out'), { recursive: true })
writeFileSync(join(here, 'out', 'cli-help.txt'), Object.entries(H).map(([k, v]) => `===== ${k} =====\n${v}`).join('\n'))

const has = (k, s) => H[k].includes(s)
const checks = [
  ['vite dev: --host --port --strictPort --open --force --mode --base --debug', ['--host', '--port', '--strictPort', '--open', '--force', '--mode', '--base', '--debug'].every((f) => has('vite', f))],
  ['vite dev: --experimentalBundle', has('vite', '--experimentalBundle')],
  ['vite build: --outDir --sourcemap --minify --manifest --ssr --watch --app', ['--outDir', '--sourcemap', '--minify', '--manifest', '--ssr', '--watch', '--app'].every((f) => has('vite build', f))],
  ['vite preview: --host --port --outDir', ['--host', '--port', '--outDir'].every((f) => has('vite preview', f))],
  ['next: commands build dev start typegen analyze, no lint', ['build', 'dev', 'start', 'typegen', 'analyze'].every((c) => new RegExp(`\\n\\s+${c}[ \\n]`).test(H.next)) && !/\n\s+lint[ \n]/.test(H.next)],
  ['next dev: --webpack --turbopack --port --hostname --experimental-https', ['--webpack', '--turbopack', '--port', '--hostname', '--experimental-https'].every((f) => has('next dev', f))],
  ['next dev has no --mode/--base/--force', !['--mode', '--base', '--force'].some((f) => has('next dev', f))],
  ['next build: --webpack --turbopack --analyze --debug', ['--webpack', '--turbopack', '--analyze', '--debug'].every((f) => has('next build', f))],
  ['next start: --port --hostname', ['--port', '--hostname'].every((f) => has('next start', f))],
  ['next typegen: --webpack', has('next typegen', '--webpack')],
]
let bad = 0
for (const [name, ok] of checks) {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`)
  if (!ok) bad++
}
process.exit(bad ? 1 : 0)
