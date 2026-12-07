<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ArrowDown } from '@element-plus/icons-vue'
import PropertyLogo from '../components/PropertyLogo.vue'
import VbenIcon from '../components/VbenIcon.vue'
import SliderCaptcha from '../components/SliderCaptcha.vue'
import PointCaptcha from '../components/PointCaptcha.vue'
import { getAuthConfig, platformLogin } from '../api'
import { useAuthStore } from '../stores/auth'
import { useLocaleStore } from '../stores/locale'
import { useThemeStore } from '../stores/theme'

const { t } = useI18n()
const route = useRoute()
const auth = useAuthStore()
const locale = useLocaleStore()
const theme = useThemeStore()

const form = reactive({ username: '', password: '' })
const loading = ref(false)
const error = ref('')
const captchaEnabled = ref(false)
const captchaType = ref('blockPuzzle')
const captchaVisible = ref(false)
const captchaError = ref('')
type CaptchaInstance = InstanceType<typeof SliderCaptcha> | InstanceType<typeof PointCaptcha>
const captchaRef = ref<CaptchaInstance | null>(null)

const isLight = computed(() => theme.isLight)

/** 只接受物业子系统内部路径，避免 redirect 成为开放重定向。 */
const target = computed(() => {
  const raw = String(route.query.redirect || '')
  return raw.startsWith('/property/') && !raw.startsWith('//') ? raw : '/property/'
})

const goTarget = (): void => {
  window.location.assign(target.value)
}

const goMainLogin = (): void => {
  window.location.assign('/login')
}

const toggleTheme = (event: MouseEvent): void => {
  const x = event?.clientX || window.innerWidth - 36
  const y = event?.clientY || 24
  theme.toggleWithReveal(x, y)
}

const chooseLocale = (code: string): void => {
  locale.setLocale(code)
}

const doLogin = async (verification: string): Promise<void> => {
  loading.value = true
  error.value = ''
  captchaError.value = ''
  try {
    await platformLogin(form.username, form.password, verification || undefined)
    captchaVisible.value = false
    goTarget()
  } catch (err) {
    const msg = err instanceof Error ? err.message : t('登录失败')
    if (captchaVisible.value && msg.includes('验证码')) {
      // 验证码类失败（凭证一次性消费后失效等）：弹窗内换新图重试。
      // refresh() 会 emit('error') → onCaptchaFail 清空 captchaError，故先刷新再写文案。
      captchaRef.value?.refresh()
      captchaError.value = msg
    } else {
      // 业务类失败（用户名或密码错误、账号未分配角色等）：关闭弹窗回到登录表单展示。
      captchaVisible.value = false
      error.value = msg
    }
  } finally {
    loading.value = false
  }
}

const submit = (): void => {
  if (!form.username.trim()) {
    error.value = t('请输入用户名')
    return
  }
  if (!form.password) {
    error.value = t('请输入密码')
    return
  }
  error.value = ''
  if (captchaEnabled.value) {
    captchaVisible.value = true
    captchaError.value = ''
  } else {
    void doLogin('')
  }
}

const onCaptchaSuccess = (verification: string): void => {
  void doLogin(verification)
}

const onCaptchaFail = (): void => {
  captchaError.value = ''
}

onMounted(async () => {
  try {
    const cfg = await getAuthConfig('property')
    captchaEnabled.value = !!cfg.captchaEnabled
    captchaType.value = cfg.captchaType || 'blockPuzzle'
  } catch {
    captchaEnabled.value = false
  }
  // 已登录用户不该停在登录页，直接回跳目标路径。
  const user = await auth.ensureLoaded()
  if (user) goTarget()
})
</script>

