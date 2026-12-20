// (f) A ~25-line plugin showing hook order + a virtual module.
// EXPECTED dev order: config -> configResolved -> configureServer -> buildStart -> transformIndexHtml(on GET /) ->
//   resolveId/load/transform per requested module -> handleHotUpdate (also hotUpdate) on file change.
// Build order: config -> configResolved -> buildStart -> resolveId -> load -> transform -> ... -> generateBundle -> closeBundle.
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { dev, build, fetcher, reporter, root, sleep } from './lib.mjs'

const r = reporter('f-plugin-hooks', 'plugin hook order and virtual module')
const log = []
const hooks = (tag) => ({
  name: 'demo-hooks',
  config() { log.push('config') },
  configResolved() { log.push('configResolved') },
  configureServer() { log.push('configureServer') },
  buildStart() { log.push('buildStart') },
  transformIndexHtml(html) { log.push('transformIndexHtml'); return html },
  resolveId(id) { if (id === 'virtual:demo') { log.push('resolveId(virtual:demo)'); return '\0virtual:demo' } },
  load(id) { if (id === '\0virtual:demo') { log.push('load(\\0virtual:demo)'); return 'export default "hello from a virtual module"' } },
  transform(_c, id) { if (id.endsWith('/virtual.ts') || id === '\0virtual:demo') log.push(`transform(${id.replace(/^.*fixture/, '').replace('\0', '\\0')})`) },
  handleHotUpdate({ file }) { log.push(`handleHotUpdate(${file.replace(/^.*fixture/, '')})`) },
  generateBundle() { log.push('generateBundle') },
  closeBundle() { log.push('closeBundle') },
})

const port = 5406
const server = await dev(port, { plugins: [hooks()] })
const get = fetcher(port)
await get('/')
const virt = await get('/src/virtual.ts')
const id = /from "(\/@id\/[^"]+)"/.exec(virt.text)?.[1]
await get(id)
const f = join(root, 'src/unused.ts')
const original = readFileSync(f, 'utf8')
await get('/src/unused.ts')
writeFileSync(f, original + '\n// touched\n')
await sleep(600)
writeFileSync(f, original)
await sleep(200)
await server.close()
r.info(`dev order: ${log.join(' -> ')}`)
const idx = (n) => log.findIndex((x) => x === n || x.startsWith(n + '('))
r.ok('config < configResolved < configureServer', idx('config') < idx('configResolved') && idx('configResolved') < idx('configureServer'))
r.ok('transformIndexHtml runs on the GET / request', idx('transformIndexHtml') > idx('configureServer'))
r.ok('virtual module: resolveId -> load -> transform', idx('resolveId') !== -1 && idx('resolveId') < idx('load') && idx('load') < log.indexOf('transform(\\0virtual:demo)'))
r.ok('handleHotUpdate fires for the touched file', log.some((x) => x.startsWith('handleHotUpdate(/src/unused.ts')))
r.ok('virtual module is served at /@id/__x00__virtual:demo', id === '/@id/__x00__virtual:demo')

log.length = 0
await build({
  root, configFile: false, logLevel: 'silent',
  plugins: [hooks()],
  build: { write: false, rolldownOptions: { input: { v: 'src/virtual.ts' } } },
})
r.info(`build order: ${log.join(' -> ')}`)
const order = ['config', 'configResolved', 'buildStart', 'resolveId(virtual:demo)', 'load(\\0virtual:demo)', 'generateBundle', 'closeBundle']
const pos = order.map((n) => log.indexOf(n))
r.ok('build order: ' + order.join(' < '), pos.every((p, i) => p !== -1 && (i === 0 || p > pos[i - 1])), pos.join(','))
r.ok('configureServer / handleHotUpdate never run in build', !log.some((x) => x === 'configureServer' || x.startsWith('handleHotUpdate')))
r.done()
