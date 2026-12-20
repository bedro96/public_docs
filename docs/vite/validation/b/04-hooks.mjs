// b08-b09: real hook call order in dev and in build, plus which hooks only exist in one of them
import fs from 'node:fs'
import path from 'node:path'
import { build } from 'vite'
import { recorder, startDev, get, crawl, sleep, appRoot } from './lib.mjs'

const { log, save } = recorder('04-hooks')

function hookLogger(label, sink) {
  const seen = []
  const hook = (name, extra = () => '') => {
    return function (...args) {
      const e = extra(...args)
      const key = name + (e ? ' ' + e : '')
      if (!seen.includes(key)) seen.push(key)
      sink.push(key)
    }
  }
  const rel = (id) => (typeof id === 'string' && id.startsWith(appRoot) ? path.relative(appRoot, id.split('?')[0]) : String(id).replace('\0', '\\0'))
  const only = (id, names) => names.some((n) => String(id).includes(n))
  const p = { name: 'hook-logger-' + label, enforce: 'pre' }
  p.config = hook('config')
  p.configResolved = hook('configResolved')
  p.options = hook('options')
  p.configureServer = hook('configureServer')
  p.buildStart = hook('buildStart')
  p.transformIndexHtml = hook('transformIndexHtml')
  p.resolveId = (id) => {
    if (only(id, ['books', 'App.tsx'])) sink.push('resolveId ' + id)
  }
  p.load = (id) => {
    if (only(id, ['books.ts'])) sink.push('load ' + rel(id))
  }
  p.transform = (_c, id) => {
    if (only(id, ['books.ts'])) sink.push('transform ' + rel(id))
  }
  p.moduleParsed = (info) => {
    if (only(info.id, ['books.ts'])) sink.push('moduleParsed ' + rel(info.id))
  }
  p.buildEnd = hook('buildEnd')
  p.renderStart = hook('renderStart')
  p.renderChunk = hook('renderChunk')
  p.augmentChunkHash = hook('augmentChunkHash')
  p.generateBundle = hook('generateBundle')
  p.writeBundle = hook('writeBundle')
  p.closeBundle = hook('closeBundle')
  p.hotUpdate = hook('hotUpdate (per-environment)', ({ file }) => path.basename(file))
  p.handleHotUpdate = hook('handleHotUpdate (legacy)')
  return p
}

const squash = (arr) => {
  const out = []
  for (const x of arr) if (out[out.length - 1] !== x) out.push(x)
  return out
}

// ---- dev
const devSink = []
const { server, base } = await startDev(5604, { plugins: [hookLogger('dev', devSink)] })
await get(base + '/', { accept: 'text/html', 'sec-fetch-dest': 'document' })
await crawl(base)
const p = path.join(appRoot, 'src/books.ts')
const orig = fs.readFileSync(p, 'utf8')
fs.writeFileSync(p, orig.replace('4.4', '4.6'))
await sleep(1000)
fs.writeFileSync(p, orig)
await sleep(600)
await server.close()
log('## dev (vite server): hook calls in order (consecutive duplicates squashed)')
squash(devSink).forEach((x, i) => log(String(i + 1).padStart(3), x))
log('\nNot called in dev:', ['moduleParsed', 'renderStart', 'renderChunk', 'augmentChunkHash', 'generateBundle', 'writeBundle'].filter((h) => !devSink.some((d) => d.startsWith(h))).join(', '))

delete process.env.NODE_ENV // createServer() sets it to 'development'; a production build must start clean
// ---- build
const buildSink = []
await build({
  root: appRoot,
  configFile: path.join(appRoot, 'vite.config.ts'),
  logLevel: 'silent',
  build: { outDir: 'dist-hooks', emptyOutDir: true },
  plugins: [hookLogger('build', buildSink)],
})
log('\n## vite build: hook calls in order (consecutive duplicates squashed; per-module hooks shown for books.ts only)')
squash(buildSink).forEach((x, i) => log(String(i + 1).padStart(3), x))
log('\nNot called in build:', ['configureServer', 'hotUpdate', 'handleHotUpdate'].filter((h) => !buildSink.some((d) => d.startsWith(h))).join(', '))
fs.rmSync(path.join(appRoot, 'dist-hooks'), { recursive: true, force: true })
save()
process.exit(0)
