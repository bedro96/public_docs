// Shared helpers for verify.mjs scripts (zero dependencies, Node >= 22).
import { spawn, spawnSync } from 'node:child_process'
import { readdirSync, readFileSync, statSync, writeFileSync, mkdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

export const toolsDir = dirname(fileURLToPath(import.meta.url))
export const PYTHON = process.env.PYTHON ?? '/home/azureuser/.venvs/hanja-app/bin/python'

export function makeReporter(app) {
  const results = []
  const report = (name, pass, detail = '') => {
    results.push({ check: name, pass: Boolean(pass), detail: String(detail) })
    console.log(`${pass ? 'PASS' : 'FAIL'} ${name}${detail ? ` (${detail})` : ''}`)
  }
  const finish = (extra = {}) => {
    const failed = results.filter((r) => !r.pass).length
    const out = {
      app,
      date: new Date().toISOString(),
      node: process.version,
      total: results.length,
      failed,
      results,
      ...extra,
    }
    const dir = join(process.cwd(), '..', 'results')
    mkdirSync(dir, { recursive: true })
    writeFileSync(join(dir, `${app}.json`), JSON.stringify(out, null, 2) + '\n')
    console.log(`\n${app}: ${results.length - failed}/${results.length} checks passed`)
    process.exitCode = failed ? 1 : 0
    return out
  }
  return { report, finish, results }
}

export function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { encoding: 'utf8', ...opts })
  return { code: r.status, out: (r.stdout ?? '') + (r.stderr ?? '') }
}

// Starts a long-running server, resolves once `readyRe` appears in its output.
export function start(cmd, args, { readyRe, timeoutMs = 60000, env = {}, cwd = process.cwd() } = {}) {
  const child = spawn(cmd, args, { cwd, env: { ...process.env, ...env }, detached: true })
  let log = ''
  const ready = new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error(`timeout waiting for ${readyRe}\n${log}`)), timeoutMs)
    const onData = (d) => {
      log += d.toString()
      if (readyRe.test(log)) {
        clearTimeout(t)
        resolve()
      }
    }
    child.stdout.on('data', onData)
    child.stderr.on('data', onData)
    child.on('exit', (code) => {
      clearTimeout(t)
      reject(new Error(`exited early (${code})\n${log}`))
    })
  })
  const stop = () => {
    try { process.kill(-child.pid, 'SIGTERM') } catch {}
  }
  return { child, ready, stop, getLog: () => log }
}

export async function get(url, init) {
  const res = await fetch(url, { redirect: 'manual', ...init })
  const body = await res.text()
  return { status: res.status, headers: res.headers, body }
}

export function walk(dir) {
  const files = []
  for (const name of readdirSync(dir)) {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) files.push(...walk(p))
    else files.push(p)
  }
  return files
}

export function grepDir(dir, needle) {
  return walk(dir).filter((f) => {
    try { return readFileSync(f, 'utf8').includes(needle) } catch { return false }
  })
}

export function browserE2E(baseUrl) {
  const r = run(PYTHON, [join(toolsDir, 'e2e.py'), baseUrl])
  const json = r.out.split('\n').find((l) => l.startsWith('E2E_JSON '))
  const parsed = json ? JSON.parse(json.slice(9)) : null
  return { ...r, parsed }
}
