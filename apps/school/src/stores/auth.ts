import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { CurrentUser, MenuNode } from '@video-manager/shared'
import { fetchCurrentUser, fetchSchoolMenus, type SchoolMenuNode } from '../api'
import { toSchoolRoutePath } from '../utils/navigation'

// 菜单路径统一转成应用内路径（剥离 /school 前缀），避免 base 叠加成 /school/school/xxx。
// componentPath 由后端组件注册表下发，动态路由按此解析，不再手写 componentMap。
const toMenuNode = (node: SchoolMenuNode): MenuNode => ({
  id: node.id,
  code: node.code,
  subCode: node.subCode || 'school',
  parentId: node.parentId,
  type: node.type === 'DIR' ? 'DIR' : 'MENU',
  title: node.title,
  i18n: node.i18n,
  path: toSchoolRoutePath(node.path),
  componentKey: node.code,
  componentPath: node.componentPath,
  componentProps: node.componentProps,
  icon: node.icon,
  permission: node.permission,
  sort: node.sort,
  children: (node.children || []).map(toMenuNode),
})

export const useAuthStore = defineStore('school-auth', () => {
  const user = ref<CurrentUser | null>(null)
  const loaded = ref(false)
  const menus = ref<MenuNode[]>([])
  const homeCode = ref('')
  const permissions = ref<string[]>([])
  const isAuthenticated = computed(() => Boolean(user.value))

  let readyPromise: Promise<CurrentUser | null> | null = null
  let menusPromise: Promise<MenuNode[]> | null = null

  const ensureLoaded = async (force = false): Promise<CurrentUser | null> => {
    if (loaded.value && !force && readyPromise) return readyPromise
    if (!readyPromise || force) {
      readyPromise = fetchCurrentUser()
        .then((value) => {
          user.value = value
          permissions.value = [...(value?.permissions || [])]
          return value
        })
        .catch(() => null)
        .finally(() => { loaded.value = true })
    }
    return readyPromise
  }

  const refreshMe = async (): Promise<CurrentUser | null> => {
    user.value = null
    loaded.value = false
    readyPromise = null
    return ensureLoaded(true)
  }

  const ensureMenusLoaded = (): Promise<MenuNode[]> => {
    if (!menusPromise) {
      menusPromise = fetchSchoolMenus()
        .then((data) => {
          menus.value = data.items.map(toMenuNode)
          homeCode.value = data.homeCode
          return menus.value
        })
        .catch(() => {
          menus.value = []
          homeCode.value = ''
          menusPromise = null
          return menus.value
        })
    }
    return menusPromise
  }

  const invalidateMenus = (): void => {
    menusPromise = null
    menus.value = []
    homeCode.value = ''
  }

  const resetAuth = (): void => {
    user.value = null
    loaded.value = false
    readyPromise = null
    menus.value = []
    homeCode.value = ''
    permissions.value = []
    menusPromise = null
  }

  return {
    user, loaded, menus, homeCode, permissions, isAuthenticated,
    ensureLoaded, refreshMe, ensureMenusLoaded, invalidateMenus, resetAuth,
  }
})
