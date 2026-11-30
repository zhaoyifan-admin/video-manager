export interface ApiResult<T> {
  code: number
  msg: string
  data: T
}

export type UserRole = 'admin' | 'manager' | 'reviewer' | 'user'

export interface CurrentUser {
  id: number
  username: string
  role: UserRole | string
  avatar?: string
  roles: string[]
  permissions: string[]
}

/** 后端词条：语言代码 → 译文；中文源文案仍在 title 字段 */
export type MenuI18n = Record<string, string>

export interface MenuNode {
  id: number
  code: string
  parentId: number
  type: 'DIR' | 'MENU'
  title: string
  i18n?: MenuI18n
  path: string
  componentKey?: string
  icon?: string
  permission?: string
  linkUrl?: string
  cache?: boolean
  sort?: number
  children?: MenuNode[]
}

export const VIDEO_BASE_PATH = '/video/'
export const VIDEO_API_BASE = '/video/api'

export * from './locales'
