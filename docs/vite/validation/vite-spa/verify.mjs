// Verifies the vite-spa app: build output, `vite preview`, `vite` dev server, browser e2e.
// Usage: node verify.mjs   (from this folder; ports 5191/4191/8791 are used)
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { browserE2E, get, grepDir, makeReporter, run, start } from '../tools/lib.mjs'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
const { report, finish } = makeReporter('vite-spa')
const API_PORT = '8791'
const env = { BOOKSHELF_API_PORT: API_PORT }
const CANARY = 'CANARY_SERVER_ONLY_VALUE_9f3a1c'
const extra = {}

// ---- 1. production build -------------------------------------------------
const t0 = Date.now()
const build = run('npx', ['vite', 'build'])
extra.buildWallMs = Date.now() - t0
report('vite build exits 0', build.code === 0, `${extra.buildWallMs} ms wall`)
const assets = readdirSync('dist/assets').map((f) => ({ file: f, bytes: statSync(join('dist/assets', f)).size }))
console.log('dist/assets:\n' + assets.map((a) => `  ${a.file}  ${a.bytes} B`).join('\n'))
extra.distAssets = assets
const js = assets.filter((a) => a.file.endsWith('.js'))
report('code splitting: >= 3 JS chunks', js.length >= 3, js.map((a) => a.file).join(', '))
report('dynamic import() chunk for Admin', js.some((a) => /^Admin-/.test(a.file)))
report('import.meta.glob lazy chunks (about, colophon)', js.some((a) => /^about-/.test(a.file)) && js.some((a) => /^colophon-/.test(a.file)))
report('image import is hashed asset (cover-<hash>.png)', assets.some((a) => /^cover-.+\.png$/.test(a.file)))
report('CSS extracted + hashed (index-<hash>.css)', assets.some((a) => /^index-.+\.css$/.test(a.file)))
const leaked = grepDir('dist', CANARY)
report('server secret (non-VITE_) NOT in dist', leaked.length === 0, leaked.join(',') || 'not found in any file')
const named = grepDir('dist', 'Bookshelf (Vite SPA)')
report('VITE_APP_NAME inlined into dist', named.length > 0, named.map((f) => f.replace('dist/', '')).join(','))
report('API_SECRET key not referenced in dist', grepDir('dist', 'API_SECRET').length === 0)
const manifest = JSON.parse(readFileSync('dist/.vite/manifest.json', 'utf8'))
report('build.manifest lists dynamic entries', Object.values(manifest).some((m) => m.isDynamicEntry), Object.keys(manifest).join(', '))

// ---- 2. vite preview -----------------------------------------------------
{
  const s = start('npx', ['vite', 'preview', '--port', '4191', '--strictPort'], { readyRe: /Local:\s+http/, env })
  try {
    await s.ready
    const base = 'http://127.0.0.1:4191'
    const root = await get(base + '/')
    report('preview: GET / 200 with #root', root.status === 200 && root.body.includes('id="root"'))
    const deep = await get(base + '/books/3')
    report('preview: SPA fallback /books/3 -> index.html', deep.status === 200 && deep.body.includes('id="root"'))
    report('preview: <title> from VITE_APP_NAME', root.body.includes('<title>Bookshelf (Vite SPA)</title>'))
    const api = await get(base + '/api/books')
    report('preview: /api/books via proxy (12 books)', api.status === 200 && JSON.parse(api.body).length === 12)
    const cfg = JSON.parse((await get(base + '/api/config')).body)
    report('preview: server sees secret, client never does', cfg.secretConfigured === true)
    const post = await get(base + '/api/books/3/reviews', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ author: 'curl', rating: 4, text: 'from verify.mjs' }),
    })
    report('preview: POST review -> 201', post.status === 201)
    const detail = JSON.parse((await get(base + '/api/books/3')).body)
    report('preview: review persisted in list', detail.reviews.some((r) => r.text === 'from verify.mjs'))
    report('preview: unknown book -> 404', (await get(base + '/api/books/999')).status === 404)
    const e2e = browserE2E(base)
    for (const r of e2e.parsed?.results ?? []) report(`preview ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('preview browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('preview phase', false, e.message.slice(0, 400))
  } finally {
    s.stop()
  }
}
await new Promise((r) => setTimeout(r, 800))

// ---- 3. vite dev server --------------------------------------------------
{
  const s = start('npx', ['vite', '--port', '5191', '--strictPort'], { readyRe: /Local:\s+http/, env })
  try {
    await s.ready
    const m = /ready in (\d+) ms/.exec(s.getLog())
    if (m) extra.devReadyMs = Number(m[1])
    const base = 'http://127.0.0.1:5191'
    const html = await get(base + '/')
    report('dev: index.html injects /@vite/client', html.body.includes('/@vite/client'))
    const main = await get(base + '/src/main.tsx')
    report('dev: /src/main.tsx served as unbundled ESM (imports /src/router.tsx)', main.status === 200 && /javascript/.test(main.headers.get('content-type')) && main.body.includes('"/src/router.tsx"'))
    report('dev: bare imports rewritten to pre-bundled deps', /\/node_modules\/\.vite\/deps\/react[^"']*\.js\?v=/.test(main.body))
    const envLeak = await get(base + '/src/pages/Layout.tsx')
    report('dev: module gets import.meta.hot + VITE_* only env', envLeak.body.includes('__vite__createHotContext') && envLeak.body.includes('"VITE_APP_NAME"') && !envLeak.body.includes(CANARY))
    const api = await get(base + '/api/books')
    report('dev: /api/books via server.proxy', api.status === 200 && JSON.parse(api.body).length === 12)
    const e2e = browserE2E(base)
    for (const r of e2e.parsed?.results ?? []) report(`dev ${r.check}`, r.pass, r.detail)
    if (!e2e.parsed) report('dev browser e2e ran', false, e2e.out.slice(-400))
  } catch (e) {
    report('dev phase', false, e.message.slice(0, 400))
  } finally {
    s.stop()
  }
}

finish(extra)
