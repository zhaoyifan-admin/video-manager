<template>
  <div class="header-tools">
    <!-- 通知中心 -->
    <div
      v-if="theme.widgetNotification"
      class="tool-btn tool-btn--bell"
      role="button"
      tabindex="0"
      :title="t('通知中心')"
      :aria-label="t('通知中心')"
      @click="openNotices"
      @keydown.enter="openNotices"
      @keydown.space.prevent="openNotices"
    >
      <VbenIcon name="bell" :size="16" />
      <span v-if="notices.unread" class="tool-badge">{{ notices.unread > 99 ? '99+' : notices.unread }}</span>
    </div>

    <!-- 版本信息：子系统无版本管理页，在此查看当前版本与更新记录 -->
    <div
      class="tool-btn tool-btn--version"
      role="button"
      tabindex="0"
      :title="t('版本信息')"
      :aria-label="t('版本信息')"
      @click="showVersion"
      @keydown.enter="showVersion"
      @keydown.space.prevent="showVersion"
    >
      <VbenIcon name="tags" :size="16" />
    </div>

    <!-- 刷新 -->
    <div
      v-if="theme.widgetRefresh"
      class="tool-btn tool-btn--refresh"
      role="button"
      tabindex="0"
      :title="t('刷新页面')"
      :aria-label="t('刷新页面')"
      @click="refresh"
      @keydown.enter="refresh"
      @keydown.space.prevent="refresh"
    >
      <VbenIcon name="refresh" :size="16" />
    </div>

    <!-- 主题切换 -->
    <div
      v-if="theme.widgetThemeToggle"
      class="tool-btn tool-btn--theme"
      :class="{ 'is-switching': switching }"
      role="button"
      tabindex="0"
      :title="t(theme.isLight ? t('深色模式') : t('浅色模式'))"
      :aria-label="t(theme.isLight ? t('深色模式') : t('浅色模式'))"
      @click="toggleTheme"
      @keydown.enter="toggleTheme"
      @keydown.space.prevent="toggleTheme"
    >
      <span :key="theme.isLight ? 'light' : 'dark'" class="theme-toggle-icon">
        <VbenIcon :name="theme.isLight ? 'moon' : 'sun'" :size="16" />
      </span>
    </div>

    <!-- 语言切换：与主系统 / 视频子系统共享偏好 -->
    <div ref="langRef" class="relative">
      <div
        class="tool-btn tool-btn--language"
        role="button"
        tabindex="0"
        :title="t('切换语言')"
        :aria-label="t('切换语言')"
        @click="langOpen = !langOpen"
        @keydown.enter="langOpen = !langOpen"
        @keydown.space.prevent="langOpen = !langOpen"
      >
        <VbenIcon name="language" :size="16" />
      </div>
      <Transition name="user-menu">
        <div v-if="langOpen" class="user-dropdown">
          <button
            v-for="item in locale.options"
            :key="item.code"
            type="button"
            class="user-dropdown-item w-full border-0 bg-transparent text-left"
            :style="locale.locale === item.code ? { color: 'var(--el-color-primary)' } : undefined"
            @click="chooseLocale(item.code)"
          >
            <span
              class="inline-flex h-5 min-w-5 items-center justify-center rounded px-1 text-[10px] font-bold"
              style="background: var(--nf-overlay); color: var(--el-color-primary)"
            >{{ item.short }}</span>
            <span class="flex-1 text-left">{{ item.label }}</span>
            <VbenIcon v-if="locale.locale === item.code" name="clipboard-check" :size="14" />
          </button>
        </div>
      </Transition>
    </div>

    <!-- 偏好设置 -->
    <div
      v-if="theme.widgetSettings"
      class="tool-btn tool-btn--settings"
      role="button"
      tabindex="0"
      :title="t('偏好设置')"
      :aria-label="t('偏好设置')"
      @click="emit('openSettings')"
      @keydown.enter="emit('openSettings')"
      @keydown.space.prevent="emit('openSettings')"
    >
      <VbenIcon name="settings" :size="16" />
    </div>

    <!-- 用户菜单（纯 div + CSS 浮层） -->
    <div ref="userMenuRef" class="user-menu">
      <div
        class="user-trigger"
        :class="{ 'is-open': userMenuOpen }"
        role="button"
        tabindex="0"
        :title="user?.username || t('未登录')"
        @click="userMenuOpen = !userMenuOpen"
        @keydown.enter="userMenuOpen = !userMenuOpen"
        @keydown.space.prevent="userMenuOpen = !userMenuOpen"
      >
        <span class="user-avatar">
          <img v-if="user?.avatar" :src="user.avatar" :alt="user.username" />
          <span v-else>{{ user?.username?.slice(0, 1) || 'U' }}</span>
        </span>
        <span class="user-name">{{ user?.username || t('未登录') }}</span>
        <svg class="user-chevron" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
      </div>
      <Transition name="user-menu">
        <div v-if="userMenuOpen" class="user-dropdown">
          <div class="user-dropdown-head">{{ user?.username || t('未登录') }}</div>
          <div
            class="user-dropdown-item"
            role="button"
            tabindex="0"
            @click="doLogout"
            @keydown.enter="doLogout"
          >
            <VbenIcon name="right-to-bracket" :size="15" />
            <span>{{ t('退出登录') }}</span>
          </div>
        </div>
      </Transition>
    </div>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { logoutCurrentUser } from '../../api'
