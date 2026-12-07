<template>
  <div class="select-none" :style="{ width: `${imgWidth}px` }">
    <!-- 拼图底图 -->
    <div
      class="relative overflow-hidden rounded-lg border border-nf-line bg-nf-page"
      :style="{ width: `${imgWidth}px`, height: `${imgHeight}px` }"
    >
      <img
        v-if="backImg"
        :src="`data:image/png;base64,${backImg}`"
        alt="captcha"
        class="block h-full w-full select-none"
        draggable="false"
      />
      <div v-else class="grid h-full w-full place-items-center text-xs text-nf-muted">
        {{ loading ? t('验证码加载中') : t('点击刷新验证码') }}
      </div>
      <!-- 滑块缺口：跟随滑条水平移动，叠在底图之上 -->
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
        v-if="!passed"
        type="button"
        class="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full bg-black/40 text-white/90 transition hover:bg-black/60"
        :title="t('刷新验证码')"
        @click="refresh"
      >
        <VbenIcon name="refresh" :size="13" />
      </button>
    </div>

    <!-- 滑条 -->
    <div
      ref="barRef"
      class="relative mt-2 select-none overflow-hidden rounded-lg border border-nf-line bg-nf-page"
      :class="passed ? 'border-emerald-500' : dragging ? 'border-nf-red' : ''"
      :style="{ width: `${imgWidth}px`, height: `${barHeight}px` }"
    >
      <div
        class="absolute inset-y-0 left-0"
        :class="passed ? 'bg-emerald-500/15' : ''"
        :style="{ width: `${barFill}px` }"
      />
      <span
        v-if="!dragging && !passed"
        class="pointer-events-none absolute inset-0 flex items-center justify-center pl-12 pr-3 text-xs text-nf-muted"
      >
        {{ t('将左侧拼图拖到图片中的缺口位置') }}
      </span>
      <!-- 滑块手柄 -->
      <div
        class="absolute top-0 grid cursor-grab place-items-center rounded-lg shadow"
        :class="passed ? 'bg-emerald-500 text-white' : 'bg-nf-card text-nf-muted hover:text-nf-red'"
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
        <VbenIcon :name="passed ? 'check' : 'arrow-right'" :size="16" />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { t } from '@/locales'
import { captchaCheck, captchaGet } from '@/api'
import { aesEncrypt } from '@/utils/aes'
import VbenIcon from './VbenIcon.vue'

// 所属子系统编码：题型由该系统配置决定，本组件只负责滑块交互
const props = withDefaults(defineProps<{ subsystem?: string }>(), { subsystem: 'main' })

// 底图 310×155、滑块 47×155、滑条高 40（与后端模板一致）
const imgWidth = 310
const imgHeight = 155
const blockWidth = 47
const barHeight = 40
// 后端缺口在 y=5 处生成；拼图块必须同步下移 5px，否则拼接时上下错位
const blockY = 5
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
const barRef = ref<HTMLElement | null>(null)

const blockLeft = computed(() => dragX.value)
const handleLeft = computed(() => dragX.value)
const barFill = computed(() => dragX.value + barHeight)

let startX = 0
let tipTimer: ReturnType<typeof setTimeout> | undefined

const showTip = (message: string, ok: boolean): void => {
  tip.value = message
  passed.value = ok
  clearTimeout(tipTimer)
  if (!ok) {
    tipTimer = setTimeout(() => { tip.value = '' }, 1200)
  }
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
  const next = event.clientX - startX
  dragX.value = Math.max(0, Math.min(maxDrag, next))
}

const onPointerUp = (): void => {
  if (!dragging.value) return
  dragging.value = false
  // 位移换算与 aj-captcha 前端一致：相对 310 基准宽度
  const distance = Math.round(dragX.value)
  const payload = JSON.stringify({ x: distance, y: 5 })
  const pointJson = secretKey.value ? aesEncrypt(payload, secretKey.value) : payload
  void verify(distance, pointJson)
}

const verify = async (distance: number, pointJson: string): Promise<void> => {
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
