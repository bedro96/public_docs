// b16: server.fs.strict / deny, Host allow-list, CORS, WebSocket token, experimental bundled dev
import http from 'node:http'
import path from 'node:path'
import { recorder, startDev, get, sleep, here } from './lib.mjs'

const { log, save } = recorder('09-security')
const outside = '/@fs' + path.join(here, '..', '..', 'SPEC.md') // exists, outside the project root
const inside = '/@fs' + path.join(here, 'package.json')
const dotenv = '/@fs' + path.join(here, '.env')

const raw = (port, p, host) =>
  new Promise((resolve) => {
    const req = http.request({ host: '127.0.0.1', port, path: p, headers: { host } }, (res) => {
      res.resume()
      res.on('end', () => resolve(res.statusCode))
    })
    req.end()
  })

const matrix = async (title, port, inline) => {
  const { server } = await startDev(port, inline)
  log(`\n## ${title}`)
  const cases = [
    ['/@fs/<repo>/SPEC.md (outside project root)', outside, 'localhost:' + port],
    ['/@fs/<root>/package.json (inside root)', inside, 'localhost:' + port],
    ['/@fs/<root>/.env (fs.deny pattern)', dotenv, 'localhost:' + port],
    ['/.env?raw', '/.env?raw', 'localhost:' + port],
    ['/src/books.ts, Host: localhost', '/src/books.ts', 'localhost:' + port],
    ['/src/books.ts, Host: 127.0.0.1 (IP literal)', '/src/books.ts', '127.0.0.1:' + port],
    ['/src/books.ts, Host: evil.example.com', '/src/books.ts', 'evil.example.com:' + port],
  ]
  for (const [label, p, host] of cases) log(' ', String(await raw(port, p, host)), label)
  const ok = await fetch(`http://localhost:${port}/src/books.ts`, { headers: { origin: 'http://localhost:3000' } })
  const bad = await fetch(`http://localhost:${port}/src/books.ts`, { headers: { origin: 'http://evil.example.com' } })
  log('  CORS access-control-allow-origin: Origin localhost:3000 ->', ok.headers.get('access-control-allow-origin'), '| Origin evil.example.com ->', bad.headers.get('access-control-allow-origin'))
  const wsTry = (headers) =>
    new Promise((resolve) => {
      const req = http.request({ host: '127.0.0.1', port, path: '/', headers: { host: 'localhost:' + port, connection: 'Upgrade', upgrade: 'websocket', 'sec-websocket-version': '13', 'sec-websocket-key': 'dGhlIHNhbXBsZSBub25jZQ==', 'sec-websocket-protocol': 'vite-hmr', ...headers } })
      req.on('upgrade', (_res, sock) => (sock.destroy(), resolve('101 upgraded')))
      req.on('response', (res) => resolve(String(res.statusCode)))
      req.on('error', (e) => resolve('closed (' + e.code + ')'))
      setTimeout(() => resolve('timeout'), 2000)
      req.end()
    })
  log('  WS upgrade, no Origin, no token (curl/node client)      ->', await wsTry({}))
  log('  WS upgrade, Origin: evil.example.com, no token (browser) ->', await wsTry({ origin: 'http://evil.example.com' }))
  await server.close()
}

await matrix('defaults (fs.strict: true, allowedHosts: [] )', 5609, {})
await matrix('server.fs.strict: false', 5610, { server: { fs: { strict: false } } })
await matrix("server.allowedHosts: ['evil.example.com']", 5611, { server: { allowedHosts: ['evil.example.com'] } })
await matrix('server.allowedHosts: true (checks off)', 5612, { server: { allowedHosts: true } })

log('\n## experimental.bundledDev: true (Vite 8.1+, experimental)')
try {
  const { server, base } = await startDev(5613, { experimental: { bundledDev: true } })
  let html
  for (let i = 0; i < 30; i++) {
    await sleep(500)
    html = await get(base + '/', { accept: 'text/html', 'sec-fetch-dest': 'document' })
    if (!html.text.includes('__vite_is_fallback_page__')) break
  }
  log('GET / ->', html.status, '| fallback page:', html.text.includes('__vite_is_fallback_page__'))
  log(html.text.trim().split('\n').filter((l) => /^\s*<(script|meta|link)/.test(l)).map((l) => l.trim().slice(0, 160)).join('\n'))
  const m = /src="(\/[^"]+\.m?js[^"]*)"/.exec(html.text)
  if (m) {
    const js = await get(base + m[1])
    log('GET', m[1], '->', js.status, js.headers.get('content-type'), '| bytes', js.text.length, '| modules in one file:', (js.text.match(/\/\/#region/g) ?? []).length)
  }
  await server.close()
} catch (e) {
  log('bundledDev failed:', String(e.message).split('\n')[0])
}
save()
process.exit(0)
