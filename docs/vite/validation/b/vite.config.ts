import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { buildInfo } from './plugins/build-info.ts'

export default defineConfig({
  plugins: [react(), buildInfo()],
})
