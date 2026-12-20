// (h) manualChunks vs the Rolldown chunking option (real option name in Vite 8.4: output.codeSplitting.groups).
// EXPECTED: (1) rolldownOptions.output.codeSplitting.groups -> a `vendor-<hash>.js` chunk and a <link rel="modulepreload"> for it
// in index.html; (2) manualChunks as a FUNCTION still works with no runtime warning (type-level @deprecated only);
// (3) the Rollup-style manualChunks OBJECT form fails the build: 'the object form is not supported. Use "output.codeSplitting.groups" instead'.
import { readFileSync, readdirSync, rmSync } from 'node:fs'
import { join } from 'node:path'
import { build, reporter, root, checksDir } from './lib.mjs'

const r = reporter('h-chunking', 'manualChunks vs output.codeSplitting (Rolldown)')

async function run(label, output, key = 'rolldownOptions') {
  const outDir = join(checksDir, `dist-h-${label}`)
  rmSync(outDir, { recursive: true, force: true })
  const warnings = []
  const customLogger = {
    hasWarned: false, warnedMessages: new Set(), clearScreen() {}, hasErrorLogged: () => false,
    info() {}, error: (m) => warnings.push('error: ' + m), warn: (m) => warnings.push(m.replace(/\x1b\[[0-9;]*m/g, '').trim()), warnOnce: (m) => warnings.push(m.replace(/\x1b\[[0-9;]*m/g, '').trim()),
  }
  let failure = null
  try {
    await build({ root, configFile: false, customLogger, logLevel: 'warn', build: { outDir, emptyOutDir: true, [key]: { output } } })
  } catch (e) { failure = String(e.message ?? e).split('\n')[0] }
  const files = failure ? [] : readdirSync(join(outDir, 'assets')).filter((f) => f.endsWith('.js'))
  const html = failure ? '' : readFileSync(join(outDir, 'index.html'), 'utf8')
  const preloads = [...html.matchAll(/<link rel="modulepreload" crossorigin href="([^"]+)"/g)].map((m) => m[1].split('/').pop())
  rmSync(outDir, { recursive: true, force: true })
  return { files, preloads, warnings, failure }
}

const g1 = await run('codeSplitting', { codeSplitting: { groups: [{ name: 'vendor', test: /node_modules/ }] } })
r.info(`codeSplitting.groups -> files=${g1.files.join(', ')} | preload=${g1.preloads.join(', ')} | warnings=${JSON.stringify(g1.warnings)}`)
r.ok('output.codeSplitting.groups creates vendor-<hash>.js', g1.files.some((f) => f.startsWith('vendor-')))
r.ok('the vendor chunk is <link rel="modulepreload">ed from index.html (it is a static import of the entry)', g1.preloads.some((f) => f.startsWith('vendor-')))
r.ok('no warnings for the supported option', g1.warnings.length === 0)

const g2 = await run('manualChunks-fn', { manualChunks: (id) => (id.includes('node_modules') ? 'vendor' : undefined) })
r.info(`manualChunks(function) -> files=${g2.files.join(', ')} | warnings=${JSON.stringify(g2.warnings)} | failure=${g2.failure}`)
r.ok('manualChunks as a function: still produces a vendor chunk (compat shim)', g2.files.some((f) => f.startsWith('vendor-')))
r.info(`runtime warning for the deprecated function form: ${g2.warnings.length ? g2.warnings[0] : 'NONE emitted in 8.4.4 (deprecation is only a type-level @deprecated in rolldown\'s OutputOptions: "Please use output.codeSplitting instead"; ignored if codeSplitting is also set)'}`)

const g3 = await run('manualChunks-obj', { manualChunks: { vendor: ['react', 'lodash-es'] } })
r.info(`manualChunks(object) -> files=${g3.files.join(', ')} | warnings=${JSON.stringify(g3.warnings)} | failure=${g3.failure}`)
r.ok('manualChunks OBJECT form (Rollup style) is rejected by Rolldown with an explicit "use output.codeSplitting.groups" error', Boolean(g3.failure) && /object form is not supported/.test(g3.failure), g3.failure?.slice(0, 90))

const g4 = await run('rollupOptions', { codeSplitting: { groups: [{ name: 'vendor', test: /node_modules/ }] } }, 'rollupOptions')
r.info(`rollupOptions alias (deprecated name) -> files=${g4.files.join(', ')} | warnings=${JSON.stringify(g4.warnings)}`)
r.ok('build.rollupOptions is still accepted as an alias of build.rolldownOptions', g4.files.some((f) => f.startsWith('vendor-')))
r.done()
