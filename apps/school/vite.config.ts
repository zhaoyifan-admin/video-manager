import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const root = fileURLToPath(new URL('.', import.meta.url))

// Vben Admin 式环境分层：端口/代理目标/挂载前缀等环境差异走 .env* 文件，
// 按 turbo 触发的 mode 自动加载（dev → .env.development，build → .env.production）。
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, root)
  const devPort = Number(env.VITE_PORT || 9003)
  const apiTarget = env.VITE_API_TARGET || 'http://127.0.0.1:8080'
  const apiProxy = {
    // 业务接口走 /school/api（shared:SCHOOL_API_BASE）。
    // 红线：禁止代理整个 /school 前缀——Vite proxy 先于模块转换中间件执行，
    // 整段代理会把 /school/src/*.vue 等前端模块请求也转给 Flask，
    // Flask 用 dist 构建包做 SPA 回退，dev 前端被完全遮蔽（表现为「改了没生效」）。
    '/school/api': { target: apiTarget, changeOrigin: true },
    // 登录与滑块验证码走主系统统一认证接口，同源共享会话 Cookie。
    '/api': { target: apiTarget, changeOrigin: true },
  }

  return {
    root,
    base: env.VITE_BASE_PATH || '/school/',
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
      // 监听地址走 VITE_HOST（0.0.0.0 = 内网可访问；缺省仅本机）
      host: env.VITE_HOST || 'localhost',
      port: devPort,
      // dev 必须独占端口：被占用直接报错退出，禁止静默漂移造成「改了没生效」假象
      strictPort: true,
      proxy: apiProxy,
    },
    preview: {
      // preview 与 dev 错开端口（+100），避免静态预览占用 dev 端口被误当成开发服务器
      host: env.VITE_HOST || 'localhost',
      port: devPort + 100,
      strictPort: true,
      proxy: apiProxy,
    },
  }
})
