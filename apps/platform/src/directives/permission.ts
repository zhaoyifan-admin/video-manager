import { watch, type Directive, type DirectiveBinding, type WatchStopHandle } from 'vue'
import { useAuthStore } from '../stores/auth'

// v-permission="'system:user:create'"：无权限时移除按钮，避免后端 403 后才提示。
const apply = (el: HTMLElement, binding: DirectiveBinding<string | string[]>): void => {
  const codes = Array.isArray(binding.value) ? binding.value : [binding.value]
  const permissions = useAuthStore().user?.permissions || []
  const allowed = codes.some((code) => !code || permissions.includes('*') || permissions.includes(code))
  if (allowed) {
    delete el.dataset.permissionDenied
    el.style.display = ''
    return
  }
  el.dataset.permissionDenied = '1'
  el.style.display = 'none'
}

const STOP_WATCH: unique symbol = Symbol('permissionWatch')
type PermissionEl = HTMLElement & { [STOP_WATCH]?: WatchStopHandle }

export const permissionDirective: Directive<HTMLElement, string | string[]> = {
  mounted(el, binding) {
    apply(el, binding)
    // 角色授权保存后会刷新 /auth/me；这里直接响应权限变化，无需切页才生效。
    const node = el as PermissionEl
    node[STOP_WATCH] = watch(
      () => useAuthStore().user?.permissions,
      () => apply(el, binding),
      { deep: true },
    )
  },
  updated: apply,
  unmounted(el) {
    const node = el as PermissionEl
    node[STOP_WATCH]?.()
    delete node[STOP_WATCH]
  },
}
