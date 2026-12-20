// (e) HMR: WebSocket frames on a file edit + boundary behaviour of import.meta.hot.accept.
// EXPECTED frame sequence (JSON text frames on the 'vite-hmr' subprotocol):
//   connected                         (sent right after the socket opens)
//   edit accepting.ts (self-accept)  -> update  [js-update path=/src/hmr/accepting.ts acceptedPath=same]
//   edit inner.ts (accepted by boundary.ts) -> update [js-update path=/src/hmr/boundary.ts acceptedPath=/src/hmr/inner.ts]
//   edit plain.ts (no accepter up the chain) -> full-reload
//   edit style.css -> update [css-update]
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { dev, reporter, root, sleep } from './lib.mjs'

const r = reporter('e-hmr', 'HMR websocket frames and accept() boundaries')
const port = 5405
const server = await dev(port)
const files = {
  accepting: join(root, 'src/hmr/accepting.ts'),
  inner: join(root, 'src/hmr/inner.ts'),
  plain: join(root, 'src/hmr/plain.ts'),
  css: join(root, 'src/hmr/style.css'),
  linked: join(root, 'src/hmr/linked.css'),
}
const originals = Object.fromEntries(Object.entries(files).map(([k, f]) => [k, readFileSync(f, 'utf8')]))
const frames = []
let ws
try {
  // Load the entry once so the module graph knows the importers (as a browser would).
  for (const u of ['/src/hmr/main.ts', '/src/hmr/accepting.ts', '/src/hmr/boundary.ts', '/src/hmr/inner.ts', '/src/hmr/plain.ts', '/src/hmr/style.css']) {
    await fetch(`http://127.0.0.1:${port}${u}`, { headers: { accept: '*/*' } })
  }
  ws = new WebSocket(`ws://127.0.0.1:${port}/?token=${server.config.webSocketToken}`, 'vite-hmr')
  ws.onmessage = (e) => frames.push(JSON.parse(String(e.data)))
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej })
  await sleep(300)
  r.ok('first frame is {type:"connected"}', frames[0]?.type === 'connected', JSON.stringify(frames[0]))

  // Real browsers register hot.accept() deps by importing the module; emulate that for the graph.
  const sig = (m) => `${m.type}:${(m.updates ?? []).map((u) => `${u.type}|${u.path}|${u.acceptedPath}`).join(',')}`
  const edit = async (label, file, from, to) => {
    const start = frames.length
    writeFileSync(file, originals[label].replace(from, to))
    for (let i = 0; i < 30 && frames.length === start; i++) await sleep(100)
    await sleep(150)
    return frames.slice(start)
  }

  let got = await edit('accepting', files.accepting, 'v1', 'v2')
  r.info(`self-accepting edit -> ${got.map(sig).join(' ; ')}`)
  r.ok('self-accepting module: js-update with path === acceptedPath', got.some((m) => m.type === 'update' && m.updates.some((u) => u.type === 'js-update' && u.path === '/src/hmr/accepting.ts' && u.acceptedPath === '/src/hmr/accepting.ts')))

  got = await edit('inner', files.inner, 'inner v1', 'inner v2')
  r.info(`dependency edit (boundary accepts it) -> ${got.map(sig).join(' ; ')}`)
  r.ok('boundary.ts accepts inner.ts: js-update path=boundary.ts acceptedPath=inner.ts', got.some((m) => m.type === 'update' && m.updates.some((u) => u.path === '/src/hmr/boundary.ts' && u.acceptedPath === '/src/hmr/inner.ts')))

  got = await edit('plain', files.plain, 'plain v1', 'plain v2')
  r.info(`no-boundary edit -> ${got.map(sig).join(' ; ')}`)
  r.ok('module with no accepter in its importer chain: full-reload', got.some((m) => m.type === 'full-reload'))

  got = await edit('css', files.css, 'black', 'red')
  r.info(`css imported from JS edit -> ${got.map(sig).join(' ; ')}`)
  r.ok('CSS imported from JS: js-update of the style.css proxy module (not css-update)', got.some((m) => m.type === 'update' && m.updates.some((u) => u.type === 'js-update' && u.path === '/src/hmr/style.css')))

  await fetch(`http://127.0.0.1:${port}/`, { headers: { accept: 'text/html' } }) // registers the <link> in the graph
  await fetch(`http://127.0.0.1:${port}/src/hmr/linked.css`, { headers: { accept: 'text/css,*/*' } })
  got = await edit('linked', files.linked, 'white', 'hotpink')
  r.info(`css referenced by <link> in index.html edit -> ${got.map(sig).join(' ; ')}`)
  r.ok('CSS referenced from HTML <link>: update frame with css-update (swaps <link> href, no JS re-run)', got.some((m) => m.type === 'update' && m.updates.some((u) => u.type === 'css-update' && u.path.startsWith('/src/hmr/linked.css'))))
  r.info(`all frames: ${JSON.stringify(frames.map((f) => f.type))}`)
} finally {
  for (const [k, f] of Object.entries(files)) writeFileSync(f, originals[k])
  ws?.close()
  await server.close()
}
r.done()
