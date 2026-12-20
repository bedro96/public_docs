import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { buildInfo } from './plugins/build-info.ts'

// Object-form manualChunks was the Rollup spelling; Rolldown rejects it (see results/05-build.txt)
export default defineConfig({
  plugins: [react(), buildInfo()],
  build: {
    outDir: 'dist-manual',
    rollupOptions: { output: { manualChunks: { vendor: ['react', 'react-dom'] } } },
  },
})
