// b04: Oxc strips types but never checks them; which plugins do the TS/JSX work in dev vs build
import fs from 'node:fs'
import path from 'node:path'
import { recorder, startDev, get, appRoot } from './lib.mjs'

const { log, save } = recorder('10-oxc')
const bad = path.join(appRoot, 'src/_bad.ts')
fs.writeFileSync(bad, "export const n: number = 'not a number'\nexport interface Gone { x: 1 }\nexport const f = (a: string): number => a.length\n")
const { server, base } = await startDev(5614, {})
const r = await get(base + '/src/_bad.ts')
log('src/_bad.ts contains: const n: number = \'not a number\'  (a type error) + an interface + annotations')
log('GET /src/_bad.ts ->', r.status, r.headers.get('content-type'))
log(r.text.replace(/\/\/# sourceMappingURL=.*$/m, '').trim())
log('\nclient environment plugins that touch TS/JSX/CSS:')
for (const p of server.environments.client.plugins) if (/oxc|esbuild|react|css|import-analysis/.test(p.name)) log('  ', p.name)
log('total plugins in client environment:', server.environments.client.plugins.length)
await server.close()
fs.rmSync(bad, { force: true })
save()
process.exit(0)
