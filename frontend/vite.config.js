import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En production (Docker), Nginx relaie /api vers le backend.
// En développement local (npm run dev), ce proxy fait la même chose.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000'
    }
  }
})
