import { localizedMenu, t } from '@/locales'
import type { Component } from 'vue'
import type { RouteRecordRaw, Router } from 'vue-router'
import NotFound from '../views/error/NotFound.vue'
import SystemPlaceholder from '../views/SystemPlaceholder.vue'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import type { CurrentUser, MenuNode } from '@video-manager/shared'

const DYNAMIC_PREFIX = 'school-dynamic-'

// 构建期自动发现 views 下的页面；运行期只按后端 componentPath 在已发现集合内解析，
// 不做任意路径动态 import（新增页面流程：建 .vue → 组件标识管理页登记 → 菜单引用）。
type ViewLoader = () => Promise<{ default: Component }>
const viewModules = import.meta.glob<{ default: Component }>([
  '/src/views/**/*.vue',
  '!/src/views/error/*.vue',
  '!/src/views/LoginPage.vue',
  '!/src/views/SystemPlaceholder.vue',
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
    resource?: string
    mode?: string
  }
}

let dynamicRouteNames: string[] = []
let routesSignature = ''

export const hasPermission = (user: CurrentUser | null, code?: string): boolean => {
  if (!code) return true
  const permissions = user?.permissions || []
  return permissions.includes('*') || permissions.includes(code)
}

// auth store 已把菜单 path 转成应用内路径（/notices/...），这里去掉前导斜杠作为子路由 path。
const relativePath = (path: string): string => path.replace(/^\//, '') || 'index'

const collectMenuRoutes = (
  nodes: MenuNode[] | undefined,
  locale: string,
  output: DynamicEntry[] = [],
): DynamicEntry[] => {
  for (const node of nodes || []) {
    const isRootDir = node.type === 'DIR' && (node.path === '/' || node.path === '')
    if (node.path && !isRootDir) {
      output.push({
        node,
        path: relativePath(node.path),
        absolutePath: node.path,
        name: `${DYNAMIC_PREFIX}${node.code}`,
        component: resolveView(node),
        meta: {
          title: localizedMenu(node.title, node.i18n, locale),
          permission: node.permission,
          cache: Boolean(node.cache),
          icon: node.icon,
          resource: node.componentProps?.resource as string | undefined,
          mode: node.componentProps?.mode as string | undefined,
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
  if (entry.node.type === 'MENU') return entry
  for (const child of entry.node.children || []) {
    const childEntry = visibleByCode.get(child.code)
    if (!childEntry) continue
    const hit = firstVisibleMenu(childEntry, visibleByCode, visited)
    if (hit) return hit
  }
  return null
}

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
    // 目录若登记了组件路径，说明它自身承载页面；仅无组件路径时才按 redirect 处理。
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
    name: `${DYNAMIC_PREFIX}fallback`,
    component: NotFound,
    meta: { title: t('页面不存在') },
  })
  dynamicRouteNames.push(`${DYNAMIC_PREFIX}fallback`)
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
