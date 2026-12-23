import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': { target: process.env.A1_BACKEND ?? 'http://127.0.0.1:8000', ws: true },
    },
  },
})
