// (i) server.fs.strict blocks reading files outside the allowed roots; Vite 8.4 adds the 'extended' mode.
// EXPECTED: GET /@fs/etc/passwd -> 403 (strict default true); with strict:false -> 200 with the file contents;
// a path inside fs.allow -> 200; ?raw / ?url / ?inline / .svg of a file outside allow list -> 403 even when the
// request path is otherwise legal; 'extended' additionally checks EVERY module before plugin load hooks (so a plugin
// that resolves to a not-allowed file can no longer load it) - shown with a plugin that load()s an outside file.
import { dev, fetcher, reporter, checksDir, root } from './lib.mjs'
import { join } from 'node:path'

const r = reporter('i-fs-strict', 'server.fs.strict blocks outside-root reads; extended mode')
const outside = join(checksDir, 'shared/not-imported.ts')

const run = async (port, fs, plugins = []) => {
  const server = await dev(port, { server: { fs }, plugins })
  const get = fetcher(port)
  const out = {
    passwd: await get('/@fs/etc/passwd'),
    outsideRaw: await get(`/@fs${outside}?raw`),
    outsidePlain: await get(`/@fs${outside}`),
    deny: await get('/src/../../../etc/passwd'),
    inside: await get('/@fs' + join(root, 'src/a.ts')),
    fsRaw: await get(`/@fs${join(root, '.env')}`), // .env is in server.fs.deny
    root,
  }
  await server.close()
  return out
}

const strict = await run(5409, {}) // defaults: strict true, allow = workspace root (fixture package)
r.info(`default strict: /@fs/etc/passwd=${strict.passwd.status}, outside ?raw=${strict.outsideRaw.status}, outside plain=${strict.outsidePlain.status}, inside=${strict.inside.status}, .env=${strict.fsRaw.status}`)
r.ok('strict (default): curl /@fs/etc/passwd -> 403', strict.passwd.status === 403, strict.passwd.text.slice(0, 80).replace(/\s+/g, ' '))
r.ok('strict (default): file outside root and outside allow list -> 403', strict.outsidePlain.status === 403 && strict.outsideRaw.status === 403)
r.ok('strict (default): file inside the root -> 200', strict.inside.status === 200)
r.ok('strict (default): server.fs.deny blocks .env even inside root -> 403', strict.fsRaw.status === 403)
r.ok('path traversal /src/../../../etc/passwd does not leak (no 200)', strict.deny.status !== 200 || !/root:/.test(strict.deny.text))

const loose = await run(5410, { strict: false })
r.info(`strict:false: /@fs/etc/passwd=${loose.passwd.status} (starts with: ${JSON.stringify(loose.passwd.text.slice(0, 20))}), outside plain=${loose.outsidePlain.status}`)
r.ok('strict:false: /@fs/etc/passwd -> 200 (this is why strict must stay on when the server is exposed)', loose.passwd.status === 200 && /root:/.test(loose.passwd.text))

// 'extended': a plugin loads an arbitrary outside file by absolute id (bypasses the request-level check in 'true' mode)
const leaky = {
  name: 'leaky-loader',
  resolveId(id) { if (id === 'virtual:leak') return outside },
}
const importLeak = async (port, fs) => {
  const server = await dev(port, { server: { fs }, plugins: [leaky] })
  const get = fetcher(port)
  // a module under src that imports the leak id is transformed; the resolved outside file is then requested
  const res = await server.environments.client.transformRequest(outside).then((t) => ({ ok: Boolean(t?.code) })).catch((e) => ({ ok: false, err: e.message.split('\n')[0] }))
  const http = await get(`/@fs${outside}`)
  await server.close()
  return { res, http: http.status }
}
const a = await importLeak(5411, { strict: true })
const b = await importLeak(5412, { strict: 'extended' })
r.info(`strict:true -> programmatic transformRequest(outside)=${JSON.stringify(a.res)} http=${a.http}`)
r.info(`strict:'extended' -> programmatic transformRequest(outside)=${JSON.stringify(b.res)} http=${b.http}`)
r.ok("'extended': programmatic transformRequest(outside) is rejected up front with \"Denied ID <path>\" (checked before any plugin load hook)", /Denied ID/.test(b.res.err ?? ''), b.res.err?.slice(0, 60))
r.ok("strict:true: same call fails later with the generic 'Failed to load url' (no up-front id check)", /Failed to load url/.test(a.res.err ?? ''), a.res.err?.slice(0, 60))
r.ok("'extended' still returns 403 over HTTP for the outside file", b.http === 403)
r.info("NOTE: 'extended' = also run the allow-list check on every module id before plugin load hooks (vite/dist/node/chunks/node.js: isServerAccessDeniedForTransform, safeModulePaths); plain HTTP requests behave the same as strict:true")
r.done()
