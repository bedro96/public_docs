// d11 evidence: greps the BUILD OUTPUT of each Bookshelf stack for the server-only secret value.
// The secret is read from the project's own .env/.env.local and is NEVER printed (only counts and file names).
// Usage: node env-leak-check.mjs   (build every project first; reads only, writes results/env-leak.json)
import fs from 'node:fs'
import path from 'node:path'

const here = import.meta.dirname
const ROOT = path.resolve(here, '..')
const OUT = path.join(here, 'results')
fs.mkdirSync(OUT, { recursive: true })

const targets = [
  { app: 'nextjs16-app', stack: 'Next.js 16.4.6', secretKey: 'APP_SECRET', publicKey: 'NEXT_PUBLIC_APP_NAME',
    dirs: ['.next/static', '.next/server'] },
  { app: 'vite-spa', stack: 'Vite 8.4.4 + React Router 8 (library) + Hono API', secretKey: 'API_SECRET', publicKey: 'VITE_APP_NAME',
    dirs: ['dist'] },
  { app: 'vite-ssr', stack: 'Vite 8.4.4 hand-rolled SSR (middlewareMode)', secretKey: 'API_SECRET', publicKey: 'VITE_APP_NAME',
    dirs: ['dist/client', 'dist/server'] },
  { app: 'vite-rr7', stack: 'Vite 8.4.4 + React Router 8.5.5 framework mode', secretKey: 'API_SECRET', publicKey: 'VITE_APP_NAME',
    dirs: ['build/client', 'build/server'] },
]

function readEnv(app) {
  const env = {}
  for (const f of ['.env', '.env.local']) {
    const p = path.join(ROOT, app, f)
    if (!fs.existsSync(p)) continue
    for (const line of fs.readFileSync(p, 'utf8').split('\n')) {
      const m = /^([A-Z0-9_]+)=(.*)$/.exec(line.trim())
      if (m) env[m[1]] = m[2].replace(/^["']|["']$/g, '')
    }
  }
  return env
}

function* walk(dir) {
  if (!fs.existsSync(dir)) return
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name)
    if (e.isDirectory()) yield* walk(p)
    else yield p
  }
}

const results = []
for (const t of targets) {
  const env = readEnv(t.app)
  const secret = env[t.secretKey]
  const pub = env[t.publicKey]
  if (!secret || secret.length < 8 || !pub) {
    results.push({ app: t.app, error: `missing ${t.secretKey}/${t.publicKey} in .env (or secret too short for a meaningful grep)` })
    continue
  }
  const secretBuf = Buffer.from(secret)
  const pubBuf = Buffer.from(pub)
  const keyBuf = Buffer.from(t.secretKey)
  const r = { app: t.app, stack: t.stack, dirs: {}, secretValueFiles: 0, secretIdentifierFiles: [], publicValueFiles: [] }
  for (const d of t.dirs) {
    let files = 0
    let bytes = 0
    let exists = fs.existsSync(path.join(ROOT, t.app, d))
    for (const f of walk(path.join(ROOT, t.app, d))) {
      const buf = fs.readFileSync(f)
      files++
      bytes += buf.length
      const rel = path.relative(path.join(ROOT, t.app), f)
      if (buf.includes(secretBuf)) { r.secretValueFiles++; r.secretLeakedIn = [...(r.secretLeakedIn ?? []), rel] }
      if (buf.includes(keyBuf)) r.secretIdentifierFiles.push(rel)
      if (buf.includes(pubBuf)) r.publicValueFiles.push(rel)
    }
    r.dirs[d] = { exists, files, kiB: Math.round(bytes / 1024) }
  }
  // Client-visible directories vs server-only ones, for the slide table.
  const isClient = (rel) => /^(\.next\/static|dist\/client|dist\/(assets|index\.html)|build\/client)/.test(rel) || rel === 'dist/index.html'
  r.secretIdentifierInClient = r.secretIdentifierFiles.filter(isClient).length
  r.secretIdentifierInServer = r.secretIdentifierFiles.length - r.secretIdentifierInClient
  r.publicValueInClient = r.publicValueFiles.filter(isClient).length
  results.push(r)
}

const report = { generatedAt: new Date().toISOString(), node: process.version, note: 'secret value never printed; counts only', results }
fs.writeFileSync(path.join(OUT, 'env-leak.json'), JSON.stringify(report, null, 2) + '\n')
for (const r of results) {
  if (r.error) { console.log(`${r.app}: ERROR ${r.error}`); continue }
  const dirs = Object.entries(r.dirs).map(([d, v]) => `${d}(${v.files} files)`).join(' ')
  console.log(`${r.app}: secret VALUE in ${r.secretValueFiles} file(s)${r.secretLeakedIn ? ' -> ' + r.secretLeakedIn.join(',') : ''}; ` +
    `identifier ${r.secretIdentifierInClient} client / ${r.secretIdentifierInServer} server file(s); ` +
    `public name inlined in ${r.publicValueInClient} client file(s) [${dirs}]`)
}
process.exit(results.some((r) => r.error || r.secretValueFiles > 0) ? 1 : 0)
