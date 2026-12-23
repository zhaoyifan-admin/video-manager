// SharedWorker：同一浏览器（同源）所有页签共用一条 SSE 长连接。
// 连接由本 Worker 独占持有，收到的事件广播给每个页签的 MessagePort；
// 最后一个页签关闭时 Worker 随进程销毁，连接一并释放。
const ports = new Set<MessagePort>()
let source: EventSource | null = null

const broadcast = (data: unknown): void => {
  for (const port of ports) port.postMessage(data)
}

const listen = (name: string): void => {
  source?.addEventListener(name, (e) => {
    try {
      const raw = (e as MessageEvent).data
      broadcast(typeof raw === 'string' ? JSON.parse(raw) : raw)
    } catch {
      // 心跳注释行等非 JSON 载荷直接忽略
    }
  })
}

const ensureStream = (): void => {
  if (source) return
  source = new EventSource('/api/system/notices/stream')
  listen('snapshot')
  listen('new')
  // 断线由 EventSource 自动重连，重连后服务端重推快照
}

const ctx = globalThis as unknown as { onconnect: ((e: MessageEvent) => void) | null }
ctx.onconnect = (e: MessageEvent) => {
  const port = e.ports[0]
  ports.add(port)
  port.start()
  ensureStream()
}
