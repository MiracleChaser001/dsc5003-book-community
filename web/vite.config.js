import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      // Keep the session cookie same-origin during development: the browser
      // talks to 5173 only, so /api must be proxied rather than called directly.
      '/api': {
        target: 'http://localhost:5000',
        // Must stay false. The backend compares the Host it received with the
        // Origin header to reject cross-site writes; rewriting Host to
        // localhost:5000 (changeOrigin: true) makes that comparison fail and
        // every POST/PUT/DELETE returns 403 ORIGIN_NOT_ALLOWED.
        changeOrigin: false
      }
    }
  }
})
