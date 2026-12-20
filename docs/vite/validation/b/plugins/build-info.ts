import type { Plugin } from 'vite'

const virtualId = 'virtual:build-info'
const resolvedId = '\0' + virtualId

export function buildInfo(): Plugin {
  return {
    name: 'build-info',
    enforce: 'pre',
    config: () => ({ define: { __APP_VERSION__: JSON.stringify('1.2.3') } }),
    resolveId(id) {
      if (id === virtualId) return resolvedId
    },
    load(id) {
      if (id === resolvedId)
        return `export const env = ${JSON.stringify(this.environment.name)}`
    },
    transformIndexHtml: () => [
      { tag: 'meta', attrs: { name: 'built-by', content: 'bookshelf' }, injectTo: 'head' },
    ],
    configureServer(server) {
      server.middlewares.use('/ping', (_req, res) => res.end('pong'))
    },
    hotUpdate({ file }) {
      if (file.endsWith('.md')) {
        this.environment.hot.send({ type: 'custom', event: 'note-changed', data: { file } })
        return []
      }
    },
  }
}
