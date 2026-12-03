import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getAuditEnabled, setAuditEnabled } from '../api'

// 审计总开关：三个日志页共享同一状态，任一页切换后其余页进入时同步。
export const useAuditStore = defineStore('audit', () => {
  const enabled = ref(false)
  const loaded = ref(false)

  const refresh = async (): Promise<void> => {
    try {
      enabled.value = (await getAuditEnabled()).enabled
      loaded.value = true
    } catch {
      // 无权限 / 未登录时保持默认关闭，不打扰用户。
      enabled.value = false
      loaded.value = true
    }
  }

  const toggle = async (value: boolean): Promise<void> => {
    const result = await setAuditEnabled(value)
    enabled.value = result.enabled
  }

  return { enabled, loaded, refresh, toggle }
})
