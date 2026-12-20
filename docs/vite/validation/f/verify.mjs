// Reproduces the mapping rows / patterns of slides f04, f05, f06 on the rr-lab app (Next.js Bookshelf -> React Router 8 / Vite 8).
// Usage: node verify.mjs   (writes results/verify.json). Ports 5481 (prod), 5482 (prod + --env-file), 5483 (dev).
import { readFileSync, writeFileSync, mkdirSync, existsSync, readdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { run, start, get, grepDir, PYTHON } from '../tools/lib.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const lab = join(here, 'rr-lab')
const bin = (n) => join(here, 'node_modules', '.bin', n)
const results = []
const report = (check, pass, detail = '') => {
  results.push({ check, pass: Boolean(pass), detail: String(detail) })
  console.log(`${pass ? 'PASS' : 'FAIL'} ${check}${detail ? ` (${detail})` : ''}`)
}
const COOKIE = { cookie: 'session=abc' }
const read = (u, init) => get(u, init)

// 1) build
let t0 = Date.now()
const b = run(bin('react-router'), ['build'], { cwd: lab })
report('build: react-router build exits 0', b.code === 0, `${Date.now() - t0} ms (1 run, shared 2-core VM; do not generalize)`)
if (b.code !== 0) { console.log(b.out); process.exit(1) }
const tsc = run(bin('react-router'), ['typegen'], { cwd: lab })
const tc = run(bin('tsc'), ['--noEmit', '-p', lab], { cwd: lab })
report('typecheck: tsc --noEmit (typegen route types) passes', tc.code === 0, tc.out.trim().split('\n')[0])

const clientDir = join(lab, 'build', 'client')
const serverDir = join(lab, 'build', 'server')
report('env: VITE_APP_NAME inlined in client bundle', grepDir(clientDir, 'Bookshelf-RR8').length > 0)
report('env: APP_SECRET value absent from client bundle', grepDir(clientDir, 'lab-secret-do-not-ship').length === 0)
report('env: APP_SECRET value not baked into server bundle either', grepDir(serverDir, 'lab-secret-do-not-ship').length === 0)
const assets = readdirSync(join(clientDir, 'assets'))
report('build: histogram code is a separate chunk', assets.some((f) => /^histogram-.*\.js$/.test(f)), assets.filter((f) => f.startsWith('histogram')).join(','))
report('build: CSS Module class names are hashed in the CSS asset', assets.filter((f) => f.endsWith('.css')).some((f) => /_card_[\w-]+/.test(readFileSync(join(clientDir, 'assets', f), 'utf8'))))

async function suite(port, label, extra) {
  const base = `http://localhost:${port}`
  const o = {}
  let r = await read(base + '/')
  report(`${label}: GET / 200 with 12 book links and <title>`, r.status === 200 && (r.body.match(/href="\/books\/\d+"/g) ?? []).length === 12 && /<title>Bookshelf<\/title>/.test(r.body), `status=${r.status}`)
  r = await read(base + '/books/1')
  report(`${label}: meta() gives "<book title> | Bookshelf" (generateMetadata + title template)`, /<title>The Salt Cartographer \| Bookshelf<\/title>/.test(r.body))
  r = await read(base + '/books/999')
  report(`${label}: /books/999 -> HTTP 404 (Next sample streams not-found with 200)`, r.status === 404, `status=${r.status}`)
  r = await read(base + '/books/1', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'author=zed&stars=4&text=posted+without+js' })
  report(`${label}: POST form without JS runs the route action`, r.status === 200 && r.body.includes('Thanks for your review!'), `status=${r.status}`)
  r = await read(base + '/books/1')
  report(`${label}: GET after action shows the new review (loader runs per request, no cache layer)`, r.body.includes('posted without js'))
  r = await read(base + '/admin')
  o.adminNoCookie = { status: r.status, location: r.headers.get('location') }
  report(`${label}: /admin without cookie -> middleware redirect() status is 302`, r.status === 302 && r.headers.get('location') === '/login', JSON.stringify(o.adminNoCookie))
  r = await read(base + '/admin', { headers: COOKIE })
  o.adminSecret = (r.body.match(/APP_SECRET configured on server: (?:<!-- -->)?(true|false)/) ?? [])[1]
  report(`${label}: /admin with cookie -> 200`, r.status === 200, `secret configured on server = ${o.adminSecret}`)
  r = await read(base + '/api/books')
  const j = JSON.parse(r.body)
  report(`${label}: resource route /api/books JSON + Cache-Control + custom header`, r.status === 200 && j.count === 12 && /s-maxage=60/.test(r.headers.get('cache-control') ?? '') && !!r.headers.get('x-books-signature'), r.headers.get('cache-control'))
  r = await read(base + '/api/books', { method: 'POST' })
  report(`${label}: POST /api/books (resource route has only loader) -> 405`, r.status === 405, `status=${r.status}`)
  r = await read(base + '/about')
  report(`${label}: /about sends route headers() Cache-Control (ISR-like CDN caching is manual)`, /s-maxage=60/.test(r.headers.get('cache-control') ?? '') || label.includes('dev'), r.headers.get('cache-control'))
  const img = (r.body.match(/<img[^>]+src="([^"]+)"/) ?? [])[1]
  report(`${label}: <img> from static import is a plain asset URL`, !!img && !img.includes('_next/image'), img)
  const bro = run(PYTHON, [join(here, 'browser.py'), base], { cwd: here })
  const line = bro.out.split('\n').find((l) => l.startsWith('BROWSER_JSON '))
  const parsed = line ? JSON.parse(line.slice(13)) : []
  for (const x of parsed) results.push({ check: `${label}: browser: ${x.check}`, pass: x.pass, detail: x.detail })
  report(`${label}: browser script ran (${parsed.length} checks)`, parsed.length > 0 && bro.code === 0, bro.code === 0 ? '' : bro.out.split('\n').filter((l) => l.startsWith('FAIL')).join(' / ').slice(0, 400))
  return o
}

