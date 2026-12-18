import { getActivePinia } from 'pinia'
import type { CurrentUser } from '@video-manager/shared'
import { useAuthStore } from '../stores/auth'

/**
 * 权限判定（与主系统 utils/permission.ts 同口径）：
 * 空权限码视为无需授权；'*' 表示全量权限。
 * pinia 未安装时保守返回 false，避免模块顶层调用抛错。
 */
export const hasPermission = (value: string | string[]): boolean => {
  if (!getActivePinia()) return false
  const user: CurrentUser | null = useAuthStore().user
  const permissions = user?.permissions || []
  const codes = Array.isArray(value) ? value : [value]
  return codes.some((code) => permissions.includes('*') || permissions.includes(code))
}

export const can = hasPermission

/**
 * tvue-crud 内置按钮权限工厂。
 *
 * tvue 只认函数 `(key,row,index)=>boolean` 或布尔对象；它把返回值交给内置
 * v-permission 指令，仅当严格为 false 时隐藏按钮。这里把按钮 key 映射到权限码，
 * 未配置的按钮返回 true 保持默认可见。
 */
export const crudPermission = (
  map: Record<string, string | string[]>,
): ((key: string) => boolean) => {
  return (key: string): boolean => {
    const code = map[key]
    return code ? hasPermission(code) : true
  }
}
