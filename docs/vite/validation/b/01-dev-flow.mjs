// b02-b04: dev request flow, URL shapes, on-demand transform order, module graph dump
import { recorder, startDev, get, crawl, appRoot } from './lib.mjs'
import path from 'node:path'

const { log, save } = recorder('01-dev-flow')
const order = []
const tracer = {
  name: 'trace',
  enforce: 'pre',
  transform(_code, id) {
    const f = id.split('?')[0]
    order.push(f.startsWith(appRoot) ? path.relative(appRoot, f) : f)
  },
}
const { server, base } = await startDev(5601, { plugins: [tracer] })
const env = server.environments.client

log('## 1. GET / (index.html) -> transformIndexHtml result')
const html = await get(base + '/', { accept: 'text/html', 'sec-fetch-dest': 'document' })
log(html.status, html.headers.get('content-type'), 'cache-control:', html.headers.get('cache-control'))
log(html.text.trim())

log('\n## 2. transform order BEFORE any module request:', JSON.stringify(order))
const dump = () => {
  const rows = []
  for (const [url, m] of env.moduleGraph.urlToModuleMap) {
    rows.push(
      `${url.padEnd(40)} transformed=${m.transformResult ? 'Y' : 'n'} selfAccept=${m.isSelfAccepting ?? '-'} ` +
        `imports=[${[...m.importedModules].map((x) => x.url).join(', ')}]`,
    )
  }
  return rows
}
log('graph size before crawl:', env.moduleGraph.urlToModuleMap.size)

log('\n## 3. browser-like crawl from /src/main.tsx (status per request, in request order)')
const seq = await crawl(base)
for (const [u, s] of seq) log(' ', s, u)
log('transform hook order (plugin container, first-seen):', JSON.stringify(order))

log('\n## 4. module graph dump (server.environments.client.moduleGraph.urlToModuleMap)')
for (const r of dump()) log(r)
const app = await env.moduleGraph.getModuleByUrl('/src/App.tsx')
log('\nApp.tsx node own props:', Object.keys(app).join(','))
log('App.tsx importers:', [...app.importers].map((x) => x.url).join(', '))
const details = await env.moduleGraph.getModuleByUrl('/src/Details.tsx')
log('Details.tsx (lazy, never requested): node=', !!details, 'transformed=', !!details?.transformResult)

log('\n## 5. special URL shapes')
const client = await get(base + '/@vite/client')
log('/@vite/client', client.status, client.headers.get('content-type'), 'first line:', client.text.split('\n')[0])
const virt = await get(base + '/@id/__x00__virtual:build-info')
log('/@id/__x00__virtual:build-info', virt.status, '->', virt.text.trim().split('\n').pop())
const fsurl = await get(base + '/@fs' + path.join(appRoot, 'src/books.ts'))
log('/@fs/<abs>/src/books.ts', fsurl.status)
const mainRes = await get(base + '/src/main.tsx')
log('\n/src/main.tsx response headers: cache-control:', mainRes.headers.get('cache-control'), '| etag:', mainRes.headers.get('etag'))
const again = await get(base + '/src/main.tsx', { 'if-none-match': mainRes.headers.get('etag') })
log('/src/main.tsx with If-None-Match ->', again.status)
log('\n/src/main.tsx body (what the browser really gets):')
log(mainRes.text.trim())
const appRes = await get(base + '/src/App.tsx')
log('\n/src/App.tsx imports (rewritten):')
for (const l of appRes.text.split('\n')) if (/^import /.test(l)) log(' ', l)
log('\nApp.tsx env/define header lines:')
for (const l of appRes.text.split('\n').slice(0, 12)) if (/import\.meta\.env|__APP_VERSION__|__vite__injectQuery/.test(l)) log(' ', l.slice(0, 160))

await server.close()
save()
process.exit(0)
