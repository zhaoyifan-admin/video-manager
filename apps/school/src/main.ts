import { createApp, h } from 'vue'
import { createPinia } from 'pinia'
import { RouterView } from 'vue-router'
import ElementPlus, { ElConfigProvider } from 'element-plus'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import Tvue from '@zhaoyifannan/tvue'

import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import '@zhaoyifannan/tvue/dist/index.css'
import './theme.css'
import './console-theme.css'
import router from './router'
import { i18n } from './locales'
import { useLocaleStore } from './stores/locale'
import { useThemeStore } from './stores/theme'
import { permissionDirective } from './directives/permission'
import { can } from './utils/permission'

const app = createApp({
  setup() {
    const locale = useLocaleStore()
    // ElConfigProvider 保持响应式：语言切换后 Element Plus 内置文案即时更新。
    return () => h(ElConfigProvider, { locale: locale.elementLocale }, { default: () => h(RouterView) })
  },
})
const pinia = createPinia()
app.use(pinia)
app.config.globalProperties.$can = can
useThemeStore().init()
useLocaleStore().init()
app.use(i18n)
app.use(router)
app.use(ElementPlus)
app.use(Tvue, {
  size: 'default',
  crudOption: { overHidden: true, height: 'auto' },
  locale: useLocaleStore().locale === 'en-US' ? 'en' : 'zh-cn',
})
for (const [name, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(name, component)
}
app.directive('permission', permissionDirective)
app.mount('#app')
