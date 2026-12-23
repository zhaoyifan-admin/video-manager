import { createApp, h } from 'vue'
import { RouterView } from 'vue-router'
import { createPinia } from 'pinia'
import ElementPlus, { ElConfigProvider } from 'element-plus'

import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import Tvue from '@zhaoyifannan/tvue'
import '@zhaoyifannan/tvue/dist/index.css'
// FontAwesome Free（solid / brands）供菜单图标选择器与侧边栏共用
import '@fortawesome/fontawesome-free/css/all.min.css'
import { loadIconfontStyles, setIconSources } from './utils/icons'
import { fetchIconSources } from './api'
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
// 模板中统一用 $can('system:user:create')，与 v-permission 共用同一判定逻辑。
app.config.globalProperties.$can = can
useThemeStore().init()
useLocaleStore().init()
app.use(i18n)
app.use(router)
// tvue-crud 内部依赖表格、弹窗、树等控件，管理端使用 Element Plus 全量注册。
app.use(ElementPlus)
app.use(Tvue, { size: 'default', crudOption:{searchLabelWidth: 'auto', labelWidth: 'auto', height: 'auto', overHidden: true}, locale: useLocaleStore().locale === 'en-US' ? 'en' : 'zh-cn' })
for (const [name, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(name, component)
}
app.directive('permission', permissionDirective)
// 静态兜底 iconfont 样式 + 已保存的第三方图标源（sys_config icon_sources）：注入样式/脚本并解析可选图标
loadIconfontStyles()
fetchIconSources().then(setIconSources).catch(() => setIconSources([]))
app.mount('#app')