import VbenIcon from '../../components/VbenIcon.vue'
import { useAuthStore } from '../../stores/auth'
import { useLocaleStore } from '../../stores/locale'
import { useNoticeStore } from '../../stores/notices'
import { useTabsStore } from '../../stores/tabs'
import { useThemeStore } from '../../stores/theme'
import { gotoPropertyLogin } from '../../utils/navigation'
import { showVersionInfo } from '../../utils/updatePrompt'

const emit = defineEmits<{ openSettings: [] }>()
const router = useRouter()
const auth = useAuthStore()
const theme = useThemeStore()
const locale = useLocaleStore()
const notices = useNoticeStore()
const tabs = useTabsStore()
const user = computed(() => auth.user)

const openNotices = (): void => { void router.push('/notices') }
const showVersion = (): void => { void showVersionInfo('property') }
const refresh = (): void => { window.location.reload() }

// 主题切换：全局圆形揭示动画由 store 处理，这里只传触发坐标；图标做弹入反馈
const switching = ref(false)
let switchTimer: ReturnType<typeof setTimeout> | undefined
const toggleTheme = (event: MouseEvent | KeyboardEvent): void => {
  const x = 'clientX' in event && event.clientX ? event.clientX : window.innerWidth - 36
  const y = 'clientY' in event && event.clientY ? event.clientY : 24
  theme.toggleWithReveal(x, y)
  switching.value = false
  requestAnimationFrame(() => {
    switching.value = true
    clearTimeout(switchTimer)
    switchTimer = setTimeout(() => { switching.value = false }, 480)
  })
}

// 语言下拉与用户下拉（纯 div + CSS，点击外部 / ESC 关闭）
const langOpen = ref(false)
const langRef = ref<HTMLElement | null>(null)
const chooseLocale = (code: string): void => {
  locale.setLocale(code)
  langOpen.value = false
}
const userMenuOpen = ref(false)
const userMenuRef = ref<HTMLElement | null>(null)
const onDocClick = (e: MouseEvent): void => {
  if (userMenuRef.value && !userMenuRef.value.contains(e.target as Node)) userMenuOpen.value = false
  if (langRef.value && !langRef.value.contains(e.target as Node)) langOpen.value = false
}
const onDocKeydown = (e: KeyboardEvent): void => {
  if (e.key === 'Escape') {
    userMenuOpen.value = false
    langOpen.value = false
  }
}

const doLogout = async (): Promise<void> => {
  userMenuOpen.value = false
  await logoutCurrentUser().catch(() => {})
  auth.resetAuth()
  notices.reset()
  tabs.reset()
  gotoPropertyLogin()
}

onMounted(() => {
  document.addEventListener('click', onDocClick)
  window.addEventListener('keydown', onDocKeydown)
})
onBeforeUnmount(() => {
  clearTimeout(switchTimer)
  document.removeEventListener('click', onDocClick)
  window.removeEventListener('keydown', onDocKeydown)
})
</script>

<style scoped>
.header-tools { display: flex; align-items: center; gap: 2px; }

/* ===== 统一工具按钮：div + CSS，便于自由叠加动画 ===== */
.tool-btn {
  position: relative;
  flex: 0 0 auto;
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: var(--nf-text-secondary);
  cursor: pointer;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
  transition: color 0.22s ease, background 0.22s ease, transform 0.18s ease;
}
/* 主色光晕：hover 时从中心扩散 */
.tool-btn::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(circle at 50% 50%, color-mix(in srgb, var(--el-color-primary) 26%, transparent), transparent 70%);
  opacity: 0;
  transform: scale(0.6);
  transition: opacity 0.26s ease, transform 0.26s ease;
}
.tool-btn:hover { color: var(--el-color-primary); background: var(--nf-overlay); }
.tool-btn:hover::before { opacity: 1; transform: scale(1); }
.tool-btn:active { transform: scale(0.86); }
.tool-btn:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: 1px; }
.tool-btn .vben-icon { position: relative; z-index: 1; display: block; }

