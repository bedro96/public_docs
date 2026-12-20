// b10-b11: real `vite build` CLI output, dist tree, manifest, dynamic-import preload wrapper, vendor split
import fs from 'node:fs'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import { recorder, appRoot } from './lib.mjs'

const { log, save } = recorder('05-build')
const bin = path.join(appRoot, 'node_modules/.bin/vite')
const run = (args) => {
  const t = performance.now()
  const r = spawnSync(bin, args, { cwd: appRoot, encoding: 'utf8' })
  return { out: (r.stdout + r.stderr).replace(/\x1b\[[0-9;]*m/g, ''), ms: Math.round(performance.now() - t) }
}
const tree = (dir, prefix = '') => {
  for (const f of fs.readdirSync(dir).sort()) {
    const full = path.join(dir, f)
    if (fs.statSync(full).isDirectory()) {
      log(prefix + f + '/')
      tree(full, prefix + '  ')
    } else log(prefix + f.padEnd(34 - prefix.length), String(fs.statSync(full).size).padStart(8), 'B')
  }
}

fs.rmSync(path.join(appRoot, 'dist'), { recursive: true, force: true })
log('$ vite build --manifest   (vite 8.4.4 / rolldown 1.5.1, Node ' + process.version + ')')
const a = run(['build', '--manifest'])
log(a.out.trim())
log('wall clock incl. node start:', a.ms, 'ms (first run)')
const times = []
for (let i = 0; i < 2; i++) times.push(run(['build', '--manifest']).ms)
log('2 more runs, wall clock ms:', times.join(', '))

log('\n## dist/ tree')
tree(path.join(appRoot, 'dist'))

log('\n## dist/index.html')
log(fs.readFileSync(path.join(appRoot, 'dist/index.html'), 'utf8').trim())

const man = JSON.parse(fs.readFileSync(path.join(appRoot, 'dist/.vite/manifest.json'), 'utf8'))
log('\n## dist/.vite/manifest.json (keys -> file, isEntry, isDynamicEntry, imports, css)')
for (const [k, v] of Object.entries(man)) {
  log(' ', k.padEnd(28), '->', v.file, v.isEntry ? 'entry' : '', v.isDynamicEntry ? 'dynamic' : '', v.imports ? 'imports=' + JSON.stringify(v.imports) : '', v.css ? 'css=' + JSON.stringify(v.css) : '')
}

const entry = fs.readdirSync(path.join(appRoot, 'dist/assets')).find((f) => /^index-.*\.js$/.test(f))
const js = fs.readFileSync(path.join(appRoot, 'dist/assets', entry), 'utf8')
log('\n## entry chunk ' + entry + ': dynamic import wrapper / glob / define / env')
for (const re of [/[A-Za-z_$]{1,12}\(\(\)=>import\(`\.\/Details[^)]{0,40}\)[^;]{0,60}/, /\.\/content\/hello\.md[^,]{0,40}/, /v?1\.2\.3/, /BookshelfProd/, /rebeccapurple|#639/]) {
  const m = re.exec(js)
  log(' ', String(re).padEnd(34), m ? '=> ' + m[0].slice(0, 150) : '(not found)')
}
log('  secret canary "do-not-leak-canary" in any dist file:', fs.readdirSync(path.join(appRoot, 'dist/assets')).some((f) => fs.readFileSync(path.join(appRoot, 'dist/assets', f), 'utf8').includes('do-not-leak')))
const css = fs.readFileSync(path.join(appRoot, 'dist/assets', fs.readdirSync(path.join(appRoot, 'dist/assets')).find((f) => f.endsWith('.css'))), 'utf8')
log('  dist css:', css.trim().slice(0, 200))

log('\n## vendor split: vite build --config vite.config.split.ts (build.rolldownOptions.output.codeSplitting.groups)')
fs.rmSync(path.join(appRoot, 'dist-split'), { recursive: true, force: true })
const b = run(['build', '--config', 'vite.config.split.ts'])
log(b.out.trim())
log('\n## dist-split/ tree')
tree(path.join(appRoot, 'dist-split/assets'))

log('\n## object-form manualChunks via the deprecated rollupOptions alias: vite build --config vite.config.manual.ts')
fs.rmSync(path.join(appRoot, 'dist-manual'), { recursive: true, force: true })
const c = run(['build', '--config', 'vite.config.manual.ts'])
log(c.out.trim().split('\n').filter((l) => !/^\s+at /.test(l)).slice(0, 14).join('\n'))
fs.rmSync(path.join(appRoot, 'dist-manual'), { recursive: true, force: true })
fs.rmSync(path.join(appRoot, 'dist-split'), { recursive: true, force: true })
save()
process.exit(0)
