<template>
  <div class="header-tools">
    <el-badge v-if="theme.widgetNotification" :value="notices.unread" :hidden="!notices.unread" :max="99">
      <el-button text title="通知中心" aria-label="通知中心" @click="openNotices">
        <VbenIcon name="bell" :size="16" />
      </el-button>
    </el-badge>
    <el-button text title="视频子系统" aria-label="视频子系统" @click="openVideo">
      <VbenIcon name="video" :size="16" />
    </el-button>
    <el-button v-if="theme.widgetRefresh" text title="刷新页面" @click="refresh">
      <VbenIcon name="refresh" :size="16" />
    </el-button>
    <el-button
      v-if="theme.widgetThemeToggle"
      text
      class="theme-toggle"
      :class="{ 'is-switching': switching }"
      :title="theme.isLight ? '深色模式' : '浅色模式'"
      @click="toggleTheme"
    >
      <span :key="theme.isLight ? 'light' : 'dark'" class="theme-toggle-icon">
        <VbenIcon :name="theme.isLight ? 'moon' : 'sun'" :size="16" />
      </span>
    </el-button>
    <el-button v-if="theme.widgetSettings" text title="偏好设置" @click="emit('openSettings')">
      <VbenIcon name="settings" :size="16" />
    </el-button>
    <el-dropdown @command="handleCommand">
      <span class="user-trigger" :title="user?.username || '未登录'">
        <el-avatar v-if="user?.avatar" :src="user.avatar" :size="26" />
        <el-avatar v-else :size="26">{{ user?.username?.slice(0, 1) || 'U' }}</el-avatar>
        <span class="user-name">{{ user?.username || '未登录' }}</span>
      </span>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="video">打开视频子系统</el-dropdown-item>
          <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { logout } from '../../api'
import VbenIcon from '../../components/VbenIcon.vue'
import { useAuthStore } from '../../stores/auth'
import { useNoticeStore } from '../../stores/notices'
import { useThemeStore } from '../../stores/theme'

const emit = defineEmits<{ openSettings: [] }>()
const router = useRouter()
const auth = useAuthStore()
const theme = useThemeStore()
const notices = useNoticeStore()
const user = computed(() => auth.user)

const openNotices = (): void => { void router.push('/console/notices') }
const openVideo = (): void => { window.location.assign('/video/') }
const refresh = (): void => { window.location.reload() }

// 切换动画：先清标记再下一帧置位，保证连续点击也能重播光环
const switching = ref(false)
let switchTimer: ReturnType<typeof setTimeout> | undefined
const toggleTheme = (): void => {
  theme.toggle()
  switching.value = false
  requestAnimationFrame(() => {
    switching.value = true
    clearTimeout(switchTimer)
    switchTimer = setTimeout(() => { switching.value = false }, 520)
  })
}
onBeforeUnmount(() => clearTimeout(switchTimer))

const handleCommand = async (command: string): Promise<void> => {
  if (command === 'video') {
    openVideo()
    return
  }
  if (command === 'logout') {
    await logout().catch(() => {})
    auth.resetAuth()
    notices.reset()
    router.push({ name: 'login' })
  }
}
</script>

<style scoped>
.header-tools { display: flex; align-items: center; gap: 2px; }
/* 顶部工具按钮与菜单图标统一为 16px 图标、28px 方形点击区 */
.header-tools .el-button.is-text {
  width: 28px;
  height: 28px;
  padding: 0;
  margin: 0;
  box-sizing: border-box;
}
.header-tools .el-button.is-text .vben-icon { display: block; }
.user-trigger { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
.user-name { font-size: var(--nf-font-base); color: var(--nf-text-primary); max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

/* 主题切换：图标翻转弹入 + 主色光环扩散 */
.theme-toggle { position: relative; }
.theme-toggle-icon { display: inline-flex; animation: theme-icon-in 0.45s cubic-bezier(0.34, 1.56, 0.64, 1) both; }
.theme-toggle::after {
  content: '';
  position: absolute;
  inset: 2px;
  border: 1px solid var(--el-color-primary);
  border-radius: 6px;
  opacity: 0;
  pointer-events: none;
}
.theme-toggle.is-switching::after { animation: theme-ring 0.5s ease-out both; }
@keyframes theme-icon-in {
  from { opacity: 0; transform: rotate(-135deg) scale(0.5); }
  60% { opacity: 1; transform: rotate(10deg) scale(1.15); }
  to { opacity: 1; transform: rotate(0) scale(1); }
}
@keyframes theme-ring {
  from { opacity: 0.9; transform: scale(1); }
  to { opacity: 0; transform: scale(1.9); }
}
@media (prefers-reduced-motion: reduce) {
  .theme-toggle-icon, .theme-toggle.is-switching::after { animation: none; }
}
</style>
