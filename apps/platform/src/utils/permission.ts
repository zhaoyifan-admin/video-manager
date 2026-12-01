import { getActivePinia } from 'pinia'
import type { CurrentUser } from '@video-manager/shared'
import { useAuthStore } from '../stores/auth'

/**
 * 统一权限判定：v-permission、tvue-crud 原生按钮与页面内 can() 共用同一份逻辑。
 * 空权限码视为无需授权；'*' 表示全量权限。
 */
export const hasPermission = (
  user: CurrentUser | null | undefined,
  value?: string | string[],
): boolean => {
  if (!value || (Array.isArray(value) && value.length === 0)) return true
  const permissions = user?.permissions || []
  if (permissions.includes('*')) return true
  const codes = Array.isArray(value) ? value : [value]
  return codes.some((code) => !code || permissions.includes(code))
}

/**
 * 可直接调用的公共权限判定：can('system:user:create')。
 * 每次调用都读取当前 auth store，权限刷新后页面重渲染即生效。
 * 在 pinia 安装之前（如模块顶层）调用时保守返回 false。
 */
export const can = (value?: string | string[]): boolean => {
  if (!value || (Array.isArray(value) && value.length === 0)) return true
  if (!getActivePinia()) return false
  return hasPermission(useAuthStore().user, value)
}

/** 兼容旧写法：useCan() 直接返回同一个 can 函数。 */
export const useCan = (): ((value?: string | string[]) => boolean) => can

/**
 * 给 tvue-crud 的 `:permission` 用的工厂函数。
 *
 * tvue 只认函数 `(key,row,index)=>boolean` 或布尔对象；它会把返回值交给内置
 * v-permission 指令，仅当严格为 false 时隐藏按钮。传权限码字符串（truthy）
 * 不生效。这里把按钮 key 映射到权限码并调用 can()，未配置的按钮返回 true
 * 保持默认可见。
 */
export const crudPermission = (
  map: Record<string, string | string[]>,
): ((key: string) => boolean) => {
  return (key: string): boolean => {
    const code = map[key]
    return code ? can(code) : true
  }
}

declare module 'vue' {
  interface ComponentCustomProperties {
    $can: (value?: string | string[]) => boolean
  }
}
