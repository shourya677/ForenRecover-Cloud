import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const backendTarget = 'http://127.0.0.1:8001'

export default defineConfig({
  plugins: [react()],

  server: {
    host: '127.0.0.1',
    port: 5174,
    strictPort: true,

    proxy: {
      '/api': {
        target: backendTarget,
        changeOrigin: true,
      },
    },
  },

  preview: {
    host: '127.0.0.1',
    port: 4174,
    strictPort: true,

    proxy: {
      '/api': {
        target: backendTarget,
        changeOrigin: true,
      },
    },
  },
})
