<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
const route = useRoute()
const title = computed(() => t((route.meta.title as string) || '智慧校园'))
</script>

<template>
  <section class="rounded-xl border border-[#26262b] bg-[#181818] p-8">
    <h2 class="text-lg font-medium">{{ title }}</h2>
    <p class="mt-3 text-sm text-[#757575]">{{ t('该业务模块正在接入中，请稍后再试') }}</p>
  </section>
</template>
