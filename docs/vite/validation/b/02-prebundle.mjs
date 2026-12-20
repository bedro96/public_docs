// b05: dependency pre-bundling cache, immutable headers, late-discovered dep -> full-reload
import fs from 'node:fs'
import path from 'node:path'
import { recorder, startDev, get, crawl, sleep, appRoot } from './lib.mjs'

const { log, save } = recorder('02-prebundle')
const cache = path.join(appRoot, 'node_modules/.vite')
fs.rmSync(cache, { recursive: true, force: true })
const late = path.join(appRoot, 'src/_late.ts')
fs.writeFileSync(late, "import { renderToString } from 'react-dom/server'\nexport default renderToString\n")

const t0 = performance.now()
const logs = []
const push = (m) => logs.push(m.replace(/\x1b\[[0-9;]*m/g, ''))
const customLogger = { info: push, warn: push, warnOnce: push, error: push, clearScreen() {}, hasErrorLogged: () => false, hasWarned: false }
const { server, base } = await startDev(5602, { customLogger, logLevel: 'info' })
log('server.listen() returned after', Math.round(performance.now() - t0), 'ms (cold cache, includes dep scan start)')
const env = server.environments.client

const frames = []
const clientSrc = (await get(base + '/@vite/client')).text
const token = /const wsToken = "([^"]+)"/.exec(clientSrc)?.[1]
const ws = new WebSocket(`ws://localhost:5602/?token=${token}`, 'vite-hmr')
ws.onmessage = (e) => frames.push(e.data)
await new Promise((r) => (ws.onopen = r))

await get(base + '/', { 'sec-fetch-dest': 'document', accept: 'text/html' })
await crawl(base)
await env.depsOptimizer.scanProcessing
await sleep(1500)

log('\n## node_modules/.vite/deps (after first page load)')
for (const f of fs.readdirSync(path.join(cache, 'deps')).sort()) {
  log(' ', f.padEnd(34), String(fs.statSync(path.join(cache, 'deps', f)).size).padStart(8), 'bytes')
}
const meta = JSON.parse(fs.readFileSync(path.join(cache, 'deps/_metadata.json'), 'utf8'))
log('\n_metadata.json keys:', Object.keys(meta).join(', '))
log('hash/lockfileHash/configHash/browserHash:', meta.hash, meta.lockfileHash, meta.configHash, meta.browserHash)
for (const [k, v] of Object.entries(meta.optimized)) log(`  optimized[${k}] -> ${v.file}  needsInterop=${v.needsInterop}`)

const appJs = (await get(base + '/src/App.tsx')).text
const depUrl = /"(\/node_modules\/\.vite\/deps\/react\.js\?v=\w+)"/.exec(appJs)[1]
const dep = await get(base + depUrl)
log('\n## dep response', depUrl)
log('status', dep.status, '| cache-control:', dep.headers.get('cache-control'), '| etag:', dep.headers.get('etag'))
const src = await get(base + '/src/books.ts')
log('source module cache-control:', src.headers.get('cache-control'))

log('\n## late dependency: request /src/_late.ts (imports react-dom/server, not seen by the initial scan)')
frames.length = 0
const tLate = performance.now()
const late1 = await get(base + '/src/_late.ts')
const rewritten = late1.text.split('\n').find((l) => l.includes('react-dom_server') || l.includes('react-dom/server'))
log('status', late1.status, '| rewritten import:', rewritten)
// request the rewritten dep URL: the dev server answers it only after the optimizer run has finished
const depUrl2 = /"(\/node_modules\/\.vite\/deps\/react-dom_server\.js\?v=\w+)"/.exec(late1.text)?.[1]
if (depUrl2) {
  const late2 = await get(base + depUrl2)
  log('dep URL', depUrl2, '->', late2.status, 'after', Math.round(performance.now() - tLate), 'ms |', late2.text.length, 'bytes')
}
await sleep(4000)
log('WebSocket frames received since the request (waited for the optimizer, then 4 s more):', frames.length)
for (const f of frames) log(' ', f)
const meta2 = JSON.parse(fs.readFileSync(path.join(cache, 'deps/_metadata.json'), 'utf8'))
log('vite logger output:')
for (const l of logs) log('  [vite]', l)
log('optimized after:', Object.keys(meta2.optimized).join(', '), '| _metadata.json browserHash on disk:', meta.browserHash, '->', meta2.browserHash)

ws.close()
await server.close()
fs.rmSync(late, { force: true })
save()
process.exit(0)
