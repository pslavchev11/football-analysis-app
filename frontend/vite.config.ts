import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
  // Dates must not depend on the machine's timezone: run every test west of Greenwich.
  test: { include: ['src/**/*.test.ts'], env: { TZ: 'America/Los_Angeles' } },
})
