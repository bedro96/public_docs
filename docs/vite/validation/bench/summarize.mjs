// Aggregate validation/results/bench-<app>.json (bench.mjs output) into validation/results/bench-summary.json.
// The deck (deck/sections/d2.js, slides d22/d23/d19/d20) reads ONLY the summary, at build time.
//
//   node summarize.mjs                       # ../results/bench-*.json -> ../results/bench-summary.json
//   node summarize.mjs --max-load=4          # load1 gate for timing samples (default 4)
//   node summarize.mjs --min-runs=3          # valid runs needed before a median is reported (default 3)
//   node summarize.mjs --results=<dir> --out=<file> --quiet
//
// Rules (so a noisy / partial run can never turn into a printed number):
//  * Statistics are recomputed from `runs` (a killed run has no `summary`); a sample counts only when its run has
//    no `error`, the value is a finite number, and `load1Start` was recorded and <= --max-load.
//  * A metric needs valid samples from >= --min-runs runs (default 3); otherwise it is `{ n: 0, median: null }` and the
//    deck prints "미측정" (what was rejected is kept in `rejectedSamples`).
//  * Bytes (production size) are deterministic and are NOT load-gated. Source: bench `size`; fallback = the same
//    harness run in validation/d2/results (bytes only) or an explicit citation in SIZE_FALLBACK. The source is recorded.
import fs from 'node:fs'
import path from 'node:path'

const HERE = import.meta.dirname
const args = process.argv.slice(2)
const opt = (n, d) => args.find((a) => a.startsWith(`--${n}=`))?.split('=').slice(1).join('=') ?? d
const MAX_LOAD = Number(opt('max-load', 4))
const MIN_RUNS = Number(opt('min-runs', 3))
const RESULTS = path.resolve(HERE, opt('results', '../results'))
const OUT = path.resolve(HERE, opt('out', path.join(RESULTS, 'bench-summary.json')))
const D2_RESULTS = path.resolve(HERE, '../d2/results')
const QUIET = args.includes('--quiet')

// Deterministic bytes recorded earlier by the same harness (validation/results/nextjs16.md:60); used only when no bench `size` exists.
const SIZE_FALLBACK = {
  'nextjs16-app': { jsRaw: 579833, jsGzip: 178396, jsFiles: 9, cssRaw: 1137, cssGzip: 715, htmlInlineScriptBytes: 22859, source: 'validation/results/nextjs16.md:60 (bench size, earlier run)' },
}

const PHASES = {
  dev: ['devListenMs', 'devFirst200Ms', 'firstPageLoadMs', 'secondPageLoadMs', 'hmrFirstMs', 'hmrAllMs'],
  build: ['buildWallMs', 'buildCpuMs'],
  start: ['startListenMs', 'startFirst200Ms'],
}
// CPU time (user+sys of the whole build process tree) measures the work, not the waiting: it is not load-gated.
const NO_GATE = new Set(['buildCpuMs'])
const r1 = (x) => Math.round(x * 10) / 10
const num = (x) => typeof x === 'number' && Number.isFinite(x)
const median = (xs) => {
  const s = [...xs].sort((a, b) => a - b), m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}
const readJson = (p) => { try { return JSON.parse(fs.readFileSync(p, 'utf8')) } catch { return null } }

function metricSamples(phase, key, run) {
  if (phase === 'build' && run.exitCode !== 0) return []
  if (key === 'hmrAllMs') return Array.isArray(run.hmrMs) ? run.hmrMs : []
  return [run[key]]
}

function summarizeMetric(phase, key, runs) {
  const valid = [], excluded = { error: 0, load: 0, missing: 0 }
  let reloads = 0, validRuns = 0
  for (const run of runs) {
    const xs = metricSamples(phase, key, run).filter(num)
    if (!xs.length) { excluded.missing += 1; continue }
    if (run.error) { excluded.error += xs.length; continue }
    if (!NO_GATE.has(key) && (!num(run.load1Start) || run.load1Start > MAX_LOAD)) { excluded.load += xs.length; continue }
    valid.push(...xs)
    validRuns += 1
    if (key === 'hmrAllMs') reloads += run.hmrFullReloads || 0
  }
  const ok = validRuns >= MIN_RUNS
  const out = ok
    ? { n: valid.length, runs: validRuns, median: r1(median(valid)), min: r1(Math.min(...valid)), max: r1(Math.max(...valid)), samples: valid.map(r1) }
    : { n: 0, runs: validRuns, median: null, min: null, max: null, samples: [], rejectedSamples: valid.map(r1) }
  out.excluded = excluded
  if (key === 'hmrAllMs') out.fullReloads = reloads
  return out
}

function loadStats(runsByPhase) {
  const starts = [], ends = []
  Object.values(runsByPhase).forEach((rs) => (rs || []).forEach((r) => {
    if (num(r.load1Start)) starts.push(r.load1Start)
    if (num(r.load1End)) ends.push(r.load1End)
  }))
  return {
    load1StartMin: starts.length ? Math.min(...starts) : null,
    load1StartMax: starts.length ? Math.max(...starts) : null,
    load1EndMax: ends.length ? Math.max(...ends) : null,
    runsAboveGate: starts.filter((x) => x > MAX_LOAD).length,
    runsTotal: starts.length,
  }
}

