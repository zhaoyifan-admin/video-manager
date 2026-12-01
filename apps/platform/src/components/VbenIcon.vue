<template>
  <svg
    class="vben-icon"
    :width="sizeValue"
    :height="sizeValue"
    viewBox="0 0 24 24"
    fill="none"
    :stroke="color || 'currentColor'"
    stroke-width="1.5"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <component
      :is="shape.tag"
      v-for="(shape, index) in shapes"
      :key="index"
      v-bind="shape.attrs"
    />
  </svg>
</template>

<script setup lang="ts">
import { computed } from 'vue'

type Shape = { tag: 'path' | 'circle' | 'rect' | 'line'; attrs: Record<string, string | number> }

const icons: Record<string, Shape[]> = {
  bell: [
    { tag: 'path', attrs: { d: 'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9' } },
    { tag: 'path', attrs: { d: 'M13.73 21a2 2 0 0 1-3.46 0' } },
  ],
  video: [
    { tag: 'path', attrs: { d: 'm22 8-6 4 6 4V8Z' } },
    { tag: 'rect', attrs: { x: 2, y: 6, width: 14, height: 12, rx: 2 } },
  ],
  refresh: [
    { tag: 'path', attrs: { d: 'M21 12a9 9 0 0 0-9-9 9 9 0 0 0-6.36 2.64L3 8' } },
    { tag: 'path', attrs: { d: 'M3 3v5h5' } },
    { tag: 'path', attrs: { d: 'M3 12a9 9 0 0 0 9 9 9 9 0 0 0 6.36-2.64L21 16' } },
    { tag: 'path', attrs: { d: 'M21 21v-5h-5' } },
  ],
  moon: [
    { tag: 'path', attrs: { d: 'M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z' } },
  ],
  sun: [
    { tag: 'circle', attrs: { cx: 12, cy: 12, r: 4 } },
    { tag: 'path', attrs: { d: 'M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41' } },
  ],
  settings: [
    { tag: 'path', attrs: { d: 'M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2Z' } },
    { tag: 'circle', attrs: { cx: 12, cy: 12, r: 3 } },
  ],
  language: [
    { tag: 'circle', attrs: { cx: 12, cy: 12, r: 9 } },
    { tag: 'path', attrs: { d: 'M3 12h18' } },
    { tag: 'path', attrs: { d: 'M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18' } },
  ],
  chart: [
    { tag: 'path', attrs: { d: 'M3 3v18h18' } },
    { tag: 'path', attrs: { d: 'M7 16l4-4 3 3 5-6' } },
  ],
  list: [
    { tag: 'path', attrs: { d: 'M8 6h13M8 12h13M8 18h13' } },
    { tag: 'path', attrs: { d: 'M3 6h.01M3 12h.01M3 18h.01' } },
  ],
  'right-to-bracket': [
    { tag: 'path', attrs: { d: 'M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4' } },
    { tag: 'path', attrs: { d: 'm16 17 5-5-5-5M21 12H9' } },
  ],
  'triangle-exclamation': [
    { tag: 'path', attrs: { d: 'm10.29 3.86-8.47 14.7A2 2 0 0 0 3.53 22h16.94a2 2 0 0 0 1.71-3.44L13.71 3.86a2 2 0 0 0-3.42 0Z' } },
    { tag: 'path', attrs: { d: 'M12 9v4M12 17h.01' } },
  ],
  'file-lines': [
    { tag: 'path', attrs: { d: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z' } },
    { tag: 'path', attrs: { d: 'M14 2v6h6M16 13H8M16 17H8M10 9H8' } },
  ],
  'clipboard-check': [
    { tag: 'path', attrs: { d: 'M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2' } },
    { tag: 'rect', attrs: { x: 8, y: 2, width: 8, height: 4, rx: 1 } },
    { tag: 'path', attrs: { d: 'm9 14 2 2 4-4' } },
  ],
  tags: [
    { tag: 'path', attrs: { d: 'M20.59 13.41 13.41 20.59a2 2 0 0 1-2.82 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82Z' } },
    { tag: 'circle', attrs: { cx: 7, cy: 7, r: 1.2 } },
  ],
  gauge: [
    { tag: 'path', attrs: { d: 'm12 14 4-4' } },
    { tag: 'path', attrs: { d: 'M3.34 19a10 10 0 1 1 17.32 0' } },
  ],
  house: [
    { tag: 'path', attrs: { d: 'm3 10 9-7 9 7v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z' } },
    { tag: 'path', attrs: { d: 'M9 22v-7h6v7' } },
  ],
  user: [
    { tag: 'path', attrs: { d: 'M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2' } },
    { tag: 'circle', attrs: { cx: 12, cy: 7, r: 4 } },
  ],
  users: [
    { tag: 'path', attrs: { d: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2' } },
    { tag: 'circle', attrs: { cx: 9, cy: 7, r: 4 } },
    { tag: 'path', attrs: { d: 'M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75' } },
  ],
  /* 标签页右键菜单：线性图标，与参考设计一致 */
  xmark: [
    { tag: 'path', attrs: { d: 'M18 6 6 18M6 6l12 12' } },
  ],
  pin: [
    { tag: 'path', attrs: { d: 'M12 17v5' } },
    { tag: 'path', attrs: { d: 'M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1v3.76Z' } },
  ],
  maximize: [
    { tag: 'path', attrs: { d: 'M8 3H5a2 2 0 0 0-2 2v3' } },
    { tag: 'path', attrs: { d: 'M16 3h3a2 2 0 0 1 2 2v3' } },
    { tag: 'path', attrs: { d: 'M21 16v3a2 2 0 0 1-2 2h-3' } },
    { tag: 'path', attrs: { d: 'M3 16v3a2 2 0 0 0 2 2h3' } },
  ],
  external: [
    { tag: 'path', attrs: { d: 'M15 3h6v6' } },
    { tag: 'path', attrs: { d: 'M10 14 21 3' } },
    { tag: 'path', attrs: { d: 'M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6' } },
  ],
  'close-left': [
    { tag: 'path', attrs: { d: 'M20 12H9' } },
    { tag: 'path', attrs: { d: 'm14 6-6 6 6 6' } },
    { tag: 'path', attrs: { d: 'M4 4v16' } },
  ],
  'close-right': [
    { tag: 'path', attrs: { d: 'M4 12h11' } },
    { tag: 'path', attrs: { d: 'm10 6 6 6-6 6' } },
    { tag: 'path', attrs: { d: 'M20 4v16' } },
  ],
  'close-others': [
    { tag: 'path', attrs: { d: 'm8 6-4 6 4 6' } },
    { tag: 'path', attrs: { d: 'm16 6 4 6-4 6' } },
    { tag: 'path', attrs: { d: 'M12 4v16' } },
  ],
  'close-all': [
    { tag: 'path', attrs: { d: 'm8 7-5 5 5 5' } },
    { tag: 'path', attrs: { d: 'm16 7 5 5-5 5' } },
    { tag: 'path', attrs: { d: 'M3 12h18' } },
  ],
  'arrow-right': [
    { tag: 'path', attrs: { d: 'M5 12h14' } },
    { tag: 'path', attrs: { d: 'm12 5 7 7-7 7' } },
  ],
  check: [
    { tag: 'path', attrs: { d: 'M20 6 9 17l-5-5' } },
  ],
}

const props = withDefaults(defineProps<{ name: string; size?: number | string; color?: string }>(), { size: 16 })
const sizeValue = computed(() => typeof props.size === 'number' ? `${props.size}px` : props.size)
const shapes = computed(() => icons[props.name] || icons.settings)
</script>

<style scoped>
.vben-icon { display: block; flex: 0 0 auto; }
</style>
