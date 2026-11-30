<template>
  <div class="relative min-h-screen overflow-hidden bg-nf-page">
    <!-- 影院感背景：深浅主题各一张抽象光轨图，遮罩随主题切换 -->
    <div class="absolute inset-0 bg-cover bg-center" :style="{ backgroundImage: `url('${bgImage}')` }" />
    <div
      class="absolute inset-0"
      :class="isLight ? 'bg-gradient-to-r from-white/75 via-white/40 to-white/15' : 'bg-gradient-to-r from-black/75 via-black/35 to-black/15'"
    />
    <div
      class="absolute inset-0"
      :class="isLight ? 'bg-gradient-to-t from-white/40 via-transparent to-transparent' : 'bg-gradient-to-t from-black/45 via-transparent to-transparent'"
    />
    <!-- 氛围层：柔和光斑 + 顶部主色细线，让整页背景不止一层底图 -->
    <div class="pointer-events-none absolute -left-24 top-[-8%] h-80 w-80 rounded-full bg-nf-red/15 blur-3xl" />
    <div class="pointer-events-none absolute -right-24 bottom-[-12%] h-96 w-96 rounded-full bg-sky-500/10 blur-3xl" />
    <div class="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-nf-red/50 to-transparent" />

    <!-- 右上角工具：主题切换 + 语言切换（与主系统偏好共享，登录后沿用） -->
    <div class="absolute right-4 top-4 z-20 flex items-center gap-2 sm:right-6 sm:top-6">
      <button
        type="button"
        class="grid h-9 w-9 place-items-center rounded-full border bg-nf-card/70 text-nf-muted shadow-sm backdrop-blur transition-colors hover:text-nf-red"
        :class="isLight ? 'border-nf-border/70' : 'border-white/15'"
        :title="t(theme.isLight ? '深色模式' : '浅色模式')"
        :aria-label="t(theme.isLight ? '深色模式' : '浅色模式')"
        @click="toggleTheme"
      >
        <VbenIcon :name="theme.isLight ? 'moon' : 'sun'" :size="17" />
      </button>
      <el-dropdown trigger="click" @command="chooseLocale">
        <button
          type="button"
          class="flex h-9 items-center gap-1.5 rounded-full border bg-nf-card/70 px-3 text-xs font-medium text-nf-muted shadow-sm backdrop-blur transition-colors hover:text-nf-red"
          :class="isLight ? 'border-nf-border/70' : 'border-white/15'"
          :title="t('切换语言')"
          :aria-label="t('切换语言')"
        >
          <VbenIcon name="language" :size="16" />
          <span>{{ locale.currentLabel }}</span>
          <el-icon class="text-[10px]"><arrow-down /></el-icon>
        </button>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item
              v-for="item in locale.options"
              :key="item.code"
              :command="item.code"
              :disabled="locale.locale === item.code"
            >
              <span
                class="inline-flex h-5 min-w-5 items-center justify-center rounded px-1 text-[10px] font-bold"
                style="background: var(--nf-overlay); color: var(--el-color-primary)"
              >{{ item.short }}</span>
              <span class="ml-2">{{ item.label }}</span>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <div class="relative z-10 mx-auto flex min-h-screen w-full max-w-[1440px] items-center justify-center px-5 py-10 sm:px-8 lg:px-12">
      <div
        class="grid w-full max-w-6xl overflow-hidden rounded-2xl border bg-nf-card/80 shadow-2xl shadow-black/50 backdrop-blur-xl lg:grid-cols-[1.05fr_0.95fr]"
        :class="isLight ? 'border-nf-border/70' : 'border-white/10'"
      >
        <!-- 左侧品牌展示区 -->
        <section class="relative hidden flex-col justify-between overflow-hidden p-12 lg:flex">
          <div class="pointer-events-none absolute inset-0 bg-gradient-to-br from-nf-red/20 via-transparent to-transparent" />
          <PlatformLogo
            :size="260"
            class="pointer-events-none absolute -bottom-20 -right-12 opacity-[0.06]"
          />

          <div class="relative flex items-center gap-3">
            <PlatformLogo :size="56" class="drop-shadow-lg" />
            <div>
              <div class="text-lg font-semibold tracking-wide" :class="isLight ? 'text-nf-text' : 'text-white'">{{ t("中型管理系统") }}</div>
              <div class="mt-0.5 text-[10px] font-medium tracking-[0.28em]" :class="isLight ? 'text-nf-muted' : 'text-white/45'">MEDIA OPERATIONS</div>
            </div>
          </div>

          <div class="relative mt-16">
            <h2 class="text-3xl font-semibold leading-snug" :class="isLight ? 'text-nf-text' : 'text-white'">{{ t("统一入口，掌控全局") }}</h2>
            <p class="mt-4 max-w-md text-sm leading-6" :class="isLight ? 'text-nf-muted' : 'text-white/60'">
              {{ t("一次登录，按权限访问控制台与视频子系统") }}
            </p>
            <ul class="mt-8 space-y-3 text-sm" :class="isLight ? 'text-nf-text' : 'text-white/70'">
              <li class="flex items-center gap-3">
                <span class="h-1.5 w-1.5 shrink-0 rounded-full bg-nf-red" />
                {{ t("权限、组织、字典统一管理") }}
              </li>
              <li class="flex items-center gap-3">
                <span class="h-1.5 w-1.5 shrink-0 rounded-full bg-nf-red" />
                {{ t("视频审核与运营集中处理") }}
              </li>
              <li class="flex items-center gap-3">
                <span class="h-1.5 w-1.5 shrink-0 rounded-full bg-nf-red" />
                {{ t("审计日志与数据范围可追溯") }}
              </li>
            </ul>
          </div>

          <div class="relative mt-12 text-xs" :class="isLight ? 'text-nf-muted' : 'text-white/40'">{{ t("统一登录入口 · 子系统按权限访问") }}</div>
        </section>

        <!-- 右侧登录表单 -->
        <section class="flex flex-col justify-center px-7 py-10 sm:px-12 lg:px-14">
          <div class="mb-8 flex items-center gap-3 lg:hidden">
            <PlatformLogo :size="48" class="drop-shadow-md" />
            <span class="text-base font-medium text-nf-text">{{ t("中型管理系统") }}</span>
          </div>

          <div class="mb-7">
            <h1 class="text-2xl font-semibold text-nf-text">{{ t("欢迎回来") }}</h1>
            <p class="mt-2 text-sm text-nf-muted">{{ t("请输入账号信息以继续") }}</p>
          </div>

          <el-form label-position="top" @submit.prevent="submit">
            <el-form-item :label="t('用户名')">
              <el-input
                v-model="form.username"
                size="large"
                autocomplete="username"
                :placeholder="t('请输入用户名')"
                @keyup.enter="submit"
              />
            </el-form-item>
            <el-form-item :label="t('密码')">
              <el-input
                v-model="form.password"
                size="large"
                type="password"
                autocomplete="current-password"
                :placeholder="t('请输入密码')"
                show-password
                @keyup.enter="submit"
              />
            </el-form-item>
            <p v-if="error" class="mb-3 text-xs" style="color: var(--nf-danger-text)">{{ error }}</p>
            <el-button type="primary" size="large" class="w-full" :loading="submitting" @click="submit">
              {{ t("登录") }}
            </el-button>
          </el-form>

          <div class="mt-8 border-t border-nf-line pt-5 text-center text-xs text-nf-muted">
            {{ t("视频子系统入口：/video/") }}
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { login } from './api'
import { useAuthStore } from './stores/auth'
import { useThemeStore } from './stores/theme'
import { useLocaleStore } from './stores/locale'
import PlatformLogo from './components/PlatformLogo.vue'
import VbenIcon from './components/VbenIcon.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const theme = useThemeStore()
const locale = useLocaleStore()