function sizeFrom(b, source) {
  const s = b && b.size
  if (!s || !s.js) return null
  return { jsRaw: s.js.raw, jsGzip: s.js.gzip, jsFiles: s.js.files, cssRaw: s.css?.raw ?? null, cssGzip: s.css?.gzip ?? null,
    htmlInlineScriptBytes: s.html?.inlineScriptRaw ?? null, route: s.route ?? null, gzipLevel: s.gzipLevel ?? null, source }
}

function summarizeApp(app, b) {
  const runs = b.runs || {}
  const metrics = {}
  for (const [phase, keys] of Object.entries(PHASES)) for (const k of keys) metrics[k] = summarizeMetric(phase, k, runs[phase] || [])
  let size = sizeFrom(b, `validation/results/bench-${app}.json`)
  if (!size) {
    const self = readJson(path.join(D2_RESULTS, `bench-${app}.json`))
    size = sizeFrom(self, `validation/d2/results/bench-${app}.json (same bench.mjs, bytes only)`)
  }
  if (!size && SIZE_FALLBACK[app]) size = { ...SIZE_FALLBACK[app] }
  const builds = (runs.build || []).filter((r) => r.exitCode === 0 && r.outputBytes)
  const sys = b.system || {}
  return {
    app,
    startedAt: b.startedAt ?? null,
    finishedAt: b.finishedAt ?? null,
    complete: !!b.finishedAt,
    nRequested: b.n ?? null,
    maxLoadGate: b.maxLoad ?? null,
    loadWarnings: b.loadWarnings || [],
    load: loadStats(runs),
    metrics,
    measuredMetrics: Object.entries(metrics).filter(([, m]) => m.n > 0).map(([k]) => k),
    size: size || null,
    buildOutputBytes: builds.length ? builds[builds.length - 1].outputBytes : null,
    install: b.install ?? null,
    system: {
      cpuModel: sys.cpuModel ?? null, cpuCores: sys.cpuCores ?? null, ramGiB: sys.ramGiB ?? null, node: sys.node ?? null,
      npm: sys.npm ?? null, os: sys.os ?? null, distro: sys.distro ?? null, chrome: sys.chrome ?? null,
      loadavgAtCapture: sys.loadavgAtCapture ?? null, packages: sys.packages ?? null,
    },
  }
}

const files = fs.existsSync(RESULTS)
  ? fs.readdirSync(RESULTS).filter((f) => /^bench-.+\.json$/.test(f) && f !== 'bench-summary.json').sort()
  : []
const apps = {}
for (const f of files) {
  const b = readJson(path.join(RESULTS, f))
  if (b && b.app) apps[b.app] = summarizeApp(b.app, b)
}
// Deterministic sizes are still reported for apps without a bench file in RESULTS (d2 bytes / citation only).
for (const app of ['nextjs16-app', 'vite-spa', 'vite-ssr', 'vite-rr7']) {
  if (apps[app]) continue
  const self = readJson(path.join(D2_RESULTS, `bench-${app}.json`))
  const size = sizeFrom(self, `validation/d2/results/bench-${app}.json (same bench.mjs, bytes only)`) || (SIZE_FALLBACK[app] ? { ...SIZE_FALLBACK[app] } : null)
  if (size) apps[app] = { app, complete: false, noBenchFile: true, load: null, metrics: {}, measuredMetrics: [], size, system: null }
}

const sysApp = Object.values(apps).find((a) => a.system && a.system.cpuModel)
const summary = {
  _doc: 'Generated by validation/bench/summarize.mjs from validation/results/bench-<app>.json. Do not edit by hand. Timing samples count only if the run has no error and load1Start <= maxLoadGate, and a metric needs >= minRuns valid runs; otherwise n=0/median=null (deck prints 미측정). Bytes are deterministic and not load-gated.',
  generatedAt: new Date().toISOString(),
  maxLoadGate: MAX_LOAD,
  minRuns: MIN_RUNS,
  inputs: files.map((f) => `validation/results/${f}`),
  machine: sysApp ? sysApp.system : null,
  anyTimingMeasured: Object.values(apps).some((a) => a.measuredMetrics.length > 0),
  apps,
}
fs.writeFileSync(OUT, JSON.stringify(summary, null, 2) + '\n')
if (!QUIET) {
  console.log(`wrote ${path.relative(process.cwd(), OUT)} (load gate <= ${MAX_LOAD})`)
  for (const a of Object.values(apps)) {
    const m = (k) => (a.metrics[k]?.n ? `${a.metrics[k].median}ms n=${a.metrics[k].n}` : '미측정')
    console.log(`${a.app.padEnd(14)} dev200=${m('devFirst200Ms')} hmr=${m('hmrAllMs')} build=${m('buildWallMs')} jsGzip=${a.size ? a.size.jsGzip : '미측정'}`)
  }
}