/* 各按钮特色动效 */
.tool-btn--bell:hover .vben-icon { animation: bell-swing 0.7s ease; }
@keyframes bell-swing {
  0%, 100% { transform: rotate(0); }
  20% { transform: rotate(16deg); }
  40% { transform: rotate(-12deg); }
  60% { transform: rotate(8deg); }
  80% { transform: rotate(-4deg); }
}
.tool-btn--refresh .vben-icon { transition: transform 0.5s cubic-bezier(0.34, 1.56, 0.64, 1); }
.tool-btn--refresh:hover .vben-icon { transform: rotate(180deg); }
.tool-btn--settings .vben-icon { transition: transform 0.45s cubic-bezier(0.34, 1.56, 0.64, 1); }
.tool-btn--settings:hover .vben-icon { transform: rotate(90deg); }

/* 通知徽标 */
.tool-badge {
  position: absolute;
  top: 1px;
  right: -1px;
  z-index: 2;
  min-width: 15px;
  height: 15px;
  padding: 0 4px;
  border-radius: 8px;
  background: var(--el-color-danger, #e50914);
  color: #fff;
  font-size: 10px;
  line-height: 15px;
  text-align: center;
  box-shadow: 0 0 0 2px var(--nf-bg-card);
  animation: badge-pop 0.35s cubic-bezier(0.34, 1.56, 0.64, 1) both;
}
@keyframes badge-pop { from { transform: scale(0); } to { transform: scale(1); } }

/* 主题切换：hover 轻旋 + 切换时图标弹入（全局圆形揭示见 console-theme.css） */
.theme-toggle-icon { position: relative; z-index: 1; display: inline-flex; transition: transform 0.4s ease; }
.tool-btn--theme:hover .theme-toggle-icon:not(.is-switching) { transform: rotate(25deg); }
.tool-btn--theme.is-switching .theme-toggle-icon { animation: theme-icon-in 0.48s cubic-bezier(0.34, 1.56, 0.64, 1) both; }
@keyframes theme-icon-in {
  from { opacity: 0; transform: rotate(-120deg) scale(0.4); }
  60% { opacity: 1; transform: rotate(12deg) scale(1.18); }
  to { opacity: 1; transform: rotate(0) scale(1); }
}

/* ===== 用户菜单 ===== */
.user-menu { position: relative; margin-left: 4px; }
.user-trigger {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 3px 7px 3px 3px;
  border-radius: 20px;
  cursor: pointer;
  user-select: none;
  transition: background 0.22s ease;
}
.user-trigger:hover, .user-trigger.is-open { background: var(--nf-overlay); }
.user-trigger:focus-visible { outline: 2px solid var(--el-color-primary); outline-offset: 1px; }
.user-avatar {
  position: relative;
  width: 26px;
  height: 26px;
  flex: 0 0 26px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: linear-gradient(135deg, var(--el-color-primary), #ff6a3d);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  box-shadow: 0 0 0 0 color-mix(in srgb, var(--el-color-primary) 50%, transparent);
  transition: box-shadow 0.3s ease;
}
.user-trigger:hover .user-avatar { box-shadow: 0 0 0 3px color-mix(in srgb, var(--el-color-primary) 22%, transparent); }
.user-avatar img { width: 100%; height: 100%; object-fit: cover; }
.user-name { font-size: var(--nf-font-base); color: var(--nf-text-primary); max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.user-chevron { width: 12px; height: 12px; fill: none; stroke: var(--nf-text-muted); stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; transition: transform 0.25s ease; }
.user-trigger.is-open .user-chevron { transform: rotate(180deg); }

/* 用户下拉浮层 */
.user-dropdown {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 100;
  min-width: 168px;
  padding: 6px;
  border-radius: 12px;
  border: 1px solid var(--nf-line-soft);
  background: var(--nf-bg-elevated);
  box-shadow: 0 16px 40px -12px var(--nf-shadow);
}
.user-dropdown-head {
  padding: 8px 10px 10px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--nf-line-soft);
  font-size: var(--nf-font-xs);
  color: var(--nf-text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.user-dropdown-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 10px;
  border-radius: 8px;
  font-size: var(--nf-font-sm);
  color: var(--nf-text-primary);
  cursor: pointer;
  user-select: none;
  transition: background 0.2s ease, color 0.2s ease;
}
.user-dropdown-item:hover { background: var(--nf-overlay); color: var(--el-color-danger, #e50914); }
.user-dropdown-item .vben-icon { color: var(--nf-text-muted); }
.user-dropdown-item:hover .vben-icon { color: inherit; }
.user-menu-enter-active, .user-menu-leave-active { transition: opacity 0.18s ease, transform 0.18s ease; }
.user-menu-enter-from, .user-menu-leave-to { opacity: 0; transform: translateY(-6px) scale(0.96); }

@media (prefers-reduced-motion: reduce) {
  .tool-btn, .tool-btn::before, .tool-btn .vben-icon, .theme-toggle-icon,
  .user-avatar, .user-chevron, .user-dropdown-item { transition: none; animation: none; }
}
</style>
