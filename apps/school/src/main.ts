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
// 平台保存的第三方图标源：未登录静默跳过，登录后刷新页面即注入生效
import axios from 'axios'
import { setIconSources } from './utils/icons'
axios.get('/api/system/icon-sources', { withCredentials: true, timeout: 5000 })
  .then(resp => { if (resp.data?.code === 0) setIconSources(resp.data?.data?.items || []) })
  .catch(() => {})
app.mount('#app')
