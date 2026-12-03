<template>
  <div v-if="tabs.count" :class="['global-tab', `global-tab--${theme.tabbarStyle}`]">
    <div
      ref="listRef"
      class="tab-list"
      :class="{ 'is-dragging': drag.active }"
      @wheel="onWheel"
      @mousedown="onListMouseDown"
    >
      <template v-if="theme.tabbarStyle === 'chrome'">
        <div
          v-for="(tab, index) in tabs.tabs"
          :key="tab.path"
          class="tab-item tab-item--chrome"
          :class="{ active: tab.path === tabs.activePath }"
          @click="activate(tab.path)"
          @contextmenu.prevent="openContext($event, tab.path)"
          @auxclick="(event: MouseEvent) => onAuxClick(event, tab.path)"
        >
          <div class="tab-chrome">
            <span v-if="index > 0 && tab.path !== tabs.activePath" class="tab-chrome-divider" />
            <div class="tab-chrome-bg">
              <div class="tab-chrome-bg-content" />
              <svg class="tab-chrome-bg-before" width="7" height="7" viewBox="0 0 7 7">
                <path d="M 0 7 A 7 7 0 0 0 7 0 L 7 7 Z" />
              </svg>
              <svg class="tab-chrome-bg-after" width="7" height="7" viewBox="0 0 7 7">
                <path d="M 0 0 A 7 7 0 0 0 7 7 L 0 7 Z" />
              </svg>
            </div>
            <div class="tab-chrome-extra">
              <el-icon v-if="!tab.fixed" class="tab-close" @click.stop="close(tab.path)"><Close /></el-icon>
            </div>
            <div class="tab-chrome-main">
              <AppIcon v-if="theme.showTabIcon && tab.icon" :name="tab.icon" :size="14" class="tab-icon" />
              <span class="tab-title">{{ tab.title }}</span>
            </div>
          </div>
        </div>
      </template>
      <template v-else>
        <div
          v-for="tab in tabs.tabs"
          :key="tab.path"
          class="tab-item"
          :class="{ active: tab.path === tabs.activePath }"
          @click="activate(tab.path)"
          @contextmenu.prevent="openContext($event, tab.path)"
          @auxclick="(event: MouseEvent) => onAuxClick(event, tab.path)"
        >
          <AppIcon v-if="theme.showTabIcon && tab.icon" :name="tab.icon" :size="14" class="tab-icon" />
          <span class="tab-title">{{ tab.title }}</span>
          <el-icon v-if="!tab.fixed" class="tab-close" @click.stop="close(tab.path)"><Close /></el-icon>
        </div>
      </template>
    </div>
    <el-dropdown trigger="click" @command="handleCommand">
      <el-icon class="tab-more"><MoreFilled /></el-icon>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="closeAll">{{ t("关闭全部标签页") }}</el-dropdown-item>
          <el-dropdown-item command="closeOthers">{{ t("关闭其它标签页") }}</el-dropdown-item>
          <el-dropdown-item divided command="toggleMaximize">
            {{ tabs.maximized ? t('还原标签页') : t('最大化标签页') }}
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>

    <teleport to="body">
      <ul
        v-if="context.visible"
        class="tab-context"
        :style="{ left: `${context.left}px`, top: `${context.top}px` }"
        @mousedown.stop
      >
        <li class="tab-context-item" :class="{ disabled: context.fixed }" @mousedown="handleContext('closeCurrent')">
          <VbenIcon name="xmark" :size="16" /><span>{{ t("关闭") }}</span>
        </li>
        <li class="tab-context-item" :class="{ disabled: context.isHome }" @mousedown="handleContext('toggleFixed')">
          <VbenIcon name="pin" :size="16" /><span>{{ context.fixed ? t('取消固定') : t('固定') }}</span>
        </li>
        <li class="tab-context-item" @mousedown="handleContext('toggleMaximize')">
          <VbenIcon name="maximize" :size="16" /><span>{{ tabs.maximized ? t('还原') : t('最大化') }}</span>
        </li>
        <li class="tab-context-item" @mousedown="handleContext('reload')">
          <VbenIcon name="refresh" :size="16" /><span>{{ t("重新加载") }}</span>
        </li>
        <li class="tab-context-item" @mousedown="handleContext('openNewWindow')">
          <VbenIcon name="external" :size="16" /><span>{{ t("在新窗口打开") }}</span>
        </li>
        <li class="tab-context-divider" />
        <li class="tab-context-item" :class="{ disabled: context.index <= 0 }" @mousedown="handleContext('closeLeft')">
          <VbenIcon name="close-left" :size="16" /><span>{{ t("关闭左侧标签页") }}</span>
        </li>
        <li class="tab-context-item" :class="{ disabled: context.index >= tabs.tabs.length - 1 }" @mousedown="handleContext('closeRight')">
          <VbenIcon name="close-right" :size="16" /><span>{{ t("关闭右侧标签页") }}</span>
        </li>
        <li class="tab-context-divider" />
        <li class="tab-context-item" @mousedown="handleContext('closeOthers')">
          <VbenIcon name="close-others" :size="16" /><span>{{ t("关闭其它标签页") }}</span>
        </li>
        <li class="tab-context-item" @mousedown="handleContext('closeAll')">
          <VbenIcon name="close-all" :size="16" /><span>{{ t("关闭全部标签页") }}</span>
        </li>
      </ul>
    </teleport>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { Close, MoreFilled } from '@element-plus/icons-vue'
