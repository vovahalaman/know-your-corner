import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // The map loads late. Without this, the dev server reloads the page, and the chat, when it first appears.
  optimizeDeps: { include: ['maplibre-gl'] },
  // While developing: calls to /api go to the Python server.
  // Written as { target }, it keeps the page's own address, which Python needs for the way back from Google.
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000' } } },
})
