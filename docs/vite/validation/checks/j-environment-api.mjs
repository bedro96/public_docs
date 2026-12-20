// (j) Environment API: two environments + a module runner executing server code.
// EXPECTED: server.environments has client, ssr and a custom `edge` environment; each has its own module graph and its own
// config (resolve.conditions / define); ssr + edge are RunnableDevEnvironments whose `runner.import()` executes code inside
// this Node process with import.meta.env.SSR === true; the same module imported in two environments gets two different
// instances; and `future.removeSsrLoadModule: 'warn'` warns when the legacy server.ssrLoadModule is called.
import { createRunnableDevEnvironment, isRunnableDevEnvironment, createServer } from 'vite'
import { reporter, root } from './lib.mjs'
import { writeFileSync, rmSync } from 'node:fs'
import { join } from 'node:path'

const r = reporter('j-environment-api', 'Environment API: environments + module runner')
const probe = join(root, 'src/env-probe.ts')
writeFileSync(probe, `declare const __ENV_NAME__: string
export const info = { ssr: import.meta.env.SSR, name: __ENV_NAME__, counter: (globalThis as any).__n = ((globalThis as any).__n ?? 0) + 1 }
export const state = { calls: 0 }
export const bump = () => ++state.calls
`)
const warnings = []
const customLogger = {
  hasWarned: false, warnedMessages: new Set(), clearScreen() {}, hasErrorLogged: () => false,
  info() {}, error: (m) => warnings.push(m), warn: (m) => warnings.push(m), warnOnce: (m) => warnings.push(m),
}
try {
  const server = await createServer({
    root, configFile: false, customLogger, logLevel: 'info', clearScreen: false,
    server: { middlewareMode: true },
    appType: 'custom',
    future: { removeSsrLoadModule: 'warn' },
    define: { __ENV_NAME__: '"default"' },
    environments: {
      ssr: { define: { __ENV_NAME__: '"ssr"' } },
      edge: {
        // a custom server-like environment: its own conditions, define and module graph
        define: { __ENV_NAME__: '"edge"' },
        resolve: { conditions: ['edge-light', 'worker'], noExternal: true },
        dev: { createEnvironment: (name, config) => createRunnableDevEnvironment(name, config) },
      },
    },
  })
  const envs = server.environments
  r.info(`environment names: ${Object.keys(envs).join(', ')}`)
  r.ok('client, ssr and custom edge environments exist', ['client', 'ssr', 'edge'].every((n) => n in envs))
  r.ok('client is NOT runnable (code goes to the browser); ssr and edge are runnable', !isRunnableDevEnvironment(envs.client) && isRunnableDevEnvironment(envs.ssr) && isRunnableDevEnvironment(envs.edge))
  r.ok('per-environment config: resolve.conditions differ', JSON.stringify(envs.edge.config.resolve.conditions) !== JSON.stringify(envs.ssr.config.resolve.conditions), `edge=${JSON.stringify(envs.edge.config.resolve.conditions)} ssr=${JSON.stringify(envs.ssr.config.resolve.conditions)}`)
  r.ok('every environment has its own module graph instance', new Set(Object.values(envs).map((e) => e.moduleGraph)).size === 3)

  const ssr = await envs.ssr.runner.import('/src/env-probe.ts')
  const edge = await envs.edge.runner.import('/src/env-probe.ts')
  r.info(`ssr module -> ${JSON.stringify(ssr.info)} ; edge module -> ${JSON.stringify(edge.info)}`)
  r.ok('runner.import() executed TS in the Node process with import.meta.env.SSR === true', ssr.info.ssr === true && edge.info.ssr === true)
  r.ok('per-environment define applied: ssr -> "ssr", edge -> "edge"', ssr.info.name === 'ssr' && edge.info.name === 'edge')
  r.ok('same file = two independent module instances (state is not shared between environments)', (ssr.bump(), ssr.bump(), ssr.state.calls === 2 && edge.state.calls === 0))
  const again = await envs.ssr.runner.import('/src/env-probe.ts')
  r.ok('importing again in the same runner returns the cached instance', again === ssr)

  let legacy = await server.ssrLoadModule('/src/env-probe.ts')
  r.ok('legacy server.ssrLoadModule still works in 8.4.4', legacy?.info?.ssr === true)
  const warned = warnings.join('\n').replace(/\x1b\[[0-9;]*m/g, '')
  r.info(`captured while calling ssrLoadModule with future.removeSsrLoadModule:'warn': ${JSON.stringify(warned.trim().slice(0, 200))}`)
  r.ok("future.removeSsrLoadModule:'warn' prints a message saying ssrLoadModule is replaced with the Environment Runner", /ssrLoadModule/.test(warned) && /runner/i.test(warned))
  await server.close()
} finally {
  rmSync(probe, { force: true })
}
r.done()
