<script setup lang="ts">
const props = withDefaults(defineProps<{ markSize?: number }>(), { markSize: 40 })
</script>

<template>
  <svg
    :width="props.markSize"
    :height="props.markSize"
    viewBox="0 0 40 40"
    fill="none"
    role="img"
    aria-label="物业管理系统标识"
    xmlns="http://www.w3.org/2000/svg"
    class="shrink-0"
  >
    <circle cx="20" cy="20" r="18" fill="#059669" fill-opacity="0.12" stroke="#059669" stroke-width="1.5" />
    <rect x="9" y="9" width="10" height="10" rx="1.5" fill="#34d399" />
    <rect x="21" y="9" width="10" height="10" rx="1.5" fill="#10b981" />
    <rect x="9" y="21" width="10" height="10" rx="1.5" fill="#10b981" />
    <rect x="21" y="21" width="10" height="10" rx="1.5" fill="#059669" />
  </svg>
</template>
