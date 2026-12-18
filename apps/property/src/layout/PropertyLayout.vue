<template>
  <el-container :class="['console-shell', { 'is-maximized': tabs.maximized }]" style="height: 100vh">
    <el-aside :width="asideWidth" class="console-aside flex flex-col">
      <div class="aside-logo" :class="{ 'aside-logo--compact': compactAside }">
        <AppLogo :compact="compactAside" @click="goHome" />
      </div>
      <AppMenu
        class="aside-menu"
        :menus="menuItems"
        mode="vertical"
        :collapse="compactAside"
        :active-path="route.path"
        :accordion="theme.menuAccordion"
        @select="onMenuSelect"
      />
      <button
        v-if="theme.sidebarCollapsedButton"
        class="aside-collapse"
        :title="theme.sidebarCollapsed ? t('展开侧边栏') : t('收起侧边栏')"
        @click="theme.setPreference('sidebarCollapsed', !theme.sidebarCollapsed)"
      >
        <el-icon><component :is="theme.sidebarCollapsed ? Expand : Fold" /></el-icon>
      </button>
    </el-aside>

    <el-container class="flex-1" direction="vertical" style="min-height: 0">
      <el-header v-if="theme.showHeader" class="console-header flex items-center justify-between">
        <HeaderBreadcrumb
          v-if="showBreadcrumb"
          :crumbs="breadcrumbs"
          :show-icon="theme.breadcrumbIcon"
          :fallback="String(route.meta.title || t('物业管理'))"
        />
        <HeaderTools @open-settings="settingsVisible = true" />
      </el-header>
      <div v-else class="console-noheader-tools flex items-center justify-end">
        <HeaderTools @open-settings="settingsVisible = true" />
      </div>
      <GlobalTab v-if="theme.showTabs" @navigate="navigate" />
      <el-main class="console-main">
        <router-view v-slot="{ Component, route: current }">
          <transition :name="transitionName" mode="out-in">
            <keep-alive v-if="current.meta.cache">
              <component :is="Component" :key="current.path" />
            </keep-alive>
            <component v-else :is="Component" :key="current.path" />
          </transition>
        </router-view>
      </el-main>
      <el-footer v-if="theme.showFooter" class="console-footer">{{ t('物业管理系统') }} · PROPERTY OPERATIONS</el-footer>
    </el-container>

    <div v-if="theme.watermark" class="console-watermark">{{ watermarkText }}</div>
  </el-container>

  <ThemeDrawer v-model="settingsVisible" />
</template>

<script setup lang="ts">
import { localizedMenu, t } from '@/locales'
import { computed, onMounted, ref, watch } from 'vue'
import { Expand, Fold } from '@element-plus/icons-vue'
import { useRoute, useRouter } from 'vue-router'
import { HOME_MENU_CODES, withHomeFirst, type MenuNode } from '@video-manager/shared'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import { useNoticeStore } from '../stores/notices'
import { useTabsStore } from '../stores/tabs'
import { FALLBACK_ROUTE_NAME } from '../router/dynamic'
import { useThemeStore } from '../stores/theme'
import AppLogo from './components/AppLogo.vue'
import AppMenu from './components/AppMenu.vue'
import GlobalTab from './components/GlobalTab.vue'
import HeaderBreadcrumb from './components/HeaderBreadcrumb.vue'
import HeaderTools from './components/HeaderTools.vue'
import ThemeDrawer from './components/ThemeDrawer.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const locale = useLocaleStore()
const theme = useThemeStore()
const notices = useNoticeStore()
const tabs = useTabsStore()
// 必须先于下方路由 watcher(immediate) 恢复标签，否则同步逻辑会先把存储覆盖成首页+当前页。
tabs.loadPersisted()
// 历史版本会把 404 兜底页记入页签并持久化；恢复时按路由解析剔除，避免重登录后残留「页面不存在」
for (const tab of [...tabs.tabs]) {
  const resolved = router.resolve(tab.path)
  if (resolved.name === 'not-found-catch-all' || resolved.name === FALLBACK_ROUTE_NAME) tabs.drop(tab.path)
}
const settingsVisible = ref(false)

const compactAside = computed(() => theme.sidebarCollapsed)
const asideWidth = computed(() => `${theme.sidebarCollapsed ? 64 : theme.sidebarWidth}px`)
const transitionName = computed(() => theme.transitionEnable ? theme.transitionName : 'none')
const watermarkText = computed(() => {
  const name = auth.user?.username || 'admin'
  return `${name} · ${new Date().toLocaleDateString('zh-CN')}`
})

// hidden 节点由后端下发，仅生成路由（细粒度资源页），不进入侧栏。
const stripHidden = (nodes: MenuNode[]): MenuNode[] =>
  nodes.filter((node) => !node.hidden).map((node) => ({
    ...node,
    children: node.children ? stripHidden(node.children) : undefined,
  }))

// 物业根节点只用于分组：单 DIR 时提升其子节点，保持扁平侧栏。
const menuItems = computed<MenuNode[]>(() => {
  const roots = stripHidden(auth.menus || [])
  const items = roots.length === 1 && roots[0].type === 'DIR' ? (roots[0].children || []) : roots
  return withHomeFirst(items, auth.homeCode || HOME_MENU_CODES.property)
})

