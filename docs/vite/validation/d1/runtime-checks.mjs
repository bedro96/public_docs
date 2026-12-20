// d09/d10/d11 evidence for the Vite-side stacks (read-only against the other agents' build outputs):
//  1. vite-rr7 `react-router-serve` in production: does `.env` reach process.env? (GET /api/config -> secretConfigured)
//     with and without `node --env-file=.env`. The secret itself is never printed, only the boolean the app returns.
//  2. redirect status of the /admin guard (RR framework-mode middleware, hand-rolled SSR loader, SPA fallback).
//  3. Cache-Control of hashed assets and of data/HTML responses on each Vite-side server.
// Usage: node runtime-checks.mjs   (needs the projects built: vite-rr7/build, vite-ssr/dist, vite-spa/dist)
import { spawn } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

const here = import.meta.dirname
const ROOT = path.resolve(here, '..')
const OUT = path.join(here, 'results')
fs.mkdirSync(OUT, { recursive: true })
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const out = { generatedAt: new Date().toISOString(), node: process.version, checks: [] }
const note = (check, data) => { out.checks.push({ check, ...data }); console.log(check, JSON.stringify(data)) }

async function waitFor(url, ms = 20000) {
  const t0 = Date.now()
  while (Date.now() - t0 < ms) {
    try { await fetch(url, { redirect: 'manual' }); return Date.now() - t0 } catch { await sleep(250) }
  }
  throw new Error('server did not start: ' + url)
}

async function withServer({ cwd, cmd, args, env, port }, work) {
  const child = spawn(cmd, args, { cwd, env: { ...process.env, PORT: String(port), ...env }, stdio: 'ignore' })
  try {
    await waitFor(`http://localhost:${port}/`)
    return await work(`http://localhost:${port}`)
  } finally {
    const closed = new Promise((r) => child.once('exit', r))
    child.kill('SIGTERM')
    await Promise.race([closed, sleep(3000)])
  }
}

const hdr = (res, ...names) => Object.fromEntries(names.map((n) => [n, res.headers.get(n)]))
const manual = (url, cookie) => fetch(url, { redirect: 'manual', headers: cookie ? { cookie } : {} })

// 1+2+3 for vite-rr7 (react-router-serve, production build)
const rr7 = path.join(ROOT, 'vite-rr7')
const rrBin = path.join(rr7, 'node_modules/.bin/react-router-serve')
const asset = fs.readdirSync(path.join(rr7, 'build/client/assets')).find((f) => /^entry\.client-.*\.js$/.test(f))
for (const withEnvFile of [false, true]) {
  await withServer({ cwd: rr7, cmd: 'node', args: [...(withEnvFile ? ['--env-file=.env'] : []), rrBin, './build/server/index.js'], env: { NODE_ENV: 'production' }, port: 5492 }, async (base) => {
    const cfg = await (await fetch(`${base}/api/config`)).json()
    note(`vite-rr7 prod react-router-serve ${withEnvFile ? 'WITH node --env-file=.env' : 'plain (no env file)'}`, { secretConfigured: cfg.secretConfigured, mode: cfg.mode })
    if (withEnvFile) return
    const noCookie = await manual(`${base}/admin`)
    note('vite-rr7 /admin without cookie (route middleware)', { status: noCookie.status, location: noCookie.headers.get('location') })
    const withCookie = await manual(`${base}/admin`, 'bookshelf_session=demo')
    note('vite-rr7 /admin with cookie', { status: withCookie.status })
    note('vite-rr7 hashed asset', hdr(await fetch(`${base}/assets/${asset}`), 'cache-control', 'content-type'))
    note('vite-rr7 /api/books resource route', hdr(await fetch(`${base}/api/books`), 'cache-control', 'content-type'))
    note('vite-rr7 /books/1 document', hdr(await fetch(`${base}/books/1`), 'cache-control', 'content-type'))
  })
}

// vite-ssr production server.js (copies .env into process.env itself via loadEnv)
const ssr = path.join(ROOT, 'vite-ssr')
await withServer({ cwd: ssr, cmd: 'node', args: ['server.js'], env: { NODE_ENV: 'production' }, port: 5493 }, async (base) => {
  const cfg = await (await fetch(`${base}/api/config`)).json()
  note('vite-ssr prod node server.js (loadEnv -> process.env in server.js)', { secretConfigured: cfg.secretConfigured })
  const r = await manual(`${base}/admin`)
  note('vite-ssr /admin without cookie (route loader, throw redirect)', { status: r.status, location: r.headers.get('location') })
  const ssrAsset = fs.readdirSync(path.join(ssr, 'dist/client/assets')).find((f) => /^index-.*\.js$/.test(f))
  note('vite-ssr hashed asset (express.static default)', hdr(await fetch(`${base}/assets/${ssrAsset}`), 'cache-control'))
})

// vite-spa `vite preview` (static dist + Hono API started by a plugin hook)
const spa = path.join(ROOT, 'vite-spa')
await withServer({ cwd: spa, cmd: 'node', args: [path.join(spa, 'node_modules/vite/bin/vite.js'), 'preview', '--port', '5494', '--strictPort'], env: {}, port: 5494 }, async (base) => {
  const r = await manual(`${base}/admin`)
  note('vite-spa vite preview GET /admin (SPA fallback, no server guard)', { status: r.status, contentType: r.headers.get('content-type'), location: r.headers.get('location') })
  const cfg = await (await fetch(`${base}/api/config`)).json()
  note('vite-spa API (Hono started by plugin hook) reads secret', { secretConfigured: cfg.secretConfigured })
})

fs.writeFileSync(path.join(OUT, 'runtime-checks.json'), JSON.stringify(out, null, 2) + '\n')
console.log('wrote results/runtime-checks.json')