import { useTabsStore } from '../../stores/tabs'
import { useThemeStore } from '../../stores/theme'
import AppIcon from '../../components/AppIcon.vue'
import VbenIcon from '../../components/VbenIcon.vue'

const emit = defineEmits<{ navigate: [path: string] }>()
const tabs = useTabsStore()
const theme = useThemeStore()
const listRef = ref<HTMLElement | null>(null)
const context = reactive({ visible: false, left: 0, top: 0, path: '', index: 0, fixed: false, isHome: false })
const drag = reactive({ active: false, moved: false, startX: 0, startScroll: 0 })

const activate = (path: string): void => {
  /* 拖拽滚动结束后会紧跟着一次 click，这里拦掉避免误切换标签 */
  if (drag.moved) { drag.moved = false; return }
  tabs.setActive(path)
  emit('navigate', path)
}

const close = (path: string): void => {
  const wasActive = tabs.activePath === path
  tabs.removeTab(path)
  if (wasActive && tabs.activePath && tabs.activePath !== path) emit('navigate', tabs.activePath)
}

const openContext = (event: MouseEvent, path: string): void => {
  const index = tabs.tabs.findIndex(item => item.path === path)
  context.path = path
  context.index = index
  context.fixed = Boolean(tabs.tabs[index]?.fixed)
  context.isHome = path === tabs.homePath
  /* 菜单约 200px 宽、360px 高，贴边时向内收，避免溢出视口 */
  context.left = Math.min(event.clientX, window.innerWidth - 210)
  context.top = Math.min(event.clientY, window.innerHeight - 380)
  context.visible = true
}

/** 批量关闭后若激活页被关闭，store 会返回新的落点，需同步导航路由 */
const navigateAfterClose = (next: string | null): void => {
  if (next) emit('navigate', next)
}

const handleContext = (command: string): void => {
  const path = context.path
  context.visible = false
  if (!path) return
  switch (command) {
    case 'closeCurrent':
      if (!context.fixed) close(path)
      break
    case 'toggleFixed':
      if (!context.isHome) tabs.toggleFixed(path)
      break
    case 'toggleMaximize': tabs.toggleMaximize(); break
    case 'reload': window.location.reload(); break
    case 'openNewWindow':
      window.open(`${window.location.origin}${path}`, '_blank', 'noopener')
      break
    case 'closeOthers': navigateAfterClose(tabs.closeOthers(path)); break
    case 'closeLeft':
      if (context.index > 0) navigateAfterClose(tabs.closeLeft(path))
      break
    case 'closeRight':
      if (context.index < tabs.tabs.length - 1) navigateAfterClose(tabs.closeRight(path))
      break
    case 'closeAll': navigateAfterClose(tabs.closeAll()); break
  }
}

const handleCommand = (command: string): void => {
  if (command === 'closeAll') {
    navigateAfterClose(tabs.closeAll())
  } else if (command === 'closeOthers' && tabs.activePath) {
    navigateAfterClose(tabs.closeOthers(tabs.activePath))
  } else if (command === 'toggleMaximize') {
    tabs.toggleMaximize()
  }
}

const onAuxClick = (event: MouseEvent, path: string): void => {
  if (event.button !== 1 || !theme.tabMiddleClickClose) return
  event.preventDefault()
  close(path)
}

/* 横向滚动：滚轮（含触摸板横向deltaX） + 按住拖拽，不再需要左右按钮 */
const onWheel = (event: WheelEvent): void => {
  const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY
  if (!delta) return
  if (!theme.tabWheelable && !event.deltaX) return
  event.preventDefault()
  listRef.value?.scrollBy({ left: delta, behavior: 'smooth' })
}

const onListMouseDown = (event: MouseEvent): void => {
  if (event.button !== 0 || (event.target as HTMLElement).closest('.tab-close')) return
  drag.startX = event.clientX
  drag.startScroll = listRef.value?.scrollLeft ?? 0
  drag.moved = false
  drag.active = true
}

