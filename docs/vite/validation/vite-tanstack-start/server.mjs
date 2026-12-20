// Minimal Node host for the TanStack Start build: `vite build` emits dist/server/server.js whose default export is
// `{ fetch(request) => Response }` (a Web-standard handler, not a listening server) and dist/client with the static assets.
import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { Readable } from 'node:stream'

const port = Number(process.env.PORT ?? 3000)
const clientDir = path.join(import.meta.dirname, 'dist/client')
const { default: server } = await import('./dist/server/server.js')

const types = { '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.json': 'application/json', '.ico': 'image/x-icon' }

http
  .createServer(async (req, res) => {
    const url = new URL(req.url, `http://${req.headers.host}`)
    const file = path.join(clientDir, path.normalize(url.pathname))
    if (file.startsWith(clientDir + path.sep) && fs.existsSync(file) && fs.statSync(file).isFile()) {
      res.writeHead(200, { 'content-type': types[path.extname(file)] ?? 'application/octet-stream', 'cache-control': 'public, max-age=31536000, immutable' })
      return fs.createReadStream(file).pipe(res)
    }
    const hasBody = req.method !== 'GET' && req.method !== 'HEAD'
    const request = new Request(url, { method: req.method, headers: req.headers, body: hasBody ? Readable.toWeb(req) : undefined, duplex: 'half' })
    const response = await server.fetch(request)
    const headers = {}
    for (const [k, v] of response.headers) headers[k] = k === 'set-cookie' ? response.headers.getSetCookie() : v
    res.writeHead(response.status, headers)
    if (response.body) Readable.fromWeb(response.body).pipe(res)
    else res.end()
  })
  .listen(port, () => console.log(`tanstack-start listening on http://localhost:${port}`))
