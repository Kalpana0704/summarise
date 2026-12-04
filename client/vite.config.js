import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    strictPort: false,
    proxy: {
      '/api': {
        target: loadEnv(mode, process.cwd(), 'API_PROXY_TARGET').API_PROXY_TARGET || 'http://127.0.0.1:5000',
        changeOrigin: true,
        // Allow time for summarization and multiple provider attempts.
        timeout: 260000,
        proxyTimeout: 260000,
      },
    },
  },
}));