const onDocMouseMove = (event: MouseEvent): void => {
  if (!drag.active || !listRef.value) return
  const delta = event.clientX - drag.startX
  if (Math.abs(delta) > 4) drag.moved = true
  if (drag.moved) {
    listRef.value.scrollLeft = drag.startScroll - delta
    event.preventDefault()
  }
}

const onDocMouseUp = (): void => {
  drag.active = false
  /* click 在 mouseup 同步触发，这里延后一帧再清标记，
     避免拖拽后紧跟着的一次正常点击被误判为拖拽尾巴 */
  window.setTimeout(() => { drag.moved = false }, 0)
}

const hideContext = (event: MouseEvent): void => {
  if ((event.target as HTMLElement)?.closest('.tab-context')) return
  context.visible = false
}
onMounted(() => {
  document.addEventListener('mousedown', hideContext)
  document.addEventListener('mousemove', onDocMouseMove)
  document.addEventListener('mouseup', onDocMouseUp)
})
onBeforeUnmount(() => {
  document.removeEventListener('mousedown', hideContext)
  document.removeEventListener('mousemove', onDocMouseMove)
  document.removeEventListener('mouseup', onDocMouseUp)
})
</script>

<style scoped>
.global-tab {
  position: relative;
  z-index: 5;
  display: flex;
  flex: 0 0 33px;
  align-items: center;
  gap: 4px;
  height: 33px;
  /* 上下边距对称：32px 条带 - 28px 标签 - 1px 下边框 = 3px 余量，
     上 2px + 下 1px（含边框）≈ 上下各 2px，卡片标签垂直居中不再偏下 */
  padding: 3px 10px 1px;
  background: var(--nf-bg-card);
  /* 标签栏与下方内容区的分界阴影：颜色跟随主题主色，深浅主题由 color-mix 自动适配 */
  box-shadow: 0 4px 14px -4px color-mix(in srgb, var(--el-color-primary) 26%, transparent);
}
.tab-list {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: 1;
  overflow-x: auto;
  scrollbar-width: none;
  cursor: grab;
  user-select: none;
}
.tab-list.is-dragging { cursor: grabbing; }
.tab-list::-webkit-scrollbar { display: none; }
.tab-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex: 0 0 auto;
  height: 28px;
  padding: 0 12px;
  border: 1px solid var(--nf-border);
  border-radius: 4px;
  color: var(--nf-text-secondary);
  font-size: var(--nf-font-xs);
  cursor: pointer;
  white-space: nowrap;
}
.tab-item:hover { color: var(--nf-text-primary); }
.tab-item.active {
  border-color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  /* 激活标签浮起：主色阴影与下方内容区分 */
  box-shadow: 0 3px 10px -3px color-mix(in srgb, var(--el-color-primary) 40%, transparent);
}
.tab-close { font-size: 16px; border-radius: 4px; transition: background 0.15s ease, color 0.15s ease; }
.tab-close:hover { color: var(--nf-red); background: var(--nf-overlay); }
.tab-icon { display: inline-flex; }
.tab-more {
  flex: 0 0 auto;
  font-size: 14px; /* 与标签主体图标（AppIcon size=14）保持一致 */
  cursor: pointer;
  color: var(--nf-text-muted);
}

