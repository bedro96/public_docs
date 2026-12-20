// Verifies vite-ssr: client+server build, production server (node server.js), dev server with SSR + HMR.
// Usage: node verify.mjs   (ports 5291 prod / 5292 dev)
import http from 'node:http'
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { browserE2E, get, grepDir, makeReporter, run, start } from '../tools/lib.mjs'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
const { report, finish } = makeReporter('vite-ssr')
const CANARY = 'CANARY_SERVER_ONLY_VALUE_9f3a1c'
const extra = {}
const count = (s, re) => (s.match(re) ?? []).length

// Collects every chunk of a streamed response with its arrival time.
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

// ---- 1. build ------------------------------------------------------------
const b = run('npm', ['run', 'build'])
report('npm run build (client + ssr) exits 0', b.code === 0)
console.log(b.out.split('\n').filter((l) => /dist\/|built in|INEFFECTIVE/.test(l)).join('\n'))
extra.buildLog = b.out.split('\n').filter((l) => /dist\/|built in|INEFFECTIVE/.test(l))
report('client bundle has no server secret', grepDir('dist/client', CANARY).length === 0)
report('server bundle has no secret value either (read via process.env at runtime)', grepDir('dist/server', CANARY).length === 0)
report('server-only data tree-shaken from client (no book titles in dist/client JS)',
  grepDir('dist/client/assets', 'The Pragmatic Bundler').length === 0)
report('server bundle contains the data', grepDir('dist/server', 'The Pragmatic Bundler').length === 1)
report('ssr-manifest emitted', grepDir('dist/client/.vite', 'cover').length > 0)

// ---- 2. production server -----------------------------------------------
{
  const s = start('node', ['server.js'], { readyRe: /listening on/, env: { NODE_ENV: 'production', PORT: '5291' } })
  try {
    await s.ready
    const base = 'http://127.0.0.1:5291'
    const home = await get(base + '/')
    report('prod: GET / SSR html has 12 book rows (no JS needed)', count(home.body, /data-testid="book-row"/g) === 12)
    report('prod: hydration state serialized (__staticRouterHydrationData)', home.body.includes('window.__staticRouterHydrationData'))
    report('prod: client entry script + hashed css in <head>', /src="\/assets\/index-[\w-]+\.js"/.test(home.body) && /href="\/assets\/index-[\w-]+\.css"/.test(home.body))
    const st = await streamChunks(base + '/books/3')
    const all = st.chunks.map((c) => c.text).join('')
    const firstDone = st.chunks[0].text
    report('prod: /books/3 SSR (title + 2 reviews in HTML)', st.status === 200 && all.includes('Server Components in Practice') && count(all, /<li><strong>/g) === 2)
    report('prod: streaming -> shell first with Suspense fallback', st.chunks.length >= 2 && !st.chunks[0].text.includes('data-testid="related"') && all.includes('data-testid="related-fallback"'),
      `${st.chunks.length} chunks at ${st.chunks.map((c) => c.ms + 'ms').join(', ')}`)
    report('prod: streaming -> late chunk carries the related list', all.includes('<ul data-testid="related">') && st.chunks.at(-1).ms - st.chunks[0].ms >= 100,
      `delta ${st.chunks.at(-1).ms - st.chunks[0].ms} ms`)
    extra.streaming = st.chunks.map((c) => ({ ms: c.ms, bytes: c.text.length, head: c.text.slice(0, 60) }))
    void firstDone
    report('prod: unknown book -> 404 status', (await get(base + '/books/999')).status === 404)
    const guard = await get(base + '/admin')
    report('prod: /admin without cookie -> 302 /login (server guard)', guard.status === 302 && guard.headers.get('location') === '/login')
    const ok = await get(base + '/admin', { headers: { cookie: 'bookshelf_session=demo' } })
    report('prod: /admin with cookie -> 200', ok.status === 200 && ok.body.includes('data-testid="admin-title"'))
    const post = await get(base + '/books/3', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' }, body: 'author=curl&rating=4&text=no-js-review' })
    report('prod: no-JS <form method=post> -> action -> 302 back', post.status === 302 && post.headers.get('location')?.endsWith('/books/3'), `status ${post.status}`)
    report('prod: new review visible in next SSR response', (await get(base + '/books/3')).body.includes('no-js-review'))
    const api = await get(base + '/api/books')
    report('prod: /api/books JSON (12)', api.status === 200 && JSON.parse(api.body).length === 12)
    report('prod: server reads secret, client never sees it', JSON.parse((await get(base + '/api/config')).body).secretConfigured === true && !home.body.includes(CANARY))
    const e2e = browserE2E(base)
    for (const r of e2e.parsed?.results ?? []) report(`prod ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('prod browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('prod phase', false, e.message.slice(0, 500))
  } finally {
    s.stop()
  }
}
await new Promise((r) => setTimeout(r, 800))

// ---- 3. dev server (middlewareMode + runner) -----------------------------
{
  const s = start('node', ['server.js'], { readyRe: /listening on/, env: { NODE_ENV: 'development', PORT: '5292' } })
  const aboutPath = 'src/pages/About.tsx'
  const original = readFileSync(aboutPath, 'utf8')
  try {
    await s.ready
    const base = 'http://127.0.0.1:5292'
    const home = await get(base + '/')
    report('dev: SSR html + 12 rows via runner.import', count(home.body, /data-testid="book-row"/g) === 12)
    report('dev: transformIndexHtml injected /@vite/client + react-refresh preamble', home.body.includes('/@vite/client') && home.body.includes('@react-refresh'))
    report('dev: loaders ran on the server (state serialized)', home.body.includes('__staticRouterHydrationData'))
    const src = await get(base + '/src/pages/About.tsx')
    report('dev: client modules served by Vite middleware (/src/*.tsx)', src.status === 200 && src.body.includes('__vite__createHotContext'))
    const before = await get(base + '/about')
    writeFileSync(aboutPath, original.replace('plain server-rendered HTML', 'plain server-rendered HTML (HMR-EDITED)'))
    await new Promise((r) => setTimeout(r, 700))
    const after = await get(base + '/about')
    report('dev: edit SSR module -> next request re-renders new code (no restart)', !before.body.includes('HMR-EDITED') && after.body.includes('HMR-EDITED'))
    writeFileSync(aboutPath, original)
    await new Promise((r) => setTimeout(r, 500))
    report('dev: no ssrLoadModule deprecation warning (future.removeSsrLoadModule=warn)', !/ssrLoadModule/.test(s.getLog()), 'log has no mention')
    const e2e = browserE2E(base)
    for (const r of e2e.parsed?.results ?? []) report(`dev ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('dev browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('dev phase', false, e.message.slice(0, 500))
  } finally {
    writeFileSync(aboutPath, original)
    s.stop()
  }
}

finish(extra)
