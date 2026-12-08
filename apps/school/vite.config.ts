import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const root = fileURLToPath(new URL('.', import.meta.url))

export default defineConfig({
  root,
  base: '/school/',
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
    port: 9003,
    proxy: {
      // 智慧校园子系统：业务接口与静态资源都挂在 /school 前缀下。
      '/school': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
      // 登录与滑块验证码走主系统统一认证接口，同源共享会话 Cookie。
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
})
