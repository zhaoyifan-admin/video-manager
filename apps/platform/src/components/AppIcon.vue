<template>
  <VbenIcon v-if="vbenName" :name="vbenName" :size="size" :color="color" />
  <el-icon v-else-if="icon.kind === 'el'" :size="size" :color="color">
    <component :is="icon.value" />
  </el-icon>
  <svg
    v-else-if="icon.kind === 'svg'"
    class="app-icon-svg"
    :style="{ width: sizeValue, height: sizeValue, color }"
    aria-hidden="true"
  >
    <use :href="icon.value" />
  </svg>
  <i
    v-else-if="icon.kind === 'font'"
    class="app-icon-font"
    :class="icon.value"
    :style="{ fontSize: sizeValue, color }"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { resolveIcon } from '../utils/icons'
import VbenIcon from './VbenIcon.vue'
import { t } from '@/locales'

const props = withDefaults(defineProps<{
  name?: string | number | null
  size?: number | string
  color?: string
}>(), {
  name: '',
  size: 16,
})

const icon = computed(() => resolveIcon(props.name))
const sizeValue = computed(() => typeof props.size === 'number' ? `${props.size}px` : props.size)
const vbenIconNames = new Set([
  'bell', 'video', 'refresh', 'moon', 'sun', 'settings', 'chart', 'list',
  'right-to-bracket', 'triangle-exclamation', 'file-lines', 'clipboard-check',
  'tags', 'gauge', 'house', 'user', 'users',
])
const vbenName = computed(() => {
  const raw = String(props.name || '').trim()
  return vbenIconNames.has(raw) ? raw : ''
})
</script>

<style scoped>
.app-icon-font,
.app-icon-svg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  vertical-align: middle;
}
</style>
