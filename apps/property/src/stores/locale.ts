import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  LOCALE_EVENT,
  getStoredLocale,
  persistLocale,
  type LocaleCode,
} from '@video-manager/shared'
import { i18n } from '../locales'

export const useLocaleStore = defineStore('property-locale', () => {
  const locale = ref<LocaleCode>(getStoredLocale())

  const apply = (code: LocaleCode): void => {
    locale.value = code
    persistLocale(code)
    i18n.global.locale.value = code as 'zh-CN' | 'en-US'
    window.dispatchEvent(new CustomEvent(LOCALE_EVENT, { detail: code }))
  }

  const toggle = (): void => {
    apply(locale.value === 'zh-CN' ? 'en-US' : 'zh-CN')
  }

  const init = (): void => {
    apply(getStoredLocale())
  }

  return { locale, apply, toggle, init }
})
