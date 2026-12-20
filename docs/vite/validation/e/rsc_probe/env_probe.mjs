// Lists the Vite environments that @vitejs/plugin-rsc registers (dev server, middlewareMode, no HTTP listener).
import { createServer, isRunnableDevEnvironment } from 'vite'

const server = await createServer({ server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' })
for (const [name, env] of Object.entries(server.environments)) {
  console.log(`${name}: consumer=${env.config.consumer} runnable=${isRunnableDevEnvironment(env)}`)
}
await new Promise((r) => setTimeout(r, 2000))
await server.close()