// 主题切换：带圆形揭示动画，偏好与登录后主系统共享
const toggleTheme = (event: MouseEvent): void => {
  theme.toggleWithReveal(event.clientX, event.clientY)
}

// 语言切换：登录页无 tvue 表格，无需整页重载，避免丢失已输入内容
const chooseLocale = (code: string): void => {
  locale.setLocale(code, false)
}

// 预览用：/login?theme=light 或 ?theme=dark 只临时切换当前会话，不写入用户偏好。
const previewTheme = String(route.query.theme || '')
if (previewTheme === 'light' || previewTheme === 'dark') {
  theme.$patch({ theme: previewTheme })
  theme.syncDom()
}

const isLight = computed(() => theme.effectiveTheme === 'light')
const bgImage = computed(() => (isLight.value ? '/login-bg-light.svg' : '/login-bg.svg'))

const form = reactive({ username: '', password: '' })
const submitting = ref(false)
const error = ref('')

const submit = async () => {
  if (!form.username || !form.password) {
    error.value = t("请输入用户名与密码")
    return
  }
  submitting.value = true
  error.value = ''
  try {
    const user = await login(form.username, form.password)
    auth.setUser(user)
    router.push(String(route.query.redirect || '/console'))
  } catch (err) {
    error.value = err.message || t("登录失败")
  } finally {
    submitting.value = false
  }
}
</script>
