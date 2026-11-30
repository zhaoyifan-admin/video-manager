import { createI18n } from 'vue-i18n'
import {
  DEFAULT_LOCALE,
  enMessages,
  getStoredLocale,
  zhMessages,
} from '@video-manager/shared'

/** 视频子系统与主系统共用同一套词典与语言偏好，切换后两端同步生效。 */
export const i18n = createI18n({
  legacy: false,
  globalInjection: true,
  flatJson: true,
  locale: getStoredLocale(),
  fallbackLocale: DEFAULT_LOCALE,
  messages: {
    'zh-CN': zhMessages,
    'en-US': enMessages,
  },
  missingWarn: false,
  fallbackWarn: false,
})

export const t = (key: string, options: Record<string, unknown> = {}): string =>
  i18n.global.t(key, options)
