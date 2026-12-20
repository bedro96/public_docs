// Playbook step 0 (slide f03): inventory the Next.js app BEFORE touching anything.
// Usage: node inventory.mjs [path-to-next-app]   (default: ../nextjs16-app)
import { readdirSync, readFileSync, statSync, writeFileSync, mkdirSync } from 'node:fs'
import { join, relative, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const root = process.argv[2] ?? join(here, '..', 'nextjs16-app')
const SKIP = new Set(['node_modules', '.next', 'dist', 'build'])

function walk(dir) {
  return readdirSync(dir).flatMap((n) => {
    if (SKIP.has(n) || n.startsWith('.')) return []
    const p = join(dir, n)
    return statSync(p).isDirectory() ? walk(p) : [p]
  })
}

const files = walk(root).filter((f) => /\.(tsx?|jsx?)$/.test(f) && !/(verify\.mjs|next-env\.d\.ts)$/.test(f))
const imports = {} // module -> {count, files:Set}
const directives = { 'use client': [], 'use server': [], 'use cache': [] }
const envUses = {}
const routeFiles = []

for (const f of files) {
  const rel = relative(root, f)
  const src = readFileSync(f, 'utf8')
  for (const m of src.matchAll(/from\s+['"](next(?:\/[\w-]+)*|server-only)['"]/g)) {
    const e = (imports[m[1]] ??= { count: 0, files: new Set() })
    e.count++
    e.files.add(rel)
  }
  for (const d of Object.keys(directives)) if (new RegExp(`^\\s*['"]${d}['"]\\s*;?\\s*$`, 'm').test(src)) directives[d].push(rel)
  for (const m of src.matchAll(/process\.env\.([A-Z_][A-Z0-9_]*)/g)) (envUses[m[1]] ??= new Set()).add(rel)
  if (/(^|\/)(page|layout|route)\.tsx?$|(^|\/)proxy\.ts$/.test(rel)) routeFiles.push(rel)
}

const nextImportTotal = Object.entries(imports).filter(([k]) => k.startsWith('next')).reduce((s, [, v]) => s + v.count, 0)
const result = {
  app: relative(join(here, '..'), root),
  sourceFiles: files.length,
  routeFiles,
  nextImportTotal,
  imports: Object.fromEntries(Object.entries(imports).map(([k, v]) => [k, { count: v.count, files: [...v.files] }])),
  directives,
  env: Object.fromEntries(Object.entries(envUses).map(([k, v]) => [k, [...v]])),
}

console.log(`source files: ${files.length}   route files: ${routeFiles.length}   next/* import statements: ${nextImportTotal}`)
console.log('\nimport                 count  files')
for (const [k, v] of Object.entries(imports).sort((a, b) => b[1].count - a[1].count)) console.log(`${k.padEnd(22)} ${String(v.count).padStart(3)}    ${[...v.files].join(', ')}`)
console.log('\ndirectives:')
for (const [k, v] of Object.entries(directives)) console.log(`  ${k.padEnd(11)} ${v.length}  ${v.join(', ')}`)
console.log('\nprocess.env.*:')
for (const [k, v] of Object.entries(envUses)) console.log(`  ${k.padEnd(22)} ${[...v].join(', ')}`)

mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'inventory.json'), JSON.stringify(result, null, 2) + '\n')
