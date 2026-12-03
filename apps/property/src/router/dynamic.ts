import { localizedMenu, t } from '@/locales'
import { markRaw, type Component } from 'vue'
import type { RouteRecordRaw, Router } from 'vue-router'
import DashboardPage from '../views/DashboardPage.vue'
import CrudPage from '../views/CrudPage.vue'
import BillingCrudPage from '../views/BillingCrudPage.vue'
import ModulePlaceholderPage from '../views/ModulePlaceholderPage.vue'
import NotFound from '../views/error/NotFound.vue'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import type { CurrentUser, MenuNode } from '@video-manager/shared'

// 物业菜单 component_key 为空，按 menu_code 映射到具体组件；未登记的节点落占位页。
const componentMap: Record<string, { component: Component; resource?: string }> = {
  'property-dashboard': { component: markRaw(DashboardPage) },
  'property-asset': { component: markRaw(CrudPage), resource: 'communities' },
  'property-customer': { component: markRaw(CrudPage), resource: 'owners' },
  'property-billing': { component: markRaw(BillingCrudPage), resource: 'feeItems' },
  'property-repair': { component: markRaw(ModulePlaceholderPage) },
  'property-equipment': { component: markRaw(ModulePlaceholderPage) },
  'property-pass': { component: markRaw(ModulePlaceholderPage) },
  'property-notice': { component: markRaw(ModulePlaceholderPage) },
}

const DYNAMIC_PREFIX = 'property-dynamic-'

interface DynamicEntry {
  node: MenuNode
  path: string
  absolutePath: string
  name: string
  component: Component
  resource?: string
  meta: {
    title: string
    permission?: string
    cache: boolean
    icon?: string
  }
}

let dynamicRouteNames: string[] = []
let routesSignature = ''

export const hasPermission = (user: CurrentUser | null, code?: string): boolean => {
  if (!code) return true
  const permissions = user?.permissions || []
  return permissions.includes('*') || permissions.includes(code)
}

// auth store 已把菜单 path 转成应用内路径（/assets/xxx）；这里去掉前导斜杠作为子路由 path。
const relativePath = (path: string): string => path.replace(/^\//, '') || 'index'

const collectMenuRoutes = (
  nodes: MenuNode[] | undefined,
  locale: string,
  output: DynamicEntry[] = [],
): DynamicEntry[] => {
  for (const node of nodes || []) {
    // 根 DIR（转换后为 /）只用于侧栏分组；首页 property-dashboard 由静态路由提供。
    const isRootDir = node.type === 'DIR' && (node.path === '/' || node.path === '')
    if (node.path && !isRootDir && node.code !== 'property-dashboard') {
      const mapped = componentMap[node.code]
      output.push({
        node,
        path: relativePath(node.path),
        absolutePath: node.path,
        name: `${DYNAMIC_PREFIX}${node.code}`,
        component: mapped?.component || ModulePlaceholderPage,
        resource: mapped?.resource,
        meta: {
          title: localizedMenu(node.title, node.i18n, locale),
          permission: node.permission,
          cache: Boolean(node.cache),
          icon: node.icon,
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

// 由后端菜单同步物业动态路由；签名未变时跳过注册，避免重复导航。
export const syncPropertyRoutes = async (router: Router, user: CurrentUser | null): Promise<boolean> => {
  const menus: MenuNode[] = await useAuthStore().ensureMenusLoaded()
  const targetRoutes = collectMenuRoutes(menus, useLocaleStore().locale)
  const visibleRoutes = targetRoutes.filter((item) => hasPermission(user, item.meta.permission))
  const signature = JSON.stringify({
    id: user?.id,
    routes: visibleRoutes.map((item) => item.name),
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
          meta: { ...item.meta, resource: item.resource },
          component: item.component,
        }
    router.addRoute('property', route)
    dynamicRouteNames.push(item.name)
  }

  router.addRoute('property', {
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

export const invalidatePropertyRoutes = (router: Router): void => clearDynamicRoutes(router)
export const resetPropertyRoutes = (router: Router): void => clearDynamicRoutes(router)
