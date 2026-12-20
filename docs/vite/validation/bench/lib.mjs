// Shared helpers for the Bookshelf validation apps (bench.mjs and per-app verify scripts).
import { spawn, execSync } from 'node:child_process'
import os from 'node:os'
import fs from 'node:fs'
import path from 'node:path'
import net from 'node:net'
import zlib from 'node:zlib'
import { chromium } from 'playwright-core'

export const CHROME_PATH = process.env.CHROME_PATH || '/usr/bin/google-chrome'
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
export const now = () => performance.now()

export function median(xs) {
  if (!xs.length) return null
  const s = [...xs].sort((a, b) => a - b)
  const m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}

export function summarize(xs) {
  const v = xs.filter((x) => typeof x === 'number' && Number.isFinite(x))
  if (!v.length) return { n: 0, median: null, min: null, max: null, samples: xs }
  const r = (x) => Math.round(x * 10) / 10
  return { n: v.length, median: r(median(v)), min: r(Math.min(...v)), max: r(Math.max(...v)), samples: v.map(r) }
}

export function loadAvg1() {
  return os.loadavg()[0]
}

// Wait until the 1-minute load average drops to maxLoad (or give up after maxWaitMs).
export async function waitForQuiet(maxLoad = 3, maxWaitMs = 600000, log = () => {}) {
  const t0 = Date.now()
  let waited = false
  while (loadAvg1() > maxLoad && Date.now() - t0 < maxWaitMs) {
    if (!waited) log(`load ${loadAvg1().toFixed(2)} > ${maxLoad}, waiting...`)
    waited = true
    await sleep(10000)
  }
  return { load1: Number(loadAvg1().toFixed(2)), waitedMs: Date.now() - t0, quiet: loadAvg1() <= maxLoad }
}

export function sysInfo(appDir) {
  const cpus = os.cpus()
  const sh = (c) => {
    try {
      return execSync(c, { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim()
    } catch {
      return null
    }
  }
  const info = {
    capturedAt: new Date().toISOString(),
    cpuModel: cpus[0]?.model,
    cpuCores: cpus.length,
    ramGiB: Number((os.totalmem() / 1024 ** 3).toFixed(1)),
    node: process.version,
    npm: sh('npm -v'),
    os: `${os.type()} ${os.release()} (${os.platform()}/${os.arch()})`,
    distro: sh('. /etc/os-release && echo "$PRETTY_NAME"'),
    chrome: sh(`${CHROME_PATH} --version`),
    playwrightCore: sh(`node -e "console.log(require('${path.resolve(import.meta.dirname, 'node_modules/playwright-core/package.json')}').version)"`),
    loadavgAtCapture: os.loadavg().map((x) => Number(x.toFixed(2))),
  }
  if (appDir) info.packages = installedPackages(appDir)
  return info
}

export function installedPackages(appDir) {
  const pj = JSON.parse(fs.readFileSync(path.join(appDir, 'package.json'), 'utf8'))
  const out = {}
  for (const name of Object.keys({ ...pj.dependencies, ...pj.devDependencies })) {
    try {
      out[name] = JSON.parse(fs.readFileSync(path.join(appDir, 'node_modules', name, 'package.json'), 'utf8')).version
    } catch {
      out[name] = null
    }
  }
  return out
}

export function installFootprint(appDir) {
  const nm = path.join(appDir, 'node_modules')
  let sizeMiB = null
  let packageCount = null
  try {
    sizeMiB = Number((parseInt(execSync(`du -sk ${JSON.stringify(nm)}`).toString().split('\t')[0], 10) / 1024).toFixed(1))
  } catch {}
  try {
    const lock = JSON.parse(fs.readFileSync(path.join(appDir, 'package-lock.json'), 'utf8'))
    packageCount = Object.keys(lock.packages).filter((k) => k.startsWith('node_modules/')).length
  } catch {}
  let fileCount = null
  try {
    fileCount = parseInt(execSync(`find ${JSON.stringify(nm)} -type f | wc -l`).toString().trim(), 10)
  } catch {}
  return { nodeModulesMiB: sizeMiB, lockfilePackages: packageCount, nodeModulesFiles: fileCount }
}

export function dirBytes(dir) {
  let total = 0
  let files = 0
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name)
      if (e.isDirectory()) walk(p)
      else if (e.isFile()) {
        total += fs.statSync(p).size
        files++
      }
    }
  }
  if (fs.existsSync(dir)) walk(dir)
  return { bytes: total, files }
}

