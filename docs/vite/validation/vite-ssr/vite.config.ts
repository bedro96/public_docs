import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Makes Vite log a warning if anything still calls the legacy server.ssrLoadModule().
  future: { removeSsrLoadModule: 'warn' },
})
