import { defineStore } from 'pinia'
import { getMe, getSystemMenus } from '../api'
import type { CurrentUser, MenuNode } from '@video-manager/shared'
import { useRegistryStore } from './registry'

// 仅首次调用时请求 /auth/me；后续路由守卫复用该 Promise。
let readyPromise: Promise<CurrentUser | null> | null = null
// 菜单只在实际进入控制台布局时加载；同一会话内复用 Promise，避免登录阶段重复请求。
let menusPromise: Promise<MenuNode[]> | null = null

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as CurrentUser | null,
    menus: [] as MenuNode[],
    homeCode: '',
    permissions: [] as string[],
  }),

  getters: {
    isAuthenticated: (state): boolean => Boolean(state.user),
  },

  actions: {
    async fetchMe(): Promise<CurrentUser | null> {
      try {
        this.user = await getMe()
        this.permissions = [...(this.user?.permissions || [])]
        // 角色授权变更后刷新身份时，必须同步 readyPromise，
        // 否则路由守卫会从旧的 Promise 拿到改动前的权限。
        readyPromise = Promise.resolve(this.user)
        if (this.user) useRegistryStore().prewarm()
      } catch {
        this.user = null
        readyPromise = Promise.resolve(null)
      }
      return this.user
    },

    ensureLoaded(): Promise<CurrentUser | null> {
      if (!readyPromise) readyPromise = this.fetchMe()
      return readyPromise
    },

    /** 角色授权变更后刷新身份；失败时保留当前登录态，避免保存授权后误登出。 */
    async refreshMe(): Promise<CurrentUser | null> {
      try {
        const user = await getMe()
        this.user = user
        this.permissions = [...(user?.permissions || [])]
        readyPromise = Promise.resolve(user)
        if (user) useRegistryStore().prewarm()
      } catch {
        // 保留当前 user 与 readyPromise，下一次导航仍按旧身份继续。
      }
      return this.user
    },

    setUser(user: CurrentUser | null): void {
      this.user = user
      this.menus = []
      this.homeCode = ''
      this.permissions = [...(user?.permissions || [])]
      readyPromise = Promise.resolve(user)
      menusPromise = null
    },

    /** 只在控制台布局真正需要菜单时调用，同一会话只请求一次。 */
    ensureMenusLoaded(): Promise<MenuNode[]> {
      if (!menusPromise) {
        menusPromise = getSystemMenus()
          .then((data) => {
            this.menus = data?.items || []
            this.homeCode = data?.homeCode || ''
            return this.menus
          })
          .catch(() => {
            this.menus = []
            // 失败不缓存，下一次进入控制台仍可重试；成功结果才在同一会话内复用。
            menusPromise = null
            return this.menus
          })
      }
      return menusPromise
    },

    /** 角色授权变更等场景主动失效，下次进入应用场景再拉最新菜单。 */
    invalidateMenus(): void {
      menusPromise = null
      this.menus = []
      this.homeCode = ''
    },

    resetAuth(): void {
      this.user = null
      this.menus = []
      this.homeCode = ''
      this.permissions = []
      readyPromise = null
      menusPromise = null
      // 公共资源缓存随登录态一起清空，切换账号后按新身份重新预热。
      useRegistryStore().resetAll()
    },

    patchUser(patch: Partial<CurrentUser>): void {
      if (this.user) this.user = { ...this.user, ...patch }
    },

    setMenus(menus: MenuNode[]): void {
      this.menus = menus
    },

    setPermissions(items: string[]): void {
      this.permissions = items
    },
  },
})
