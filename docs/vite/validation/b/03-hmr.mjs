// b06-b07: real HMR WebSocket frames for edits at different points of the module graph
import fs from 'node:fs'
import path from 'node:path'
import { recorder, startDev, get, crawl, sleep, appRoot } from './lib.mjs'

const { log, save } = recorder('03-hmr')
const { server, base } = await startDev(5603, {})
const env = server.environments.client

const clientSrc = (await get(base + '/@vite/client')).text
const token = /const wsToken = "([^"]+)"/.exec(clientSrc)?.[1]
log('client WebSocket line :', /new WebSocket\([^)]*\)/.exec(clientSrc)?.[0])
const frames = []
const ws = new WebSocket(`ws://localhost:5603/?token=${token}`, 'vite-hmr')
ws.onmessage = (e) => frames.push(e.data)
await new Promise((r) => (ws.onopen = r))
log('negotiated subprotocol:', JSON.stringify(ws.protocol))
await sleep(300)
log('first frame on connect :', frames[0])

await get(base + '/', { accept: 'text/html', 'sec-fetch-dest': 'document' })
await crawl(base)
await get(base + '/src/styles.css', { accept: 'text/css,*/*;q=0.1', 'sec-fetch-dest': 'style' })
await sleep(500)

const show = async (title, file, fn) => {
  const p = path.join(appRoot, file)
  const orig = fs.readFileSync(p, 'utf8')
  frames.length = 0
  fs.writeFileSync(p, fn(orig))
  await sleep(1300)
  const got = [...frames]
  fs.writeFileSync(p, orig)
  await sleep(900)
  log(`\n--- ${title}`)
  if (!got.length) log('(no frame)')
  for (const fr of got) log(fr)
}

const node = async (u) => env.moduleGraph.getModuleByUrl(u)
for (const u of ['/src/LikeButton.tsx', '/src/App.tsx', '/src/books.ts', '/src/main.tsx']) {
  const m = await node(u)
  log(`graph: ${u.padEnd(22)} selfAccepting=${m.isSelfAccepting} importers=[${[...m.importers].map((x) => x.url).join(', ')}]`)
}

await show('edit src/LikeButton.tsx (component-only file = Fast Refresh boundary)', 'src/LikeButton.tsx', (s) => s.replace('♥', '★'))
await show('edit src/books.ts (data file; importers: App.tsx, LikeButton? -> walk up)', 'src/books.ts', (s) => s.replace('4.4', '4.5'))
await show('edit src/main.tsx (entry: nobody imports it, not self-accepting)', 'src/main.tsx', (s) => s + '\n// touched\n')
await show('edit src/App.module.css (CSS module imported from JS)', 'src/App.module.css', (s) => s.replace('rebeccapurple', 'tomato'))
await show('edit src/styles.css (plain CSS, linked from index.html)', 'src/styles.css', (s) => s.replace('white', '#eee'))
await show('edit src/content/hello.md (plugin hotUpdate -> custom event)', 'src/content/hello.md', (s) => s + 'more\n')
await show('edit src/Details.tsx (lazy module never requested yet)', 'src/Details.tsx', (s) => s + '\n// touched\n')

ws.close()
await server.close()
save()
process.exit(0)