const serve = (port, envFile) => start(envFile ? 'node' : bin('react-router-serve'), envFile ? ['--env-file=.env', bin('react-router-serve'), './build/server/index.js'] : ['./build/server/index.js'], { cwd: lab, env: { PORT: String(port), NODE_ENV: 'production' }, readyRe: /http:\/\/localhost:\d+/ })

const summary = {}
let s = serve(5481)
await s.ready
summary.prodNoEnvFile = await suite(5481, 'prod (no --env-file)')
s.stop()
await new Promise((r) => setTimeout(r, 800))

s = serve(5482, true)
await s.ready
const probe = await read('http://localhost:5482/admin', { headers: COOKIE })
summary.prodEnvFile = (probe.body.match(/APP_SECRET configured on server: (?:<!-- -->)?(true|false)/) ?? [])[1]
report('env: with `node --env-file=.env` server process.env.APP_SECRET is set', summary.prodEnvFile === 'true', `configured=${summary.prodEnvFile}`)
s.stop()
await new Promise((r) => setTimeout(r, 800))

const d = start(bin('react-router'), ['dev', '--port', '5483'], { cwd: lab, readyRe: /localhost:5483/, timeoutMs: 90000 })
await d.ready
const dev = await read('http://localhost:5483/admin', { headers: COOKIE })
summary.dev = (dev.body.match(/APP_SECRET configured on server: (?:<!-- -->)?(true|false)/) ?? [])[1]
report('env (dev): `react-router dev` loads .env into server process.env?', summary.dev !== undefined, `configured=${summary.dev} (observation, recorded either way)`)
d.stop()

const failed = results.filter((r) => !r.pass).length
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'verify.json'), JSON.stringify({ date: new Date().toISOString(), node: process.version, versions: { vite: '8.4.4', 'react-router': '8.5.5', react: '19.2.9' }, total: results.length, failed, summary, results }, null, 2) + '\n')
console.log(`\nrr-lab: ${results.length - failed}/${results.length} checks passed`)
process.exitCode = failed ? 1 : 0
