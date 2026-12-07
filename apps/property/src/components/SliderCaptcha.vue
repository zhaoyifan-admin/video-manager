<template>
  <div class="select-none" :style="{ width: `${imgWidth}px` }">
    <div
      class="relative overflow-hidden rounded-lg border border-[#333338] bg-[#121215]"
      :style="{ width: `${imgWidth}px`, height: `${imgHeight}px` }"
    >
      <img
        v-if="backImg"
        :src="`data:image/png;base64,${backImg}`"
        alt="captcha"
        class="block h-full w-full select-none"
        draggable="false"
      />
      <div v-else class="grid h-full w-full place-items-center text-xs text-[#8e8e94]">
        {{ loading ? t('验证码加载中') : t('点击刷新验证码') }}
      </div>
      <div
        v-if="blockImg && backImg"
        class="pointer-events-none absolute top-1"
        :style="{
          left: `${blockLeft}px`,
          width: `${blockWidth}px`,
          height: `${imgHeight}px`,
          backgroundImage: `url(data:image/png;base64,${blockImg})`,
          backgroundSize: '100%',
          backgroundRepeat: 'no-repeat',
        }"
      />
      <Transition name="fade">
        <div
          v-if="tip"
          class="absolute inset-0 grid place-items-center text-sm font-medium text-white"
          :class="passed ? 'bg-emerald-600/80' : 'bg-red-600/80'"
        >
          {{ tip }}
        </div>
      </Transition>
      <button
        v-if="!passed"
        type="button"
        class="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full bg-black/40 text-white/90 transition hover:bg-black/60"
        :title="t('刷新验证码')"
        @click="refresh"
      >
        <el-icon><Refresh /></el-icon>
      </button>
    </div>

    <div
      class="relative mt-2 select-none overflow-hidden rounded-lg border border-[#333338] bg-[#121215]"
      :class="passed ? 'border-emerald-500' : dragging ? 'border-red-500' : ''"
      :style="{ width: `${imgWidth}px`, height: `${barHeight}px` }"
    >
      <div
        class="absolute inset-y-0 left-0"
        :class="passed ? 'bg-emerald-500/15' : ''"
        :style="{ width: `${barFill}px` }"
      />
      <span
        v-if="!dragging && !passed"
        class="pointer-events-none absolute inset-0 flex items-center justify-center pl-12 pr-3 text-xs text-[#8e8e94]"
      >
        {{ t('将左侧拼图拖到图片中的缺口位置') }}
      </span>
      <div
        class="absolute top-0 grid cursor-grab place-items-center rounded-lg shadow"
        :class="passed ? 'bg-emerald-600 text-white' : 'bg-[#26262b] text-[#b3b3b3] hover:text-white'"
        :style="{
          left: `${handleLeft}px`,
          width: `${barHeight}px`,
          height: `${barHeight}px`,
          transition: animating ? 'left .3s, width .3s' : 'none',
          touchAction: 'none',
        }"
        @pointerdown="onPointerDown"
        @pointermove="onPointerMove"
        @pointerup="onPointerUp"
        @pointercancel="onPointerUp"
      >
        <el-icon :size="16"><component :is="passed ? Check : ArrowRight" /></el-icon>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowRight, Check, Refresh } from '@element-plus/icons-vue'
import { captchaCheck, captchaGet } from '../api'
import { aesEncrypt } from '../utils/aes'

const { t } = useI18n()

// 所属子系统编码：题型由该系统配置决定，本组件只负责滑块交互
const props = withDefaults(defineProps<{ subsystem?: string }>(), { subsystem: 'property' })

const imgWidth = 310
const imgHeight = 155
const blockWidth = 47
const barHeight = 40
const maxDrag = imgWidth - blockWidth - 2

const emit = defineEmits<{
  success: [captchaVerification: string]
  error: []
}>()

const backImg = ref('')
const blockImg = ref('')
const token = ref('')
const secretKey = ref('')
const loading = ref(false)
const dragging = ref(false)
const passed = ref(false)
const animating = ref(false)
const tip = ref('')
const dragX = ref(0)

const blockLeft = computed(() => dragX.value)
const handleLeft = computed(() => dragX.value)
const barFill = computed(() => dragX.value + barHeight)

let startX = 0
let tipTimer: ReturnType<typeof setTimeout> | undefined

const showTip = (message: string, ok: boolean): void => {
  tip.value = message
  passed.value = ok
  clearTimeout(tipTimer)
  if (!ok) tipTimer = setTimeout(() => { tip.value = '' }, 1200)
}

const load = async (): Promise<void> => {
  loading.value = true
  backImg.value = ''
  blockImg.value = ''
  token.value = ''
  secretKey.value = ''
  try {
    const res = await captchaGet(props.subsystem)
    if (res.repCode === '0000' && res.repData) {
      backImg.value = res.repData.originalImageBase64
      blockImg.value = res.repData.jigsawImageBase64 || ''
      token.value = res.repData.token
      secretKey.value = res.repData.secretKey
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
  clearTimeout(tipTimer)
  // 换新图必须清空上次结果：否则 passed=false（红底）会保留「验证成功」文案，误导用户。
  tip.value = ''
  passed.value = false
  dragX.value = 0
  animating.value = false
  dragging.value = false
  emit('error')
  void load()
}

const onPointerDown = (event: PointerEvent): void => {
  if (passed.value || !backImg.value) return
  dragging.value = true
  animating.value = false
  startX = event.clientX - dragX.value
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}

const onPointerMove = (event: PointerEvent): void => {
  if (!dragging.value) return
  dragX.value = Math.max(0, Math.min(maxDrag, event.clientX - startX))
}

const onPointerUp = (): void => {
  if (!dragging.value) return
  dragging.value = false
  const payload = JSON.stringify({ x: Math.round(dragX.value), y: 5 })
  const pointJson = secretKey.value ? aesEncrypt(payload, secretKey.value) : payload
  void verify(pointJson)
}

const verify = async (pointJson: string): Promise<void> => {
  try {
    const res = await captchaCheck(token.value, pointJson, props.subsystem)
    if (res.repCode === '0000' && res.repData?.captchaVerification) {
      passed.value = true
      showTip(t('验证成功'), true)
      emit('success', res.repData.captchaVerification)
    } else {
      showTip(res.repMsg || t('验证失败'), false)
      animating.value = true
      dragX.value = 0
      await new Promise(resolve => setTimeout(resolve, 300))
      animating.value = false
      void load()
    }
  } catch {
    showTip(t('验证失败'), false)
    void load()
  }
}

onBeforeUnmount(() => clearTimeout(tipTimer))
void load()

defineExpose({ refresh })
</script>
