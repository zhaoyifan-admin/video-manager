import axios from 'axios'
import { ElMessageBox } from 'element-plus'
import { t } from '@/locales'

/**
 * 系统更新提示：启动与定时轮询 /api/system/versions/latest（已应用版本），
 * 与本地已知晓版本比对，弹窗展示更新描述，用户自行决定「立即刷新 / 稍后」。
 *
 * 决策口径（12-17 用户确认）：服务端替换仅管理员在主系统「版本管理」页触发；
 * 本提示对所有登录用户统一为「知晓 + 刷新」语义，回执落 sys_version_ack。
 * localStorage 记录已知晓版本（确认后不再提示）；sessionStorage 防同会话重复打扰。
 */
export interface LatestAppVersion {
  id: number
  version: string
  description: string
  publishedAt: string
  appliedAt: string
}

const escapeHtml = (text: string): string =>
    text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

const ack = (versionId: number, action: 'UPDATED' | 'IGNORED'): void => {
  void axios.post(`/api/system/versions/${versionId}/ack`, { action }, { withCredentials: true }).catch(() => {
    // 回执失败不影响主流程
  })
}

export const startUpdateCheck = (subCode: string, intervalMs = 5 * 60 * 1000): void => {
  const storageKey = `nf-version-seen:${subCode}`
  const sessionKey = `nf-version-prompted:${subCode}`

  const prompt = async (item: LatestAppVersion): Promise<void> => {
    try {
      await ElMessageBox.confirm(
          `<p>${t('新版本')} <b>${escapeHtml(item.version)}</b>${t('已生效，刷新页面即可使用新功能：')}</p>` +
          `<p style="margin-top:8px;white-space:pre-wrap;line-height:1.6">${escapeHtml(item.description || '')}</p>`,
          t('系统更新'),
          {
            dangerouslyUseHTMLString: true,
            confirmButtonText: t('立即刷新'),
            cancelButtonText: t('稍后'),
            type: 'info',
          },
      )
      localStorage.setItem(storageKey, item.version)
      ack(item.id, 'UPDATED')
      window.location.reload()
    } catch {
      ack(item.id, 'IGNORED')
    }
  }

  const check = async (): Promise<void> => {
    if (sessionStorage.getItem(sessionKey)) return
    try {
      const resp = await axios.get('/api/system/versions/latest', {
        params: { subCode }, withCredentials: true, timeout: 8000,
      })
      const item = (resp.data?.data?.item || null) as LatestAppVersion | null
      if (!item?.version) return
      if (localStorage.getItem(storageKey) === item.version) return
      sessionStorage.setItem(sessionKey, '1')
      await prompt(item)
    } catch {
      // 未登录或服务未就绪：静默跳过
    }
  }

  void check()
  window.setInterval(() => { void check() }, intervalMs)
}
