/**
 * 标签页级会话标识。
 *
 * - window.name 属于单个浏览上下文，刷新保留、跨同源/跨源导航到同一标签仍保留，
 *   新标签为空 —— 正好满足「同地址多标签独立登录，且同一标签切换子系统不丢登录态」。
 * - sessionStorage 作为 window.name 被其他脚本占用时的标签内兜底。
 */
const TAB_KEY = 'nf-tab-session-id'
const WINDOW_NAME_PREFIX = 'nf-tab:'
const TAB_HEADER = 'X-Tab-Session'

export const getTabSessionId = (): string => {
  if (typeof window === 'undefined') return ''
  const fromName = window.name.startsWith(WINDOW_NAME_PREFIX)
    ? window.name.slice(WINDOW_NAME_PREFIX.length)
    : ''
  if (fromName) return fromName

  let id = ''
  try {
    id = sessionStorage.getItem(TAB_KEY) || ''
  } catch {
    id = ''
  }
  if (!id) {
    const bytes = new Uint8Array(12)
    crypto.getRandomValues(bytes)
    id = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
    try {
      sessionStorage.setItem(TAB_KEY, id)
    } catch {
      // 隐私模式禁用存储时仅靠 window.name 维持本标签会话
    }
  }
  window.name = `${WINDOW_NAME_PREFIX}${id}`
  return id
}

/** 附加到每个 API 请求的标签会话头 */
export const tabSessionHeaders = (): Record<string, string> => {
  const id = getTabSessionId()
  return id ? { [TAB_HEADER]: id } : {}
}
