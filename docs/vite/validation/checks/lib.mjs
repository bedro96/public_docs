// Helpers shared by the check scripts (each script is still runnable on its own).
import { createServer, build } from 'vite'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const checksDir = dirname(fileURLToPath(import.meta.url))
export const root = join(checksDir, 'fixture')
export { createServer, build }

export function reporter(id, title) {
  console.log(`CHECK ${id}: ${title}`)
  let failed = 0
  return {
    ok(name, pass, detail = '') {
      if (!pass) failed++
      console.log(`  ${pass ? 'PASS' : 'FAIL'} ${name}${detail ? `  [${detail}]` : ''}`)
    },
    info(text) { console.log(`  INFO ${text}`) },
    done() {
      console.log(`RESULT ${id} ${failed ? 'FAIL' : 'PASS'}`)
      process.exit(failed ? 1 : 0)
    },
  }
}

export async function dev(port, config = {}) {
  const { server: serverOpts, plugins, ...rest } = config
  const server = await createServer({
    root,
    configFile: false,
    logLevel: 'error',
    clearScreen: false,
    plugins,
    ...rest,
    server: { host: '127.0.0.1', port, strictPort: true, ...serverOpts },
  })
  await server.listen()
  return server
}

export const fetcher = (port) => async (path, init) => {
  const res = await fetch(`http://127.0.0.1:${port}${path}`, init)
  return { status: res.status, headers: res.headers, text: await res.text() }
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

export const virtualDemo = () => ({
  name: 'virtual-demo',
  resolveId(id) { if (id === 'virtual:demo') return '\0virtual:demo' },
  load(id) { if (id === '\0virtual:demo') return 'export default "hello from a virtual module"' },
})
