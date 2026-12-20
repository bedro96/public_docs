import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

export const here = path.dirname(fileURLToPath(import.meta.url))
export const appRoot = here
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

// Every capture prints to stdout and is saved verbatim to results/<name>.txt
export function recorder(name) {
  const lines = []
  const log = (...a) => {
    const s = a.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(' ')
    console.log(s)
    lines.push(s)
  }
  const save = () => {
    fs.mkdirSync(path.join(here, 'results'), { recursive: true })
    fs.writeFileSync(path.join(here, 'results', name + '.txt'), lines.join('\n') + '\n')
  }
  return { log, save }
}

export async function startDev(port, inline = {}) {
  const server = await createServer({
    root: appRoot,
    configFile: path.join(appRoot, 'vite.config.ts'),
    logLevel: process.env.VITE_LOG ?? 'warn',
    ...inline,
    server: { port, strictPort: true, ...(inline.server ?? {}) },
  })
  if (!inline.server?.middlewareMode) await server.listen()
  return { server, base: `http://localhost:${port}` }
}

export async function get(url, headers = {}) {
  const res = await fetch(url, { headers })
  return { status: res.status, headers: res.headers, text: await res.text() }
}

// Browser-like crawl: follow static imports (not dynamic ones) of the entry module
export async function crawl(base, entry = '/src/main.tsx') {
  const seen = new Set()
  const order = []
  const q = [entry]
  while (q.length) {
    const u = q.shift()
    if (seen.has(u)) continue
    seen.add(u)
    const { status, text } = await get(base + u, { accept: '*/*' })
    order.push([u, status])
    for (const m of text.matchAll(/^import\s+(?:[^'"]*?from\s+)?["']([^"']+)["']/gm)) {
      const s = m[1]
      if (s.startsWith('/') && !s.startsWith('/@vite/')) q.push(s)
    }
  }
  return order
}


