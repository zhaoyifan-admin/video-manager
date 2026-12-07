<template>
  <div class="select-none" :style="{ width: `${imgWidth}px` }">
    <!-- 点选底图：按 wordList 顺序点击文字 -->
    <div
      class="relative overflow-hidden rounded-lg border border-nf-line bg-nf-page"
      :style="{ width: `${imgWidth}px`, height: `${imgHeight}px` }"
    >
      <img
        v-if="backImg"
        ref="imgRef"
        :src="`data:image/png;base64,${backImg}`"
        alt="captcha"
        class="block h-full w-full cursor-crosshair select-none"
        draggable="false"
        @click="onImageClick"
      />
      <div v-else class="grid h-full w-full place-items-center text-xs text-nf-muted">
        {{ loading ? t('验证码加载中') : t('点击刷新验证码') }}
      </div>
      <!-- 用户点击序号标记 -->
      <div
        v-for="(point, index) in markers"
        :key="index"
        class="pointer-events-none absolute grid h-5 w-5 place-items-center rounded-full bg-emerald-600 text-[11px] font-medium text-white shadow"
        :style="{ left: `${point.left - 10}px`, top: `${point.top - 10}px` }"
      >
        {{ index + 1 }}
      </div>
      <!-- 结果提示 -->
      <Transition name="fade">
        <div
          v-if="tip"
          class="absolute inset-0 grid place-items-center text-sm font-medium text-white"
          :class="passed ? 'bg-emerald-600/80' : 'bg-red-600/80'"
        >
          {{ tip }}
        </div>
      </Transition>
      <!-- 刷新按钮 -->
      <button
        v-if="!passed && !busy"
        type="button"
        class="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full bg-black/40 text-white/90 transition hover:bg-black/60"
        :title="t('刷新验证码')"
        @click="refresh"
      >
        <VbenIcon name="refresh" :size="13" />
      </button>
    </div>

    <!-- 提示条：展示需要依次点击的文字 -->
    <div
      class="mt-2 flex h-10 items-center justify-center rounded-lg border px-3 text-center text-xs"
      :class="passed ? 'border-emerald-500 text-emerald-600' : failed ? 'border-red-500 text-red-500' : 'border-nf-line text-nf-muted'"
      :style="{ width: `${imgWidth}px` }"
    >
      {{ instruction }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { t } from '@/locales'
import { captchaCheck, captchaGet } from '@/api'
import { aesEncrypt } from '@/utils/aes'
import VbenIcon from './VbenIcon.vue'

// 所属子系统编码：题型由该系统配置决定，本组件只负责点选交互
const props = withDefaults(defineProps<{ subsystem?: string }>(), { subsystem: 'main' })

// 与 aj-captcha 点选题型一致：310x155 底图、按序点击 3 个字
const imgWidth = 310
const imgHeight = 155
const checkNum = 3

const emit = defineEmits<{
  success: [captchaVerification: string]
  error: []
}>()

const backImg = ref('')
const token = ref('')
const secretKey = ref('')
const words = ref<string[]>([])
const loading = ref(false)
const busy = ref(false)
const passed = ref(false)
const failed = ref(false)
const tip = ref('')
const markers = ref<{ left: number; top: number }[]>([])
const imgRef = ref<HTMLImageElement | null>(null)

const instruction = computed(() => (
  words.value.length
    ? `${t('请依次点击')}【${words.value.join('、')}】`
    : t('点击刷新验证码')
))

let tipTimer: ReturnType<typeof setTimeout> | undefined
let retryTimer: ReturnType<typeof setTimeout> | undefined

const showTip = (message: string, ok: boolean): void => {
  tip.value = message
  passed.value = ok
  failed.value = !ok
  clearTimeout(tipTimer)
  if (!ok) tipTimer = setTimeout(() => { tip.value = '' }, 1200)
}

const reset = (): void => {
  backImg.value = ''
  token.value = ''
  secretKey.value = ''
  words.value = []
  markers.value = []
  passed.value = false
  failed.value = false
  busy.value = false
  tip.value = ''
}

const load = async (): Promise<void> => {
  loading.value = true
  reset()
  try {
    const res = await captchaGet(props.subsystem)
    if (res.repCode === '0000' && res.repData) {
      backImg.value = res.repData.originalImageBase64
      token.value = res.repData.token
      secretKey.value = res.repData.secretKey
      words.value = res.repData.wordList || []
    } else {
      showTip(res.repMsg || t('验证码加载失败'), false)
    }
  } catch {
    showTip(t('验证码加载失败'), false)
  } finally {
    loading.value = false
  }
}

const refresh = (): void => {
  clearTimeout(retryTimer)
  clearTimeout(tipTimer)
  // load() 内的 reset() 会清空 tip/passed/failed，先提前清一次，
  // 保证 emit('error') 到 load() 之间不会闪现上次的成功态。
  tip.value = ''
  passed.value = false
  failed.value = false
  emit('error')
  void load()
}

const onImageClick = (event: MouseEvent): void => {
  if (passed.value || busy.value || !backImg.value || !imgRef.value) return
  const rect = imgRef.value.getBoundingClientRect()
  const left = event.clientX - rect.left
  const top = event.clientY - rect.top
  if (left < 0 || top < 0 || left > rect.width || top > rect.height) return

  markers.value.push({ left, top })
  if (markers.value.length < checkNum) return

  busy.value = true
  // 与 aj-captcha pointTransfrom 一致：换算到 310x155 逻辑坐标
  const logical = markers.value.map((point) => ({
    x: Math.round(imgWidth * point.left / rect.width),
    y: Math.round(imgHeight * point.top / rect.height),
  }))
  const pointJson = secretKey.value
    ? aesEncrypt(JSON.stringify(logical), secretKey.value)
    : JSON.stringify(logical)
  void verify(pointJson)
}

const verify = async (pointJson: string): Promise<void> => {
  // 留一点时间让用户看到第 3 个点击标记，再提交校验
  await new Promise(resolve => setTimeout(resolve, 400))
  try {
    const res = await captchaCheck(token.value, pointJson, props.subsystem)
    if (res.repCode === '0000' && res.repData?.captchaVerification) {
      showTip(t('验证成功'), true)
      emit('success', res.repData.captchaVerification)
    } else {
      showTip(res.repMsg || t('验证失败'), false)
      busy.value = false
      retryTimer = setTimeout(() => { void refresh() }, 700)
    }
  } catch {
    showTip(t('验证失败'), false)
    busy.value = false
    retryTimer = setTimeout(() => { void refresh() }, 700)
  }
}

onBeforeUnmount(() => {
  clearTimeout(tipTimer)
  clearTimeout(retryTimer)
})
void load()

defineExpose({ refresh })
</script>
