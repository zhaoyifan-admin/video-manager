import type { CurrentUser } from '@video-manager/shared'
import { useAuthStore } from '../stores/auth'

export const hasPermission = (value: string | string[]): boolean => {
  const user: CurrentUser | null = useAuthStore().user
  const permissions = user?.permissions || []
  const codes = Array.isArray(value) ? value : [value]
  return codes.some((code) => permissions.includes('*') || permissions.includes(code))
}

export const can = hasPermission

/** tvue-crud 的 :permission 需要函数，不能直接传权限码字符串。 */
export const crudPermission = (map: Record<string, string | string[]>): ((key: string) => boolean) =>
  (key: string): boolean => (map[key] ? hasPermission(map[key]) : true)
