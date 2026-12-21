import { fileURLToPath } from 'node:url'
import http from 'node:http'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

const root = fileURLToPath(new URL('.', import.meta.url))

/**
 * dev 代理上游不可达时直接 502 并给出启动指引。
 * 铁律：开发环境绝不静默回落 Flask 托管的 dist 生产包（那会造成「dev 跑生产、改了没生效」）。
 */
const failLoud = (label: string) => (proxy: { on(event: string, listener: (...args: unknown[]) => void): void }) => {
  proxy.on('error', (...args: unknown[]) => {
    const err = args[0] as NodeJS.ErrnoException
    const res = args[2] as unknown
    if (!(res instanceof http.ServerResponse)) return
    res.writeHead(502, { 'content-type': 'text/plain; charset=utf-8' })
    res.end(`[${label}] 子系统 dev 服务器不可达（${err.code || err.message}）。\n` +
      '请在工程根目录执行 pnpm dev（turbo 并行启动全部前端），或先启动该子系统的 dev server 后刷新页面。')
  })
}

// Vben Admin 式环境分层：端口/代理目标/挂载前缀等环境差异走 .env* 文件，
// 按 turbo 触发的 mode 自动加载（dev → .env.development，build → .env.production）。
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, root)
  const devPort = Number(env.VITE_PORT || 9000)
  const apiTarget = env.VITE_API_TARGET || 'http://127.0.0.1:8000'

  // 开发态：平台内的子系统跳转直连各子系统 dev 服务器（turbo dev 并行启动），
  // 页面即源码、热更新直达（ws:true 代理子系统 HMR websocket）。
  // 生产构建不走此代理——Flask 同源托管各子系统 dist。
  const subsystemDevProxy = {
    // 业务 API 直达 Flask，避免 dev→dev 二跳
    '/video/api': { target: apiTarget, changeOrigin: true },
    '/property/api': { target: apiTarget, changeOrigin: true },
    '/school/api': { target: apiTarget, changeOrigin: true },
    // 页面与模块：直达子系统 dev 服务器
    '/video': {
      target: env.VITE_DEV_VIDEO || 'http://localhost:9001',
      changeOrigin: true,
      ws: true,
      configure: failLoud('video'),
    },
    '/property': {
      target: env.VITE_DEV_PROPERTY || 'http://localhost:9002',
      changeOrigin: true,
      ws: true,
      configure: failLoud('property'),
    },
    '/school': {
      target: env.VITE_DEV_SCHOOL || 'http://localhost:9003',
      changeOrigin: true,
      ws: true,
      configure: failLoud('school'),
    },
    // 平台自身业务与统一认证
    '/api': { target: apiTarget, changeOrigin: true },
  }

  // preview = 生产演练：托管的是 dist，子系统跳转与 API 走 Flask 挂载（与线上拓扑一致）
  const subsystemProdProxy = (target: string) => ({
    '/video': { target, changeOrigin: true },
    '/property': { target, changeOrigin: true },
    '/school': { target, changeOrigin: true },
  })

  return {
    root,
    base: env.VITE_BASE_PATH || '/',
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
      proxy: subsystemDevProxy,
    },
    preview: {
      // preview 与 dev 错开端口（+100），避免静态预览占用 dev 端口被误当成开发服务器
      host: env.VITE_HOST || 'localhost',
      port: devPort + 100,
      strictPort: true,
      proxy: {
        ...subsystemProdProxy(apiTarget),
        '/api': { target: apiTarget, changeOrigin: true },
      },
    },
  }
})
