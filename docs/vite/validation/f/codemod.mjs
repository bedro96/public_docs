// Mechanical part of the Next.js -> React Router (Vite 8) migration (slides f03/f05).
// Applies 5 regex rules to every source file of ../nextjs16-app. A file is written to rr-lab/app/
// only when NO Next-only construct is left after the rules ("auto"); everything else is listed as "manual".
// Usage: node codemod.mjs
import { readdirSync, readFileSync, statSync, writeFileSync, mkdirSync, copyFileSync } from 'node:fs'
import { join, relative, dirname, extname } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const src = join(here, '..', 'nextjs16-app')
const out = join(here, 'rr-lab', 'app')
const SKIP = new Set(['node_modules', '.next', 'dist', 'build'])

const walk = (d) =>
  readdirSync(d).flatMap((n) => {
    if (SKIP.has(n) || n.startsWith('.')) return []
    const p = join(d, n)
    return statSync(p).isDirectory() ? walk(p) : [p]
  })

// target path in rr-lab (null = not part of the app, e.g. config files)
function target(rel) {
  if (rel === 'lib/secret.ts') return 'lib/secret.server.ts' // rule 4: .server module convention
  if (rel.startsWith('lib/') || rel.startsWith('components/') || rel.startsWith('assets/')) return rel
  if (rel === 'app/globals.css') return 'app.css'
  if (rel === 'app/page.module.css') return 'routes/home.module.css'
  return null
}

const RULES = [
  ['R1 remove "use client" (no server/client split in a Vite app)', (s) => s.replace(/^\s*['"]use client['"]\s*;?\s*\n+/m, '')],
  ['R2 process.env.NEXT_PUBLIC_X -> import.meta.env.VITE_X', (s) => s.replace(/process\.env\.NEXT_PUBLIC_(\w+)/g, 'import.meta.env.VITE_$1')],
  ['R3 next/link <Link href> -> react-router <Link to>', (s) =>
    /from ['"]next\/link['"]/.test(s)
      ? s.replace(/import Link from ['"]next\/link['"]/, "import { Link } from 'react-router'").replace(/<Link(\s[^>]*?)\bhref=/g, '<Link$1to=')
      : s],
  ['R4 remove import "server-only" (file renamed *.server.ts instead)', (s) => s.replace(/^import ['"]server-only['"]\s*\n/m, '')],
  ['R5 @/lib/secret -> @/lib/secret.server', (s) => s.replace(/@\/lib\/secret(['"])/g, '@/lib/secret.server$1')],
]

// Constructs that no regex rule can translate: the file needs a human.
const RESIDUAL = [
  [/from ['"]next(\/[\w-]+)*['"]/, 'next/* import left'],
  [/^\s*['"]use (server|cache)['"]/m, '"use server"/"use cache" directive'],
  [/@\/app\/actions/, 'imports a Server Action'],
  [/\bexport (default )?(async )?function (generateStaticParams|generateMetadata)/, 'Next route convention'],
  [/export const metadata/, 'Next metadata export'],
  [/export default (async )?function \w*(Page|Layout)/, 'App Router page/layout (needs loader/route module)'],
  [/export async function (GET|POST)\b/, 'route handler (GET/POST) -> resource route loader/action'],
]

const report = { auto: [], manual: [], ruleHits: Object.fromEntries(RULES.map(([n]) => [n, 0])), changedLines: 0 }
for (const f of walk(src)) {
  const rel = relative(src, f).split('\\').join('/')
  const ext = extname(f)
  const dest = target(rel)
  if (!/\.(tsx?|jsx?)$/.test(ext)) {
    if (dest) {
      mkdirSync(dirname(join(out, dest)), { recursive: true })
      copyFileSync(f, join(out, dest))
      report.auto.push({ file: rel, to: `app/${dest}`, note: 'copied as is' })
    }
    continue
  }
  if (/(verify\.mjs|next-env\.d\.ts|next\.config\.ts)$/.test(rel)) continue
  const before = readFileSync(f, 'utf8')
  let after = before
  const hits = []
  for (const [name, fn] of RULES) {
    const next = fn(after)
    if (next !== after) {
      hits.push(name.split(' ')[0])
      report.ruleHits[name]++
    }
    after = next
  }
  const changed = before.split('\n').filter((l, i) => l !== after.split('\n')[i]).length
  const residual = RESIDUAL.filter(([re]) => re.test(after)).map(([, why]) => why)
  if (dest && residual.length === 0) {
    mkdirSync(dirname(join(out, dest)), { recursive: true })
    writeFileSync(join(out, dest), after)
    report.changedLines += changed
    report.auto.push({ file: rel, to: `app/${dest}`, rules: hits, lines: before.split('\n').length })
  } else {
    report.manual.push({ file: rel, why: residual.length ? residual : ['no target mapping'], rulesThatWouldApply: hits })
  }
}

console.log(`AUTO   (${report.auto.length}):`)
for (const a of report.auto) console.log(`  ${a.file.padEnd(32)} -> ${a.to.padEnd(36)} ${a.rules?.join(',') ?? a.note}`)
console.log(`MANUAL (${report.manual.length}):`)
for (const m of report.manual) console.log(`  ${m.file.padEnd(32)} ${m.why.join(' | ')}`)
console.log('rule hits:', JSON.stringify(report.ruleHits, null, 1))
mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'codemod.json'), JSON.stringify(report, null, 2) + '\n')
