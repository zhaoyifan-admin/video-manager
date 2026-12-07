import { watch, type Directive, type DirectiveBinding, type WatchStopHandle } from 'vue'
import { useAuthStore } from '../stores/auth'
import { hasPermission } from '../utils/permission'

// v-permission="'school:edu:course:create'"：无权限时移除按钮，避免后端 403 后才提示。
const apply = (el: HTMLElement, binding: DirectiveBinding<string | string[]>): void => {
  if (hasPermission(binding.value)) {
    delete el.dataset.permissionDenied
    el.style.display = ''
    return
  }
  el.dataset.permissionDenied = '1'
  el.style.display = 'none'
}

const STOP_WATCH: unique symbol = Symbol('permissionWatch')
type PermissionEl = HTMLElement & { [STOP_WATCH]?: WatchStopHandle }
const currentPermissions = (): string[] | undefined => useAuthStore().user?.permissions

export const permissionDirective: Directive<HTMLElement, string | string[]> = {
  mounted(el, binding) {
    apply(el, binding)
    const node = el as PermissionEl
    // 角色授权保存后刷新 /auth/me，响应权限变化立即生效。
    node[STOP_WATCH] = watch(currentPermissions, () => apply(el, binding), { deep: true })
  },
  updated: apply,
  unmounted(el) {
    const node = el as PermissionEl
    node[STOP_WATCH]?.()
    delete node[STOP_WATCH]
  },
}
