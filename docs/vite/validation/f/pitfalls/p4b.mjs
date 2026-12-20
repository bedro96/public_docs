// P4b (slide f06): the same "@/*" alias check, but on the React Router lab (framework mode) instead of a plain Vite project.
// Three builds of a rr-lab copy: (a) as is, (b) resolve.tsconfigPaths removed (tsconfig kept), (c) tsconfig.json removed (option kept).
// Usage: node pitfalls/p4b.mjs   -> results/pitfalls-p4b.json
import { cpSync, rmSync, readFileSync, writeFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { run } from '../../tools/lib.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, '..')
const bin = join(root, 'node_modules', '.bin', 'react-router')
const results = []

function variant(name, mutate) {
  const dir = join(here, '.work', `p4b-${name}`)
  rmSync(dir, { recursive: true, force: true })
  cpSync(join(root, 'rr-lab'), dir, { recursive: true, filter: (s) => !/[\\/](build|\.react-router|node_modules)([\\/]|$)/.test(s) })
  mutate(dir)
  const r = run(bin, ['build'], { cwd: dir })
  const lines = r.out.split('\n').map((l) => l.trim()).filter((l) => /resolve|@\/|error/i.test(l))
  const msg = lines.slice(0, 3).join(' | ').slice(0, 300) || '(no error line)'
  results.push({ variant: name, buildExit: r.code, firstErrorLine: r.code === 0 ? null : msg })
  console.log(`${name}: build exit ${r.code}${r.code === 0 ? '' : ' | ' + msg}`)
  rmSync(dir, { recursive: true, force: true })
}

variant('a-as-is', () => {})
variant('b-no-tsconfigPaths-option', (dir) => {
  const f = join(dir, 'vite.config.ts')
  writeFileSync(f, readFileSync(f, 'utf8').replace(/\n\s*resolve: \{ tsconfigPaths: true \},/, ''))
})
variant('c-no-tsconfig-json', (dir) => rmSync(join(dir, 'tsconfig.json')))

writeFileSync(join(root, 'results', 'pitfalls-p4b.json'), JSON.stringify({ date: new Date().toISOString(), node: process.version, results }, null, 2) + '\n')
