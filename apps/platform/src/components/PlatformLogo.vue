<template>
  <svg
    class="block shrink-0"
    :width="size"
    :height="size"
    viewBox="0 0 120 120"
    role="img"
    aria-label="平台 Logo"
  >
    <!-- 按 tvue 官方 logo-icon.svg 还原：三块圆角方块 + 旋转的 Vue 绿块 -->
    <rect x="24" y="22" width="36" height="36" rx="9" fill="#409eff" />
    <rect x="60" y="22" width="36" height="36" rx="9" fill="#409eff" />
    <rect x="42" y="58" width="36" height="36" rx="9" fill="#79bbff" />
    <rect x="82" y="72" width="26" height="26" rx="8" fill="#42b883" transform="rotate(14 95 85)" />
  </svg>
</template>

<script setup lang="ts">
withDefaults(defineProps<{ size?: number | string }>(), { size: 24 })
</script>
