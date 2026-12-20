// Generic benchmark harness. Usage:
//   node bench.mjs <app> [--n=5] [--max-load=3] [--only=dev,build,start,size] [--hmr-edits=3] [--max-wait=600]
//   node bench.mjs --list
// Apps are described in apps.json. Results: ../results/bench-<app>.json
import fs from 'node:fs'
import path from 'node:path'
import { execSync } from 'node:child_process'
import {
  dirBytes, htmlAssetSizes, installFootprint, launchBrowser, loadAvg1, measureHmr, measurePageLoad, measureStart,
  now, rmDirs, startProc, stopProc, summarize, sysInfo, waitForQuiet, waitPortFree,
} from './lib.mjs'

const HERE = import.meta.dirname
const apps = JSON.parse(fs.readFileSync(path.join(HERE, 'apps.json'), 'utf8'))
const args = process.argv.slice(2)
const opt = (n, d) => args.find((a) => a.startsWith(`--${n}=`))?.split('=')[1] ?? d
if (args.includes('--list') || !args[0] || args[0].startsWith('--')) {
  console.log(Object.entries(apps).filter(([k]) => !k.startsWith('_')).map(([k, v]) => `${k}${v.todo ? '  (placeholder: fill commands in apps.json)' : ''}`).join('\n'))
  process.exit(args[0] === '--list' ? 0 : 1)
}
const name = args[0]
const cfg = apps[name]
if (!cfg) throw new Error(`unknown app ${name}; see --list`)
if (cfg.todo || !cfg.devCmd || !cfg.buildCmd || !cfg.startCmd) throw new Error(`${name} is a placeholder: fill devCmd/buildCmd/startCmd/hmrFile/hmrFind in apps.json and remove "todo"`)

const N = Number(opt('n', 5))
const MAX_LOAD = Number(opt('max-load', 3))
const MAX_WAIT_MS = Number(opt('max-wait', 600)) * 1000
const HMR_EDITS = Number(opt('hmr-edits', 3))
const only = new Set(opt('only', 'dev,build,start,size').split(','))
const dir = path.resolve(HERE, cfg.dir)
const cmd = (c) => c.replaceAll('{port}', String(cfg.port))
const BASE = `http://localhost:${cfg.port}`
const logDir = path.join(HERE, '.logs')
fs.mkdirSync(logDir, { recursive: true })
const resultsDir = path.resolve(HERE, '../results')
fs.mkdirSync(resultsDir, { recursive: true })
const log = (...a) => console.log(`[${name}]`, ...a)
const round = (x) => (x == null ? null : Math.round(x * 10) / 10)

const result = {
  app: name,
  startedAt: new Date().toISOString(),
  config: cfg,
  n: N,
  maxLoad: MAX_LOAD,
  system: sysInfo(dir),
  install: installFootprint(dir),
  definitions: {
    devListenMs: 'spawn -> TCP port accepts connections (dev server process up)',
    devFirst200Ms: "spawn -> first HTTP 200 for urls.entry (dev server ready to serve '/'; includes any server-side compile Next does for it)",
    devFirstRequestMs: 'duration of the first successful request for urls.entry',
    firstPageLoadMs: 'fresh browser context, cold HTTP cache: page.goto(urls.entry) until the load event, right after devFirst200Ms (dev, cold tool caches). Includes client-side on-demand transforms for Vite',
    secondPageLoadMs: 'same, second fresh context (warm server)',
    hmrMs: 'file write -> new text visible in the open page (MutationObserver in page; epoch clock). hmrFirst = first edit of a session',
    buildWallMs: 'wall time of buildCmd after removing cleanBuild dirs',
    startListenMs: 'production server: spawn -> port open',
    startFirst200Ms: 'production server: spawn -> first HTTP 200 for urls.entry',
    size: "files referenced by the HTML of urls.entry (script src, stylesheet, modulepreload, preload script/style), fetched with accept-encoding identity; gzip = zlib level 9; inline <script> bytes reported separately (Next inlines RSC payload)",
  },
  runs: { dev: [], build: [], start: [] },
  loadWarnings: [],
}
const out = path.join(resultsDir, `bench-${name}.json`)
if (args.includes('--merge') && fs.existsSync(out)) {
  // keep phases that are not re-run now (e.g. run dev first, then build/start/size separately)
  const prev = JSON.parse(fs.readFileSync(out, 'utf8'))
  for (const ph of ['dev', 'build', 'start']) if (!only.has(ph) && prev.runs?.[ph]?.length) result.runs[ph] = prev.runs[ph]
  if (!only.has('size') && prev.size) result.size = prev.size
  result.merged = true
}
const save = () => fs.writeFileSync(out, JSON.stringify(result, null, 2) + '\n')

