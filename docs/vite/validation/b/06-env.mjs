// b12: .env loading order, VITE_ prefix filtering, dev vs build treatment of import.meta.env and define
import fs from 'node:fs'
import path from 'node:path'
import { build, loadEnv, resolveConfig } from 'vite'
import { recorder, startDev, get, appRoot, here } from './lib.mjs'

const { log, save } = recorder('06-env')

const dir = path.join(here, '.tmp-env')
fs.rmSync(dir, { recursive: true, force: true })
fs.mkdirSync(dir)
const w = (f, s) => fs.writeFileSync(path.join(dir, f), s)
w('.env', 'VITE_A=.env\nVITE_B=.env\nVITE_C=.env\nVITE_D=.env\nDB_PASSWORD=from-.env\n')
w('.env.local', 'VITE_B=.env.local\nVITE_C=.env.local\nVITE_D=.env.local\n')
w('.env.production', 'VITE_C=.env.production\nVITE_D=.env.production\n')
w('.env.production.local', 'VITE_D=.env.production.local\n')

log('## loadEnv(mode, dir, prefix): files in this folder: .env, .env.local, .env.production, .env.production.local')
log("loadEnv('production', dir, 'VITE_') =>", loadEnv('production', dir, 'VITE_'))
log("loadEnv('development', dir, 'VITE_') =>", loadEnv('development', dir, 'VITE_'))
const unfiltered = loadEnv('production', dir, '')
log("loadEnv('production', dir, '')      => keys incl. DB_PASSWORD:", 'DB_PASSWORD' in unfiltered, '| total keys', Object.keys(unfiltered).length, '(prefix \'\' also pulls in real process.env; values not printed)')
process.env.VITE_A = 'from-shell'
log("with process.env.VITE_A='from-shell' =>", loadEnv('production', dir, 'VITE_').VITE_A, '(real environment variable wins over every file)')
delete process.env.VITE_A
fs.rmSync(dir, { recursive: true, force: true })

try {
  await resolveConfig({ root: appRoot, envPrefix: '' }, 'build')
  log("envPrefix: '' => accepted")
} catch (e) {
  log("envPrefix: '' => throws:", e.message.split('\n')[0])
}

log('\n## dev: what the browser receives (src/App.tsx) and the global define shim (/@vite/env)')
const { server, base } = await startDev(5606, {})
const app = (await get(base + '/src/App.tsx')).text
const head = app.split('\n')[0]
log('import.meta.env literal :', /import\.meta\.env = (\{[^}]*\})/.exec(head)?.[1])
log('contains SECRET_TOKEN in dev module?', app.includes('SECRET_TOKEN'), '| contains do-not-leak?', app.includes('do-not-leak'))
log('App.tsx still has the identifier __APP_VERSION__ in dev:', /__APP_VERSION__/.test(app))
const envMod = (await get(base + '/node_modules/vite/dist/client/env.mjs')).text
log('/@vite/env (env.mjs) define lines:')
for (const l of envMod.split('\n')) if (/defines|__APP_VERSION__|globalThis\[key\]/.test(l)) log('  ', l.trim())
await server.close()

delete process.env.NODE_ENV // createServer() sets it to 'development'; a production build must start clean
log('\n## build (mode=production): same app, output inspected in memory')
const out = await build({ root: appRoot, configFile: path.join(appRoot, 'vite.config.ts'), logLevel: 'silent', build: { write: false } })
const chunks = (Array.isArray(out) ? out[0] : out).output.filter((o) => o.type === 'chunk')
const all = chunks.map((c) => c.code).join('\n')
log('contains BookshelfProd (.env.production wins over .env):', all.includes('BookshelfProd'))
log('contains "Bookshelf" from .env only:', /"Bookshelf"/.test(all))
log('contains do-not-leak-canary (SECRET_TOKEN, no VITE_ prefix):', all.includes('do-not-leak'))
log('contains identifier __APP_VERSION__ / import.meta.env:', /__APP_VERSION__/.test(all), /import\.meta\.env/.test(all))
log('define replaced statically: found string 1.2.3 ->', /1\.2\.3/.exec(all)?.[0])

save()
process.exit(0)
