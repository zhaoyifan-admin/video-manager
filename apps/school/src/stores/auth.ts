import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { CurrentUser, MenuNode } from '@video-manager/shared'
import { fetchCurrentUser, fetchSchoolMenus } from '../api'
import { toSchoolRoutePath } from '../utils/navigation'

// 校园菜单接口返回的节点字段与 shared MenuNode 对齐，这里补齐缺省字段。
// path 统一转成应用内路径（剥离 /school 前缀），使菜单高亮、findByPath、面包屑
// 与 route.path 口径一致；router.push 也不会因 base 叠加而拼出 /school/school/xxx。
const toMenuNode = (node: {
  id: number; code: string; parentId: number; type: string; title: string
  i18n?: Record<string, string>; path: string; icon?: string; permission?: string
  componentKey?: string; componentPath?: string
  componentProps?: Record<string, unknown>; hidden?: boolean
  sort?: number; children?: unknown[]
}): MenuNode => ({
  id: node.id,
  code: node.code,
  subCode: 'school',
  parentId: node.parentId,
  type: node.type === 'DIR' ? 'DIR' : 'MENU',
  title: node.title,
  i18n: node.i18n,
  path: toSchoolRoutePath(node.path),
  componentKey: node.componentKey,
  componentPath: node.componentPath,
  componentProps: node.componentProps,
  hidden: node.hidden,
  icon: node.icon,
  permission: node.permission,
  sort: node.sort,
  children: (node.children as Array<Parameters<typeof toMenuNode>[0]> || []).map(toMenuNode),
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

  // 动态路由在校园布局真正需要菜单时调用，同一会话只请求一次；失败不缓存以便重试。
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

  /**
   * 当前登录者是否为主系统派驻的子系统管理员（校园最高权限）。
   * 该标记由后端 `/auth/me` 下发，只读；命中后拥有治理元数据写能力，
   * 但账号本身在校园侧不可增删改。
   */
  const isSubsystemAdmin = computed(() => Boolean(user.value?.isSubsystemAdmin))

  return {
    user, loaded, menus, homeCode, permissions, isAuthenticated, isSubsystemAdmin,
    ensureLoaded, refreshMe, ensureMenusLoaded, invalidateMenus, resetAuth,
  }
})
