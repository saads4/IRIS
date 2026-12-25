import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // VITE_BACKEND_URL is used by Docker, where the backend is another host.
  const target = env.VITE_BACKEND_URL || `http://127.0.0.1:${env.VITE_BACKEND_PORT || '8000'}`
  // The app calls relative URLs; Vite forwards them to the backend.
  const proxy = { '/api': target, '/health': target }

  return {
    plugins: [react(), tailwindcss()],
    server: { port: 5173, proxy },
    preview: { port: 5173, proxy },
  }
})
