import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Em desenvolvimento (npm run dev) as chamadas /api vão para o FastAPI.
// API_URL permite apontar para o container (docker-compose.dev.yml usa http://api:8000).
const apiUrl = process.env.API_URL || 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: { host: true, proxy: { '/api': apiUrl }, watch: { usePolling: !!process.env.CHOKIDAR_USEPOLLING } },
  preview: { proxy: { '/api': apiUrl } },
})
