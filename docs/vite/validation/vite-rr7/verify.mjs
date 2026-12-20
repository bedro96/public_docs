// Verifies vite-rr7 (React Router framework mode): react-router build, react-router-serve (prod), react-router dev (HMR).
// Usage: node verify.mjs   (ports 5392 prod / 5391 dev)
import http from 'node:http'
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { browserE2E, get, grepDir, makeReporter, run, start } from '../tools/lib.mjs'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
const { report, finish } = makeReporter('vite-rr7')
const CANARY = 'CANARY_SERVER_ONLY_VALUE_9f3a1c'
const extra = {}
const count = (s, re) => (s.match(re) ?? []).length

function streamChunks(url) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now()
    const chunks = []
    http.get(url, (res) => {
      res.on('data', (d) => chunks.push({ ms: Date.now() - t0, text: d.toString() }))
      res.on('end', () => resolve({ status: res.statusCode, chunks }))
    }).on('error', reject)
  })
}

// ---- 1. typegen + typecheck + build -------------------------------------------
const tc = run('npm', ['run', 'typecheck'])
report('react-router typegen && tsc --noEmit passes (generated Route types)', tc.code === 0, tc.code === 0 ? '' : tc.out.slice(-400))
const b = run('npm', ['run', 'build'])
report('react-router build exits 0 (client + ssr environments)', b.code === 0)
extra.buildLog = b.out.split('\n').filter((l) => /build\/|built in|building|✓ \d+ modules/.test(l))
console.log(extra.buildLog.join('\n'))
report('client bundle has no server secret', grepDir('build/client', CANARY).length === 0)
report('server bundle has no secret value (read via process.env at runtime)', grepDir('build/server', CANARY).length === 0)
report('server data never reaches the client bundle (no book titles in build/client JS)', grepDir('build/client/assets', 'The Pragmatic Bundler').length === 0)
report('server bundle has the data', grepDir('build/server', 'The Pragmatic Bundler').length === 1)
report('client route chunks carry no loader/middleware code', grepDir('build/client/assets', 'only for signed-in users').length === 0 && grepDir('build/client/assets', 'requireSession').length === 0)
const assets = readdirSync('build/client/assets')
extra.clientAssets = assets
report('one client chunk per route module (home/book/about/login/admin/shell/root)', ['home', 'book', 'about', 'login', 'admin', 'shell', 'root'].every((r) => assets.some((a) => a.startsWith(r + '-') && a.endsWith('.js'))))
report('resource routes ship empty client chunks (api.books-*.js is 0 kB of code)', assets.filter((a) => /^api\./.test(a)).every((a) => readFileSync('build/client/assets/' + a, 'utf8').trim().length < 40))

