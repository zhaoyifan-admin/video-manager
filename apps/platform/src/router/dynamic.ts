import { localizedMenu, t } from '@/locales'
import type { Component } from 'vue'
import type { RouteRecordRaw, Router } from 'vue-router'
import NotFound from '../views/error/NotFound.vue'
import SystemPlaceholder from '../views/system/SystemPlaceholder.vue'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import type { CurrentUser, MenuNode } from '@video-manager/shared'
import { setDefaultConsolePath, resetDefaultConsolePath } from './static'

// 动态路由：由后端 /api/system/menus 返回的菜单树生成，挂载在 main 下。
const DYNAMIC_PREFIX = 'main-dynamic-'
// main 布局内的 404 兜底路由名：布局层据此把「页面不存在」排除出页签
export const FALLBACK_ROUTE_NAME = `${DYNAMIC_PREFIX}fallback`

// 构建期自动发现 views 下的所有页面组件；新增 .vue 文件无需改本文件。
// 运行期只用后端登记的 componentPath 在已发现的集合内解析，不做任意路径 import。
type ViewLoader = () => Promise<{ default: Component }>
const viewModules = import.meta.glob<{ default: Component }>([
  '/src/views/**/*.vue',
  '!/src/views/error/*.vue',
  '!/src/views/system/SystemPlaceholder.vue',
])
const placeholderLoader: ViewLoader = () => Promise.resolve({ default: SystemPlaceholder })

const resolveView = (node: MenuNode): ViewLoader => {
  const path = node.componentPath
  if (!path) return placeholderLoader
  return (viewModules[`/src/views/${path}`] as ViewLoader) || placeholderLoader
}

interface DynamicEntry {
  node: MenuNode
  path: string
  absolutePath: string
  name: string
  component: ViewLoader
  meta: {
    title: string
    permission?: string
    cache: boolean
    icon?: string
    optionKey?: string
  }
}

let dynamicRouteNames: string[] = []
let routesSignature = ''

// 权限码判断：无权限码放行；管理员的 '*' 通配；否则精确匹配。
export const hasPermission = (user: CurrentUser | null, code?: string): boolean => {
  if (!code) return true
  const permissions = user?.permissions || []
  return permissions.includes('*') || permissions.includes(code)
}

// 主系统动态路由的防御过滤：只接纳 /main 路由（空路径由子节点决定）。
// 与后端 rbac._is_main_menu 同口径——视频运营管理入口虽 subCode=video，
// 但路径为 /main/video-mgmt，属主系统页面；/property、/video 等子系统业务菜单不得注册进主系统。
const isMainNode = (node: MenuNode): boolean =>
  !node.path || node.path.startsWith('/main')

// 收集所有带路径的菜单节点：DIR（目录）也要生成路由，否则目录路径会落进 404。
const collectMenuRoutes = (
  nodes: MenuNode[] | undefined,
  locale: string,
  output: DynamicEntry[] = [],
): DynamicEntry[] => {
  for (const node of nodes || []) {
    if (!isMainNode(node)) continue
    if (node.path) {
      output.push({
        node,
        path: node.path.replace(/^\/main\/?/, '') || 'index',
        absolutePath: node.path,
        name: `${DYNAMIC_PREFIX}${node.code}`,
        component: resolveView(node),
        meta: {
          title: localizedMenu(node.title, node.i18n, locale),
          permission: node.permission,
          cache: Boolean(node.cache),
          icon: node.icon,
          optionKey: node.optionKey,
        },
      })
    }
    if (node.children?.length) collectMenuRoutes(node.children, locale, output)
  }
  return output
}

// 目录 redirect：取其下第一个有权限的菜单；visibleByCode 已过滤过权限。
const firstVisibleMenu = (
  entry: DynamicEntry,
  visibleByCode: Map<string, DynamicEntry>,
  visited = new Set<string>(),
): DynamicEntry | null => {
  if (visited.has(entry.node.code)) return null
  visited.add(entry.node.code)
  if (entry.node.type === 'MENU') return entry
  for (const child of entry.node.children || []) {
    const childEntry = visibleByCode.get(child.code)
    if (!childEntry) continue
    const hit = firstVisibleMenu(childEntry, visibleByCode, visited)
    if (hit) return hit
  }
  return null
}

// 按当前用户与后端菜单同步动态路由；菜单按需加载且同一会话只请求一次。
// 签名未变时跳过 addRoute，避免重复导航触发的重复注册。
export const syncConsoleRoutes = async (router: Router, user: CurrentUser | null): Promise<boolean> => {
  const menus: MenuNode[] = await useAuthStore().ensureMenusLoaded()

  const targetRoutes = collectMenuRoutes(menus, useLocaleStore().locale)
  const visibleRoutes = targetRoutes.filter((item) => hasPermission(user, item.meta.permission))
  const signature = JSON.stringify({
    id: user?.id,
    routes: visibleRoutes.map((item) => item.name),
    components: visibleRoutes.map((item) => item.node.componentPath || ''),
    optionKeys: visibleRoutes.map((item) => item.meta.optionKey || ''),
    permissions: user?.permissions || [],
  })
  if (signature === routesSignature) return false

  for (const name of dynamicRouteNames) router.removeRoute(name)
  dynamicRouteNames = []

  const visibleByCode = new Map(visibleRoutes.map((item) => [item.node.code, item]))
  for (const item of visibleRoutes) {
    const route: RouteRecordRaw = item.node.type === 'DIR'
      ? {
          path: item.path,
          name: item.name,
          meta: item.meta,
          redirect: firstVisibleMenu(item, visibleByCode)?.absolutePath || '/403',
        }
      : {
          path: item.path,
          name: item.name,
          meta: item.meta,
          component: item.component,
        }
    router.addRoute('main', route)
    dynamicRouteNames.push(item.name)
  }

  // 工作台是一级 MENU，优先作为默认落点；没有工作台时再退回原来的「首个目录」
  const workbench = visibleRoutes.find((item) => item.node.code === 'workbench')
  const firstTop = visibleRoutes.find((item) => !item.node.parentId && item.node.type === 'DIR')
    || visibleRoutes.find((item) => !item.node.parentId)
  const landing = workbench || (firstTop ? firstVisibleMenu(firstTop, visibleByCode) : null)
  setDefaultConsolePath(landing?.absolutePath)

  // main 内兜底必须在动态路由之后注册，否则通配路由会抢占具体菜单路径。
  router.addRoute('main', {
    path: ':pathMatch(.*)*',
    name: FALLBACK_ROUTE_NAME,
    component: NotFound,
    meta: { title: t('页面不存在') },
  })
  dynamicRouteNames.push(FALLBACK_ROUTE_NAME)
  routesSignature = signature
  return true
}

// 清空当前已注册的动态路由；退出登录、授权变更等情况复用。
const clearDynamicRoutes = (router: Router): void => {
  for (const name of dynamicRouteNames) router.removeRoute(name)
  dynamicRouteNames = []
  routesSignature = ''
  resetDefaultConsolePath()
}

// 角色授权变更后清空旧路由；菜单缓存由 auth.invalidateMenus() 失效，下次进入控制台再拉。
export const invalidateConsoleRoutes = (router: Router): void => {
  clearDynamicRoutes(router)
}

// 退出登录或登录过期时清空动态路由，防止下个账号看到上个账号的菜单。
export const resetDynamicRoutes = (router: Router): void => {
  clearDynamicRoutes(router)
}
