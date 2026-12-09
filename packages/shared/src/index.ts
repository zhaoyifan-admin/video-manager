export interface ApiResult<T> {
  code: number
  msg: string
  data: T
}

export type UserRole = 'admin' | 'manager' | 'user'

export interface CurrentUser {
  id: number
  username: string
  role: UserRole | string
  /** 视频子系统兼容层推导的有效角色；中控按权限码授权时优先，role 为快照兜底 */
  effectiveRole?: string
  avatar?: string
  roles: string[]
  permissions: string[]
  /** 客户归属（0=未归属，1=平台运营方） */
  customerId?: number
  /** 按子系统切片的功能权限码；扁平 permissions 保持兼容不动 */
  subPermissions?: Record<string, string[]>
  /** 校务子系统：学校类型与用户所属组织 */
  schoolType?: string
  orgIds?: number[]
  /**
   * 智慧校园：当前登录者是否为主系统派驻的子系统管理员。
   * 该标记为只读，校园侧不可修改；命中后在服务端被授予治理元数据写能力，
   * 且账号本身在校园侧只读（见设计说明书 2.5）。
   */
  isSubsystemAdmin?: boolean
}

/** 后端词条：语言代码 → 译文；中文源文案仍在 title 字段 */
export type MenuI18n = Record<string, string>

export interface MenuNode {
  id: number
  code: string
  /** 所属系统编码；主系统为 'main'，其余为真实子系统编码。 */
  subCode?: string
  parentId: number
  type: 'DIR' | 'MENU'
  title: string
  i18n?: MenuI18n
  path: string
  componentKey?: string
  /** 组件标识登记的前端 views 相对路径，动态路由按此解析 */
  componentPath?: string
  /** 组件附加参数（后端下发），如通用 CRUD 页的 resource */
  componentProps?: Record<string, unknown>
  /** 仅生成路由、不在侧栏显示 */
  hidden?: boolean
  icon?: string
  permission?: string
  linkUrl?: string
  cache?: boolean
  sort?: number
  children?: MenuNode[]
}

export const VIDEO_BASE_PATH = '/video/'
export const VIDEO_API_BASE = '/video/api'

export const PROPERTY_BASE_PATH = '/property/'
export const PROPERTY_API_BASE = '/property/api'

export const SCHOOL_BASE_PATH = '/school/'
export const SCHOOL_API_BASE = '/school/api'

/** 各系统主页菜单编码：侧栏展示顺序不依赖可调整的 sortNo。 */
export const HOME_MENU_CODES = {
  main: 'workbench',
  property: 'property-dashboard',
  school: 'school-dashboard',
} as const

/**
 * 将主页菜单置顶到每一层菜单的首位，其余节点保持后端下发顺序。
 * 目录自身承载页面时同样按编码置顶，避免手工调整排序后主页被挤下去。
 */
export const withHomeFirst = (nodes: MenuNode[], homeCode: string): MenuNode[] =>
  [...nodes]
    .sort((a, b) => Number(b.code === homeCode) - Number(a.code === homeCode))
    .map(node => (node.children?.length
      ? { ...node, children: withHomeFirst(node.children, homeCode) }
      : node))

/**
 * 通用资源缓存工厂：会话级 Promise 缓存，同一接口跨页面只请求一次。
 * - ensure：首次调用 loader 并缓存 Promise；失败不缓存，下次调用自动重试
 * - invalidate / invalidatePrefix：写操作成功后定向失效（单个 key 或前缀）
 * - resetAll：登出时整体清空
 */
export interface ResourceRegistry {
  ensure<T>(key: string, loader: () => Promise<T>): Promise<T>
  invalidate(key: string): void
  invalidatePrefix(prefix: string): void
  resetAll(): void
}

export const createResourceRegistry = (): ResourceRegistry => {
  const cache = new Map<string, Promise<unknown>>()
  return {
    ensure<T>(key: string, loader: () => Promise<T>): Promise<T> {
      const cached = cache.get(key) as Promise<T> | undefined
      if (cached) return cached
      const promise = loader().catch((error: unknown) => {
        cache.delete(key)
        throw error
      })
      cache.set(key, promise)
      return promise
    },
    invalidate(key: string): void {
      cache.delete(key)
    },
    invalidatePrefix(prefix: string): void {
      for (const key of [...cache.keys()]) {
        if (key.startsWith(prefix)) cache.delete(key)
      }
    },
    resetAll(): void {
      cache.clear()
    },
  }
}

export * from './locales'