const findByPath = (nodes: MenuNode[] | undefined, path: string): MenuNode | null => {
  for (const node of nodes || []) {
    if (node.path === path) return node
    const hit = findByPath(node.children, path)
    if (hit) return hit
  }
  return null
}
const firstMenuPath = (nodes: MenuNode[] | undefined): string => {
  for (const node of nodes || []) {
    if (node.type === 'MENU' && node.path) return node.path
    const hit = firstMenuPath(node.children)
    if (hit) return hit
  }
  return ''
}
const findCrumbs = (nodes: MenuNode[] | undefined, path: string, trail: MenuNode[] = []): MenuNode[] | null => {
  for (const node of nodes || []) {
    const chain = [...trail, node]
    if (node.path === path) return chain
    const hit = findCrumbs(node.children, path, chain)
    if (hit) return hit
  }
  return null
}
const breadcrumbs = computed(() => {
  const hit = findCrumbs(auth.menus, route.path)
  const source = hit?.length
    ? hit
    : (route.meta.title ? [{ code: 'current', title: String(route.meta.title), icon: '' }] : [])
  return source.map(item => ({
    code: item.code,
    title: localizedMenu(item.title, 'i18n' in item ? item.i18n : undefined, locale.locale),
    icon: item.icon,
  }))
})
const showBreadcrumb = computed(() =>
  theme.showBreadcrumb && !(theme.hideBreadcrumbOne && breadcrumbs.value.length <= 1),
)

const navigate = (path: string): void => { void router.push(path) }
const goHome = (): void => navigate(tabs.homePath || firstMenuPath(menuItems.value) || '/')

const onMenuSelect = (index: string): void => {
  const node = findByPath(menuItems.value, index)
  if (!node) { navigate(index); return }
  if (node.type === 'DIR') {
    const child = firstMenuPath(node.children)
    if (child) navigate(child)
    return
  }
  if (node.path) navigate(node.path)
}

// 路由变化同步标签页：与主系统同口径。
watch(
  () => [route.path, menuItems.value, locale.locale] as const,
  () => {
    const node = findByPath(menuItems.value, route.path)
    const homePath = firstMenuPath(menuItems.value)
    if (homePath && !tabs.homePath) {
      const homeNode = findByPath(menuItems.value, homePath)
      tabs.syncHome({
        path: homePath,
        title: homeNode ? localizedMenu(homeNode.title, homeNode.i18n, locale.locale) : t('首页'),
        icon: homeNode?.icon,
      })
    }
    // 404 兜底页（布局内 fallback / 全局 catch-all）不记为页签，避免出现「页面不存在」标签
    const isNotFoundRoute = route.name === 'not-found-catch-all' || route.name === FALLBACK_ROUTE_NAME
    if (route.path && route.name !== 'login' && !isNotFoundRoute) {
      tabs.addTab({
        path: route.path,
        title: node ? localizedMenu(node.title, node.i18n, locale.locale) : String(route.meta.title || t('页面')),
        icon: node?.icon || String(route.meta.icon || ''),
      })
      tabs.setActive(route.path)
    }
  },
  { immediate: true, deep: true },
)

watch(() => route.path, () => { void notices.refresh() })
watch(
  () => [route.meta.title, theme.dynamicTitle] as const,
  () => {
    const title = String(route.meta.title || t('物业管理'))
    document.title = theme.dynamicTitle ? `${title} - 物业管理系统` : t('物业管理系统')
  },
  { immediate: true },
)
watch(() => theme.tabPersist, enabled => { if (!enabled) tabs.clearPersisted() })

onMounted(() => {
  void notices.refresh()
})
</script>

<style scoped>
.aside-logo {
  height: var(--nf-header-height);
  display: flex;
  align-items: center;
  flex: 0 0 auto;
}
.aside-logo--compact { justify-content: center; }
/* 菜单可滚动但滚动条悬浮不占位：隐藏原生滚动条（与 GlobalTab 页签栏同口径） */
.aside-menu { flex: 1; min-height: 0; overflow-y: auto; border-right: none; scrollbar-width: none; }
.aside-menu::-webkit-scrollbar { display: none; }
.aside-collapse {
  flex: 0 0 40px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  background: transparent;
  color: var(--nf-text-muted);
  cursor: pointer;
}
.aside-collapse:hover { color: var(--el-color-primary); }
.console-noheader-tools { flex: 0 0 36px; height: 36px; padding: 0 16px; background: var(--nf-bg-elevated); }
.console-footer { height: 36px; display: flex; align-items: center; justify-content: center; color: var(--nf-text-muted); font-size: var(--nf-font-xs); }
.console-shell.is-maximized .console-aside,
.console-shell.is-maximized .console-header,
.console-shell.is-maximized .console-noheader-tools { display: none !important; }
.console-watermark {
  position: fixed;
  inset: 0;
  z-index: 900;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
  font-size: var(--nf-font-xl);
  color: var(--nf-text-muted);
  opacity: 0.14;
  transform: rotate(-24deg);
  user-select: none;
}
</style>
