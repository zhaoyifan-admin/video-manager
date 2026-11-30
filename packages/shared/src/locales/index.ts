/** 国际化基础设施：两端共用的语言代码、偏好持久化与文案词典。 */

/** 内置语言保持字面量提示，其他语言由后端语言注册表动态下发。 */
export type BuiltinLocaleCode = 'zh-CN' | 'en-US'
export type LocaleCode = BuiltinLocaleCode | (string & {})

export interface LocaleOption {
  code: LocaleCode
  /** 该语言下的原生名称 */
  label: string
  /** 下拉/图标里的短标识 */
  short: string
}

export interface LanguageOption extends LocaleOption {
  builtIn: boolean
  enabled: boolean
  sortNo: number
}

export const SOURCE_LOCALE: BuiltinLocaleCode = 'zh-CN'
export const BUILTIN_LOCALES: BuiltinLocaleCode[] = ['zh-CN', 'en-US']

export const LOCALE_OPTIONS: LocaleOption[] = [
  { code: 'zh-CN', label: '简体中文', short: '中' },
  { code: 'en-US', label: 'English', short: 'EN' },
]

export const DEFAULT_LOCALE: BuiltinLocaleCode = 'zh-CN'
export const LOCALE_STORAGE_KEY = 'nf-locale'
/** 两端同域，通过 storage 事件同步语言偏好 */
export const LOCALE_EVENT = 'nf-locale-change'

/** available 来自后端语言注册表；未提供时保持旧行为，仅识别内置中英文。 */
export const normalizeLocale = (value: unknown, available?: string[]): LocaleCode => {
  const code = String(value || '').trim()
  if (available?.length) {
    if (available.includes(code)) return code
    return available.includes(DEFAULT_LOCALE) ? DEFAULT_LOCALE : available[0]
  }
  return code === 'en-US' ? 'en-US' : DEFAULT_LOCALE
}

export const getStoredLocale = (available?: string[]): LocaleCode => {
  try {
    return normalizeLocale(localStorage.getItem(LOCALE_STORAGE_KEY), available)
  } catch {
    return normalizeLocale(DEFAULT_LOCALE, available)
  }
}

export const persistLocale = (code: LocaleCode): void => {
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, code)
  } catch {
    // 隐私模式下忽略持久化失败，本次会话内仍可切换
  }
}

export { enMessages, zhMessages } from './dictionary'
