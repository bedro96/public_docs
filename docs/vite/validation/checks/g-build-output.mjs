// (g) Production build: chunk list, hashed filenames, modulepreload links, build.manifest.
// EXPECTED: entry chunk index-<hash>.js, a shared chunk for lodash `shuffle` used by two dynamic imports, lazy chunks,
// index.html with <script type="module" crossorigin src="/assets/index-<hash>.js"> and <link rel="modulepreload"> for the
// entry's STATIC imports only (dynamic imports are loaded through the __vitePreload helper instead), and
// .vite/manifest.json describing file / imports / dynamicImports per entry.
import { existsSync, readFileSync, readdirSync, rmSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { build, reporter, root, checksDir } from './lib.mjs'

const r = reporter('g-build-output', 'production build: chunks, hashes, modulepreload, manifest')
const outDir = join(checksDir, 'dist-g')
rmSync(outDir, { recursive: true, force: true })
await build({ root, configFile: false, logLevel: 'silent', build: { outDir, emptyOutDir: true, manifest: true } })

const assets = readdirSync(join(outDir, 'assets')).sort()
r.info('dist/assets:\n' + assets.map((f) => `    ${f}  ${statSync(join(outDir, 'assets', f)).size} B`).join('\n'))
const js = assets.filter((f) => f.endsWith('.js'))
r.ok('every file name carries an 8-char content hash', assets.every((f) => /-[A-Za-z0-9_-]{8}\.[a-z]+$/.test(f)))
r.ok('entry chunk index-<hash>.js exists', js.some((f) => f.startsWith('index-')))
r.ok('lazy.ts and lazy2.ts became separate chunks', js.some((f) => f.startsWith('lazy-')) && js.some((f) => f.startsWith('lazy2-')))
r.ok('the lodash code shared by both lazy chunks was hoisted into a shared chunk', js.length >= 4, js.join(', '))

const html = readFileSync(join(outDir, 'index.html'), 'utf8')
const scriptSrc = /<script type="module" crossorigin src="(\/assets\/index-[^"]+\.js)"/.exec(html)?.[1]
r.ok('index.html <script type="module" crossorigin> points at the hashed entry', Boolean(scriptSrc), scriptSrc)
const preloads = [...html.matchAll(/<link rel="modulepreload" crossorigin href="([^"]+)"/g)].map((m) => m[1])
r.info(`modulepreload links in index.html: ${JSON.stringify(preloads)}`)
const entryCode = readFileSync(join(outDir, scriptSrc), 'utf8')
const staticImports = [...entryCode.matchAll(/^import[^;]*?from\s*["']\.\/([^"']+)["']/gm)].map((m) => m[1])
r.info(`entry static imports: ${JSON.stringify(staticImports)}`)
r.ok('modulepreload links == the entry\'s static chunk imports (none here: react+lodash are inlined into the entry; see check h for a vendor chunk)', JSON.stringify(preloads.map((p) => p.split('/').pop()).sort()) === JSON.stringify(staticImports.map((p) => p.split('/').pop()).sort()))
r.ok('lazy chunks are NOT modulepreloaded in the HTML (loaded on demand)', !preloads.some((p) => /lazy/.test(p)))
const mapDeps = /__vite__mapDeps=\(i,m=__vite__mapDeps,d=\(m\.f\|\|\(m\.f=(\[[^\]]*\])/.exec(entryCode)?.[1]
r.info(`__vite__mapDeps table injected into the entry: ${mapDeps}`)
r.ok('dynamic imports are wrapped by the preload helper: helper(() => import("./lazy-<hash>.js"), __vite__mapDeps([..]))', /\(\)=>import\(["'`]\.\/lazy-[^"'`]+["'`]\),__vite__mapDeps\(\[[\d,]+\]\)/.test(entryCode.replace(/\s+/g, '')), (entryCode.match(/.{0,12}import\(`\.\/lazy-[^`]+`\).{0,30}/) ?? [''])[0])
r.ok('the preload deps of lazy.ts include the shared shuffle-<hash>.js chunk', /shuffle-/.test(mapDeps ?? ''))
const shared = js.find((f) => f.startsWith('shuffle-'))
r.ok('shared chunk imports back from the entry chunk (Rolldown keeps shared modules where their owner lives)', new RegExp('from\\s*"\\./index-').test(readFileSync(join(outDir, 'assets', shared), 'utf8')))
r.ok('modulepreload polyfill is bundled into the entry (feature-detects relList.supports)', /relList/.test(entryCode))

const manifestPath = join(outDir, '.vite/manifest.json')
r.ok('build.manifest writes .vite/manifest.json', existsSync(manifestPath))
const manifest = JSON.parse(readFileSync(manifestPath, 'utf8'))
const entry = Object.values(manifest).find((m) => m.isEntry)
r.info('manifest entry: ' + JSON.stringify(entry))
r.ok('manifest entry has file + dynamicImports (lazy chunks) + isEntry', entry?.file?.startsWith('assets/index-') && (entry.dynamicImports ?? []).length === 2)
r.ok('manifest maps source keys like src/lazy.ts to hashed files', Boolean(manifest['src/lazy.ts']?.file?.startsWith('assets/lazy-')))
rmSync(outDir, { recursive: true, force: true })
r.done()
