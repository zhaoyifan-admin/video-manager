import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getUnreadNoticeCount, markNoticeRead } from '../api'

// 顶栏通知角标：与主系统共用平台通知接口，未登录/无权限时静默归零。
export const useNoticeStore = defineStore('property-notices', () => {
  const unread = ref(0)

  const refresh = async (): Promise<void> => {
    try {
      unread.value = (await getUnreadNoticeCount()).count
    } catch {
      unread.value = 0
    }
  }

  const markRead = async (id: number): Promise<void> => {
    await markNoticeRead(id)
    await refresh()
  }

  const reset = (): void => {
    unread.value = 0
  }

  return { unread, refresh, markRead, reset }
})
