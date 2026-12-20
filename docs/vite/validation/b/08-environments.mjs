// b14-b15: Environment API in 8.4.4 + SSR mechanics (runner.import in dev, build --ssr in prod)
import fs from 'node:fs'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { createBuilder, isRunnableDevEnvironment } from 'vite'
import { recorder, startDev, appRoot } from './lib.mjs'

const { log, save } = recorder('08-environments')
const { server } = await startDev(5608, { server: { middlewareMode: true, hmr: false } })

log('## server.environments (middlewareMode, default config)')
for (const [name, env] of Object.entries(server.environments)) {
  const o = env.config
  log(`  ${name.padEnd(7)} class=${env.constructor.name} consumer=${o.consumer} runnable=${isRunnableDevEnvironment(env)} plugins=${env.plugins.length}`)
  log(`          resolve.conditions=${JSON.stringify(o.resolve.conditions)}`)
  log(`          resolve.externalConditions=${JSON.stringify(o.resolve.externalConditions)} noDiscovery=${o.optimizeDeps.noDiscovery}`)
}

const ssr = server.environments.ssr
log('\n## same virtual module, different environment: virtual:build-info `env` (plugin reads this.environment.name)')
const mod = await ssr.runner.import('/src/entry-server.tsx')
const html = mod.render()
log('ssr.runner.import("/src/entry-server.tsx").render() ->')
const flat = html.replace(/<!-- -->/g, '').replace(/src="data:[^"]*"/g, 'src="data:…"')
log(flat.slice(0, 260), '…')
log('h1 shows (ssr):', flat.includes('(ssr)'), '| shows (client):', flat.includes('(client)'))
log('\nssr module graph URLs:', [...ssr.moduleGraph.urlToModuleMap.keys()].filter((u) => u.startsWith('/')).join(', '))
log('client module graph size (nobody requested anything):', server.environments.client.moduleGraph.urlToModuleMap.size)
log('ssrLoadModule still exists in 8.4.4:', typeof server.ssrLoadModule)
const viaLegacy = await server.ssrLoadModule('/src/entry-server.tsx')
log('ssrLoadModule result has render():', typeof viaLegacy.render)
await server.close()

delete process.env.NODE_ENV // createServer() sets it to 'development'; a production build must start clean
log('\n## production: vite build --ssr src/entry-server.tsx --outDir dist-ssr')
const r = spawnSync(path.join(appRoot, 'node_modules/.bin/vite'), ['build', '--ssr', 'src/entry-server.tsx', '--outDir', 'dist-ssr'], { cwd: appRoot, encoding: 'utf8' })
log((r.stdout + r.stderr).replace(/\x1b\[[0-9;]*m/g, '').trim())
const ssrDir = path.join(appRoot, 'dist-ssr')
for (const f of fs.readdirSync(ssrDir, { recursive: true }).sort()) {
  const full = path.join(ssrDir, f)
  if (fs.statSync(full).isFile()) log(' ', f.padEnd(36), fs.statSync(full).size, 'B')
}
const entry = fs.readFileSync(path.join(ssrDir, 'entry-server.js'), 'utf8')
log('\ndist-ssr/entry-server.js: first import lines (deps stay external):')
for (const l of entry.split('\n').filter((l) => /^import /.test(l)).slice(0, 6)) log('  ', l)
log('lines in file:', entry.split('\n').length, '(minify off for SSR build)')
const prod = await import(path.join(ssrDir, 'entry-server.js'))
log('node import("dist-ssr/entry-server.js").render() ->', prod.render().replace(/<!-- -->/g, '').replace(/src="data:[^"]*"/g, 'src="data:…"').slice(0, 200), '…')
fs.rmSync(ssrDir, { recursive: true, force: true })

log('\n## build every environment: createBuilder({ builder: {} }) (vite build --app)')
const builder = await createBuilder({
  root: appRoot,
  configFile: path.join(appRoot, 'vite.config.ts'),
  logLevel: 'silent',
  builder: {},
  environments: { ssr: { build: { outDir: 'dist-app/server', rolldownOptions: { input: 'src/entry-server.tsx' } } } },
  build: { outDir: 'dist-app/client' },
})
log('builder.environments:', Object.keys(builder.environments).join(', '))
await builder.buildApp()
for (const f of fs.readdirSync(path.join(appRoot, 'dist-app'), { recursive: true }).sort()) {
  if (fs.statSync(path.join(appRoot, 'dist-app', f)).isFile() && !f.endsWith('.map')) log(' ', f)
}
fs.rmSync(path.join(appRoot, 'dist-app'), { recursive: true, force: true })
save()
process.exit(0)
