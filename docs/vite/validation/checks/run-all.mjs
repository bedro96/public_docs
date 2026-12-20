// Runs every check script in its own process and writes ../results/checks.json (+ checks.md).
import { spawn } from 'node:child_process'
import { readdirSync, writeFileSync, mkdirSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { cpus } from 'node:os'

const here = dirname(fileURLToPath(import.meta.url))
const resultsDir = join(here, '..', 'results')
mkdirSync(resultsDir, { recursive: true })
const scripts = readdirSync(here).filter((f) => /^[a-k]-.*\.mjs$/.test(f)).sort()
const only = process.argv[2]

const runOne = (file) => new Promise((resolve) => {
  const t0 = Date.now()
  const child = spawn(process.execPath, [join(here, file)], { cwd: here, env: { ...process.env, NO_COLOR: '1' } })
  let out = ''
  child.stdout.on('data', (d) => (out += d))
  child.stderr.on('data', (d) => (out += d))
  const timer = setTimeout(() => child.kill('SIGKILL'), 120_000)
  child.on('close', (code) => {
    clearTimeout(timer)
    const checks = [...out.matchAll(/^ {2}(PASS|FAIL) (.*)$/gm)].map((m) => ({ pass: m[1] === 'PASS', name: m[2] }))
    resolve({
      id: file.replace(/\.mjs$/, ''),
      title: /^CHECK [^:]+: (.*)$/m.exec(out)?.[1] ?? '',
      pass: code === 0,
      exitCode: code,
      durationMs: Date.now() - t0,
      passed: checks.filter((c) => c.pass).length,
      failed: checks.filter((c) => !c.pass).length,
      output: out,
    })
  })
})

const results = []
for (const file of scripts) {
  if (only && !file.startsWith(only)) continue
  process.stdout.write(`== ${file} ... `)
  const res = await runOne(file)
  results.push(res)
  console.log(`${res.pass ? 'PASS' : 'FAIL'} (${res.passed} ok / ${res.failed} failed, ${res.durationMs} ms)`)
  if (!res.pass) console.log(res.output)
}

const vitePkg = JSON.parse((await import('node:fs')).readFileSync(join(here, 'node_modules/vite/package.json'), 'utf8'))
const summary = {
  generatedAt: new Date().toISOString(),
  node: process.version,
  vite: vitePkg.version,
  cpus: cpus().length,
  total: results.length,
  passed: results.filter((r) => r.pass).length,
  checks: results,
}
writeFileSync(join(resultsDir, 'checks.json'), JSON.stringify(summary, null, 2) + '\n')
const md = [
  `# Vite ${vitePkg.version} claim checks`, '',
  `Node ${process.version}, ${cpus().length} CPUs, generated ${summary.generatedAt}.`, '',
  '| check | title | result | assertions | ms |', '|---|---|---|---|---|',
  ...results.map((r) => `| ${r.id} | ${r.title} | ${r.pass ? 'PASS' : 'FAIL'} | ${r.passed}/${r.passed + r.failed} | ${r.durationMs} |`), '',
  ...results.flatMap((r) => [`## ${r.id}`, '', '```text', r.output.trim(), '```', '']),
].join('\n')
writeFileSync(join(resultsDir, 'checks.md'), md)
console.log(`\n${summary.passed}/${summary.total} checks passed -> results/checks.json, results/checks.md`)
process.exit(summary.passed === summary.total ? 0 : 1)