async function gate(label) {
  const q = await waitForQuiet(MAX_LOAD, MAX_WAIT_MS, (m) => log(label, m))
  if (!q.quiet) result.loadWarnings.push(`${label}: started with load1=${q.load1} > ${MAX_LOAD} after waiting ${Math.round(q.waitedMs / 1000)}s`)
  return q
}

const browser = await launchBrowser()
try {
  // ---- dev: cold start, first page load, HMR ----
  if (only.has('dev')) {
    for (let i = 0; i < N; i++) {
      const q = await gate(`dev#${i + 1}`)
      await waitPortFree(cfg.port)
      rmDirs(dir, cfg.cleanDev)
      const proc = startProc(cmd(cfg.devCmd), { cwd: dir, logFile: path.join(logDir, `${name}-dev-${i + 1}.log`) })
      const run = { rep: i + 1, load1Start: q.load1 }
      let ctx
      try {
        const st = await measureStart(proc, BASE + cfg.urls.entry)
        Object.assign(run, { devListenMs: round(st.listenMs), devFirst200Ms: round(st.first200Ms), devFirstRequestMs: round(st.firstRequestMs) })
        const first = await measurePageLoad(browser, BASE + cfg.urls.entry)
        run.firstPageLoadMs = round(first.loadMs)
        run.firstPageRequests = first.requests
        await first.ctx.close()
        const second = await measurePageLoad(browser, BASE + cfg.urls.entry)
        run.secondPageLoadMs = round(second.loadMs)
        await second.ctx.close()
        if (cfg.hmrFile && cfg.hmrFind) {
          const m = await measurePageLoad(browser, BASE + (cfg.urls.hmr || cfg.urls.entry))
          ctx = m.ctx
          await new Promise((r) => setTimeout(r, 1500)) // let hydration / HMR socket settle
          const samples = await measureHmr(m.page, { file: path.join(dir, cfg.hmrFile), find: cfg.hmrFind, reps: HMR_EDITS })
          run.hmrSamples = samples
          run.hmrFirstMs = samples[0]?.ms ?? null
          run.hmrMs = samples.map((s) => s.ms)
          run.hmrFullReloads = samples.filter((s) => s.reloaded).length
        }
      } catch (e) {
        run.error = String(e?.message ?? e)
      } finally {
        await ctx?.close().catch(() => {})
        await stopProc(proc, cfg.port)
      }
      run.load1End = Number(loadAvg1().toFixed(2))
      result.runs.dev.push(run)
      log(`dev#${i + 1}`, JSON.stringify({ ...run, hmrSamples: undefined }))
      save()
    }
  }

  // ---- production build ----
  if (only.has('build')) {
    for (let i = 0; i < N; i++) {
      const q = await gate(`build#${i + 1}`)
      rmDirs(dir, cfg.cleanBuild)
      // CPU time (user+sys of the whole process tree) is much less sensitive to other jobs on a shared machine than wall time.
      const cpuFile = path.join(logDir, `${name}-build-${i + 1}.cpu`)
      const inner = cmd(cfg.buildCmd).replace(/'/g, `'\\''`)
      const proc = startProc(`/usr/bin/time -f '%U %S' -o ${JSON.stringify(cpuFile)} sh -c '${inner}'`, { cwd: dir, logFile: path.join(logDir, `${name}-build-${i + 1}.log`) })
      const t = now()
      await new Promise((r) => proc.child.on('exit', r))
      let buildCpuMs = null
      try { const [u, sy] = fs.readFileSync(cpuFile, 'utf8').trim().split(/\s+/).slice(-2).map(Number); buildCpuMs = round((u + sy) * 1000) } catch {}
      const run = { rep: i + 1, load1Start: q.load1, buildWallMs: round(now() - t), buildCpuMs, exitCode: proc.exited.code, load1End: Number(loadAvg1().toFixed(2)) }
      run.outputBytes = Object.fromEntries((cfg.outputDirs || []).map((d) => [d, dirBytes(path.join(dir, d))]))
      result.runs.build.push(run)
      log(`build#${i + 1}`, JSON.stringify(run))
      save()
      if (run.exitCode !== 0) throw new Error(`build failed, see ${logDir}`)
    }
  }

  // ---- production server start + output size ----
  if (only.has('start') || only.has('size')) {
    if (only.has('start')) {
      for (let i = 0; i < N; i++) {
        const q = await gate(`start#${i + 1}`)
        await waitPortFree(cfg.port)
        const proc = startProc(cmd(cfg.startCmd), { cwd: dir, logFile: path.join(logDir, `${name}-start-${i + 1}.log`) })
        const run = { rep: i + 1, load1Start: q.load1 }
        try {
          const st = await measureStart(proc, BASE + cfg.urls.entry)
          Object.assign(run, { startListenMs: round(st.listenMs), startFirst200Ms: round(st.first200Ms), startFirstRequestMs: round(st.firstRequestMs) })
        } catch (e) {
          run.error = String(e?.message ?? e)
        } finally {
          await stopProc(proc, cfg.port)
        }
        run.load1End = Number(loadAvg1().toFixed(2))
        result.runs.start.push(run)
        log(`start#${i + 1}`, JSON.stringify(run))
        save()
      }
    }
    if (only.has('size')) {
      await waitPortFree(cfg.port)
      const proc = startProc(cmd(cfg.startCmd), { cwd: dir, logFile: path.join(logDir, `${name}-size.log`) })
      try {
        await measureStart(proc, BASE + cfg.urls.entry)
        result.size = await htmlAssetSizes(BASE, cfg.urls.entry)
        result.size.outputDirs = Object.fromEntries((cfg.outputDirs || []).map((d) => [d, dirBytes(path.join(dir, d))]))
        log('size', JSON.stringify({ js: result.size.js, css: result.size.css, html: result.size.html }))
      } finally {
        await stopProc(proc, cfg.port)
      }
    }
  }
} finally {
  await browser.close()
  const ok = (r) => !r.error
  const col = (rs, k) => rs.filter(ok).map((r) => r[k])
  const d = result.runs.dev
  result.summary = {
    devListenMs: summarize(col(d, 'devListenMs')),
    devFirst200Ms: summarize(col(d, 'devFirst200Ms')),
    firstPageLoadMs: summarize(col(d, 'firstPageLoadMs')),
    secondPageLoadMs: summarize(col(d, 'secondPageLoadMs')),
    hmrFirstMs: summarize(col(d, 'hmrFirstMs')),
    hmrAllMs: summarize(d.filter(ok).flatMap((r) => r.hmrMs ?? [])),
    buildWallMs: summarize(col(result.runs.build, 'buildWallMs')),
    buildCpuMs: summarize(col(result.runs.build, 'buildCpuMs')),
    startListenMs: summarize(col(result.runs.start, 'startListenMs')),
    startFirst200Ms: summarize(col(result.runs.start, 'startFirst200Ms')),
    productionJsGzipBytes: result.size?.js.gzip ?? null,
    productionJsRawBytes: result.size?.js.raw ?? null,
    productionCssGzipBytes: result.size?.css.gzip ?? null,
    productionCssRawBytes: result.size?.css.raw ?? null,
    htmlInlineScriptBytes: result.size?.html.inlineScriptRaw ?? null,
  }
  result.finishedAt = new Date().toISOString()
  result.loadAtEnd = Number(loadAvg1().toFixed(2))
  save()
  log('wrote', path.relative(process.cwd(), out))
}
