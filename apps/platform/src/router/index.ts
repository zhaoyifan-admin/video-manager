import { ElMessageBox } from 'element-plus'
import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { staticRoutes, globalFallbackRoute, getDefaultConsolePath } from './static'
import { hasPermission, syncConsoleRoutes, resetDynamicRoutes } from './dynamic'
import { useAuthStore } from '../stores/auth'
import { useTabsStore } from '../stores/tabs'
import { setUnauthorizedHandler } from '../api'
import { t } from '@/locales'

let kickAlertActive = false

const router = createRouter({
  history: createWebHistory(),
  routes: staticRoutes,
})

// 全局兜底；main 内的 404 在动态菜单同步后注册，避免通配路由抢占具体菜单。
router.addRoute(globalFallbackRoute)

router.beforeEach(async (to: RouteLocationNormalized) => {
  const auth = useAuthStore()
  // 登录页：会话内已确认无登录态（退出登录 / 401）时不再请求 /auth/me，
  // 避免登录页多发一次注定 401 的探测；首次进入（可能带有效会话）仍探测一次，
  // 用于自动跳回控制台。
  if (to.name === 'login') {
    if (auth.sessionEnded) return true
    const user = await auth.ensureLoaded()
    return user ? { name: 'main' } : true
  }
  const user = await auth.ensureLoaded()
  const isPublic = to.meta?.public === true
  // /main 是控制台保护区：直接粘贴 /main/xxx 到未登录设备时，动态路由尚未注入，
  // 请求会被 public 的 404 兜底接住——此时也必须回登录页，不能以 404 面目放行。
  if (!user && (!isPublic || to.path.startsWith('/main'))) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (user && to.path.startsWith('/main')) {
    const firstPass = await syncConsoleRoutes(router, user)
    // /main 根路径：菜单同步完成后再决定落点，避免解析期 redirect 读到旧值。
    if (to.name === 'main') {
      return { path: getDefaultConsolePath(), replace: true }
    }
    // 动态路由在守卫内注入，必须用完整路径重新导航一次才能命中。
    if (firstPass && to.name === 'not-found-catch-all') {
      return { path: to.path, query: to.query, hash: to.hash, replace: true }
    }
    if (!hasPermission(user, to.meta.permission as string | undefined)) {
      return { name: 'forbidden', query: { redirect: to.fullPath } }
    }
  }
  return true
})

setUnauthorizedHandler((kicked?: boolean) => {
  const auth = useAuthStore()
  auth.resetAuth()
  // 会话已失效（被踢或 401）：页签含 localStorage 持久化一并清空，下次登录不残留。
  useTabsStore().reset()
  resetDynamicRoutes(router)
  if (router.currentRoute.value.name !== 'login') {
    if (kicked) {
      // 同账号互踢：阻断式提示后回登录页（防抖，避免并发 401 弹多个框）
      if (!kickAlertActive) {
        kickAlertActive = true
        ElMessageBox.alert(t('您的账号已在其他设备登录，您已被迫下线'), t('下线通知'), { type: 'warning' })
          .finally(() => {
            kickAlertActive = false
            router.push({ name: 'login' })
          })
      }
    } else {
      router.push({ name: 'login' })
    }
  }
})

export default router
