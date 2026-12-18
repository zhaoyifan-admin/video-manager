import { defineStore } from 'pinia'
import { useThemeStore } from './theme'

export interface RouteTab {
  path: string
  title: string
  icon?: string
  fixed?: boolean
}

/** 页签按系统隔离存储：三端同域，共用键会让子系统页签串入主系统。 */
const SUBSYSTEM = 'school'
const TABS_KEY = `nf-tabs:${SUBSYSTEM}`
/** 历史共享键，仅用于一次性迁移；迁移时按本系统路由前缀过滤。 */
const LEGACY_TABS_KEY = 'nf-tabs'

type PersistedTabs = {
  tabs: RouteTab[]
  activePath: string
  homePath: string
}

/** 校园路由经 history base 剥离前缀，形如 /dashboard；排除其它系统的绝对路径。 */
const ownsTabPath = (path: string): boolean => !/^\/(main|property|video|school)(\/|$)/.test(path)

export const useTabsStore = defineStore('tabs', {
  state: () => ({
    tabs: [] as RouteTab[],
    activePath: '',
    homePath: '',
    suppressed: [] as string[],
    /** 标签最大化：会话态，刻意不写入本地存储，刷新后自动还原布局 */
    maximized: false,
  }),

  getters: {
    count: (state): number => state.tabs.length,
  },

  actions: {
    /** 偏好设置开启「刷新后保留」时写入本地存储 */
    persist(): void {
      if (!useThemeStore().tabPersist) return
      try {
        const payload: PersistedTabs = {
          tabs: this.tabs,
          activePath: this.activePath,
          homePath: this.homePath,
        }
        localStorage.setItem(TABS_KEY, JSON.stringify(payload))
      } catch {
        // 忽略存储失败，标签仍在当前会话内有效。
      }
    },

    clearPersisted(): void {
      try {
        localStorage.removeItem(TABS_KEY)
        localStorage.removeItem(LEGACY_TABS_KEY)
      } catch { /* 忽略 */ }
    },

    loadPersisted(): void {
      const theme = useThemeStore()
      if (!theme.tabPersist) return
      try {
        let raw = localStorage.getItem(TABS_KEY)
        const migrating = !raw
        if (migrating) raw = localStorage.getItem(LEGACY_TABS_KEY)
        if (!raw) return
        const saved = JSON.parse(raw) as PersistedTabs
        if (!Array.isArray(saved.tabs)) return
        this.tabs = saved.tabs.filter(
          item => item && typeof item.path === 'string' && ownsTabPath(item.path),
        )
        this.activePath = typeof saved.activePath === 'string' && ownsTabPath(saved.activePath)
          ? saved.activePath
          : ''
        this.homePath = typeof saved.homePath === 'string' && ownsTabPath(saved.homePath)
          ? saved.homePath
          : ''
        // 旧键保留给尚未迁移的其它系统读取，不在此删除；独立作用域始终优先。
        if (migrating) this.persist()
      } catch {
        this.tabs = []
      }
    },

    /** 设置首页路径并保证其作为固定标签存在 */
    syncHome(tab: RouteTab): void {
      this.homePath = tab.path
      const existing = this.tabs.find(item => item.path === tab.path)
      if (existing) {
        existing.fixed = true
        existing.title = tab.title
        existing.icon = tab.icon
        this.persist()
        return
      }
      this.tabs.unshift({ ...tab, fixed: true })
      this.persist()
    },

    /** 固定/取消固定标签：固定标签不可关闭，首页标签不允许取消固定 */
    toggleFixed(path: string): void {
      const tab = this.tabs.find(item => item.path === path)
      if (!tab || path === this.homePath) return
      tab.fixed = !tab.fixed
      this.persist()
    },

    /** 切换标签最大化（隐藏侧边栏与顶栏，仅保留标签栏与内容区） */
    toggleMaximize(): void {
      this.maximized = !this.maximized
    },

    /** 关闭标签后屏蔽旧路径，直到导航到新路由后再释放，避免 watcher 补回 */
    suppress(path: string): void {
      if (path && !this.suppressed.includes(path)) this.suppressed.push(path)
    },

    /** 批量关闭时一次屏蔽多个路径，避免路由 watcher 把已关闭标签补回 */
    suppressMany(paths: string[]): void {
      for (const path of paths) this.suppress(path)
    },

    /** 被屏蔽路径在短时间内释放；返回是否因激活页被关闭而需要导航 */
    finishBatchClose(removed: string[], keepPath: string): string | null {
      this.suppressMany(removed)
      this.persist()
      window.setTimeout(() => {
        for (const path of removed) this.release(path)
      }, 1000)
      if (this.tabs.some(item => item.path === this.activePath)) return null
      this.activePath = keepPath
      return keepPath
    },

    release(path: string): void {
      this.suppressed = this.suppressed.filter(item => item !== path)
    },

    addTab(tab: RouteTab): void {
      if (!tab.path || this.suppressed.includes(tab.path)) return
      const existing = this.tabs.find(item => item.path === tab.path)
      if (existing) {
        existing.title = tab.title
        if (tab.icon) existing.icon = tab.icon
        this.persist()
        return
      }
      this.tabs.push({ ...tab })

      // 数量上限：优先淘汰最早打开且非固定的标签，当前页永不淘汰。
      const limit = useThemeStore().tabMaxCount
      while (limit > 0 && this.tabs.length > limit) {
        const index = this.tabs.findIndex(item => !item.fixed && item.path !== this.activePath)
        if (index < 0) break
        this.tabs.splice(index, 1)
      }
      this.persist()
    },

    setActive(path: string): void {
      if (this.activePath === path) return
      this.activePath = path
      this.persist()
    },

    /** 关闭指定标签，返回需要重新导航的路径；固定标签不可关闭 */
    removeTab(path: string): string | null {
      const index = this.tabs.findIndex(item => item.path === path)
      if (index < 0 || this.tabs[index].fixed) return null
      this.suppress(path)
      this.tabs.splice(index, 1)
      this.persist()
      if (this.activePath !== path) {
        window.setTimeout(() => this.release(path), 1000)
        return null
      }
      const next = this.tabs[index] || this.tabs[index - 1]
      this.activePath = next?.path || this.homePath
      window.setTimeout(() => this.release(path), 1000)
      return this.activePath
    },

    /** 关闭其它标签：保留指定标签与固定标签；返回需要导航的路径（无则 null） */
    closeOthers(path: string): string | null {
      const kept = this.tabs.filter(item => item.fixed || item.path === path)
      if (kept.length === this.tabs.length) return null
      const removed = this.tabs.filter(item => !item.fixed && item.path !== path).map(item => item.path)
      this.tabs = kept
      return this.finishBatchClose(removed, path)
    },

    /** 关闭左侧标签；返回需要导航的路径（无则 null） */
    closeLeft(path: string): string | null {
      const index = this.tabs.findIndex(item => item.path === path)
      if (index <= 0) return null
      const removed = this.tabs.filter((item, i) => !item.fixed && i < index).map(item => item.path)
      if (!removed.length) return null
      this.tabs = this.tabs.filter((item, i) => item.fixed || i >= index)
      return this.finishBatchClose(removed, path)
    },

    /** 关闭右侧标签；返回需要导航的路径（无则 null） */
    closeRight(path: string): string | null {
      const index = this.tabs.findIndex(item => item.path === path)
      if (index < 0 || index >= this.tabs.length - 1) return null
      const removed = this.tabs.filter((item, i) => !item.fixed && i > index).map(item => item.path)
      if (!removed.length) return null
      this.tabs = this.tabs.filter((item, i) => item.fixed || i <= index)
      return this.finishBatchClose(removed, path)
    },

    /** 关闭全部标签：固定标签（首页/工作台）保留，只清非固定标签；
     *  激活页被关闭时导航回保留的首页标签，返回需要导航的路径（无则 null）。 */
    closeAll(): string | null {
      if (!this.tabs.length) return null
      const removed = this.tabs.filter(item => !item.fixed).map(item => item.path)
      if (!removed.length) return null
      this.tabs = this.tabs.filter(item => item.fixed)
      const keepPath = this.tabs.some(item => item.path === this.activePath)
        ? this.activePath
        : (this.tabs.find(item => item.path === this.homePath)?.path || this.tabs[0]?.path || '')
      return this.finishBatchClose(removed, keepPath)
    },

    /** 布局层定向剔除单个失效标签（如持久化恢复出的 404 兜底页），不触发导航 */
    drop(path: string): void {
      const index = this.tabs.findIndex(item => item.path === path)
      if (index < 0) return
      this.tabs.splice(index, 1)
      if (this.activePath === path) this.activePath = this.homePath || this.tabs[0]?.path || ''
      this.persist()
    },

    reset(): void {
      this.tabs = []
      this.activePath = ''
      this.homePath = ''
      this.maximized = false
      this.clearPersisted()
    },
  },
})
