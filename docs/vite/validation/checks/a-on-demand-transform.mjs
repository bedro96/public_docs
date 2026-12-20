// (a) The dev server transforms modules on demand, not up front.
// EXPECTED: only /src/main.ts is transformed after the first request; /src/a.ts has a graph node
// (discovered as an import) but transformResult === null until the browser asks for it;
// /src/unused.ts is never transformed. Ends with "RESULT a-on-demand-transform PASS".
import { dev, fetcher, reporter } from './lib.mjs'

const r = reporter('a-on-demand-transform', 'dev server transforms on demand')
const transformed = []
const counter = {
  name: 'transform-counter',
  transform(_code, id) {
    if (id.includes('/fixture/src/')) transformed.push(id.split('/fixture')[1])
  },
}
const server = await dev(5401, { plugins: [counter] })
const get = fetcher(5401)
const graph = server.environments.client.moduleGraph

await get('/') // the HTML itself never triggers a JS transform
r.ok('index.html request transforms no source module', transformed.length === 0, `transformed=${JSON.stringify(transformed)}`)

await get('/src/main.ts')
r.ok('after GET /src/main.ts only main.ts was transformed', transformed.length === 1 && transformed[0] === '/src/main.ts', JSON.stringify(transformed))

const a = await graph.getModuleByUrl('/src/a.ts')
r.ok('a.ts is already a node in the module graph (found via import analysis)', Boolean(a))
r.ok('...but a.ts has NOT been transformed yet (transformResult is null)', a?.transformResult == null)

await get('/src/a.ts')
r.ok('after GET /src/a.ts it is transformed', transformed.includes('/src/a.ts'), JSON.stringify(transformed))
r.ok('b.ts (imported by a.ts) still not transformed', !transformed.includes('/src/b.ts'))
r.ok('unused.ts never transformed', !transformed.includes('/src/unused.ts'))
const unusedNode = await graph.getModuleByUrl('/src/unused.ts')
r.ok('unused.ts has no module-graph node at all', !unusedNode)
r.info(`transform order: ${transformed.join(' -> ')}`)
r.info(`module graph size (urlToModuleMap): ${graph.urlToModuleMap.size}`)

await server.close()
r.done()