/* ===== 浏览器风格标签：对齐 Vben Admin tabs-chrome ===== */
.global-tab--chrome {
  /* 对齐 vben tabs-chrome：gap 7、相邻标签重叠 12px。
     SVG 圆角、主体圆角、gap 三者必须同为 7px，否则会出现缺角/缝隙 */
  --tab-gap: 7px;
  --tab-overlap: 12px;
  gap: 0;
  padding-bottom: 0;
}
.global-tab--chrome .tab-list {
  gap: 0;
  height: 100%;
}
.global-tab--chrome .tab-item {
  position: relative;
  z-index: 1;
  height: 100%;
  margin: 0;
  margin-right: calc(var(--tab-overlap) * -1);
  padding: 0;
  border: none;
  border-radius: 0;
  background: transparent;
  color: var(--nf-text-secondary);
}
.global-tab--chrome .tab-item.active {
  z-index: 2;
  border: none;
  background: transparent;
  color: var(--nf-tab-active-text);
  /* 覆盖基础 .tab-item.active 的主色投影，chrome 风格全程无阴影 */
  box-shadow: none;
}
.global-tab--chrome .tab-item:hover:not(.active) { color: var(--nf-text-primary); }
.tab-chrome {
  position: relative;
  display: flex;
  align-items: center;
  width: 100%;
  height: 100%;
  padding: 0 4px;
}
.tab-chrome-divider {
  position: absolute;
  top: 50%;
  /* 相邻标签重叠 --tab-overlap(12px)，交点在重叠区中点：
     当前标签左边界 +6px，而非向左偏移（那会压到前一条标签文字上） */
  left: calc(var(--tab-overlap) / 2);
  z-index: 0;
  width: 1px;
  height: 16px;
  background: var(--nf-border);
  transform: translateY(-50%);
  transition: opacity 0.15s ease;
}
.global-tab--chrome .tab-item:hover:not(.active) .tab-chrome-divider,
.global-tab--chrome .tab-item:hover:not(.active) + .tab-item .tab-chrome-divider,
.global-tab--chrome .tab-item.active + .tab-item .tab-chrome-divider { opacity: 0; }
.tab-chrome-bg {
  position: absolute;
  inset: 0;
  z-index: -1;
  /* 与 vben 一致：左右各留 gap-1，SVG 角标 7px 从 -1px 起，正好贴合主体 */
  padding: 0 calc(var(--tab-gap) - 1px);
  pointer-events: none;
  transition: padding-bottom 0.15s ease;
}
.tab-chrome-bg-content {
  height: 100%;
  border-radius: var(--tab-gap) var(--tab-gap) 0 0;
  /* vben 未激活标签无底色，只有激活标签整块填充 */
  background: transparent;
  transition: background 0.15s ease, margin 0.15s ease, border-radius 0.15s ease;
}
.tab-chrome-bg-before,
.tab-chrome-bg-after {
  position: absolute;
  bottom: 0;
  width: var(--tab-gap);
  height: var(--tab-gap);
  fill: transparent;
  transition: fill 0.15s ease;
}
.tab-chrome-bg-before { left: -1px; }
.tab-chrome-bg-after { right: -1px; }
.global-tab--chrome .tab-item.active .tab-chrome-bg-content {
  background: var(--nf-tab-active-bg);
  box-shadow: none;
}
.global-tab--chrome .tab-item.active .tab-chrome-bg-before,
.global-tab--chrome .tab-item.active .tab-chrome-bg-after {
  fill: var(--nf-tab-active-bg);
}
.global-tab--chrome .tab-item:hover:not(.active) .tab-chrome-bg { padding-bottom: 2px; }
.global-tab--chrome .tab-item:hover:not(.active) .tab-chrome-bg-content {
  margin: 0 2px;
  border-radius: 6px;
  background: var(--nf-bg-hover);
}
/* hover 只作用于主体圆角块，SVG 角标保持透明——与 vben 行为一致，
   两者同时填充会多出两个色块，造成“缺一块少一块”的观感 */
.global-tab--chrome .tab-chrome-extra {
  position: absolute;
  top: 50%;
  right: var(--tab-gap);
  z-index: 3;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  transform: translateY(-50%);
}
.global-tab--chrome .tab-chrome-extra .tab-close { font-size: 16px; }
.tab-chrome-main {
  position: relative;
  z-index: 2;
  display: flex;
  flex: 1 1 auto;
  min-width: 0;
  align-items: center;
  height: 100%;
  margin: 0 calc(var(--tab-gap) * 2);
  padding: 0 16px 0 8px;
  border-radius: 5px 5px 0 0;
  overflow: hidden;
}
.tab-chrome-main .tab-icon { margin-right: 5px; }
.tab-chrome-main .tab-title {
  font-size: var(--nf-font-base);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>

<style>
/* 标签右键菜单：对齐参考设计——线性图标 + 文字、两组分隔线、禁用态 */
.tab-context {
  position: fixed;
  z-index: 3000;
  min-width: 186px;
  margin: 0;
  padding: 6px;
  list-style: none;
  border: 1px solid var(--nf-border);
  border-radius: 10px;
  background: var(--nf-bg-elevated);
  box-shadow: 0 12px 32px var(--nf-shadow);
  font-size: var(--nf-font-base);
  user-select: none;
}
.tab-context-item {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 34px;
  padding: 0 10px;
  border-radius: 6px;
  color: var(--nf-text-primary);
  white-space: nowrap;
  cursor: pointer;
}
.tab-context-item > .vben-icon { color: var(--nf-text-secondary); }
.tab-context-item:not(.disabled):hover { background: var(--nf-overlay); }
.tab-context-item:not(.disabled):hover > .vben-icon { color: var(--el-color-primary); }
.tab-context-item.disabled { color: var(--nf-text-muted); cursor: not-allowed; }
.tab-context-item.disabled > .vben-icon { color: var(--nf-text-muted); opacity: 0.5; }
.tab-context-divider {
  height: 1px;
  margin: 5px 6px;
  background: var(--nf-line-soft);
}
</style>
