import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  // Load env vars so VITE_BACKEND_PORT can override the proxy target
  const env = loadEnv(mode, process.cwd(), '')
  const backendPort = env.VITE_BACKEND_PORT || '8000'
  const backendTarget = `http://localhost:${backendPort}`

  return {
    plugins: [react()],
    server: {
      port: 5173,
      // Proxy all /api and /auth requests to the backend.
      // This means the frontend never hardcodes a backend URL — it uses
      // relative paths (/api/...) and Vite forwards them automatically.
      proxy: {
        '/api': {
          target: backendTarget,
          changeOrigin: true,
        },
        '/auth': {
          target: backendTarget,
          changeOrigin: true,
        },
        '/health': {
          target: backendTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
