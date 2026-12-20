// Section c traps: reproduces on a COPY of validation/nextjs16-app (.work/app) the build/runtime pitfalls the deck lists.
//   T0 `next build --webpack`          (the opt-out from Turbopack)
//   T1 stale .next/dev/types           (route created in dev, deleted, then `next build` fails the type check)
//   T2 output: 'standalone'            (static assets are not copied into .next/standalone)
//   T3 output: 'export'                (fails with Cache Components + a route handler)
//   T4 private env read in a Client Component that is SSR'd (value shows up in the prerendered HTML)
// Usage: node probe.mjs first (creates .work/app), then node traps.mjs [--only=webpack,stale,standalone,export,leak]
// (an --only run merges into the existing results/c-traps.json). Logs -> results/c-trap-*.log, summary -> results/c-traps.json
// The APP_SECRET value is never printed; only booleans/lengths are recorded.
import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const APP = path.join(here, '.work', 'app')
const RES = path.join(here, 'results')
const NEXT = path.join(APP, 'node_modules/.bin/next')
const ENV = { ...process.env, NEXT_TELEMETRY_DISABLED: '1', FORCE_COLOR: '0' }
const CONFIG = path.join(APP, 'next.config.ts')
const ORIGINAL_CONFIG = fs.readFileSync(CONFIG, 'utf8')
const only = process.argv.find((a) => a.startsWith('--only='))?.slice(7).split(',')
const want = (k) => !only || only.includes(k)
const SUMMARY_FILE = path.join(RES, 'c-traps.json')
const summary = only && fs.existsSync(SUMMARY_FILE) ? JSON.parse(fs.readFileSync(SUMMARY_FILE, 'utf8')) : {}
const strip = (t) => t.replace(/\x1b\[[0-9;]*m/g, '')
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const rm = (p) => fs.rmSync(path.join(APP, p), { recursive: true, force: true })
const write = (p, t) => { fs.mkdirSync(path.dirname(path.join(APP, p)), { recursive: true }); fs.writeFileSync(path.join(APP, p), t) }
const log = (name, text) => fs.writeFileSync(path.join(RES, `c-trap-${name}.log`), text)
const lines = (s, re) => s.split('\n').filter((l) => re.test(l)).map((l) => l.trim()).slice(0, 8)
function build(args = []) {
  const t0 = Date.now()
  const r = spawnSync(NEXT, ['build', ...args], { cwd: APP, encoding: 'utf8', env: ENV })
  return { status: r.status, ms: Date.now() - t0, out: r.stdout + r.stderr }
}
function config(extra) {
  fs.writeFileSync(CONFIG, ORIGINAL_CONFIG.replace('cacheComponents: true,', `cacheComponents: true,\n  ${extra},`))
}
async function waitHttp(url, tries = 300) {
  for (let i = 0; i < tries; i++) {
    try { await fetch(url); return true } catch { await sleep(500) }
  }
  return false
}
async function dev(port, work) {
  const srv = spawn(NEXT, ['dev', '-p', String(port)], { cwd: APP, env: ENV })
  let ready = false
  srv.stdout.on('data', (d) => { if (String(d).includes('Ready')) ready = true })
  for (let i = 0; i < 150 && !ready; i++) await sleep(200)
  try { await work(`http://127.0.0.1:${port}`) } finally { srv.kill(); await sleep(1500) }
}

try {
  // T0
  if (want('webpack')) {
    rm('.next')
    const t0 = build(['--webpack'])
    log('webpack', t0.out)
    summary.webpack = { exit: t0.status, wallMs: t0.ms, header: strip(t0.out.split('\n')[0]), routeLines: lines(t0.out, /^[┌├└│] /).length }
  }

  // T1
  if (want('stale')) {
    rm('.next')
    await dev(3182, async (base) => {
      await fetch(`${base}/`)
      write('app/err1/page.tsx', 'export default function Err1() { return <p>temporary route</p> }\n')
      await fetch(`${base}/err1`)
      await sleep(1500)
      rm('app/err1')
    })
    const stale = fs.existsSync(path.join(APP, '.next/dev/types/validator.ts')) && /err1/.test(fs.readFileSync(path.join(APP, '.next/dev/types/validator.ts'), 'utf8'))
    const t1 = build()
    log('stale-types', t1.out)
    rm('.next/dev')
    const t1b = build()
    log('stale-types-after-rm-dev', t1b.out)
    summary.staleTypes = { devTypesMentionErr1: stale, buildExit: t1.status, errorLines: lines(t1.out, /Failed to type check|Cannot find module|err1/), afterRmDevExit: t1b.status }
  }

  // T2 (--reuse-standalone skips the ~6 min rebuild when .next/standalone from a previous run is still there)
  if (want('standalone')) {
    const sa = path.join(APP, '.next/standalone')
    const reuse = process.argv.includes('--reuse-standalone') && fs.existsSync(path.join(sa, 'server.js'))
    let t2 = { status: summary.standalone?.exit ?? 0, ms: summary.standalone?.wallMs ?? null }
    if (!reuse) {
      config("output: 'standalone'")
      rm('.next')
      t2 = build()
      log('standalone', t2.out)
    } else rm('.next/standalone/.next/static')
    const chunk = fs.existsSync(path.join(APP, '.next/static/chunks')) ? fs.readdirSync(path.join(APP, '.next/static/chunks')).find((f) => f.endsWith('.js')) : null
    const standalone = { exit: t2.status, wallMs: t2.ms, topLevel: fs.existsSync(sa) ? fs.readdirSync(sa).sort() : null, hasDotNextStatic: fs.existsSync(path.join(sa, '.next/static')), hasServerJs: fs.existsSync(path.join(sa, 'server.js')) }
    if (standalone.hasServerJs && chunk) {
      const url = `http://127.0.0.1:3183/_next/static/chunks/${chunk}`
      const serve = async (work) => {
        const srv = spawn('node', ['server.js'], { cwd: sa, env: { ...ENV, PORT: '3183', HOSTNAME: '127.0.0.1' } })
        let err = ''
        srv.stderr.on('data', (d) => { err += d })
        const exited = new Promise((r) => srv.on('exit', r))
        try {
          if (!(await waitHttp('http://127.0.0.1:3183/'))) throw new Error(`standalone server did not start: ${err.slice(0, 300)}`)
          return await work()
        } finally { srv.kill(); await Promise.race([exited, sleep(5000)]); await sleep(500) }
      }
      standalone.chunkBeforeCopy = await serve(async () => (await fetch(url)).status)
      standalone.pageBeforeCopy = await serve(async () => (await fetch('http://127.0.0.1:3183/about')).status)
      fs.cpSync(path.join(APP, '.next/static'), path.join(sa, '.next/static'), { recursive: true })
      // restart after the copy: separates "static dir is missing" from "server must be restarted"
      standalone.chunkAfterCopyRestart = await serve(async () => (await fetch(url)).status)
    }
    summary.standalone = standalone
  }

  // T3
  if (want('export')) {
    config("output: 'export'")
    rm('.next')
    const t3 = build()
    log('export', t3.out)
    summary.export = { exit: t3.status, wallMs: t3.ms, errorLines: lines(t3.out, /Error|force-static|output: export|Failed/) }
  }

  // T4
  if (want('leak')) {
    fs.writeFileSync(CONFIG, ORIGINAL_CONFIG)
    const secret = /^APP_SECRET=(.+)$/m.exec(fs.readFileSync(path.join(APP, '.env.local'), 'utf8'))?.[1]?.trim()
    write('components/LeakProbe.tsx', "'use client'\n\nexport function LeakProbe() {\n  return <p>probe={process.env.APP_SECRET}</p>\n}\n")
    write('app/leak/page.tsx', "import { LeakProbe } from '@/components/LeakProbe'\n\nexport default function Leak() {\n  return <LeakProbe />\n}\n")
    rm('.next')
    const t4 = build()
    log('env-leak', t4.out)
    const html = fs.existsSync(path.join(APP, '.next/server/app/leak.html')) ? fs.readFileSync(path.join(APP, '.next/server/app/leak.html'), 'utf8') : ''
    const staticDir = path.join(APP, '.next/static')
    const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]))
    const inStatic = fs.existsSync(staticDir) ? walk(staticDir).filter((f) => secret && fs.readFileSync(f, 'utf8').includes(secret)).length : null
    summary.envLeak = { exit: t4.status, secretLength: secret?.length ?? null, secretInPrerenderedHtml: Boolean(secret && html.includes(secret)), staticFilesContainingSecret: inStatic, routeLeakSymbol: lines(t4.out, /\/leak/)[0] }
  }

} finally {
  fs.writeFileSync(CONFIG, ORIGINAL_CONFIG)
  rm('app/leak'); rm('app/err1'); rm('components/LeakProbe.tsx')
  fs.writeFileSync(path.join(RES, 'c-traps.json'), JSON.stringify(summary, null, 2))
  console.log(JSON.stringify(summary, null, 2))
}