// ---- 2. production: react-router-serve ----------------------------------------
{
  const s = start('npx', ['react-router-serve', './build/server/index.js'], { readyRe: /react-router-serve\] http/, env: { NODE_ENV: 'production', PORT: '5392', API_SECRET: CANARY } })
  try {
    await s.ready
    const base = 'http://127.0.0.1:5392'
    const home = await get(base + '/')
    report('prod: GET / SSR html has 12 book rows (no JS needed)', count(home.body, /data-testid="book-row"/g) === 12)
    report('prod: server state serialized (window.__reactRouterContext)', home.body.includes('window.__reactRouterContext'))
    report('prod: modulepreload + hashed entry in html', /rel="modulepreload" href="\/assets\/entry\.client-[\w-]+\.js"/.test(home.body))
    report('prod: VITE_APP_NAME inlined in SSR html', home.body.includes('Bookshelf (React Router framework mode)'))
    const st = await streamChunks(base + '/books/3')
    const all = st.chunks.map((c) => c.text).join('')
    report('prod: /books/3 SSR (title + 2 reviews)', st.status === 200 && all.includes('Server Components in Practice') && count(all, /<li><strong>/g) === 2)
    report('prod: streaming -> shell first with Suspense fallback', st.chunks.length >= 2 && st.chunks[0].text.includes('data-testid="related-fallback"') && !st.chunks[0].text.includes('data-testid="related"'),
      `${st.chunks.length} chunks at ${st.chunks.map((c) => c.ms + 'ms').join(', ')}`)
    report('prod: streaming -> late chunk carries the related list', st.chunks.at(-1).ms - st.chunks[0].ms >= 50 && all.includes('<ul data-testid="related">'), `delta ${st.chunks.at(-1).ms - st.chunks[0].ms} ms`)
    extra.streaming = st.chunks.map((c) => ({ ms: c.ms, bytes: c.text.length, head: c.text.slice(0, 60) }))
    const data = await get(base + '/books/3.data')
    report('prod: single-fetch endpoint /books/3.data (turbo-stream) used by client navigations', data.status === 200 && data.headers.get('x-remix-response') === 'yes' && data.body.includes('routes/book'))
    report('prod: unknown book -> 404 status + ErrorBoundary', (await get(base + '/books/999')).status === 404)
    const guard = await get(base + '/admin')
    report('prod: /admin without cookie -> 302 /login (route middleware)', guard.status === 302 && guard.headers.get('location') === '/login')
    const guardData = await get(base + '/admin.data')
    report('prod: middleware also guards client navigations (/admin.data -> SingleFetchRedirect)', guardData.body.includes('SingleFetchRedirect') && guardData.body.includes('/login'), guardData.body.slice(0, 80))
    const ok = await get(base + '/admin', { headers: { cookie: 'bookshelf_session=demo' } })
    report('prod: /admin with cookie -> 200', ok.status === 200 && ok.body.includes('data-testid="admin-title"'))
    const post = await get(base + '/books/3', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'author=curl&rating=4&text=no-js-review' })
    report('prod: no-JS <form method=post> -> action runs (status 2xx/3xx)', post.status < 400, `status ${post.status}`)
    report('prod: new review visible in next SSR response', (await get(base + '/books/3')).body.includes('no-js-review'))
    const login = await get(base + '/login', { method: 'POST' })
    report('prod: POST /login action -> 302 /admin + Set-Cookie', login.status === 302 && login.headers.get('location') === '/admin' && /bookshelf_session=demo/.test(login.headers.get('set-cookie') ?? ''))
    const api = await get(base + '/api/books')
    report('prod: resource route /api/books -> JSON (12), no HTML', api.status === 200 && api.headers.get('content-type')?.includes('application/json') && JSON.parse(api.body).length === 12)
    const one = await get(base + '/api/books/3')
    report('prod: resource route /api/books/:id', one.status === 200 && JSON.parse(one.body).book.id === 3)
    const cfg = JSON.parse((await get(base + '/api/config')).body)
    report('prod: server reads API_SECRET from process.env, client bundle never contains it', cfg.secretConfigured === true && !home.body.includes(CANARY))
    const e2e = browserE2E(base)
    for (const r of e2e.parsed?.results ?? []) report(`prod ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('prod browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('prod phase', false, e.message.slice(0, 500))
  } finally {
    s.stop()
  }
}
{
  // .env is read by Vite at build time (VITE_* only); the production server process does NOT load it.
  const s = start('npx', ['react-router-serve', './build/server/index.js'], { readyRe: /react-router-serve\] http/, env: { NODE_ENV: 'production', PORT: '5393' } })
  try {
    await s.ready
    const cfg = JSON.parse((await get('http://127.0.0.1:5393/api/config')).body)
    report('prod: without API_SECRET in the process env, the server does NOT see .env (secretConfigured=false)', cfg.secretConfigured === false)
  } catch (e) {
    report('prod no-env phase', false, e.message.slice(0, 300))
  } finally {
    s.stop()
  }
}
await new Promise((r) => setTimeout(r, 800))

// ---- 3. dev server (react-router dev = Vite dev server with the framework plugin) --------
{
  const s = start('npx', ['react-router', 'dev', '--port', '5391'], { readyRe: /Local:\s+http/, env: { API_SECRET: CANARY } })
  const aboutPath = 'app/routes/about.tsx'
  const original = readFileSync(aboutPath, 'utf8')
  try {
    await s.ready
    const base = 'http://127.0.0.1:5391'
    const home = await get(base + '/')
    report('dev: SSR html + 12 rows', count(home.body, /data-testid="book-row"/g) === 12)
    // No Vite index.html here: the framework writes its own inline module script (virtual modules under /@id/__x00__virtual:react-router/*)
    report('dev: html has no /@vite/client tag; framework injects its own HMR runtime (virtual:react-router/inject-hmr-runtime) + per-route /app/*.tsx imports',
      !home.body.includes('src="/@vite/client"') && home.body.includes('/@id/__x00__virtual:react-router/inject-hmr-runtime') && home.body.includes('import * as route0 from "/app/root.tsx"'))
    const src = await get(base + '/app/routes/about.tsx')
    report('dev: route module served as native ESM by Vite (/app/routes/about.tsx)', src.status === 200 && src.body.includes('__vite__createHotContext'))
    const before = await get(base + '/about')
    writeFileSync(aboutPath, original.replace('pre-rendered HTML', 'pre-rendered HTML (HMR-EDITED)'))
    await new Promise((r) => setTimeout(r, 900))
    const after = await get(base + '/about')
    report('dev: edit route module -> next SSR request shows it (no restart)', !before.body.includes('HMR-EDITED') && after.body.includes('HMR-EDITED'))
    writeFileSync(aboutPath, original)
    await new Promise((r) => setTimeout(r, 500))
    const admin = await get(base + '/admin')
    report('dev: /admin middleware redirect works in dev too', admin.status === 302 && admin.headers.get('location') === '/login')
    // Dev only: the test navigates (page.goto) while React Router's lazy route discovery fetch (/__manifest) may be in flight;
    // Chrome aborts it and RR logs "Failed to fetch manifest patches". Harmless, intermittent, so it is filtered for the dev run.
    process.env.E2E_IGNORE_CONSOLE = 'Failed to fetch manifest patches'
    const e2e = browserE2E(base)
    delete process.env.E2E_IGNORE_CONSOLE
    for (const r of e2e.parsed?.results ?? []) report(`dev ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('dev browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('dev phase', false, e.message.slice(0, 500) + '\n' + s.getLog().slice(-500))
  } finally {
    writeFileSync(aboutPath, original)
    s.stop()
  }
}

finish(extra)
