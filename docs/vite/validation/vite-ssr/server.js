import fs from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { Transform } from 'node:stream'
import express from 'express'
import { createServer as createViteServer, isRunnableDevEnvironment, loadEnv } from 'vite'

const isProd = process.env.NODE_ENV === 'production'
const port = Number(process.env.PORT ?? 5174)
const root = import.meta.dirname

// Server-only env: Vite never exposes these to client code, but our own server can read them.
for (const [k, v] of Object.entries(loadEnv(isProd ? 'production' : 'development', root, ''))) {
  process.env[k] ??= v
}

const app = express()
app.disable('x-powered-by')
const httpServer = http.createServer(app)

let vite
if (!isProd) {
  vite = await createViteServer({
    server: { middlewareMode: true, hmr: { server: httpServer } }, // HMR WebSocket shares our port
    appType: 'custom', // we serve HTML ourselves
  })
  app.use(vite.middlewares)
} else {
  app.use(express.static(path.join(root, 'dist/client'), { index: false }))
}

async function loadEntry() {
  if (isProd) return import('./dist/server/entry-server.js')
  const ssr = vite.environments.ssr
  if (!isRunnableDevEnvironment(ssr)) throw new Error('ssr environment is not runnable')
  // Environment API replacement for: await vite.ssrLoadModule('/src/entry-server.tsx')
  return ssr.runner.import('/src/entry-server.tsx')
}

const readTemplate = async (url) => {
  if (isProd) return fs.readFileSync(path.join(root, 'dist/client/index.html'), 'utf-8')
  return vite.transformIndexHtml(url, fs.readFileSync(path.join(root, 'index.html'), 'utf-8'))
}

function toWebRequest(req) {
  const url = new URL(req.originalUrl, `http://${req.headers.host}`)
  const headers = new Headers()
  for (const [k, v] of Object.entries(req.headers)) if (typeof v === 'string') headers.set(k, v)
  const init = { method: req.method, headers }
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    init.body = new URLSearchParams(req.body ?? {}).toString() // no-JS <form method="post">
    headers.set('content-type', 'application/x-www-form-urlencoded')
    headers.delete('content-length')
  }
  return new Request(url, init)
}

app.use('/api', express.json(), async (req, res, next) => {
  try {
    const { handleApi } = await loadEntry()
    const out = handleApi(req.method, `/api${req.path}`, req.body)
    if (!out) return next()
    res.status(out.status).json(out.json)
  } catch (e) {
    vite?.ssrFixStacktrace?.(e)
    next(e)
  }
})

app.use(express.urlencoded({ extended: false }), async (req, res, next) => {
  try {
    const url = req.originalUrl
    const { render } = await loadEntry()
    const result = await render(toWebRequest(req))

    if (result.kind === 'response') {
      // redirect thrown by a loader/action (e.g. the /admin guard)
      res.status(result.response.status)
      result.response.headers.forEach((value, key) => res.setHeader(key, value))
      return res.end()
    }

    const template = await readTemplate(url)
    const [head, tail] = template.split('<!--ssr-outlet-->')
    res.status(result.status).set({ 'Content-Type': 'text/html; charset=utf-8' })
    res.write(head)
    const body = new Transform({
      transform(chunk, _enc, cb) {
        res.write(chunk)
        cb()
      },
    })
    body.on('finish', () => res.end(tail))
    result.pipe(body)
    res.on('close', () => result.abort())
  } catch (e) {
    vite?.ssrFixStacktrace?.(e)
    next(e)
  }
})

httpServer.listen(port, () => {
  console.log(`bookshelf-vite-ssr listening on http://localhost:${port} (${isProd ? 'production' : 'development'})`)
})
