// Probe 1 - defaults that the config slide (d12) talks about, read from Vite's own resolved config.
// EXPECTED (Vite 8.4.4): base '/', outDir 'dist', envPrefix 'VITE_', assetsInlineLimit 4096,
// server.port 5173, resolve.tsconfigPaths false, build.manifest false, build.sourcemap false.
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { resolveConfig, version } from 'vite'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, 'fixture-basic')
const cfg = await resolveConfig({ root, configFile: false, logLevel: 'error' }, 'build')

const out = {
  vite: version,
  node: process.version,
  base: cfg.base,
  outDir: cfg.build.outDir,
  envPrefix: cfg.envPrefix,
  assetsInlineLimit: cfg.build.assetsInlineLimit,
  cssCodeSplit: cfg.build.cssCodeSplit,
  minify: cfg.build.minify,
  target: cfg.build.target,
  manifest: cfg.build.manifest,
  sourcemap: cfg.build.sourcemap,
  serverPort: cfg.server.port,
  tsconfigPaths: cfg.resolve.tsconfigPaths,
  aliasCount: cfg.resolve.alias.length,
}
console.log(JSON.stringify(out, null, 2))
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'config.json'), JSON.stringify(out, null, 2) + '\n')
