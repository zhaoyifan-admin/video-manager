<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import PropertyLogo from '../components/PropertyLogo.vue'
import SliderCaptcha from '../components/SliderCaptcha.vue'
import PointCaptcha from '../components/PointCaptcha.vue'
import { getAuthConfig, platformLogin } from '../api'
import { useAuthStore } from '../stores/auth'

const { t } = useI18n()
const route = useRoute()
const auth = useAuthStore()

const form = reactive({ username: '', password: '' })
const loading = ref(false)
const error = ref('')
const captchaEnabled = ref(false)
const captchaType = ref('blockPuzzle')
const captchaVisible = ref(false)
const captchaError = ref('')
type CaptchaInstance = InstanceType<typeof SliderCaptcha> | InstanceType<typeof PointCaptcha>
const captchaRef = ref<CaptchaInstance | null>(null)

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
    if (captchaVisible.value) {
      captchaError.value = msg
      captchaRef.value?.refresh()
    } else {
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
  <div class="relative min-h-screen overflow-hidden bg-[#0b0b0d] text-[#f5f5f5]">
    <div class="pointer-events-none absolute -left-32 -top-24 h-96 w-96 rounded-full bg-emerald-600/10 blur-3xl" />
    <div class="pointer-events-none absolute -bottom-32 -right-24 h-[28rem] w-[28rem] rounded-full bg-sky-500/10 blur-3xl" />

    <div class="relative z-10 mx-auto flex min-h-screen w-full max-w-5xl items-center justify-center px-5 py-10">
      <div class="grid w-full overflow-hidden rounded-2xl border border-[#26262b] bg-[#121215]/85 shadow-2xl shadow-black/50 backdrop-blur-xl lg:grid-cols-2">
        <section class="relative hidden flex-col justify-between overflow-hidden p-12 lg:flex">
          <div class="pointer-events-none absolute inset-0 bg-gradient-to-br from-emerald-600/20 via-transparent to-transparent" />
          <div class="relative flex items-center gap-3">
            <PropertyLogo :mark-size="48" />
            <div>
              <div class="text-lg font-semibold tracking-wide">{{ t('物业管理系统') }}</div>
              <div class="mt-0.5 text-[10px] font-medium tracking-[0.28em] text-[#757575]">PROPERTY OPERATIONS</div>
            </div>
          </div>
          <div class="relative mt-16">
            <h2 class="text-3xl font-semibold leading-snug">{{ t('一次登录，管理整个社区') }}</h2>
            <p class="mt-4 max-w-md text-sm leading-6 text-[#8e8e94]">
              {{ t('与主系统共享账号和会话，按权限访问物业业务模块') }}
            </p>
            <ul class="mt-8 space-y-3 text-sm text-[#b3b3b3]">
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('小区、楼栋、房屋档案统一管理') }}</li>
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('收费、报修、巡检业务闭环') }}</li>
              <li class="flex items-center gap-3"><span class="h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />{{ t('租户切换无需重复登录') }}</li>
            </ul>
          </div>
          <div class="relative mt-12 text-xs text-[#757575]">{{ t('统一认证入口 · 子系统独立体验') }}</div>
        </section>

        <section class="flex flex-col justify-center px-8 py-12 sm:px-12">
          <div class="mb-8 flex items-center gap-3 lg:hidden">
            <PropertyLogo :mark-size="40" />
            <span class="text-base font-medium">{{ t('物业管理系统') }}</span>
          </div>
          <div class="mb-7">
            <h1 class="text-2xl font-semibold">{{ t('欢迎回来') }}</h1>
            <p class="mt-2 text-sm text-[#8e8e94]">{{ t('请输入账号信息以继续') }}</p>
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
            <p v-if="error" class="mb-3 text-xs text-red-400">{{ error }}</p>
            <el-button type="primary" size="large" class="w-full" :loading="loading && !captchaVisible" @click="submit">
              {{ t('登录') }}
            </el-button>
          </el-form>

          <div class="mt-8 border-t border-[#26262b] pt-5 text-center text-xs text-[#757575]">
            <button type="button" class="hover:text-emerald-400" @click="goMainLogin">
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
        <p v-if="captchaError" class="mb-0 mt-3 text-center text-xs text-red-400">{{ captchaError }}</p>
      </div>
    </el-dialog>
  </div>
</template>
