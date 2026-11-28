import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The API the dev and preview servers proxy /v1 to. Tests point this at an isolated test API.
const apiTarget = process.env.VITE_API_TARGET || 'http://127.0.0.1:8000'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/v1': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
  preview: {
    port: 5173,
    host: true,
    proxy: {
      '/v1': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
})
