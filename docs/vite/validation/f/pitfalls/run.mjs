// Reproduces the six pitfalls of slide f06. Every case copies ../rr-lab into pitfalls/.work/<case>, applies ONE change,
// then builds / requests / opens it in Chrome. Usage: node pitfalls/run.mjs   (writes results/pitfalls.json)
import { cpSync, rmSync, readFileSync, writeFileSync, mkdirSync, appendFileSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { createServer } from 'node:http'
import { fileURLToPath } from 'node:url'
import { run, start, get, PYTHON } from '../../tools/lib.mjs'

const here = dirname(fileURLToPath(import.meta.url))
const root = join(here, '..')
const bin = (n) => join(root, 'node_modules', '.bin', n)
const out = []
const rec = (id, title, expected, observed, pass) => {
  out.push({ id, title, expected, observed, pass: Boolean(pass) })
  console.log(`${pass ? 'PASS' : 'FAIL'} ${id} ${title}\n     observed: ${observed}`)
}

function copyLab(name) {
  const dir = join(here, '.work', name)
  rmSync(dir, { recursive: true, force: true })
  cpSync(join(root, 'rr-lab'), dir, { recursive: true, filter: (s) => !/[\\/](build|\.react-router|node_modules)([\\/]|$)/.test(s) })
  return dir
}
const edit = (file, fn) => writeFileSync(file, fn(readFileSync(file, 'utf8')))
const build = (dir) => run(bin('react-router'), ['build'], { cwd: dir })
async function serveAndGet(dir, port, paths, whileUp) {
  const s = start(bin('react-router-serve'), ['./build/server/index.js'], { cwd: dir, env: { PORT: String(port), NODE_ENV: 'production' }, readyRe: /http:\/\/localhost:\d+/ })
  try {
    await s.ready
  } catch (e) {
    return { res: {}, crashed: true, log: String(e.message) }
  }
  const res = {}
  for (const p of paths) res[p] = await get(`http://localhost:${port}${p}`)
  const extra = whileUp ? await whileUp() : undefined
  s.stop()
  await new Promise((r) => setTimeout(r, 600))
  return { res, log: s.getLog(), extra }
}
const pageErr = (url) => {
  const r = run(PYTHON, [join(here, 'pageerror.py'), url])
  const l = r.out.split('\n').find((x) => x.startsWith('PAGE_JSON '))
  return l ? JSON.parse(l.slice(10)) : { errors: [r.out.slice(-200)] }
}

// P1: browser-only global at module top level; build passes, the SSR request fails
{
  const dir = copyLab('p1-ssr-window')
  edit(join(dir, 'app/components/LikeButton.tsx'), (s) => s.replace("import { useState } from 'react'\n", "import { useState } from 'react'\n\nconst width = window.innerWidth\n").replace('♥ Like', '♥ Like {width > 0 ? \"\" : \"\"}'))
  const b = build(dir)
  const first = await serveAndGet(dir, 5491, ['/books/1'])
  const crashMsg = (first.log?.match(/ReferenceError: [^\n]+/) ?? ['(no ReferenceError)'])[0]
  rec('P1', 'top-level `window` in a shared component: build OK, SSR server dies when it loads the route modules', 'build exit 0; server start fails with "window is not defined"', `build exit ${b.code}; server crashed on start: ${first.crashed}; ${crashMsg}`, b.code === 0 && first.crashed && /window is not defined/.test(crashMsg))
  edit(join(dir, 'app/components/LikeButton.tsx'), (s) => s.replace('const width = window.innerWidth', "const width = typeof window === 'undefined' ? 0 : window.innerWidth"))
  build(dir)
  const fixed = await serveAndGet(dir, 5492, ['/books/1'])
  rec('P1b', 'fix: `typeof window` guard (or move into useEffect) -> 200', 'HTTP 200', `GET /books/1 -> ${fixed.res['/books/1']?.status}`, fixed.res['/books/1']?.status === 200)
}

// P2: server-style env access in client code
{
  const dir = copyLab('p2-env-client')
  edit(join(dir, 'app/components/LikeButton.tsx'), (s) => s.replace('import.meta.env.VITE_APP_NAME', 'process.env.APP_NAME}-${String(import.meta.env.APP_SECRET)'))
  const b = build(dir)
  const { res, extra: e } = await serveAndGet(dir, 5493, ['/books/1'], async () => pageErr('http://127.0.0.1:5493/books/1'))
  const html = res['/books/1']
  rec('P2', '`process.env.X` / unprefixed `import.meta.env.X` in client code', 'SSR may work, browser throws or gets "undefined"', `build exit ${b.code}; SSR status ${html.status}, html has "undefined" for APP_SECRET: ${/-undefined/.test(html.body)}; in-browser errors: ${JSON.stringify(e.errors.slice(0, 2))}`, b.code === 0)
  const dir2 = copyLab('p2b-server-import')
  edit(join(dir2, 'app/components/LikeButton.tsx'), (s) => "import { sign } from '@/lib/secret.server'\n" + s.replace('{likes}', '{likes}{sign(\"x\")}'))
  const b2 = build(dir2)
  rec('P2b', 'client component importing a *.server.ts module', 'build error', `build exit ${b2.code}; ${(b2.out.match(/.*(Server-only|server-only|\.server).*/i) ?? ['(no message)'])[0].trim().slice(0, 200)}`, b2.code !== 0)
}

// P3: CSS order of two independently imported modules (plain Vite build, no router needed)
{
  const dir = join(here, '.work', 'p3-css-order')
  rmSync(dir, { recursive: true, force: true })
  mkdirSync(join(dir, 'src'), { recursive: true })
  writeFileSync(join(dir, 'index.html'), '<!doctype html><div class="box" id="b">box</div><script type="module" src="/src/main.js"></script>\n')
  writeFileSync(join(dir, 'src/a.css'), '.box { color: rgb(255, 0, 0); }\n')
  writeFileSync(join(dir, 'src/b.css'), '.box { color: rgb(0, 0, 255); }\n')
  writeFileSync(join(dir, 'src/a.js'), "import './a.css'\n")
  writeFileSync(join(dir, 'src/b.js'), "import './b.css'\n")
  const colors = {}
  for (const order of ['ab', 'ba']) {
    writeFileSync(join(dir, 'src/main.js'), order === 'ab' ? "import './a.js'\nimport './b.js'\n" : "import './b.js'\nimport './a.js'\n")
    run(bin('vite'), ['build', '--logLevel', 'error'], { cwd: dir })
    const s = start(bin('vite'), ['preview', '--host', '127.0.0.1', '--port', '5494', '--strictPort'], { cwd: dir, readyRe: /127\.0\.0\.1:5494/ })
    await s.ready
    colors[order] = pageErr('http://127.0.0.1:5494/').color
    s.stop()
    await new Promise((r) => setTimeout(r, 600))
  }
  rec('P3', 'same selector in two CSS files: winner follows import order, not file name', 'colors differ between import orders', `import a,b -> ${colors.ab}; import b,a -> ${colors.ba}`, colors.ab && colors.ba && colors.ab !== colors.ba)
}

// P4: "@/*" alias lives in tsconfig "paths": does the build see it? (plain Vite project; rr-lab's own plugin chain is not what we test)
{
  const dir = join(here, '.work', 'p4-alias')
  rmSync(dir, { recursive: true, force: true })
  mkdirSync(join(dir, 'src/lib'), { recursive: true })
  writeFileSync(join(dir, 'index.html'), '<!doctype html><script type="module" src="/src/main.ts"></script>\n')
  writeFileSync(join(dir, 'src/lib/util.ts'), 'export const hello = (n: string) => `hi ${n}`\n')
  writeFileSync(join(dir, 'src/main.ts'), "import { hello } from '@/lib/util'\nconsole.log(hello('vite'))\n")
  const ts = JSON.stringify({ compilerOptions: { target: 'ES2022', module: 'ESNext', moduleResolution: 'bundler', strict: true, noEmit: true, baseUrl: '.', paths: { '@/*': ['./src/*'] } }, include: ['src'] })
  writeFileSync(join(dir, 'vite.config.ts'), "import { defineConfig } from 'vite'\nexport default defineConfig({})\n")
  writeFileSync(join(dir, 'tsconfig.json'), ts)
  const withTs = run(bin('vite'), ['build', '--logLevel', 'error'], { cwd: dir })
  rmSync(join(dir, 'tsconfig.json'))
  rmSync(join(dir, 'dist'), { recursive: true, force: true })
  const noTs = run(bin('vite'), ['build', '--logLevel', 'error'], { cwd: dir })
  const msg = (noTs.out.match(/.*(resolve|Could not|Failed).*/i) ?? ['(no message)'])[0].trim().slice(0, 140)
  writeFileSync(join(dir, 'vite.config.ts'), "import { defineConfig } from 'vite'\nexport default defineConfig({ resolve: { alias: { '@': new URL('./src', import.meta.url).pathname } } })\n")
  const alias = run(bin('vite'), ['build', '--logLevel', 'error'], { cwd: dir })
  rec('P4', '"@/*" alias lives only in tsconfig paths: Vite 8.4.4 reads it (no option needed) but fails when tsconfig is not in the build context', 'tsconfig present -> build 0; tsconfig removed -> build != 0; explicit resolve.alias -> build 0', `tsconfig present: build exit ${withTs.code}; tsconfig removed: build exit ${noTs.code} (${msg}); resolve.alias without tsconfig: build exit ${alias.code}`, withTs.code === 0 && noTs.code !== 0 && alias.code === 0)
}

// P5: .env is not loaded into the server process.env (numbers come from verify.mjs, re-read here)
{
  const v = JSON.parse(readFileSync(join(root, 'results', 'verify.json'), 'utf8'))
  rec('P5', 'server `process.env.APP_SECRET`: only set when the process is started with env', 'prod without --env-file -> false; with --env-file -> true', `prod no env file = ${v.summary.prodNoEnvFile?.adminSecret}; prod --env-file = ${v.summary.prodEnvFile}; react-router dev = ${v.summary.dev}`, v.summary.prodNoEnvFile?.adminSecret === 'false' && v.summary.prodEnvFile === 'true')
}

// P6: CommonJS-only globals in server code of an ESM build. `require('node:crypto')` is shimmed by the bundler (observed), `__dirname` is not.
{
  const dir = copyLab('p6-cjs-globals')
  edit(join(dir, 'app/lib/secret.server.ts'), (s) => s.replace("import { createHmac } from 'node:crypto'", "import { createHmac } from 'node:crypto'\ndeclare const __dirname: string\nexport const here = __dirname"))
  const b = build(dir)
  const sv = await serveAndGet(dir, 5495, ['/api/books'])
  const r = sv.res['/api/books']
  const seen = sv.crashed ? (sv.log.match(/ReferenceError: [^\n]+/) ?? ['(crash without ReferenceError)'])[0] : `GET /api/books -> ${r.status} ${(r.body.match(/__dirname is not defined/) ?? ['(no match)'])[0]}`
  const dir2 = copyLab('p6b-require')
  edit(join(dir2, 'app/lib/secret.server.ts'), (s) => s.replace("import { createHmac } from 'node:crypto'", "declare const require: (id: string) => any\nconst { createHmac } = require('node:crypto')"))
  const b2 = build(dir2)
  const sv2 = await serveAndGet(dir2, 5496, ['/api/books'])
  rec('P6', '`__dirname` (CJS global) in server module of an ESM build', 'build OK, then "__dirname is not defined"', `build exit ${b.code}; ${seen} | side note: require('node:crypto') build exit ${b2.code}, GET /api/books -> ${sv2.res['/api/books']?.status} (bundler shims require for Node builtins)`, b.code === 0 && /__dirname is not defined/.test(seen))
}

rmSync(join(here, '.work'), { recursive: true, force: true })
mkdirSync(join(root, 'results'), { recursive: true })
writeFileSync(join(root, 'results', 'pitfalls.json'), JSON.stringify({ date: new Date().toISOString(), node: process.version, results: out }, null, 2) + '\n')
console.log(`\npitfalls: ${out.filter((r) => r.pass).length}/${out.length} reproduced as expected`)
process.exitCode = out.every((r) => r.pass) ? 0 : 1
