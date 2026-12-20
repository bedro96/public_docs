// (d) import.meta.env only exposes VITE_* keys; `define` replacements differ between dev and build.
// EXPECTED: dev: the module is served with an `import.meta.env = {...}` object containing only built-ins + VITE_PUBLIC
// (no SECRET_KEY); build: import.meta.env.* is statically replaced and the SECRET_KEY value appears nowhere.
// `define` (__APP_VERSION__): dev serves it as a global defined by /@vite/env (runtime assignment), build inlines the literal.
import { dev, build, fetcher, reporter, root } from './lib.mjs'

const r = reporter('d-env-define', 'import.meta.env exposure + define in dev vs build')
const define = { __APP_VERSION__: JSON.stringify('1.2.3-demo') }
const server = await dev(5404, { define })
const get = fetcher(5404)

const env = await get('/src/env.ts')
const envObj = /import\.meta\.env = (\{.*\});/.exec(env.text)?.[1]
const devEnv = envObj ? JSON.parse(envObj) : {}
r.info(`dev import.meta.env keys: ${Object.keys(devEnv).join(', ')}`)
r.ok('dev: import.meta.env contains VITE_PUBLIC', devEnv.VITE_PUBLIC === 'hello')
r.ok('dev: import.meta.env does NOT contain SECRET_KEY', !('SECRET_KEY' in devEnv) && !env.text.includes('nope-this-is-a-canary'))
r.ok('dev: built-in keys MODE/DEV/PROD/BASE_URL/SSR present', ['MODE', 'DEV', 'PROD', 'BASE_URL', 'SSR'].every((k) => k in devEnv))
r.ok('dev: define key kept as a free identifier in the module (not textually replaced)', /__APP_VERSION__/.test(env.text), (env.text.match(/export const version = .*/) ?? [''])[0])
const envClient = await get('/@vite/env')
r.ok('dev: /@vite/env assigns the define value to globalThis at runtime', /__APP_VERSION__/.test(envClient.text) && envClient.text.includes('1.2.3-demo'), (envClient.text.match(/.*__APP_VERSION__.*/) ?? [''])[0].trim().slice(0, 120))
await server.close()

const out = await build({
  root, configFile: false, logLevel: 'silent', define,
  build: { write: false, minify: false, lib: false, rolldownOptions: { input: { env: 'src/env.ts' } } },
})
const chunks = (Array.isArray(out) ? out[0] : out).output.filter((o) => o.type === 'chunk')
const code = chunks.map((c) => c.code).join('\n')
r.info(`build output of env.ts (minify:false):\n${code.split('\n').map((l) => '    ' + l).join('\n')}`)
r.ok('build: VITE_PUBLIC replaced statically with "hello"', /"hello"/.test(code) && !/import\.meta\.env/.test(code))
r.ok('build: SECRET_KEY value absent from the bundle', !code.includes('nope-this-is-a-canary'))
r.ok('build: SECRET_KEY lookup became undefined (no value)', /\bundefined\b/.test(code) || /console\.log\("hello"/.test(code))
r.ok('build: define replaced with the literal 1.2.3-demo', code.includes('"1.2.3-demo"') && !code.includes('__APP_VERSION__'))
r.done()
