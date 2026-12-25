import { computed } from 'vue'
import { useRoute } from 'vue-router'

/** 当前路由对应页面的 option 配置文件地址（key 取自菜单下发的页面配置标识）。 */
export const usePageOptionFileUrl = (base = '/api/system/option-files') => {
  const route = useRoute()
  return computed(() => {
    const { optionKey } = route.meta as { optionKey?: string }
    return optionKey ? `${base}?key=${encodeURIComponent(optionKey)}` : ''
  })
}
