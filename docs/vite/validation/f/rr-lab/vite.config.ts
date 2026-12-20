import { reactRouter } from '@react-router/dev/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [reactRouter()],
  // Vite 8 reads tsconfig "paths" natively: the Next-style "@/..." imports keep working
  resolve: { tsconfigPaths: true },
})
