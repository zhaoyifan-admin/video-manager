<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const route = useRoute()
const title = computed(() => t((route.meta.title as string) || '物业管理'))
</script>

<template>
  <section class="rounded-xl border border-[#26262b] bg-[#181818] p-8">
    <h2 class="text-lg font-medium">{{ title }}</h2>
    <p class="mt-3 text-sm text-[#757575]">{{ t('物业子系统接入完成，业务模块将在后续阶段开放') }}</p>
  </section>
</template>
