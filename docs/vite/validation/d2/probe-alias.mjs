// Probe 2 - d13: does `import '@/lib/greet'` resolve in Vite when ONLY tsconfig.json has "paths"?
// Each variant is tried twice: production build (Rolldown) and dev-server transform (vite:import-analysis).
// Variants: A no config; B resolve.tsconfigPaths:true; C resolve.alias {'@': src}.
// Observed with Vite 8.4.4: A builds (Rolldown resolver reads tsconfig) but the dev transform fails.
import { mkdirSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build, createServer, version } from 'vite'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, 'fixture-basic')
const firstLine = (e) => String(e.message ?? e).split('\n')[0].slice(0, 160)

async function attempt(label, extra) {
  const outDir = join(here, '.work', `dist-alias-${label}`)
  rmSync(outDir, { recursive: true, force: true })
  let buildFailure = null
  try {
    await build({ root, configFile: false, logLevel: 'silent', build: { outDir, emptyOutDir: true }, ...extra })
  } catch (e) {
    buildFailure = firstLine(e)
  }
  const files = buildFailure ? [] : readdirSync(join(outDir, 'assets'))
  rmSync(outDir, { recursive: true, force: true })

  let devFailure = null
  const server = await createServer({ root, configFile: false, logLevel: 'silent', server: { middlewareMode: true }, ...extra })
  try {
    await server.transformRequest('/src/main.ts')
  } catch (e) {
    devFailure = firstLine(e)
  }
  await server.close()
  return { label, buildOk: !buildFailure, buildFailure, devOk: !devFailure, devFailure, files: files.length }
}

const results = {
  vite: version,
  node: process.version,
  variants: [
    await attempt('A-no-config', {}),
    await attempt('B-tsconfigPaths', { resolve: { tsconfigPaths: true } }),
    await attempt('C-alias', { resolve: { alias: { '@': join(root, 'src') } } }),
  ],
}
for (const r of results.variants) {
  console.log(`${r.label}: build=${r.buildOk ? 'OK' : 'FAIL'} dev=${r.devOk ? 'OK' : 'FAIL'} ${r.devFailure ?? ''}`)
}
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'alias.json'), JSON.stringify(results, null, 2) + '\n')
