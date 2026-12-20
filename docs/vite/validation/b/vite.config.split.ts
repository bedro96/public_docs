import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { buildInfo } from './plugins/build-info.ts'

// Vendor chunk split with the Rolldown-native codeSplitting groups (rollupOptions.manualChunks is the deprecated spelling)
export default defineConfig({
  plugins: [react(), buildInfo()],
  build: {
    outDir: 'dist-split',
    manifest: true,
    rolldownOptions: {
      output: {
        codeSplitting: { groups: [{ name: 'vendor', test: /node_modules/ }] },
      },
    },
  },
})
