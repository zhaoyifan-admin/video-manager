import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const root = fileURLToPath(new URL('.', import.meta.url))
const apiTarget = 'http://127.0.0.1:5000'

// 子系统是独立整页 SPA，开发态从平台跳转到 /<code>/ 时必须原样转发到后端挂载，
// 否则会被 Vite 当作平台 SPA 回退并落到平台前端的 404。新增子系统时在此补一行。
const subsystemProxy = {
  '/video': { target: apiTarget, changeOrigin: true },
  '/property': { target: apiTarget, changeOrigin: true },
  '/school': { target: apiTarget, changeOrigin: true },
}

export default defineConfig({
  root,
  base: '/',
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  server: {
    port: 9000,
    proxy: {
      ...subsystemProxy,
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
  preview: {
    proxy: {
      ...subsystemProxy,
      '/api': {
        target: apiTarget,
        changeOrigin: true,
      },
    },
  },
})
