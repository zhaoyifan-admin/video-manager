import { localizedMenu, t } from '@/locales'
import type { Component } from 'vue'
import type { RouteRecordRaw, Router } from 'vue-router'
import NotFound from '../views/error/NotFound.vue'
import ModulePlaceholderPage from '../views/ModulePlaceholderPage.vue'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import type { CurrentUser, MenuNode } from '@video-manager/shared'

const DYNAMIC_PREFIX = 'school-dynamic-'
// school 布局内的 404 兜底路由名：布局层据此把「页面不存在」排除出页签
export const FALLBACK_ROUTE_NAME = `${DYNAMIC_PREFIX}fallback`

// 构建期自动发现 views 下页面；运行期只按后端登记的 componentPath 解析，不做任意路径 import。
// 新增页面流程：建 .vue → 组件标识管理页登记路径 → 菜单引用，不再改本文件。
type ViewLoader = () => Promise<{ default: Component }>
const viewModules = import.meta.glob<{ default: Component }>([
  '/src/views/**/*.vue',
  '!/src/views/error/*.vue',
  '!/src/views/LoginPage.vue',
  '!/src/views/ModulePlaceholderPage.vue',
])
const placeholderLoader: ViewLoader = () => Promise.resolve({ default: ModulePlaceholderPage })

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
    resource?: string
    hidden?: boolean
  }
}

let dynamicRouteNames: string[] = []
let routesSignature = ''

export const hasPermission = (user: CurrentUser | null, code?: string): boolean => {
  if (!code) return true
  const permissions = user?.permissions || []
  return permissions.includes('*') || permissions.includes(code)
}

// auth store 已把菜单 path 转成应用内路径（/dashboard）；这里去掉前导斜杠作为子路由 path。
// 目录节点的 route_path 带尾斜杠（如 /school/portal/），需一并去掉，否则子路由匹配异常。
const relativePath = (path: string): string =>
  path.replace(/^\//, '').replace(/\/+$/, '') || 'index'

const collectMenuRoutes = (
  nodes: MenuNode[] | undefined,
  locale: string,
  output: DynamicEntry[] = [],
): DynamicEntry[] => {
  for (const node of nodes || []) {
    // 根 DIR 只用于侧栏分组；其子项按后端菜单逐条生成路由。
    const isRootDir = node.type === 'DIR' && (node.path === '/' || node.path === '')
    if (node.path && !isRootDir) {
      output.push({
        node,
        path: relativePath(node.path),
        absolutePath: node.path,
        // 智慧校园首页是首屏落点，保留稳定 name 供路由守卫与重定向判断。
        name: node.code === 'school-dashboard' ? 'dashboard' : `${DYNAMIC_PREFIX}${node.code}`,
        component: resolveView(node),
        meta: {
          title: localizedMenu(node.title, node.i18n, locale),
          permission: node.permission,
          cache: Boolean(node.cache),
          icon: node.icon,
          resource: node.componentProps?.resource as string | undefined,
          hidden: node.hidden,
        },
      })
    }
    if (node.children?.length) collectMenuRoutes(node.children, locale, output)
  }
  return output
}

const firstVisibleMenu = (
  entry: DynamicEntry,
  visibleByCode: Map<string, DynamicEntry>,
  visited = new Set<string>(),
): DynamicEntry | null => {
  if (visited.has(entry.node.code)) return null
  visited.add(entry.node.code)
  if (entry.node.type === 'MENU' && !entry.meta.hidden) return entry
  for (const child of entry.node.children || []) {
    const childEntry = visibleByCode.get(child.code)
    if (!childEntry) continue
    const hit = firstVisibleMenu(childEntry, visibleByCode, visited)
    if (hit) return hit
  }
  return null
}

// 由后端菜单同步校园动态路由；签名未变时跳过注册，避免重复导航。
export const syncSchoolRoutes = async (router: Router, user: CurrentUser | null): Promise<boolean> => {
  const menus: MenuNode[] = await useAuthStore().ensureMenusLoaded()
  const targetRoutes = collectMenuRoutes(menus, useLocaleStore().locale)
  const visibleRoutes = targetRoutes.filter((item) => hasPermission(user, item.meta.permission))
  const signature = JSON.stringify({
    id: user?.id,
    routes: visibleRoutes.map((item) => item.name),
    components: visibleRoutes.map((item) => item.node.componentPath || ''),
    resources: visibleRoutes.map((item) => item.meta.resource || ''),
    permissions: user?.permissions || [],
  })
  if (signature === routesSignature) return false

  for (const name of dynamicRouteNames) router.removeRoute(name)
  dynamicRouteNames = []

  const visibleByCode = new Map(visibleRoutes.map((item) => [item.node.code, item]))
  for (const item of visibleRoutes) {
    // 目录若登记了组件路径，说明它自身承载页面。
    // 这类目录的子资源页可能全部 hidden，redirect 会退化为 /403，必须按页面路由注册。
    const ownView = item.node.type === 'DIR' && Boolean(item.node.componentPath)
    const route: RouteRecordRaw = item.node.type === 'DIR' && !ownView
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
    router.addRoute('school', route)
    dynamicRouteNames.push(item.name)
  }

  router.addRoute('school', {
    path: ':pathMatch(.*)*',
    name: FALLBACK_ROUTE_NAME,
    component: NotFound,
    meta: { title: t('页面不存在') },
  })
  dynamicRouteNames.push(FALLBACK_ROUTE_NAME)
  routesSignature = signature
  return true
}

const clearDynamicRoutes = (router: Router): void => {
  for (const name of dynamicRouteNames) router.removeRoute(name)
  dynamicRouteNames = []
  routesSignature = ''
}

export const invalidateSchoolRoutes = (router: Router): void => clearDynamicRoutes(router)
export const resetSchoolRoutes = (router: Router): void => clearDynamicRoutes(router)
