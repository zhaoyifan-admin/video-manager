import { ElMessage } from 'element-plus'
import { t } from '@/locales'

/**
 * 在新标签页打开子系统，当前页面保持不变。
 *
 * 必须在用户点击事件内同步调用 window.open：放进 setTimeout / Promise 回调后
 * 浏览器会按非用户触发拦截弹窗。被拦截时只提示，不降级为当前页跳转，
 * 以免违背「另开一页」的意图。
 */
export const openSubsystemInNewTab = (path: string): boolean => {
  if (!path) return false
  const tab = window.open(path, '_blank')
  if (!tab) {
    ElMessage.warning(t('浏览器拦截了新标签页，请允许本站弹出窗口后重试'))
    return false
  }
  // 新标签不持有 opener，避免子系统页面反向操作平台页。
  tab.opener = null
  return true
}
