// Verifies vite-rsc: vite build (rsc + ssr + client environments), vite preview (prod), vite dev (RSC HMR).
// Usage: node verify.mjs   (ports 5592 prod / 5591 dev)
import { readFileSync, readdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { get, grepDir, makeReporter, PYTHON, run, start, toolsDir, walk } from '../tools/lib.mjs'
import { join } from 'node:path'

process.chdir(fileURLToPath(new URL('.', import.meta.url)))
const { report, finish } = makeReporter('vite-rsc')
const CANARY = 'rsc-secret-canary-7f3a91'
const extra = {}
const count = (s, re) => (s.match(re) ?? []).length

function browser(base) {
  const r = run(PYTHON, ['e2e-rsc.py', base])
  const line = r.out.split('\n').find((l) => l.startsWith('E2E_JSON '))
  return line ? JSON.parse(line.slice(9)).results : null
}

const b = run('npm', ['run', 'build'])
report('vite build exits 0 (rsc + ssr + client environments)', b.code === 0, b.code === 0 ? '' : b.out.slice(-500))
extra.buildLog = b.out.split('\n').filter((l) => /dist\/|built in|building/.test(l))
console.log(extra.buildLog.join('\n'))
for (const env of ['rsc', 'ssr', 'client']) {
  report(`build emitted the ${env} environment (dist/${env})`, readdirSync(`dist/${env}`).length > 0)
}
report('server secret value is in no output (process.env read at runtime)', walk('dist').every((f) => !readFileSync(f).includes(CANARY)))
report('book data lives only in dist/rsc (+ none in the browser bundle)', grepDir('dist/client', 'The Pragmatic Bundler').length === 0 && grepDir('dist/rsc', 'The Pragmatic Bundler').length > 0)
report('server action body is not shipped to the browser', grepDir('dist/client', "formData.get").length === 0 && grepDir('dist/client', 'author').length === 0)
report('client bundle contains the Client Component (LikeButton)', grepDir('dist/client/assets', 'Like').length > 0)

{
  const s = start('npx', ['vite', 'preview', '--port', '5592', '--strictPort'], { readyRe: /Local:\s+http/, timeoutMs: 120000 })
  try {
    await s.ready
    const base = 'http://127.0.0.1:5592'
    const home = await get(base + '/')
    report('prod: GET / SSR html has 12 book rows', home.status === 200 && count(home.body, /data-testid="book-row"/g) === 12)
    report('prod: VITE_APP_NAME inlined in the server component', home.body.includes('Bookshelf (Vite RSC)'))
    report('prod: html embeds the flight payload for hydration (rsc-html-stream)', /__FLIGHT_DATA/.test(home.body))
    report('prod: hashed client entry script', /\/assets\/index-[\w-]+\.js/.test(home.body))
    const flight = await get(base + '/books/3_.rsc')
    report('prod: <path>_.rsc returns the RSC flight payload (text/x-component)', (flight.headers.get('content-type') ?? '').startsWith('text/x-component') && flight.body.includes('Server Components in Practice'))
    extra.flightSample = flight.body.slice(0, 400)
    const d = await get(base + '/books/3')
    report('prod: /books/3 SSR (title + 2 reviews)', d.body.includes('Server Components in Practice') && count(d.body, /<li>(minho|priya)/g) === 2)
    const hidden = [...d.body.matchAll(/<input type="hidden" name="(\$ACTION[^"]*)"(?: value="([^"]*)")?/g)]
    report('prod: server action form carries $ACTION_* hidden fields (progressive enhancement)', hidden.length > 0, hidden.map((m) => m[1]).join(','))
    const fd = new FormData()
    for (const m of hidden) fd.append(m[1], (m[2] ?? '').replace(/&quot;/g, '"'))
    fd.append('author', 'curl')
    fd.append('rating', '4')
    fd.append('text', 'posted without javascript')
    const post = await get(base + '/books/3', { method: 'POST', body: fd })
    report('prod: no-JS form POST runs the server action and re-renders', post.status === 200 && post.body.includes('posted without javascript'), `status ${post.status}`)
    const about = await get(base + '/about')
    const secretRe = /Server secret configured: (?:<!-- -->)?(true|false)/
    report('prod: /about renders; secret flag is a runtime server-side value', secretRe.test(about.body), (about.body.match(secretRe) ?? [])[1])
    const rows = browser(base)
    for (const r of rows ?? []) report(`prod ${r.check}`, r.pass, r.detail)
    if (!rows) report('prod browser e2e ran', false)
  } catch (e) {
    report('prod phase', false, e.message.slice(0, 500) + '\n' + s.getLog().slice(-400))
  } finally {
    s.stop()
  }
}
await new Promise((r) => setTimeout(r, 800))

{
  const rootFile = 'src/root.tsx'
  const original = readFileSync(rootFile, 'utf8')
  const s = start('npx', ['vite', '--port', '5591', '--strictPort'], { readyRe: /Local:\s+http/, timeoutMs: 180000 })
  try {
    await s.ready
    const base = 'http://127.0.0.1:5591'
    const home = await get(base + '/')
    report('dev: SSR html + 12 rows', count(home.body, /data-testid="book-row"/g) === 12)
    report('dev: html imports the browser entry through /@id/ virtual modules', /\/@id\/__x00__virtual:vite-rsc|\/@vite\/client|entry\.browser/.test(home.body))
    extra.devHeadScripts = [...home.body.matchAll(/<script[^>]*>/g)].map((m) => m[0]).slice(0, 5)
    // Server-component HMR: editing root.tsx changes the next response with no restart.
    writeFileSync(rootFile, original.replace('<a href="/">Books</a>', '<a href="/">Books-HMR-EDIT</a>'))
    let changed = false
    for (let i = 0; i < 40 && !changed; i++) {
      await new Promise((r) => setTimeout(r, 500))
      changed = (await get(base + '/')).body.includes('Books-HMR-EDIT')
    }
    report('dev: editing a Server Component is reflected in the next SSR response (no restart)', changed)
    writeFileSync(rootFile, original)
    const rows = browser(base)
    for (const r of rows ?? []) report(`dev ${r.check}`, r.pass, r.detail)
    if (!rows) report('dev browser e2e ran', false)
  } catch (e) {
    report('dev phase', false, e.message.slice(0, 500) + '\n' + s.getLog().slice(-400))
  } finally {
    writeFileSync(rootFile, original)
    s.stop()
  }
}
finish(extra)
