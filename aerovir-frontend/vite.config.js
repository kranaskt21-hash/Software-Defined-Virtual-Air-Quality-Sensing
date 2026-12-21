import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// The browser only ever talks to /api on this dev server; Vite forwards it to
// the FastAPI backend. The Gemini key stays on the backend and never reaches the page.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: process.env.BACKEND_URL || 'http://localhost:8000', changeOrigin: true },
    },
  },
})
