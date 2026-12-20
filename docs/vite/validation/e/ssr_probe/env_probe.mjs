// Probe for slide e07: what does the Environment API expose in a middlewareMode server?
// Run from a copy of ../../vite-ssr (see ../run_ssr.sh).
import { createServer, isRunnableDevEnvironment, version } from 'vite'

const vite = await createServer({ server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' })
console.log('vite', version)
console.log('environments:', Object.keys(vite.environments).join(', '))
for (const [name, env] of Object.entries(vite.environments)) {
  console.log(`  ${name}: runnable=${isRunnableDevEnvironment(env)} consumer=${env.config.consumer}`)
}
const ssr = vite.environments.ssr
const t0 = performance.now()
const mod = await ssr.runner.import('/src/entry-server.tsx')
console.log('ssr.runner.import ->', Object.keys(mod).join(', '), `(${Math.round(performance.now() - t0)} ms, first import incl. transform)`)
const req = new Request('http://localhost/about')
const result = await mod.render(req)
console.log('render(/about) ->', result.kind, 'status', result.status)
console.log('module graph (ssr) size:', ssr.moduleGraph.idToModuleMap.size, '| (client):', vite.environments.client.moduleGraph.idToModuleMap.size)
await vite.close()
