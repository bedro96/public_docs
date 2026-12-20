// Section g (cheat-sheet) evidence: .env precedence in Vite (loadEnv) vs Next.js (@next/env loadEnvConfig).
// Same file set for both tools. Reads the INSTALLED packages of ../checks (vite) and ../nextjs16-app (@next/env).
// Usage: node env-order.mjs      -> prints a table and writes out/env-order.json
import { spawnSync } from 'node:child_process'
import { createRequire } from 'node:module'
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { join } from 'node:path'

const here = fileURLToPath(new URL('.', import.meta.url))
const fixture = join(here, '.env-fixture')
const outDir = join(here, 'out')
const viteEntry = join(here, '..', 'checks', 'node_modules', 'vite', 'dist', 'node', 'index.js')
const nextEnvEntry = join(here, '..', 'nextjs16-app', 'node_modules', '@next', 'env', 'dist', 'index.js')
const KEYS = ['VITE_A', 'VITE_B', 'VITE_C', 'VITE_D', 'VITE_E', 'PLAIN_X']

const FILES = {
  '.env': 'VITE_A=env\nVITE_B=env\nVITE_C=env\nVITE_D=env\nVITE_E=env\nPLAIN_X=env\n',
  '.env.local': 'VITE_B=local\nVITE_C=local\nVITE_D=local\n',
  '.env.development': 'VITE_C=development\nVITE_D=development\n',
  '.env.development.local': 'VITE_D=development.local\n',
  '.env.production': 'VITE_C=production\n',
  '.env.test': 'VITE_C=test\n',
}

const pick = (obj) => Object.fromEntries(KEYS.map((k) => [k, obj[k] ?? '(unset)']))

function nextCase(dev, nodeEnv) {
  // @next/env caches and mutates process.env, so each case runs in a fresh process.
  const code = `const { loadEnvConfig } = require(${JSON.stringify(nextEnvEntry)});
loadEnvConfig(${JSON.stringify(fixture)}, ${dev}, { info() {}, error: console.error })
console.log(JSON.stringify(process.env))`
  const env = { ...process.env, VITE_E: 'shell' }
  if (nodeEnv) env.NODE_ENV = nodeEnv
  else delete env.NODE_ENV
  const r = spawnSync(process.execPath, ['-e', code], { env, encoding: 'utf8' })
  if (r.status !== 0) throw new Error(r.stderr)
  return pick(JSON.parse(r.stdout.trim().split('\n').pop()))
}

rmSync(fixture, { recursive: true, force: true })
mkdirSync(fixture, { recursive: true })
for (const [name, body] of Object.entries(FILES)) writeFileSync(join(fixture, name), body)
mkdirSync(outDir, { recursive: true })

const { loadEnv } = await import(pathToFileURL(viteEntry).href)
process.env.VITE_E = 'shell' // an existing process env var must beat every .env file
const vite = {}
for (const mode of ['development', 'production', 'test']) vite[mode] = pick(loadEnv(mode, fixture, ['VITE_', 'PLAIN_']))
const viteDefaultPrefix = loadEnv('development', fixture) // default envPrefix 'VITE_'
delete process.env.VITE_E

const next = {
  'next dev (development)': nextCase(true, undefined),
  'next build/start (production)': nextCase(false, undefined),
  'NODE_ENV=test': nextCase(false, 'test'),
}

const result = { vite, next, keys: KEYS, files: FILES }
writeFileSync(join(outDir, 'env-order.json'), JSON.stringify(result, null, 2))
console.log('Vite loadEnv(mode, dir, ["VITE_","PLAIN_"])')
console.table(vite)
console.log('Next.js loadEnvConfig(dir, dev)')
console.table(next)

// Expectations from the docs/source reading. Priority high -> low:
//   Vite: .env.[mode].local > .env.[mode] > .env.local > .env   (later file wins)
//   Next: .env.[env].local > .env.local > .env.[env] > .env     (first file wins; .env.local skipped for test)
// A variable already present in the shell wins in both.
const checks = [
  ['vite development: VITE_D from .env.development.local', vite.development.VITE_D === 'development.local'],
  ['vite development: VITE_C from .env.development (beats .env.local)', vite.development.VITE_C === 'development'],
  ['vite development: VITE_B from .env.local', vite.development.VITE_B === 'local'],
  ['vite test: .env.local is still loaded (VITE_B=local)', vite.test.VITE_B === 'local'],
  ['vite: shell VITE_E wins over .env', vite.development.VITE_E === 'shell'],
  ['vite: PLAIN_X is exposed only because "PLAIN_" was passed as a prefix', vite.development.PLAIN_X === 'env' && viteDefaultPrefix.PLAIN_X === undefined],
  ['next dev: VITE_D from .env.development.local', next['next dev (development)'].VITE_D === 'development.local'],
  ['next dev: .env.local beats .env.development (VITE_C=local) - the reverse of Vite', next['next dev (development)'].VITE_C === 'local'],
  ['next build/start: .env.local beats .env.production (VITE_C=local)', next['next build/start (production)'].VITE_C === 'local'],
  ['next test: .env.test is used (VITE_C=test)', next['NODE_ENV=test'].VITE_C === 'test'],
  ['next build/start: VITE_D from .env.local (no .env.production.local)', next['next build/start (production)'].VITE_D === 'local'],
  ['next test: .env.local skipped (VITE_B=env)', next['NODE_ENV=test'].VITE_B === 'env'],
  ['next: shell VITE_E wins over .env', next['next dev (development)'].VITE_E === 'shell'],
]
let bad = 0
for (const [name, ok] of checks) {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`)
  if (!ok) bad++
}
rmSync(fixture, { recursive: true, force: true })
process.exit(bad ? 1 : 0)
