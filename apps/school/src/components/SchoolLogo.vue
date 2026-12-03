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
    aria-label="校务平台标识"
    xmlns="http://www.w3.org/2000/svg"
    class="shrink-0"
  >
    <circle cx="20" cy="20" r="18" fill="#0284c7" fill-opacity="0.12" stroke="#0284c7" stroke-width="1.5" />
    <path d="M8 14.5 20 9l12 5.5-12 5.5-12-5.5Z" fill="#38bdf8" />
    <path d="M12.5 18v8.5c2.2 1.6 4.8 2.4 7.5 2.4s5.3-.8 7.5-2.4V18" stroke="#7dd3fc" stroke-width="2" stroke-linecap="round" />
    <path d="M32 14.5v9.8" stroke="#38bdf8" stroke-width="2" stroke-linecap="round" />
    <circle cx="32" cy="26" r="1.6" fill="#7dd3fc" />
  </svg>
</template>
