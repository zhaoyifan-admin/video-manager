import { defineStore } from 'pinia'
import { ref } from 'vue'
import { ElNotification } from 'element-plus'
import { getUnreadNoticeCount, markNoticeRead } from '../api'
import { startNoticeStream, stopNoticeStream, type NoticeStreamEvent } from '../utils/noticeStream'

// P2 通知中心的全局未读数：顶栏角标与通知中心共用，避免两处各拉一次。
// 实时推送：SSE 快照/新事件驱动角标更新，连接由 SharedWorker 持有、多页签共用。
export const useNoticeStore = defineStore('notices', () => {
  const unread = ref(0)
  const streamActive = ref(false)

  const refresh = async (): Promise<void> => {
    try {
      unread.value = (await getUnreadNoticeCount()).count
    } catch {
      // 无权限（如未分配通知中心菜单）或未登录时静默归零，不打扰用户。
      unread.value = 0
    }
  }

  const onStreamEvent = (event: NoticeStreamEvent): void => {
    if (event.type === 'snapshot' && typeof event.count === 'number') {
      // 登录/重连快照：一次补齐历史积压未读
      unread.value = event.count
      streamActive.value = true
      return
    }
    if (event.type === 'new') {
      streamActive.value = true
      if (event.title) {
        ElNotification({ title: '收到新通知', message: event.title, type: 'info', duration: 5000 })
      }
      void refresh()
    }
  }

  const startStream = (): void => {
    startNoticeStream(onStreamEvent)
  }

  const stopStream = (): void => {
    stopNoticeStream()
    streamActive.value = false
  }

  const markRead = async (id: number): Promise<void> => {
    await markNoticeRead(id)
    await refresh()
  }

  const reset = (): void => {
    unread.value = 0
  }

  return { unread, streamActive, refresh, markRead, reset, startStream, stopStream }
})
