// Section c probe: builds a COPY of validation/nextjs16-app (Next.js 16.4.6) in .work/app, starts `next start`
// on port 3181 and records what the deck says about build output, RSC/Flight, proxy.ts, Server Actions and caching.
// Usage: node probe.mjs        (needs ../nextjs16-app/node_modules; writes results/c-probe.{json,txt}, results/c-build.log)
import { spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const SRC = path.join(here, '..', 'nextjs16-app')
const APP = path.join(here, '.work', 'app')
const RES = path.join(here, 'results')
const PORT = 3181
const BASE = `http://127.0.0.1:${PORT}`
fs.mkdirSync(RES, { recursive: true })

if (!fs.existsSync(APP)) {
  fs.mkdirSync(APP, { recursive: true })
  spawnSync('sh', ['-c', `tar --exclude=.next --exclude=.verify-tmp -cf - -C "${SRC}" . | tar xf - -C "${APP}"`], { stdio: 'inherit' })
}

// 1. production build (Turbopack is the default bundler in 16)
if (!(process.argv.includes('--skip-build') && fs.existsSync(path.join(APP, '.next/BUILD_ID')))) {
  fs.rmSync(path.join(APP, '.next'), { recursive: true, force: true })
  const t0 = Date.now()
  const b = spawnSync(path.join(APP, 'node_modules/.bin/next'), ['build'], { cwd: APP, encoding: 'utf8', env: { ...process.env, NEXT_TELEMETRY_DISABLED: '1', FORCE_COLOR: '0' } })
  const buildMs = Date.now() - t0
  fs.writeFileSync(path.join(RES, 'c-build.log'), b.stdout + b.stderr)
  console.log(`build exit=${b.status} wall=${buildMs}ms`)
  if (b.status !== 0) process.exit(1)
}

// 2. start the production server
const srv = spawn(path.join(APP, 'node_modules/.bin/next'), ['start', '-p', String(PORT)], { cwd: APP, env: { ...process.env, NEXT_TELEMETRY_DISABLED: '1' } })
let ready = false
srv.stdout.on('data', (d) => { if (String(d).includes('Ready')) ready = true })
for (let i = 0; i < 100 && !ready; i++) await new Promise((r) => setTimeout(r, 200))
if (!ready) { srv.kill(); throw new Error('server did not start') }

const out = { versions: {}, probes: {} }
const pick = (h, keys) => Object.fromEntries(keys.filter((k) => h.get(k) != null).map((k) => [k, h.get(k)]))
const KEYS = ['content-type', 'cache-control', 'x-nextjs-cache', 'x-nextjs-prerender', 'x-nextjs-postponed', 'x-nextjs-stale-time', 'vary', 'location']
try {
  out.versions.next = JSON.parse(fs.readFileSync(path.join(APP, 'node_modules/next/package.json'), 'utf8')).version
  out.versions.react = JSON.parse(fs.readFileSync(path.join(APP, 'node_modules/react/package.json'), 'utf8')).version
  out.versions.vendoredReact = /exports\.version = "([^"]+)"/.exec(fs.readFileSync(path.join(APP, 'node_modules/next/dist/compiled/react/cjs/react.production.js'), 'utf8'))[1]

  // HTML + inlined Flight chunks + form markup of the Server Action
  const html = await fetch(`${BASE}/books/1`)
  const htmlText = await html.text()
  out.probes.html = {
    status: html.status, ...pick(html.headers, KEYS),
    nextFPushes: (htmlText.match(/self\.__next_f\.push/g) || []).length,
    actionInputNames: [...new Set(htmlText.match(/name="\$ACTION_[A-Z_0-9:]+"/g) || [])],
    formMethodPost: /<form[^>]*method="POST"/.test(htmlText),
    formEnctype: /<form[^>]*enctype="multipart\/form-data"/i.test(htmlText),
  }

  // RSC (Flight) response: same URL with the RSC header
  const rsc = await fetch(`${BASE}/books/1`, { headers: { RSC: '1' }, redirect: 'follow' })
  const rscText = await rsc.text()
  out.probes.rsc = { status: rsc.status, finalUrl: rsc.url.replace(BASE, ''), ...pick(rsc.headers, KEYS), bytes: rscText.length, head: rscText.split('\n').slice(0, 12).map((l) => l.slice(0, 150)) }

  // Segment prefetch (16: incremental prefetch, layout dedup): only the segment tree
  const pre = await fetch(`${BASE}/books/1`, { headers: { RSC: '1', 'Next-Router-Prefetch': '1', 'Next-Router-Segment-Prefetch': '/_tree' }, redirect: 'follow' })
  const preText = await pre.text()
  out.probes.segmentPrefetchTree = { status: pre.status, finalUrl: pre.url.replace(BASE, ''), ...pick(pre.headers, KEYS), body: preText.slice(0, 300) }

  // proxy.ts
  const noCookie = await fetch(`${BASE}/admin`, { redirect: 'manual' })
  out.probes.proxyNoCookie = { status: noCookie.status, location: noCookie.headers.get('location') }
  const withCookie = await fetch(`${BASE}/admin`, { headers: { cookie: 'session=probe' }, redirect: 'manual' })
  out.probes.proxyWithCookie = { status: withCookie.status, ...pick(withCookie.headers, KEYS) }

  // Route Handler
  const api = await fetch(`${BASE}/api/books`)
  out.probes.routeHandlerGet = { status: api.status, ...pick(api.headers, KEYS) }
  const apiPost = await fetch(`${BASE}/api/books`, { method: 'POST' })
  out.probes.routeHandlerPost = { status: apiPost.status }

  // static page and cached page headers
  const about = await fetch(`${BASE}/about`)
  out.probes.about = { status: about.status, ...pick(about.headers, KEYS) }
  const home = await fetch(`${BASE}/`)
  out.probes.home = { status: home.status, ...pick(home.headers, KEYS) }

  // files on disk
  const nx = path.join(APP, '.next')
  const ls = (p) => (fs.existsSync(p) ? fs.readdirSync(p).sort() : null)
  out.probes.disk = {
    functionsConfig: JSON.parse(fs.readFileSync(path.join(nx, 'server/functions-config-manifest.json'), 'utf8')).functions['/_middleware'].runtime,
    middlewareJs: fs.existsSync(path.join(nx, 'server/middleware.js')),
    booksDir: ls(path.join(nx, 'server/app/books')),
    books1Segments: ls(path.join(nx, 'server/app/books/1.segments')),
    books1Meta: JSON.parse(fs.readFileSync(path.join(nx, 'server/app/books/1.meta'), 'utf8')),
    serverReferenceManifest: fs.existsSync(path.join(nx, 'server/server-reference-manifest.json')),
    buildId: fs.existsSync(path.join(nx, 'BUILD_ID')),
    devDirExists: fs.existsSync(path.join(nx, 'dev')),
  }
} finally {
  srv.kill()
}
fs.writeFileSync(path.join(RES, 'c-probe.json'), JSON.stringify(out, null, 2))
console.log(JSON.stringify(out, null, 2))
