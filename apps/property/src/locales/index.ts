import { createI18n } from 'vue-i18n'
import {
  DEFAULT_LOCALE,
  enMessages,
  getStoredLocale,
  zhMessages,
} from '@video-manager/shared'

// 与主系统保持同一套 i18n 语义：中文源文案直接作 key，模板可用 $t，脚本可用 t()。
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

// 菜单文案只从后端词条读取；缺失时保持中文源文案。
export const localizedMenu = (
  source: string,
  i18nEntries: Record<string, string> | undefined,
  locale: string,
): string => {
  if (!locale || locale === 'zh-CN') return source
  return i18nEntries?.[locale] || source
}
