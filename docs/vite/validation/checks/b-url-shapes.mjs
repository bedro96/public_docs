// (b) The special URL shapes /@vite/client, /@id/ and /@fs/ appear in served code.
// EXPECTED: index.html references /@vite/client; a virtual module is imported as
// /@id/__x00__virtual:demo (the \0 prefix is encoded); a file outside root is imported as /@fs/<abs path>.
import { dev, fetcher, reporter, checksDir, virtualDemo } from './lib.mjs'
import { join } from 'node:path'

const r = reporter('b-url-shapes', '/@vite/client, /@id/, /@fs/ URL shapes')
const server = await dev(5402, { plugins: [virtualDemo()], server: { fs: { allow: [checksDir] } } }) // shared/ is outside the fixture root
const get = fetcher(5402)

const html = await get('/')
r.ok('index.html injects <script type="module" src="/@vite/client">', /src="\/@vite\/client"/.test(html.text))
const client = await get('/@vite/client')
r.ok('/@vite/client is served as JS (HMR client)', client.status === 200 && client.text.includes('createHotContext'))

const v = await get('/src/virtual.ts')
const idUrl = /from "(\/@id\/[^"]+)"/.exec(v.text)?.[1]
r.ok('virtual module import rewritten to /@id/__x00__virtual:demo', idUrl === '/@id/__x00__virtual:demo', idUrl)
const virt = await get(idUrl)
r.ok('GET /@id/__x00__virtual:demo returns the load() output', virt.status === 200 && virt.text.includes('hello from a virtual module'))

const main = await get('/src/main.ts')
const ext = join(checksDir, 'shared/ext.ts')
r.ok('import outside root rewritten to /@fs/<absolute path>', main.text.includes(`"/@fs${ext}"`), `/@fs${ext}`)
const fs = await get(`/@fs${ext}`)
r.ok('GET /@fs/<abs>/shared/ext.ts -> 200 (outside root, allowed via server.fs.allow)', fs.status === 200 && fs.text.includes('ext-from-outside-root'))
r.ok('bare import rewritten to /node_modules/.vite/deps/*.js?v=', /\/node_modules\/\.vite\/deps\/react\.js\?v=[0-9a-f]+/.test(main.text))
r.info(`sample rewritten imports:\n${main.text.split('\n').filter((l) => /^import/.test(l)).map((l) => '    ' + l).join('\n')}`)

await server.close()
r.done()
