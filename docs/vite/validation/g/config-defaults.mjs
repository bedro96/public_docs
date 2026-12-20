// Section g (cheat-sheet) evidence: the DEFAULT values on slides g02/g03, measured with the INSTALLED vite's resolveConfig().
// Usage: node config-defaults.mjs      -> writes out/config-defaults.json, exit 1 on any FAIL
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { join } from 'node:path'

const here = fileURLToPath(new URL('.', import.meta.url))
const root = join(here, '.cfg-fixture')
const { resolveConfig, version } = await import(pathToFileURL(join(here, '..', 'checks', 'node_modules', 'vite', 'dist', 'node', 'index.js')).href)

rmSync(root, { recursive: true, force: true })
mkdirSync(root, { recursive: true })
writeFileSync(join(root, 'package.json'), '{"name":"cfg-fixture","private":true}\n')
writeFileSync(join(root, 'index.html'), '<!doctype html><title>x</title>\n')
writeFileSync(join(root, '.env'), 'VITE_SHOWN=1\nHIDDEN_BY_PREFIX=1\n')

delete process.env.NODE_ENV // let vite pick its per-command default
const serve = await resolveConfig({ root, configFile: false, logLevel: 'silent' }, 'serve')
delete process.env.NODE_ENV
// The `vite build` CLI passes defaultMode/defaultNodeEnv 'production' to resolveConfig; the bare function defaults to 'development'.
const build = await resolveConfig({ root, configFile: false, logLevel: 'silent' }, 'build', 'production', 'production')
const client = build.environments.client
delete process.env.NODE_ENV
const ssrBuild = await resolveConfig({ root, configFile: false, logLevel: 'silent', build: { ssr: 'entry-server.js' } }, 'build', 'production', 'production')
const ssrEnv = ssrBuild.environments.ssr
const json = (v) => JSON.stringify(v)

const rows = [
  ['root = given root (cwd when omitted)', serve.root === root.replaceAll('\\', '/')],
  ['base "/"', serve.base === '/'],
  ['mode serve=development', serve.mode === 'development'],
  ['mode build=production', build.mode === 'production'],
  ['plugins is an array (internal plugins only, no user plugin)', Array.isArray(serve.plugins)],
  ['publicDir = <root>/public', serve.publicDir.endsWith('/public')],
  ['cacheDir = <root>/node_modules/.vite', serve.cacheDir.endsWith('/.cfg-fixture/node_modules/.vite')],
  ['appType "spa"', serve.appType === 'spa'],
  ['envPrefix "VITE_": VITE_SHOWN exposed, HIDDEN_BY_PREFIX not', serve.env.VITE_SHOWN === '1' && !('HIDDEN_BY_PREFIX' in serve.env)],
  ['env built-ins BASE_URL MODE DEV PROD present', ['BASE_URL', 'MODE', 'DEV', 'PROD'].every((k) => k in serve.env)],
  ['define {} (user define)', json(serve.environments.client.define ?? {}) === '{}'],
  ['resolve.dedupe []', json(serve.resolve.dedupe) === '[]'],
  ['resolve.tsconfigPaths false', serve.resolve.tsconfigPaths === false],
  ['resolve.conditions client = module, browser, development|production', json(serve.resolve.conditions) === '["module","browser","development|production"]'],
  ['css.transformer "postcss"', serve.css.transformer === 'postcss'],
  ['oxc.jsx.development true in serve / false in build', serve.oxc.jsx.development === true && build.oxc.jsx.development === false],
  ['server.port 5173, strictPort false, host unset (-> localhost)', serve.server.port === 5173 && serve.server.strictPort === false && !serve.server.host],
  ['server.proxy undefined', serve.server.proxy === undefined],
  ['server.fs.strict true', serve.server.fs.strict === true],
  ['server.allowedHosts []', json(serve.server.allowedHosts) === '[]'],
  ['preview.port 4173', build.preview.port === 4173],
  ['build.target baseline-widely-available (resolved to chrome111 edge111 firefox114 safari16.4 ios16.4)', json(build.build.target) === '["chrome111","edge111","firefox114","safari16.4","ios16.4"]'],
  ['build.outDir "dist"', build.build.outDir === 'dist'],
  ['build.minify client "oxc"', client.build.minify === 'oxc'],
  ['build.minify ssr false', ssrEnv.build.minify === false],
  ['build.sourcemap false', build.build.sourcemap === false],
  ['build.rolldownOptions: user value {} -> resolved only adds platform; rollupOptions is an alias', json(client.build.rolldownOptions) === '{"platform":"browser"}' && build.build.rollupOptions === build.build.rolldownOptions],
  ['build.assetsInlineLimit 4096', build.build.assetsInlineLimit === 4096],
  ['build.manifest false', build.build.manifest === false],
  ['optimizeDeps.include []', json(build.optimizeDeps.include) === '[]'],
  ['ssr.target "node", ssr environment resolve.noExternal []', build.ssr.target === 'node' && json(ssrEnv.resolve.noExternal) === '[]'],
  ['environments: client always, ssr added for serve and for --ssr builds', !!client && !!ssrEnv && !!serve.environments.ssr && !build.environments.ssr],
]
const out = {
  viteVersion: version,
  envKeys: { serve: Object.keys(serve.env), build: Object.keys(build.env) },
  sample: {
    mode: [serve.mode, build.mode], base: serve.base, publicDir: serve.publicDir, cacheDir: serve.cacheDir, appType: serve.appType,
    envPrefix: serve.envPrefix, resolve: { conditions: serve.resolve.conditions, extensions: serve.resolve.extensions, tsconfigPaths: serve.resolve.tsconfigPaths },
    server: { port: serve.server.port, host: serve.server.host, fs: serve.server.fs }, preview: { port: build.preview.port },
    build: { target: build.build.target, outDir: build.build.outDir, minifyClient: client.build.minify, minifySsr: ssrEnv.build.minify, cssMinifyClient: client.build.cssMinify, cssMinifySsr: ssrEnv.build.cssMinify, assetsInlineLimit: build.build.assetsInlineLimit },
    ssr: build.ssr,
  },
}
mkdirSync(join(here, 'out'), { recursive: true })
writeFileSync(join(here, 'out', 'config-defaults.json'), JSON.stringify(out, null, 2))
console.log(`vite ${version}`)
let bad = 0
for (const [name, ok] of rows) {
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}`)
  if (!ok) bad++
}
rmSync(root, { recursive: true, force: true })
process.exit(bad ? 1 : 0)
