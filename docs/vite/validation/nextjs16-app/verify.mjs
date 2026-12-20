// Bookshelf / Next.js 16 verification. Usage: node verify.mjs [--skip-build] [--skip-dev] [--hmr-reps=10]
// Needs ../bench/node_modules (playwright-core) -> run `npm install` in ../bench once.
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { execSync } from 'node:child_process'
import {
  dirBytes, installFootprint, installedPackages, launchBrowser, loadAvg1, measureHmr, measurePageLoad, measureStart,
  median, now, rmDirs, sleep, startProc, stopProc, summarize, sysInfo, timedFetch,
} from '../bench/lib.mjs'

const APP = import.meta.dirname
const RESULTS = path.resolve(APP, '../results')
const args = process.argv.slice(2)
const flag = (n) => args.includes(`--${n}`)
const opt = (n, d) => args.find((a) => a.startsWith(`--${n}=`))?.split('=')[1] ?? d
const PORT = Number(opt('port', 3100))
const DEV_PORT = Number(opt('dev-port', 3101))
const HMR_REPS = Number(opt('hmr-reps', 10))
const BASE = `http://localhost:${PORT}`
const DEV = `http://localhost:${DEV_PORT}`
fs.mkdirSync(RESULTS, { recursive: true })

const out = { app: 'nextjs16-app', startedAt: new Date().toISOString(), checks: [], data: {} }
let failed = 0
async function check(name, fn) {
  let r
  try {
    r = await fn()
  } catch (e) {
    r = { pass: false, detail: `exception: ${e?.message ?? e}` }
  }
  const pass = r.pass === undefined ? true : !!r.pass
  if (!pass) failed++
  out.checks.push({ name, pass, detail: r.detail ?? null, info: r.info ?? undefined })
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${r.detail ? `  -- ${r.detail}` : ''}`)
}
const has = (s, re) => (re instanceof RegExp ? re.test(s) : s.includes(re))

// ---- env: secret sentinel ----
const envLocal = path.join(APP, '.env.local')
if (!fs.existsSync(envLocal)) fs.writeFileSync(envLocal, `APP_SECRET=sentinel-${crypto.randomBytes(12).toString('hex')}\n`)
const SECRET = /^APP_SECRET=(.+)$/m.exec(fs.readFileSync(envLocal, 'utf8'))[1].trim()
const PUBLIC_NAME = /^NEXT_PUBLIC_APP_NAME=(.+)$/m.exec(fs.readFileSync(path.join(APP, '.env'), 'utf8'))[1].trim()

out.data.system = sysInfo(APP)
out.data.install = installFootprint(APP)
out.data.loadAtStart = Number(loadAvg1().toFixed(2))

// ---- 1. build ----
const buildLog = path.join(RESULTS, 'nextjs16-build.log')
if (!flag('skip-build')) {
  rmDirs(APP, ['.next'])
  const p = startProc('npx next build', { cwd: APP, logFile: buildLog })
  const t = now()
  await new Promise((r) => p.child.on('exit', r))
  out.data.buildWallMs = Math.round(now() - t)
  out.data.buildExit = p.exited.code
}
const buildText = fs.existsSync(buildLog) ? fs.readFileSync(buildLog, 'utf8') : ''
const tableStart = buildText.indexOf('Route (app)')
const routeTable = tableStart >= 0 ? buildText.slice(tableStart).trim().split('\n') : []
out.data.routeTable = routeTable
await check('build: exit 0 and Cache Components enabled', () => ({
  pass: (out.data.buildExit ?? 0) === 0 && has(buildText, 'Cache Components enabled'),
  detail: `wall ${out.data.buildWallMs ?? 'n/a'} ms`,
}))
await check('build: route table has expected symbols', () => {
  const t = routeTable.join('\n')
  const ok = /◐ \//.test(t) && /○ \/about/.test(t) && /○ \/api\/books/.test(t) && /◐ \/admin/.test(t) && /books\/\[id\]/.test(t) && /Proxy \(Middleware\)/.test(t)
  return { pass: ok }
})

// ---- 2. production server ----
const prodLog = path.join(RESULTS, 'nextjs16-start.log')
const prod = startProc(`npx next start -p ${PORT}`, { cwd: APP, logFile: prodLog })
const bodies = []
const get = async (p, opts) => {
  const r = await timedFetch(BASE + p, opts)
  bodies.push(r.body)
  return r
}
try {
  out.data.prodStart = await measureStart(prod, `${BASE}/`)
  await check('prod: server starts and / returns 200', () => ({ pass: true, detail: `listen ${out.data.prodStart.listenMs.toFixed(0)} ms, first 200 ${out.data.prodStart.first200Ms.toFixed(0)} ms` }))

  // ---- routes ----
  const home = await get('/')
  out.data.home = { status: home.status, headers: home.headers }
  await check('GET / 200, 12 book links, static shell + streamed request clock', () => {
    const links = (home.body.match(/href="\/books\/\d+"/g) || []).length
    return {
      pass: home.status === 200 && links === 12 && has(home.body, 'data-testid="request-clock"') && has(home.body, 'Recent reviews') && /class="[\w-]+_card"/.test(home.body),
      detail: `links=${links} cache-control="${home.headers['cache-control']}" x-nextjs-postponed=${home.headers['x-nextjs-postponed']} prerender=${home.headers['x-nextjs-prerender']}`,
    }
  })
  await check('GET / contains RSC payload in HTML (self.__next_f) and CSS Module class', () => ({
    pass: has(home.body, 'self.__next_f.push') && /class="[\w-]+_grid"/.test(home.body),
    detail: `__next_f pushes=${(home.body.match(/__next_f\.push/g) || []).length}`,
  }))
  const b1 = await get('/books/1')
  const b1b = await get('/books/1')
  await check('GET /books/1 200 (generateStaticParams, async params) with cached reviews', () => ({
    pass: b1.status === 200 && has(b1.body, 'The Salt Cartographer') && has(b1.body, 'data-testid="review-list"') && has(b1.body, 'like-button'),
    detail: `x-nextjs-cache=${b1.headers['x-nextjs-cache']} cache-control="${b1.headers['cache-control']}"`,
  }))
  await check('/books/1 served from cache: identical "cached render" timestamp across requests', () => {
    const ts = (b) => /data-testid="reviews-generated-at">cached render: (?:<!-- -->)?([^<]+)</.exec(b)?.[1]
    return { pass: !!ts(b1.body) && ts(b1.body) === ts(b1b.body), detail: ts(b1.body) }
  })
  const b999 = await get('/books/999')
  await check('GET /books/999 (not in generateStaticParams) renders not-found UI with noindex', () => ({
    pass: has(b999.body, 'noindex') && (b999.status === 404 || b999.status === 200),
    detail: `status=${b999.status} (documented: 200 once streaming started, else 404); cache-control="${b999.headers['cache-control']}"`,
    info: 'see README "notFound() status" note',
  }))
  const about = await get('/about')
  const about2 = await get('/about')
  await check('GET /about is fully static (HIT, long s-maxage, no postpone, same bytes)', () => ({
    pass: about.status === 200 && about.headers['x-nextjs-cache'] === 'HIT' && /s-maxage=31536000/.test(about.headers['cache-control'] || '') && !about.headers['x-nextjs-postponed'] && about.body === about2.body,
    detail: `x-nextjs-cache=${about.headers['x-nextjs-cache']} cache-control="${about.headers['cache-control']}"`,
  }))
  const imgSrc = /<img[^>]+src="(\/_next\/image\?[^"]+)"/.exec(about.body)?.[1]?.replace(/&amp;/g, '&')
  await check('next/image: /about uses /_next/image and the optimizer returns webp', async () => {
    const r = await fetch(BASE + imgSrc, { headers: { accept: 'image/webp,image/*' } })
    const buf = Buffer.from(await r.arrayBuffer())
    const orig = fs.statSync(path.join(APP, 'assets/shelf.png')).size
    out.data.image = { src: imgSrc, status: r.status, contentType: r.headers.get('content-type'), bytes: buf.length, originalPngBytes: orig, cacheControl: r.headers.get('cache-control') }
    return { pass: !!imgSrc && r.status === 200 && /image\/(webp|avif)/.test(r.headers.get('content-type') || ''), detail: JSON.stringify(out.data.image) }
  })
  const api = await get('/api/books')
  await check('GET /api/books route handler returns 12 books + server-signed header', () => {
    const j = JSON.parse(api.body)
    return { pass: api.status === 200 && j.count === 12 && /^[0-9a-f]{16}$/.test(api.headers['x-books-signature'] || ''), detail: `content-type=${api.headers['content-type']} cache-control="${api.headers['cache-control']}" x-nextjs-cache=${api.headers['x-nextjs-cache']}` }
  })
  const post = await timedFetch(`${BASE}/api/books`, { method: 'POST' })
  await check('POST /api/books -> 405 (only GET exported)', () => ({ pass: post.status === 405, detail: `status=${post.status}` }))
  const login = await get('/login')
  await check('GET /login static page', () => ({ pass: login.status === 200 && has(login.body, 'Login'), detail: `x-nextjs-cache=${login.headers['x-nextjs-cache']}` }))
  const nf = await get('/does-not-exist')
  await check('unknown path -> 404', () => ({ pass: nf.status === 404 }))

  // ---- proxy ----
  const adm = await timedFetch(`${BASE}/admin`)
  await check('proxy.ts: /admin without cookie -> 307 /login', () => ({ pass: adm.status === 307 && /\/login$/.test(adm.headers.location || ''), detail: `status=${adm.status} location=${adm.headers.location}` }))
  const adm2 = await get('/admin', { headers: { cookie: 'session=anything' } })
  await check('proxy.ts: /admin with session cookie -> 200 (page content streamed)', () => ({ pass: adm2.status === 200 && has(adm2.body, 'admin-welcome'), detail: `cache-control="${adm2.headers['cache-control']}"` }))
  await check('admin page shows secret is configured but never its value', () => ({ pass: /APP_SECRET configured on server: (<!-- -->)?true/.test(adm2.body) && !has(adm2.body, SECRET) }))
  await check('proxy runtime recorded as nodejs in .next/server/functions-config-manifest.json', () => {
    const m = JSON.parse(fs.readFileSync(path.join(APP, '.next/server/functions-config-manifest.json'), 'utf8'))
    out.data.proxyManifest = m
    return { pass: m.functions['/_middleware']?.runtime === 'nodejs', detail: JSON.stringify(m.functions['/_middleware']?.runtime) }
  })

  // ---- browser checks on production ----
  const browser = await launchBrowser()
  try {
    const ctx = await browser.newContext()
    const page = await ctx.newPage()
    const consoleErrors = []
    page.on('console', (m) => m.type() === 'error' && consoleErrors.push(m.text()))
    page.on('pageerror', (e) => consoleErrors.push(String(e)))

    const rscSeen = []
    page.on('response', async (r) => {
      if (r.request().headers().rsc === '1' && rscSeen.length < 1 && r.status() === 200 && r.url().includes('_rsc=')) rscSeen.push({ url: r.url().replace(BASE, ''), status: r.status(), contentType: r.headers()['content-type'], xNextjsCache: r.headers()['x-nextjs-cache'], prefetch: r.request().headers()['next-router-prefetch'], segment: r.request().headers()['next-router-segment-prefetch'], body: await r.text().then((t) => t.slice(0, 80)).catch(() => '') })
    })
    await page.goto(`${BASE}/books/1`, { waitUntil: 'load' })
    await page.waitForFunction(() => Object.keys(document.querySelector('[data-testid=like-button]')).some((k) => k.startsWith('__reactProps$')))
    await check('RSC payload: <Link> prefetch requests return text/x-component (flight format)', async () => {
      for (let i = 0; i < 40 && !rscSeen.length; i++) await sleep(100)
      out.data.rscPrefetch = rscSeen[0] ?? null
      return { pass: !!rscSeen[0] && /text\/x-component/.test(rscSeen[0].contentType || ''), detail: JSON.stringify(rscSeen[0]) }
    })
    await check('client widget: like button increments (hydrated)', async () => {
      const b = page.getByTestId('like-button')
      await b.click()
      await b.click()
      const txt = await b.innerText()
      return { pass: /\(2\)/.test(txt), detail: txt }
    })

    // server action round trip
    const count0 = Number(await page.getByTestId('review-count').innerText())
    const gen0 = await page.getByTestId('reviews-generated-at').innerText()
    const text = `verify review ${Date.now()}`
    await page.fill('input[name=author]', 'verifier')
    await page.selectOption('select[name=stars]', '4')
    await page.fill('textarea[name=text]', text)
    const t0 = now()
    await page.getByTestId('review-submit').click()
    await page.getByTestId('review-status').filter({ hasText: 'Thanks' }).waitFor({ timeout: 20000 })
    await page.getByTestId('review-count').filter({ hasText: String(count0 + 1) }).waitFor({ timeout: 20000 })
    const roundTripMs = now() - t0
    const gen1 = await page.getByTestId('reviews-generated-at').innerText()
    await check('server action addReview + updateTag: list updates in place (read-your-own-writes)', async () => {
      const listText = await page.getByTestId('review-list').innerText()
      out.data.serverAction = { countBefore: count0, countAfter: count0 + 1, roundTripMs: Math.round(roundTripMs), cachedRenderBefore: gen0, cachedRenderAfter: gen1 }
      return { pass: listText.includes(text) && gen0 !== gen1, detail: `count ${count0}->${count0 + 1}, ${roundTripMs.toFixed(0)} ms, cached render ${gen0.slice(-26)} -> ${gen1.slice(-26)}` }
    })
    await page.reload({ waitUntil: 'load' })
    // Finding: the first full-document request after updateTag is served from the stale
    // prerendered shell (x-nextjs-postponed, no-store) while the route entry regenerates.
    const firstReloadHasNew = await page.getByTestId('review-list').innerText().then((t) => t.includes(text))
    await page.reload({ waitUntil: 'load' })
    await check('after the 2nd reload the new review is there (1st full-page request after updateTag may still be stale)', async () => {
      const ok = await page.getByTestId('review-list').filter({ hasText: text }).waitFor({ timeout: 10000 }).then(() => true, () => false)
      out.data.firstReloadAfterUpdateTagHasNew = firstReloadHasNew
      return { pass: ok, detail: `first reload had new review: ${firstReloadHasNew}` }
    })
    const after = await get('/books/1')
    await check('plain HTTP GET /books/1 also returns the new review (cache entry regenerated)', () => ({ pass: has(after.body, text), detail: `x-nextjs-cache=${after.headers['x-nextjs-cache']}` }))

    // revalidateTag(tag, 'max') -> stale-while-revalidate on the home page widget
    const polls = []
    for (let i = 0; i < 8; i++) {
      const h = await get('/')
      polls.push(has(h.body, text))
      if (polls[polls.length - 1]) break
      await sleep(400)
    }
    out.data.recentReviewsSWR = { polls, firstPollFresh: polls[0] }
    await check("revalidateTag('recent-reviews','max'): home widget becomes fresh (SWR)", () => ({ pass: polls.includes(true), detail: `fresh-per-poll=${JSON.stringify(polls)} (false first = stale served once)` }))

    // no-JS progressive enhancement
    const nojs = await browser.newContext({ javaScriptEnabled: false })
    const p2 = await nojs.newPage()
    await p2.goto(`${BASE}/books/2`)
    const nojsText = `nojs review ${Date.now()}`
    await p2.fill('input[name=author]', 'nojs')
    await p2.fill('textarea[name=text]', nojsText)
    await Promise.all([p2.waitForLoadState('load'), p2.getByTestId('review-submit').click()])
    await p2.getByTestId('review-list').waitFor({ timeout: 15000 }).catch(() => {})
    await check('server action works without JavaScript (progressive enhancement)', async () => {
      const html = await p2.content()
      return { pass: html.includes(nojsText), detail: p2.url() }
    })
    await nojs.close()

    // dynamic import chunk
    const hp = await ctx.newPage()
    const loaded = []
    hp.on('response', (r) => /\.js(\?|$)/.test(r.url()) && loaded.push(r.url()))
    await hp.goto(`${BASE}/`, { waitUntil: 'load' })
    await hp.waitForFunction(() => Object.keys(document.querySelector('[data-testid=histogram-button]')).some((k) => k.startsWith('__reactProps$')))
    await sleep(500)
    const before = new Set(loaded)
    await hp.getByTestId('histogram-button').click()
    await hp.getByTestId('histogram').waitFor({ timeout: 10000 })
    const added = loaded.filter((u) => !before.has(u))
    out.data.dynamicImport = { chunksBeforeClick: before.size, chunkRequestedOnClick: added.map((u) => new URL(u).pathname) }
    await check('dynamic import(): extra JS chunk fetched only after click', () => ({ pass: added.length >= 1, detail: JSON.stringify(out.data.dynamicImport.chunkRequestedOnClick) }))
    await check('no console/page errors in browser (hydration etc.)', () => ({ pass: consoleErrors.length === 0, detail: consoleErrors.slice(0, 3).join(' | ') }))

    // admin login flow
    const lctx = await browser.newContext()
    const lp = await lctx.newPage()
    await lp.goto(`${BASE}/admin`, { waitUntil: 'load' })
    const redirectedTo = new URL(lp.url()).pathname
    await lp.fill('input[name=user]', 'alice')
    await lp.getByTestId('login-submit').click()
    await lp.getByTestId('admin-welcome').waitFor({ timeout: 15000 })
    const cookies = await lctx.cookies()
    const sess = cookies.find((c) => c.name === 'session')
    await check('login flow: /admin -> /login -> server action sets httpOnly cookie -> /admin', () => ({ pass: redirectedTo === '/login' && !!sess && sess.httpOnly && new URL(lp.url()).pathname === '/admin', detail: `redirected to ${redirectedTo}, cookie httpOnly=${sess?.httpOnly}` }))
    await lctx.close()
    await ctx.close()
  } finally {
    await browser.close()
  }

  // ---- env leakage + .next layout ----
  const sweep = (dir, needle) => {
    const hits = []
    const walk = (d) => {
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        const p = path.join(d, e.name)
        if (e.isDirectory()) walk(p)
        else if (e.isFile() && fs.readFileSync(p).includes(needle)) hits.push(path.relative(APP, p))
      }
    }
    if (fs.existsSync(dir)) walk(dir)
    return hits
  }
  const staticHits = sweep(path.join(APP, '.next/static'), SECRET)
  const serverHits = sweep(path.join(APP, '.next/server'), SECRET)
  const pubHits = sweep(path.join(APP, '.next/static'), PUBLIC_NAME)
  const nameHits = sweep(path.join(APP, '.next/static'), 'APP_SECRET')
  out.data.envLeak = { staticSecretFiles: staticHits.length, serverSecretFiles: serverHits.length, httpBodiesWithSecret: bodies.filter((b) => b.includes(SECRET)).length, publicNameFilesInStatic: pubHits, appSecretIdentifierInStatic: nameHits.length }
  await check('env: secret value NOT in .next/static', () => ({ pass: staticHits.length === 0, detail: `files with secret=${staticHits.length}` }))
  await check('env: secret value not in any HTTP response body seen during this run', () => ({ pass: out.data.envLeak.httpBodiesWithSecret === 0, detail: `${bodies.length} bodies checked` }))
  await check('env: secret value not baked into .next/server either (read at runtime)', () => ({ pass: serverHits.length === 0, detail: `files=${serverHits.length}` }))
  await check('env: NEXT_PUBLIC_APP_NAME inlined into .next/static', () => ({ pass: pubHits.length >= 1, detail: pubHits.slice(0, 3).join(', ') }))

  const tree = []
  const top = fs.readdirSync(path.join(APP, '.next'), { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))
  for (const e of top) {
    const p = path.join(APP, '.next', e.name)
    if (e.isDirectory()) {
      const d = dirBytes(p)
      tree.push(`.next/${e.name}/  ${(d.bytes / 1024).toFixed(0)} KiB, ${d.files} files`)
      for (const c of fs.readdirSync(p, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
        const cp = path.join(p, c.name)
        tree.push(c.isDirectory() ? `  .next/${e.name}/${c.name}/  ${(dirBytes(cp).bytes / 1024).toFixed(0)} KiB, ${dirBytes(cp).files} files` : `  .next/${e.name}/${c.name}  ${fs.statSync(cp).size} B`)
      }
    } else tree.push(`.next/${e.name}  ${fs.statSync(p).size} B`)
  }
  out.data.nextTree = tree
  fs.writeFileSync(path.join(RESULTS, 'nextjs16-next-tree.txt'), tree.join('\n') + '\n')
  out.data.nextDirSizes = { total: dirBytes(path.join(APP, '.next')), static: dirBytes(path.join(APP, '.next/static')), server: dirBytes(path.join(APP, '.next/server')) }
  try {
    const pm = JSON.parse(fs.readFileSync(path.join(APP, '.next/prerender-manifest.json'), 'utf8'))
    out.data.prerenderRoutes = Object.fromEntries(Object.entries(pm.routes).slice(0, 16).map(([k, v]) => [k, { initialRevalidateSeconds: v.initialRevalidateSeconds, initialExpireSeconds: v.initialExpireSeconds, renderingMode: v.renderingMode }]))
  } catch {}
  await check('.next tree recorded (2 levels)', () => ({ pass: tree.length > 10, detail: `${tree.length} lines -> results/nextjs16-next-tree.txt` }))
} finally {
  await stopProc(prod, PORT)
}

// ---- 3. dev server: first-request compile + Fast Refresh latency ----
if (!flag('skip-dev')) {
  rmDirs(APP, ['.next/dev'])
  const devLog = path.join(RESULTS, 'nextjs16-dev.log')
  const dev = startProc(`npx next dev -p ${DEV_PORT}`, { cwd: APP, logFile: devLog })
  const sources = {}
  for (const f of ['components/LikeButton.tsx', 'app/about/page.tsx']) sources[f] = fs.readFileSync(path.join(APP, f), 'utf8')
  const browser = await launchBrowser()
  try {
    const st = await measureStart(dev, `${DEV}/`)
    const req = async (p) => (await timedFetch(DEV + p)).ms
    const second = await req('/')
    const books1 = await req('/books/1')
    const books1b = await req('/books/1')
    const about = await req('/about')
    out.data.dev = { loadAtStart: Number(loadAvg1().toFixed(2)), listenMs: Math.round(st.listenMs), firstRequestHomeMs: Math.round(st.firstRequestMs), firstHttp200FromSpawnMs: Math.round(st.first200Ms), secondRequestHomeMs: Math.round(second), firstBooks1Ms: Math.round(books1), secondBooks1Ms: Math.round(books1b), firstAboutMs: Math.round(about) }
    await check('dev: server starts; first request compiles on demand (second is faster)', () => ({ pass: second < st.firstRequestMs, detail: `ready ${out.data.dev.listenMs} ms; / first ${out.data.dev.firstRequestHomeMs} ms, second ${out.data.dev.secondRequestHomeMs} ms; /books/1 first ${out.data.dev.firstBooks1Ms} ms, second ${out.data.dev.secondBooks1Ms} ms` }))

    const { ctx, page, loadMs } = await measurePageLoad(browser, `${DEV}/books/1`)
    out.data.dev.browserFirstLoadBooks1Ms = Math.round(loadMs)
    await page.waitForFunction(() => document.querySelector('[data-testid=like-button]')?.hasAttribute('aria-label'), null, { timeout: 30000 })
    // click before the edit to prove Fast Refresh preserves client state
    await page.getByTestId('like-button').click()
    const hmr = await measureHmr(page, { file: path.join(APP, 'components/LikeButton.tsx'), find: '♥ Like', reps: HMR_REPS })
    const ms = hmr.map((s) => s.ms)
    out.data.dev.hmrClientComponent = { file: 'components/LikeButton.tsx', ...summarize(ms), reloads: hmr.filter((s) => s.reloaded).length, firstEditMs: ms[0] }
    await check(`dev: Fast Refresh latency (client component, ${HMR_REPS} edits)`, () => ({ pass: ms.every((x) => typeof x === 'number'), detail: `median ${out.data.dev.hmrClientComponent.median} ms, min ${out.data.dev.hmrClientComponent.min}, max ${out.data.dev.hmrClientComponent.max}, full reloads ${out.data.dev.hmrClientComponent.reloads}` }))
    const stateKept = await page.getByTestId('like-button').innerText()
    out.data.dev.fastRefreshKeptState = /\(1\)/.test(stateKept)
    await check('dev: client component state survives edit (Fast Refresh, no full reload)', () => ({ pass: out.data.dev.fastRefreshKeptState && out.data.dev.hmrClientComponent.reloads === 0, detail: stateKept }))
    await ctx.close()

    const c2 = await measurePageLoad(browser, `${DEV}/about`)
    const hmrS = await measureHmr(c2.page, { file: path.join(APP, 'app/about/page.tsx'), find: 'A tiny fictional library', reps: 5 })
    out.data.dev.hmrServerComponent = { file: 'app/about/page.tsx', ...summarize(hmrS.map((s) => s.ms)), reloads: hmrS.filter((s) => s.reloaded).length }
    await check('dev: server component edit visible without manual reload (5 edits)', () => ({ pass: hmrS.every((s) => typeof s.ms === 'number'), detail: `median ${out.data.dev.hmrServerComponent.median} ms, min ${out.data.dev.hmrServerComponent.min}, max ${out.data.dev.hmrServerComponent.max}, full reloads ${out.data.dev.hmrServerComponent.reloads}` }))
    await c2.ctx.close()
  } finally {
    await browser.close()
    await stopProc(dev, DEV_PORT)
    for (const [f, src] of Object.entries(sources)) fs.writeFileSync(path.join(APP, f), src)
  }
  const devLogText = fs.readFileSync(devLog, 'utf8').replace(/\x1b\[[0-9;]*m/g, '')
  const devErrors = devLogText.split('\n').filter((l) => /^(Error|⨯|Warning)/.test(l))
  await check('dev: server log has no errors/warnings (incl. instant-navigation validation of params)', () => ({ pass: devErrors.length === 0, detail: devErrors.slice(0, 3).join(' | ').slice(0, 300) || 'clean' }))
}

out.data.loadAtEnd = Number(loadAvg1().toFixed(2))
out.finishedAt = new Date().toISOString()
out.summary = { total: out.checks.length, passed: out.checks.filter((c) => c.pass).length, failed }
fs.writeFileSync(path.join(RESULTS, 'nextjs16.json'), JSON.stringify(out, null, 2) + '\n')
console.log(`\n${out.summary.passed}/${out.summary.total} checks passed${failed ? `, ${failed} FAILED` : ''}  -> ${path.relative(process.cwd(), path.join(RESULTS, 'nextjs16.json'))}`)
process.exit(failed ? 1 : 0)
