// b13: what the dev server returns for ?url ?raw ?inline ?worker, CSS Modules, plain CSS, import.meta.glob
import { recorder, startDev, get } from './lib.mjs'

const { log, save } = recorder('07-assets')
const { server, base } = await startDev(5607, {})
const show = async (title, url, headers = {}, max = 300) => {
  const r = await get(base + url, headers)
  const body = r.text.replace(/\/\/# sourceMappingURL=.*$/m, '').trim().replace(/\n+/g, '\n')
  log(`\n--- GET ${url}  -> ${r.status} ${r.headers.get('content-type')}  (${title})`)
  log(body.length > max ? body.slice(0, max) + ' …' : body)
}
await show('svg imported as module (default export = URL)', '/src/cover.svg?import')
await show('?url (browser form: ?import&url)', '/src/cover.svg?import&url')
await show('?raw', '/src/content/hello.md?raw')
await show('?inline css', '/src/styles.css?inline')
await show('?worker wrapper', '/src/work.ts?worker')
await show('CSS Module as JS (the module the browser imports)', '/src/App.module.css', {}, 900)
await show('same CSS with ?direct (what <link> gets)', '/src/App.module.css?direct', { accept: 'text/css' })
await show('plain CSS imported from <link>', '/src/styles.css', { accept: 'text/css,*/*;q=0.1', 'sec-fetch-dest': 'style' })
const app = (await get(base + '/src/App.tsx')).text
log('\n--- import.meta.glob after import-analysis (src/App.tsx):')
const g = /const notes = [^\n]*/.exec(app)?.[0] ?? app.split('\n').find((l) => l.includes('content/hello'))
log(g)
await server.close()
save()
process.exit(0)
