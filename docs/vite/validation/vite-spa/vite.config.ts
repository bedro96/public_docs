import { defineConfig, loadEnv, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import { serve } from '@hono/node-server'
import { createApi } from './server/app.ts'

const API_PORT = Number(process.env.BOOKSHELF_API_PORT ?? 8787)

// Starts the Hono API next to the Vite dev server (and `vite preview`).
// `vite build` never calls these hooks, so nothing from ./server ends up in dist.
function bookshelfApi(): Plugin {
  let started = false
  const start = (mode: string, close: (fn: () => void) => void) => {
    if (started) return
    started = true
    const env = loadEnv(mode, process.cwd(), '') // '' = no prefix filter: server-only view
    const api = serve({ fetch: createApi(env).fetch, port: API_PORT })
    close(() => api.close())
  }
  return {
    name: 'bookshelf-api',
    configureServer(server) {
      start(server.config.mode, (fn) => server.httpServer?.once('close', fn))
    },
    configurePreviewServer(server) {
      start(server.config.mode, (fn) => server.httpServer.once('close', fn))
    },
  }
}

const proxy = { '/api': `http://127.0.0.1:${API_PORT}` }

export default defineConfig({
  plugins: [react(), bookshelfApi()],
  server: { proxy },
  preview: { proxy },
  build: { manifest: true },
})