export function rmDirs(appDir, dirs = []) {
  for (const d of dirs) fs.rmSync(path.join(appDir, d), { recursive: true, force: true })
}

// ---- process control ----
export function startProc(cmd, { cwd, env = {}, logFile } = {}) {
  const e = { ...process.env, NEXT_TELEMETRY_DISABLED: '1', FORCE_COLOR: '0', NO_COLOR: '1', ...env }
  delete e.NODE_ENV
  const out = logFile ? fs.openSync(logFile, 'w') : 'ignore'
  const t0 = now()
  const child = spawn('bash', ['-c', cmd], { cwd, env: e, detached: true, stdio: ['ignore', out, out] })
  let exited = null
  child.on('exit', (code, sig) => (exited = { code, sig }))
  return { child, t0, cmd, logFile, get exited() { return exited } }
}

export async function stopProc(proc, port) {
  if (!proc) return
  try {
    process.kill(-proc.child.pid, 'SIGTERM')
  } catch {}
  const t0 = Date.now()
  while (proc.exited === null && Date.now() - t0 < 8000) await sleep(100)
  try {
    process.kill(-proc.child.pid, 'SIGKILL')
  } catch {}
  if (port) await waitPortFree(port)
}

export function portOpen(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const s = net.connect({ port, host })
    s.once('connect', () => (s.destroy(), resolve(true)))
    s.once('error', () => resolve(false))
  })
}

export async function waitPortFree(port, timeoutMs = 10000) {
  const t0 = Date.now()
  while ((await portOpen(port)) && Date.now() - t0 < timeoutMs) await sleep(100)
}

// Time (ms since proc.t0) until the port accepts connections and until `url` first returns 200.
export async function measureStart(proc, url, { timeoutMs = 180000 } = {}) {
  const port = new URL(url).port
  let listenMs = null
  let first200Ms = null
  let firstRequestMs = null
  let lastStatus = null
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    if (proc.exited !== null) throw new Error(`process exited early: ${JSON.stringify(proc.exited)}`)
    if (listenMs === null) {
      if (await portOpen(Number(port))) listenMs = now() - proc.t0
      else {
        await sleep(10)
        continue
      }
    }
    const rs = now()
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(120000), redirect: 'manual' })
      await res.arrayBuffer()
      lastStatus = res.status
      if (res.status === 200) {
        first200Ms = now() - proc.t0
        firstRequestMs = now() - rs
        break
      }
    } catch {}
    await sleep(25)
  }
  if (first200Ms === null) throw new Error(`no HTTP 200 from ${url} (last status ${lastStatus})`)
  return { listenMs, first200Ms, firstRequestMs }
}

export async function timedFetch(url, opts = {}) {
  const t = now()
  const res = await fetch(url, { redirect: 'manual', ...opts })
  const body = await res.text()
  return { status: res.status, ms: now() - t, headers: Object.fromEntries(res.headers), body }
}

// ---- browser ----
export async function launchBrowser() {
  return chromium.launch({ executablePath: CHROME_PATH, headless: true, args: ['--no-sandbox'] })
}

// Navigate with a cold HTTP cache and report load timing.
export async function measurePageLoad(browser, url) {
  const ctx = await browser.newContext()
  const page = await ctx.newPage()
  let requests = 0
  page.on('request', () => requests++)
  const t = now()
  await page.goto(url, { waitUntil: 'load', timeout: 120000 })
  const loadMs = now() - t
  return { ctx, page, loadMs, requests }
}

