import { createI18n } from 'vue-i18n'
import { enMessages, getStoredLocale, zhMessages } from '@video-manager/shared'

export const i18n = createI18n({
  legacy: false,
  locale: getStoredLocale(),
  fallbackLocale: 'zh-CN',
  messages: {
    'zh-CN': zhMessages,
    'en-US': enMessages,
  },
})
