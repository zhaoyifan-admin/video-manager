import { defineStore } from 'pinia'
import {
  BUILTIN_LOCALES,
  DEFAULT_LOCALE,
  LOCALE_OPTIONS,
  LOCALE_STORAGE_KEY,
  SOURCE_LOCALE,
  normalizeLocale,
  persistLocale,
  zhMessages,
  type BuiltinLocaleCode,
  type LocaleCode,
  type LocaleOption,
} from '@video-manager/shared'
import { i18n } from '../locales'

interface RemoteLanguage {
  code: string
  name: string
  short: string
  sortNo: number
  builtIn: boolean
  enabled: boolean
}

/** createI18n 的静态消息类型只认识内置语言；动态语言在运行时已注册中文兜底消息。 */
const applyI18nLocale = (code: LocaleCode): void => {
  i18n.global.locale.value = code as 'zh-CN'
}

const storedLocale = (): string => {
  try {
    return localStorage.getItem(LOCALE_STORAGE_KEY) || DEFAULT_LOCALE
  } catch {
    return DEFAULT_LOCALE
  }
}

/** 视频子系统语言偏好：与主系统共用 nf-locale 与后端语言注册表。 */
export const useLocaleStore = defineStore('videoLocale', {
  state: () => ({
    locale: DEFAULT_LOCALE as LocaleCode,
    options: LOCALE_OPTIONS as LocaleOption[],
    languages: [] as RemoteLanguage[],
    loaded: false,
  }),

  getters: {
    isEnglish: (state): boolean => state.locale === 'en-US',
    currentLabel: (state): string =>
      state.options.find((item) => item.code === state.locale)?.label ?? '简体中文',
    translateOptions: (state): LocaleOption[] =>
      state.options.filter((item) => item.code !== SOURCE_LOCALE),
  },

  actions: {
    applyLanguages(items: RemoteLanguage[]): void {
      const enabled = items.filter((item) => item.enabled)
        .sort((a, b) => a.sortNo - b.sortNo)
      this.languages = enabled
      this.options = enabled.map((item) => ({ code: item.code, label: item.name, short: item.short }))
      const available = this.options.map((item) => String(item.code))
      if (!available.includes(String(this.locale))) {
        this.locale = normalizeLocale(DEFAULT_LOCALE, available)
        applyI18nLocale(this.locale)
        document.documentElement.lang = this.locale
        persistLocale(this.locale)
      }
      this.options.forEach((item) => {
        if (!BUILTIN_LOCALES.includes(item.code as BuiltinLocaleCode)) {
          i18n.global.setLocaleMessage(item.code, zhMessages)
        }
      })
    },

    async loadLanguages(force = false): Promise<void> {
      if (this.loaded && !force) return
      try {
        const resp = await fetch('/api/system/languages', { credentials: 'same-origin' })
        const body = await resp.json() as {
          code?: number
          msg?: string
          data?: { items?: RemoteLanguage[] }
        }
        if (body?.code === 0 && body.data?.items) {
          this.applyLanguages(body.data.items)
          this.loaded = true
          return
        }
        throw new Error(body?.msg || 'load languages failed')
      } catch {
        if (!this.options.length) {
          this.applyLanguages(LOCALE_OPTIONS.map((item, index) => ({
            code: item.code, name: item.label, short: item.short, sortNo: 10 + index * 10,
            builtIn: true, enabled: true,
          })))
        }
      }
    },

    setLocale(value: unknown, reload = true): void {
      const available = this.options.map((item) => String(item.code))
      const next = normalizeLocale(value, available.length ? available : undefined)
      this.locale = next
      applyI18nLocale(next)
      document.documentElement.lang = next
      persistLocale(next)
      // 页面里有大量 setup 阶段生成的文案，重载保证切换后全部同步
      if (reload) window.location.reload()
    },

    init(): void {
      this.locale = storedLocale() || DEFAULT_LOCALE
      applyI18nLocale(this.locale)
      document.documentElement.lang = this.locale
      void this.loadLanguages()
      window.addEventListener('storage', (event) => {
        if (event.key !== LOCALE_STORAGE_KEY || !event.newValue) return
        void this.loadLanguages().then(() => {
          if (String(this.locale) !== event.newValue) this.setLocale(event.newValue)
        })
      })
    },
  },
})
