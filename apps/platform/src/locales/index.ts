import { createI18n } from 'vue-i18n'
import {
  DEFAULT_LOCALE,
  enMessages,
  getStoredLocale,
  zhMessages,
} from '@video-manager/shared'

/**
 * 平台主系统 i18n 实例。
 * - flatJson: true —— 直接用中文源文案作为 key，避免标点被当作层级路径。
 * - globalInjection: true —— 模板中可直接 $t('文案')，脚本中可用 useI18n()/t()。
 */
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

/** 脚本环境里的快捷翻译函数（模板优先用 $t） */
export const t = (key: string, options: Record<string, unknown> = {}): string =>
  i18n.global.t(key, options)

/**
 * 菜单/按钮展示文案：中文直接用业务表里的源文案，
 * 其他语言只取后端 sys_i18n 词条；缺失时保持中文，不再回退前端词典。
 */
export const localizedMenu = (
  source: string,
  i18nEntries: Record<string, string> | undefined,
  locale: string,
): string => {
  if (!locale || locale === 'zh-CN') return source
  return i18nEntries?.[locale] || source
}
