import type { CurrentUser } from '@video-manager/shared'
import { useAuthStore } from '../stores/auth'

export const hasPermission = (value: string | string[]): boolean => {
  const user: CurrentUser | null = useAuthStore().user
  const permissions = user?.permissions || []
  const codes = Array.isArray(value) ? value : [value]
  return codes.some((code) => permissions.includes('*') || permissions.includes(code))
}

export const can = hasPermission
