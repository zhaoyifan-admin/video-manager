import { ElMessageBox } from 'element-plus'
import { createRouter, createWebHistory, type RouteLocationNormalized } from 'vue-router'
import { staticRoutes, globalFallbackRoute } from './static'
import { hasPermission, syncPropertyRoutes, resetPropertyRoutes } from './dynamic'
import { useAuthStore } from '../stores/auth'
import { useTabsStore } from '../stores/tabs'
import { setUnauthorizedHandler } from '../api'
import { gotoPropertyLogin, propertyHref } from '../utils/navigation'
import { t } from '@/locales'

let kickAlertActive = false

const router = createRouter({
  history: createWebHistory('/property/'),
  routes: staticRoutes,
})

router.addRoute(globalFallbackRoute)

router.beforeEach(async (to: RouteLocationNormalized) => {
  // catch-all 虽标记 public，但直接刷新菜单页时会先命中它；此时必须先同步动态路由再决定是否 404。
  const isFallback = to.name === 'not-found-catch-all'
  if (to.meta?.public === true && !isFallback) return true
  const auth = useAuthStore()
  const user = await auth.ensureLoaded()
  if (!user) {
    // catch-all 兜底的菜单页不可当 public 放行：未登录一律回登录页（带 redirect）。
    if (to.meta?.public === true && !isFallback) return true
    gotoPropertyLogin(propertyHref(to.fullPath))
    return false
  }
  // 进入业务布局时按后端菜单同步动态路由；守卫内注入后需重新导航命中。
  if (to.name !== 'login') {
    const firstPass = await syncPropertyRoutes(router, user)
    // 首次命中 catch-all 且本轮刚注册了动态路由 → 重新导航，让新路由接管。
    if (isFallback && firstPass) {
      return { path: to.path, query: to.query, hash: to.hash, replace: true }
    }
    const required = to.meta.permission as string | undefined
    if (required && !hasPermission(user, required)) {
      if (to.name === 'dashboard') return false
      return { name: 'dashboard' }
    }
  }
  return true
})

setUnauthorizedHandler((kicked?: boolean) => {
  const auth = useAuthStore()
  auth.resetAuth()
  // 会话已失效（被踢或 401）：页签含 localStorage 持久化一并清空，下次登录不残留。
  useTabsStore().reset()
  resetPropertyRoutes(router)
  if (router.currentRoute.value.name !== 'login') {
    if (kicked) {
      // 同账号互踢：阻断式提示后回登录页（防抖，避免并发 401 弹多个框）
      if (!kickAlertActive) {
        kickAlertActive = true
        ElMessageBox.alert(t('您的账号已在其他设备登录，您已被迫下线'), t('下线通知'), { type: 'warning' })
          .finally(() => {
            kickAlertActive = false
            gotoPropertyLogin()
          })
      }
    } else {
      gotoPropertyLogin()
    }
  }
})

export default router
