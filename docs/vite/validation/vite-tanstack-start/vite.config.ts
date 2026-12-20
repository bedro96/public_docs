import { defineConfig } from 'vite'
import { tanstackStart } from '@tanstack/react-start/plugin/vite'
import viteReact from '@vitejs/plugin-react'

// tanstackStart() must come before viteReact(): it generates src/routeTree.gen.ts from src/routes/** and
// creates the client and ssr environments (the "server" bundle is the ssr environment build).
export default defineConfig({
  server: { port: 5491 },
  resolve: { tsconfigPaths: true },
  plugins: [tanstackStart(), viteReact()],
})
