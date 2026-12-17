import { createApp, h } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory, RouterView, type RouteRecordRaw } from 'vue-router'
// Font Awesome 6 免费版：基础样式 + solid / regular 两套字形，本地依赖离线可用。
// 项目没有用到 brands 品牌图标，刻意不引 all.min.css，避免多打包 300KB+ 无用字体。
import '@fortawesome/fontawesome-free/css/fontawesome.min.css'
import '@fortawesome/fontawesome-free/css/solid.min.css'
import '@fortawesome/fontawesome-free/css/regular.min.css'
import './theme.css'
import App from './App.vue'
import PlayerPage from './PlayerPage.vue'
import DetailPage from './DetailPage.vue'
import LoginPage from './LoginPage.vue'
import MySubmissionsPage from './MySubmissionsPage.vue'
import GlobalFeedback from './ui/GlobalFeedback.vue'
import { vLazyCover } from './composables/useCover'
import { useAuthStore } from './stores/auth'
import { useLocaleStore } from './stores/locale'
import { useThemeStore } from './stores/theme'
import { i18n } from './locales'
import { setUnauthorizedHandler } from './api'

// 视频子系统挂载在管理平台的 /video/ 下；独立开发时 vite 也按该 base 提供资源。
const VIDEO_BASE = '/video'
const videoHref = (path: string): string => {
  if (path === VIDEO_BASE) return `${VIDEO_BASE}/`
  if (path.startsWith(`${VIDEO_BASE}/`)) return path
  if (!path || path === '/') return `${VIDEO_BASE}/`
  return `${VIDEO_BASE}${path.startsWith('/') ? path : `/${path}`}`
}

// 统一登录入口在主系统：子系统不自行要求账号密码，过期后带原路径回到 /login。
const gotoMainLogin = (redirect?: string, kicked?: boolean): void => {
  const from = `${window.location.pathname}${window.location.search}${window.location.hash}`
  const target = redirect || videoHref(from)
  const kickMark = kicked ? '&kicked=1' : ''
  window.location.assign(`/login?redirect=${encodeURIComponent(target)}${kickMark}`)
}

const routes: RouteRecordRaw[] = [
  { path: '/', name: 'list', component: App }, // 视频列表页
  { path: '/login', name: 'login', component: LoginPage }, // 登录 / 注册页（子系统直连兜底）
  { path: '/detail/:id', name: 'detail', component: DetailPage }, // 影片详情页
  { path: '/play/:id', name: 'play', component: PlayerPage }, // 独立播放页
  { path: '/my-submissions', name: 'mySubmissions', component: MySubmissionsPage }, // 审核结果页（日常必需）
  // 审核中心 / 站点管理 / 分类管理已搬移至主系统控制台（/main/video-mgmt/*）。
]

const router = createRouter({
  history: createWebHistory('/video/'),
  routes,
})

// 全局路由守卫：先确认登录态，再按页面权限放行
router.beforeEach(async (to) => {
  const user = await useAuthStore().ensureLoaded()
  if (to.name === 'login') {
    return user ? { name: 'list' } : true
  }
  if (!user) {
    gotoMainLogin(videoHref(to.fullPath))
    return false
  }
  return true
})

// 任意接口返回 401（登录过期 / 被新登录互踢）：清空登录态并回到主系统入口，登录后原路返回；
// 被踢时 URL 携带 kicked=1，由主系统登录页弹出下线提示
setUnauthorizedHandler((kicked?: boolean) => {
  useAuthStore().resetAuth()
  gotoMainLogin(undefined, kicked)
})

// 根组件：路由视图 + 全局 Toast / 确认框（全部手写，无 UI 框架）
const app = createApp({
  render: () => [h(RouterView), h(GlobalFeedback)],
})

const pinia = createPinia()
app.use(pinia)
app.use(i18n)
app.use(router)
app.directive('lazy-cover', vLazyCover) // 卡片懒截帧指令（VideoCard 使用）

// 首屏渲染前落定主题与语言，避免闪屏 / 中文先闪一帧
useThemeStore().initTheme()
useLocaleStore().init()

app.mount('#app')
