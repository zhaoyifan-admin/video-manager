import { defineStore } from 'pinia'
import { getMe } from '../api'
import type { CurrentUser, MenuNode } from '@video-manager/shared'

// 仅首次调用时请求 /auth/me；后续路由守卫复用该 Promise。
let readyPromise: Promise<CurrentUser | null> | null = null

export const useAuthStore = defineStore('auth', {
  state: () => ({
    user: null as CurrentUser | null,
    menus: [] as MenuNode[],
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
      } catch {
        // 保留当前 user 与 readyPromise，下一次导航仍按旧身份继续。
      }
      return this.user
    },

    setUser(user: CurrentUser | null): void {
      this.user = user
      this.permissions = [...(user?.permissions || [])]
      readyPromise = Promise.resolve(user)
    },

    resetAuth(): void {
      this.user = null
      this.menus = []
      this.permissions = []
      readyPromise = null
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
