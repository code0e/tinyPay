import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const djangoOrigin = 'http://127.0.0.1:8000'
const apiProxy = {
  '/api': {
    target: djangoOrigin,
    changeOrigin: true,
  },
}

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    host: '127.0.0.1',
    proxy: apiProxy,
  },
  preview: {
    port: 4173,
    host: '127.0.0.1',
    proxy: apiProxy,
  },
})

