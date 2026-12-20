// (c) Dependency pre-bundling writes node_modules/.vite/deps and rewrites bare imports.
// EXPECTED: _metadata.json lists react + lodash-es, deps/*.js exist, GET /src/main.ts imports them as
// /node_modules/.vite/deps/<name>.js?v=<browserHash>, and lodash-es (hundreds of files) is ONE file there.
import { rmSync, existsSync, readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { dev, fetcher, reporter, checksDir, sleep } from './lib.mjs'

const r = reporter('c-prebundle', 'dependency pre-bundling (optimizeDeps)')
const cacheDir = join(checksDir, 'fixture/node_modules/.vite')
rmSync(cacheDir, { recursive: true, force: true })

const t0 = Date.now()
const server = await dev(5403)
const get = fetcher(5403)
const main = await get('/src/main.ts')
const ms = Date.now() - t0

const depsDir = join(cacheDir, 'deps')
for (let i = 0; i < 40 && !existsSync(join(depsDir, '_metadata.json')); i++) await sleep(250)
r.ok('node_modules/.vite/deps exists after first start', existsSync(depsDir), depsDir.replace(checksDir + '/', ''))
const meta = JSON.parse(readFileSync(join(depsDir, '_metadata.json'), 'utf8'))
const names = Object.keys(meta.optimized)
r.ok('_metadata.json lists react and lodash-es', names.includes('react') && names.includes('lodash-es'), names.join(', '))
r.ok('_metadata.json has browserHash + lockfileHash', Boolean(meta.browserHash && meta.hash), `browserHash=${meta.browserHash}`)
const jsFiles = readdirSync(depsDir).filter((f) => f.endsWith('.js'))
r.ok('deps/*.js bundles written', jsFiles.includes('react.js') && jsFiles.includes('lodash-es.js'), jsFiles.join(', '))
const impUrl = /"(\/node_modules\/\.vite\/deps\/lodash-es\.js\?v=[0-9a-f]{8})"/.exec(main.text)?.[1]
r.ok('bare imports rewritten to /node_modules/.vite/deps/*.js?v=<hash>', Boolean(impUrl), impUrl)
const srcFiles = readdirSync(join(checksDir, 'fixture/node_modules/lodash-es')).filter((f) => f.endsWith('.js')).length
r.ok('lodash-es: many source files collapsed into one pre-bundled file', srcFiles > 300 && jsFiles.length < 10, `${srcFiles} files in package -> deps/lodash-es.js (${statSync(join(depsDir, 'lodash-es.js')).size} B)`)
const reactUrl = /"(\/node_modules\/\.vite\/deps\/react\.js\?v=[0-9a-f]{8})"/.exec(main.text)?.[1]
const dep = await get(reactUrl)
r.ok('pre-bundled dep served with immutable cache header', /immutable/.test(dep.headers.get('cache-control') ?? ''), dep.headers.get('cache-control'))
r.info(`the ?v= value is the in-memory per-dep browserHash (${reactUrl.split('v=')[1]}); _metadata.json top-level browserHash=${meta.browserHash} can differ between runs, do not rely on it`)
r.info(`cold first request incl. dep optimization: ${ms} ms (environment-specific; not a benchmark)`)

await server.close()
r.done()
