// Reproduces the security fact check of slide f10 from primary sources (no secrets needed; GITHUB_TOKEN optional).
// Usage: node security_check.mjs   (writes results/security.json)
import { writeFileSync, mkdirSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const headers = { accept: 'application/vnd.github+json', 'user-agent': 'vite-guide-validation', ...(process.env.GITHUB_TOKEN ? { authorization: `Bearer ${process.env.GITHUB_TOKEN}` } : {}) }
const gh = async (path) => {
  const r = await fetch(`https://api.github.com${path}`, { headers })
  if (!r.ok) throw new Error(`${path} -> ${r.status}`)
  return r.json()
}

const out = { date: new Date().toISOString() }

// 1) Vite advisory
const a = await gh('/advisories/GHSA-p4f5-76q4-ffq7')
out.viteAdvisory = {
  ghsa: a.ghsa_id, cve: a.cve_id, summary: a.summary, severity: a.severity, cvss: a.cvss?.score, cwes: a.cwes?.map((c) => c.cwe_id),
  published: a.published_at, vulnerabilities: a.vulnerabilities.map((v) => ({ pkg: v.package.name, range: v.vulnerable_version_range, patched: v.first_patched_version })),
}
console.log('Vite advisory:', JSON.stringify(out.viteAdvisory, null, 1))

// 2) CISA KEV
const kev = await (await fetch('https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json')).json()
const hit = kev.vulnerabilities.filter((v) => v.cveID === a.cve_id || v.cveID === 'CVE-2025-31125' || /vite/i.test(v.product))
out.kev = { catalogVersion: kev.catalogVersion, entries: hit.map((v) => ({ cve: v.cveID, vendor: v.vendorProject, product: v.product, dateAdded: v.dateAdded, dueDate: v.dueDate, name: v.vulnerabilityName })) }
console.log('CISA KEV:', JSON.stringify(out.kev, null, 1))

// 3) Next.js advisories published in 2026 (count is NOT a safety ranking)
const next = []
for (let page = 1; page <= 3; page++) {
  const batch = await gh(`/advisories?ecosystem=npm&affects=next&published=2026-01-01..2026-12-31&per_page=100&page=${page}`)
  next.push(...batch)
  if (batch.length < 100) break
}
out.next = {
  count2026: next.length,
  critical: next.filter((x) => x.severity === 'critical').map((x) => ({ ghsa: x.ghsa_id, cve: x.cve_id, summary: x.summary, published: x.published_at.slice(0, 10) })),
}
console.log(`Next.js advisories published in 2026: ${next.length}; critical: ${out.next.critical.length}`)
for (const c of out.next.critical) console.log(`  ${c.published} ${c.ghsa} ${c.cve ?? ''} ${c.summary}`)

mkdirSync(join(here, 'results'), { recursive: true })
writeFileSync(join(here, 'results', 'security.json'), JSON.stringify(out, null, 2) + '\n')
