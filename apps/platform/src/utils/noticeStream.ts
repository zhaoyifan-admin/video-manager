// 通知 SSE 流接入：优先经 SharedWorker 共享唯一长连接（浏览器内所有页签
// 公用，避免每页签各建一条），不支持 SharedWorker 的环境降级为页签内直连。
export interface NoticeStreamEvent {
  type: 'snapshot' | 'new'
  count?: number
  id?: number
  title?: string
  noticeType?: string
}

type Listener = (event: NoticeStreamEvent) => void

const STREAM_URL = '/api/system/notices/stream'

let activeStop: (() => void) | null = null
let listener: Listener | null = null

const safeParse = (raw: unknown): NoticeStreamEvent | null => {
  try {
    const data = typeof raw === 'string' ? JSON.parse(raw) : raw
    if (data && typeof data === 'object' && typeof (data as NoticeStreamEvent).type === 'string') {
      return data as NoticeStreamEvent
    }
    return null
  } catch {
    return null
  }
}

const dispatch = (raw: unknown): void => {
  const event = safeParse(raw)
  if (event && listener) listener(event)
}

// 页签内直连：SharedWorker 不可用或构建失败时的兜底（连接在主页签 Network 可见）
const connectInTab = (): (() => void) => {
  const source = new EventSource(STREAM_URL)
  source.addEventListener('snapshot', (e) => dispatch((e as MessageEvent).data))
  source.addEventListener('new', (e) => dispatch((e as MessageEvent).data))
  return () => source.close()
}

export function startNoticeStream(next: Listener): void {
  listener = next
  // 幂等：连接已建立时只替换监听器，不重复建连（多页签时由 SharedWorker 汇聚）
  if (activeStop) return

  if (typeof SharedWorker !== 'undefined') {
    try {
      const worker = new SharedWorker(new URL('../workers/notice-stream.worker.ts', import.meta.url), {
        type: 'module',
        name: 'notice-stream',
      })
      worker.port.onmessage = (e: MessageEvent) => dispatch(e.data)
      worker.port.start()
      activeStop = () => worker.port.close()
      return
    } catch {
      // Worker 构建失败（脚本加载异常等）时降级为页签内直连
    }
  }
  activeStop = connectInTab()
}

export function stopNoticeStream(): void {
  activeStop?.()
  activeStop = null
  listener = null
}
