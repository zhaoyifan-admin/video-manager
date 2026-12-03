import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import Tvue from '@zhaoyifannan/tvue'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import en from 'element-plus/es/locale/lang/en'
import {
  DEFAULT_LOCALE,
  LOCALE_EVENT,
  LOCALE_OPTIONS,
  LOCALE_STORAGE_KEY,
  getStoredLocale,
  normalizeLocale,
  persistLocale,
  type LocaleCode,
  type LocaleOption,
} from '@video-manager/shared'
import { i18n } from '../locales'

// 与主系统同一套语言语义：同步 vue-i18n / Element Plus / tvue / <html lang>。
// 物业无语言管理页，选项取 shared 内置中英文；语言注册表仍由主系统维护。
export const useLocaleStore = defineStore('property-locale', () => {
  const locale = ref<LocaleCode>(getStoredLocale())
  const options = ref<LocaleOption[]>([...LOCALE_OPTIONS])

  const applyI18nLocale = (code: LocaleCode): void => {
    i18n.global.locale.value = code as 'zh-CN' | 'en-US'
  }
  const elementLocale = computed(() => (locale.value === 'en-US' ? en : zhCn))
  const currentLabel = computed(() =>
    options.value.find((item) => item.code === locale.value)?.label ?? '简体中文')

  const apply = (code: LocaleCode): void => {
    locale.value = code
    persistLocale(code)
    applyI18nLocale(code)
    document.documentElement.lang = code
    Tvue.locale.use(code === 'en-US' ? 'en' : 'zh-cn')
    window.dispatchEvent(new CustomEvent(LOCALE_EVENT, { detail: code }))
  }

  const setLocale = (value: unknown, reload = true): void => {
    const available = options.value.map((item) => String(item.code))
    const next = normalizeLocale(value, available.length ? available : undefined)
    apply(next as LocaleCode)
    if (reload) window.location.reload()
  }

  const toggle = (): void => {
    setLocale(locale.value === 'zh-CN' ? 'en-US' : 'zh-CN')
  }

  const init = (): void => {
    apply(getStoredLocale() || DEFAULT_LOCALE)
    window.addEventListener('storage', (event) => {
      if (event.key === LOCALE_STORAGE_KEY && event.newValue) setLocale(event.newValue)
    })
  }

  return {
    locale, options, elementLocale, currentLabel,
    apply, setLocale, toggle, init,
  }
})