// Edit `file` (replace `find` by `find + ' ' + token`) and time until the token is visible in the open page.
export async function measureHmr(page, { file, find, reps = 4, timeoutMs = 30000 }) {
  const original = fs.readFileSync(file, 'utf8')
  if (!original.includes(find)) throw new Error(`hmr find string not in ${file}: ${find}`)
  const samples = []
  const runId = Date.now().toString(36)
  try {
    for (let i = 0; i < reps; i++) {
      const token = `hmr${runId}x${i}`
      const origin = await page.evaluate((tok) => {
        window.__hmrSeen = new Promise((resolve) => {
          const check = () => document.body.innerText.includes(tok)
          if (check()) return resolve(performance.timeOrigin + performance.now())
          const mo = new MutationObserver(() => {
            if (check()) {
              mo.disconnect()
              resolve(performance.timeOrigin + performance.now())
            }
          })
          mo.observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true })
        })
        return performance.timeOrigin
      }, token)
      const t0 = Date.now()
      fs.writeFileSync(file, original.replace(find, `${find} ${token}`))
      let seenAt = null
      let reloaded = false
      try {
        seenAt = await Promise.race([
          page.evaluate(() => window.__hmrSeen),
          sleep(timeoutMs).then(() => {
            throw new Error('timeout')
          }),
        ])
      } catch (e) {
        if (String(e).includes('timeout')) {
          samples.push({ ms: null, error: 'timeout' })
          continue
        }
        // execution context destroyed: the page did a full reload
        reloaded = true
      }
      if (reloaded) {
        await page.waitForFunction((tok) => document.body.innerText.includes(tok), token, { timeout: timeoutMs, polling: 10 })
        samples.push({ ms: Date.now() - t0, reloaded: true })
      } else {
        const originNow = await page.evaluate(() => performance.timeOrigin)
        samples.push({ ms: Number((seenAt - t0).toFixed(1)), reloaded: originNow !== origin })
      }
      await sleep(300)
    }
  } finally {
    fs.writeFileSync(file, original)
  }
  await sleep(500)
  return samples
}

// ---- production size: sum the files referenced by the HTML of a route ----
export async function htmlAssetSizes(baseUrl, route = '/') {
  const htmlRes = await fetch(baseUrl + route, { headers: { 'accept-encoding': 'identity' } })
  const html = await htmlRes.text()
  const gz = (buf) => zlib.gzipSync(buf, { level: 9 }).length
  const refs = new Map()
  const add = (u, kind) => {
    if (!u || u.startsWith('data:')) return
    const abs = new URL(u, baseUrl + route)
    if (abs.origin !== new URL(baseUrl).origin) return
    if (!refs.has(abs.pathname + abs.search)) refs.set(abs.pathname + abs.search, { url: abs.href, kind })
  }
  for (const m of html.matchAll(/<script\b[^>]*\bsrc="([^"]+)"[^>]*>/g)) add(m[1], 'js')
  for (const m of html.matchAll(/<link\b[^>]*>/g)) {
    const tag = m[0]
    const rel = /rel="([^"]+)"/.exec(tag)?.[1]
    const href = /href="([^"]+)"/.exec(tag)?.[1]
    const as = /\bas="([^"]+)"/.exec(tag)?.[1]
    if (rel === 'stylesheet') add(href, 'css')
    else if (rel === 'modulepreload') add(href, 'js')
    else if (rel === 'preload' && as === 'script') add(href, 'js')
    else if (rel === 'preload' && as === 'style') add(href, 'css')
  }
  const files = []
  for (const { url, kind } of refs.values()) {
    const r = await fetch(url, { headers: { 'accept-encoding': 'identity' } })
    const buf = Buffer.from(await r.arrayBuffer())
    files.push({ url: new URL(url).pathname, kind, status: r.status, raw: buf.length, gzip: gz(buf) })
  }
  let inline = 0
  for (const m of html.matchAll(/<script\b(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)) inline += Buffer.byteLength(m[1])
  const sum = (kind, key) => files.filter((f) => f.kind === kind).reduce((s, f) => s + f[key], 0)
  const htmlBuf = Buffer.from(html)
  return {
    route,
    gzipLevel: 9,
    html: { raw: htmlBuf.length, gzip: gz(htmlBuf), inlineScriptRaw: inline },
    js: { files: files.filter((f) => f.kind === 'js').length, raw: sum('js', 'raw'), gzip: sum('js', 'gzip') },
    css: { files: files.filter((f) => f.kind === 'css').length, raw: sum('css', 'raw'), gzip: sum('css', 'gzip') },
    files,
  }
}
