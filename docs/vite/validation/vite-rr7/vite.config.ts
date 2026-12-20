import { reactRouter } from '@react-router/dev/vite'
import { defineConfig } from 'vite'

// The whole framework is one Vite plugin: it creates the `client` + `ssr` environments,
// generates route manifests and virtual modules, and wires the server build to build/server/index.js.
export default defineConfig({
  plugins: [reactRouter()],
  resolve: { tsconfigPaths: true }, // Vite 8 native replacement for vite-tsconfig-paths ("~/..." alias)
})
