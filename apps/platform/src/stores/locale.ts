import { defineStore } from 'pinia'
import Tvue from '@zhaoyifannan/tvue'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import en from 'element-plus/es/locale/lang/en'
import {
  BUILTIN_LOCALES,
  DEFAULT_LOCALE,
  LOCALE_OPTIONS,
  LOCALE_STORAGE_KEY,
  SOURCE_LOCALE,
  getStoredLocale,
  normalizeLocale,
  persistLocale,
  zhMessages,
  type BuiltinLocaleCode,
  type LocaleCode,
  type LocaleOption,
} from '@video-manager/shared'
import { listLanguages, type LanguageItem } from '../api'
import { i18n } from '../locales'

/** 读取原始偏好：页面初始化时语言表尚未加载，不能直接按内置白名单过滤。 */
const storedLocale = (): string => {
  try {
    return localStorage.getItem(LOCALE_STORAGE_KEY) || DEFAULT_LOCALE
  } catch {
    return DEFAULT_LOCALE
  }
}

/** createI18n 的静态消息类型只认识内置语言；动态语言在运行时已注册中文兜底消息。 */
const applyI18nLocale = (code: LocaleCode): void => {
  i18n.global.locale.value = code as 'zh-CN'
}

/**
 * 语言偏好：一处切换，同步 vue-i18n / Element Plus / tvue / <html lang>，
 * 并写入 localStorage 供视频子系统共享。可选语言由后端「国际化管理」下发。
 */
export const useLocaleStore = defineStore('locale', {
  state: () => ({
    locale: getStoredLocale() as LocaleCode,
    options: LOCALE_OPTIONS as LocaleOption[],
    languages: [] as LanguageItem[],
    loaded: false,
  }),

  getters: {
    isEnglish: (state): boolean => state.locale === 'en-US',
    currentLabel: (state): string =>
      state.options.find((item) => item.code === state.locale)?.label ?? '简体中文',
    /** 菜单/按钮词条录入用的非中文语言列表 */
    translateOptions: (state): LocaleOption[] =>
      state.options.filter((item) => item.code !== SOURCE_LOCALE),
    /** ElConfigProvider 需要的 Element Plus 语言包；新语言暂用中文包兜底 */
    elementLocale: (state): typeof zhCn => (state.locale === 'en-US' ? en : zhCn),
  },

  actions: {
    applyLanguages(items: LanguageItem[]): void {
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
      // 新增语言没有独立前端词典时，先回退中文源文案，菜单/按钮仍走后端词条。
      this.options.forEach((item) => {
        if (!BUILTIN_LOCALES.includes(item.code as BuiltinLocaleCode)) {
          i18n.global.setLocaleMessage(item.code, zhMessages)
        }
      })
    },

    async loadLanguages(force = false): Promise<void> {
      if (this.loaded && !force) return
      try {
        const res = await listLanguages()
        this.applyLanguages(res.items)
        this.loaded = true
      } catch {
        // 后端未重启或接口不可用时保留内置中英文，避免影响登录与菜单渲染
        if (!this.options.length) {
          this.applyLanguages(LOCALE_OPTIONS.map((item, index) => ({
            id: index + 1, code: item.code, name: item.label, short: item.short,
            sortNo: 10 + index * 10, builtIn: true, enabled: true, translationCount: 0,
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
      // tvue-crud 的按钮 / 搜索文案走组件库自己的语言包
      Tvue.locale.use(next === 'en-US' ? 'en' : 'zh-cn')
      // tvue-crud 的 option 在页面 setup 时一次性生成，整页重载才能让其文案全部更新
      if (reload) window.location.reload()
    },

    init(): void {
      const raw = storedLocale()
      this.locale = raw || DEFAULT_LOCALE
      applyI18nLocale(this.locale)
      document.documentElement.lang = this.locale
      Tvue.locale.use(this.locale === 'en-US' ? 'en' : 'zh-cn')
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