<template>
  <div class="relative min-h-screen overflow-hidden bg-nf-page">
    <div class="pointer-events-none absolute -left-32 -top-24 h-96 w-96 rounded-full bg-emerald-600/10 blur-3xl" />
    <div class="pointer-events-none absolute -bottom-32 -right-24 h-[28rem] w-[28rem] rounded-full bg-sky-500/10 blur-3xl" />
    <div class="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-emerald-500/50 to-transparent" />

    <!-- 右上角工具：主题 + 语言，与主系统共享偏好 -->
    <div class="absolute right-4 top-4 z-20 flex items-center gap-2 sm:right-6 sm:top-6">
      <button
        type="button"
        class="grid h-9 w-9 place-items-center rounded-full border bg-nf-card/70 text-nf-muted shadow-sm backdrop-blur transition-colors hover:text-emerald-500"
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
          class="flex h-9 items-center gap-1.5 rounded-full border bg-nf-card/70 px-3 text-xs font-medium text-nf-muted shadow-sm backdrop-blur transition-colors hover:text-emerald-500"
          :class="isLight ? 'border-nf-border/70' : 'border-white/15'"
          :title="t('切换语言')"
          :aria-label="t('切换语言')"
        >
          <VbenIcon name="language" :size="16" />
          <span>{{ locale.currentLabel }}</span>
          <el-icon class="text-[10px]"><ArrowDown /></el-icon>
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

    <div class="relative z-10 mx-auto flex min-h-screen w-full max-w-5xl items-center justify-center px-5 py-10">
      <div
        class="grid w-full overflow-hidden rounded-2xl border bg-nf-card/80 shadow-2xl shadow-black/50 backdrop-blur-xl lg:grid-cols-2"
        :class="isLight ? 'border-nf-border/70' : 'border-white/10'"
      >
        <section class="relative hidden flex-col justify-between overflow-hidden p-12 lg:flex">
          <div class="pointer-events-none absolute inset-0 bg-gradient-to-br from-emerald-600/20 via-transparent to-transparent" />
          <PropertyLogo
            :mark-size="260"
            class="pointer-events-none absolute -bottom-20 -right-12 opacity-[0.06]"
          />
          <div class="relative flex items-center gap-3">
            <PropertyLogo :mark-size="48" class="drop-shadow-lg" />
            <div>
              <div class="text-lg font-semibold tracking-wide" :class="isLight ? 'text-nf-text' : 'text-white'">{{ t('物业管理系统') }}</div>
              <div class="mt-0.5 text-[10px] font-medium tracking-[0.28em]" :class="isLight ? 'text-nf-muted' : 'text-white/45'">PROPERTY OPERATIONS</div>
            </div>
          </div>
          <div class="relative mt-16">
            <h2 class="text-3xl font-semibold leading-snug" :class="isLight ? 'text-nf-text' : 'text-white'">{{ t('一次登录，管理整个社区') }}</h2>
            <p class="mt-4 max-w-md text-sm leading-6" :class="isLight ? 'text-nf-muted' : 'text-white/60'">
              {{ t('与主系统共享账号和会话，按权限访问物业业务模块') }}
            </p>
            <ul class="mt-8 space-y-3 text-sm" :class="isLight ? 'text-nf-text' : 'text-white/70'">
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('小区、楼栋、房屋档案统一管理') }}</li>
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('收费、报修、巡检业务闭环') }}</li>
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('租户切换无需重复登录') }}</li>
            </ul>
          </div>
          <div class="relative mt-12 text-xs" :class="isLight ? 'text-nf-muted' : 'text-white/40'">{{ t('统一认证入口 · 子系统独立体验') }}</div>
        </section>

        <section class="flex flex-col justify-center px-8 py-12 sm:px-12">
          <div class="mb-8 flex items-center gap-3 lg:hidden">
            <PropertyLogo :mark-size="40" />
            <span class="text-base font-medium text-nf-text">{{ t('物业管理系统') }}</span>
          </div>
          <div class="mb-7">
            <h1 class="text-2xl font-semibold text-nf-text">{{ t('欢迎回来') }}</h1>
            <p class="mt-2 text-sm text-nf-muted">{{ t('请输入账号信息以继续') }}</p>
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
            <el-button type="primary" size="large" class="w-full" :loading="loading && !captchaVisible" @click="submit">
              {{ t('登录') }}
            </el-button>
          </el-form>

          <div class="mt-8 border-t border-nf-line pt-5 text-center text-xs text-nf-muted">
            <button type="button" class="hover:text-emerald-500" @click="goMainLogin">
              {{ t('返回主系统登录') }}
            </button>
          </div>
        </section>
      </div>
    </div>

    <el-dialog
      v-model="captchaVisible"
      :title="t('安全验证')"
      width="min(90vw, 380px)"
      align-center
      :close-on-click-modal="false"
      :close-on-press-escape="!loading"
      :show-close="!loading"
      destroy-on-close
    >
      <div class="flex flex-col items-center">
        <SliderCaptcha
          v-if="captchaVisible && captchaType !== 'clickWord'"
          subsystem="property"
          ref="captchaRef"
          @success="onCaptchaSuccess"
          @error="onCaptchaFail"
        />
        <PointCaptcha
          v-else-if="captchaVisible"
          subsystem="property"
          ref="captchaRef"
          @success="onCaptchaSuccess"
          @error="onCaptchaFail"
        />
        <p v-if="captchaError" class="mb-0 mt-3 text-center text-xs" style="color: var(--nf-danger-text)">{{ captchaError }}</p>
      </div>
    </el-dialog>
  </div>
</template>
