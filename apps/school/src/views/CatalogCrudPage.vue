<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useCatalogCrud } from '../composables/useCatalogCrud'

const route = useRoute()
const { t } = useI18n()
const resource = computed(() => {
  const fromRoute = route.meta.resource as string | undefined
  return fromRoute || 'exams'
})
const {
  data, search, page, option, permission,
  onLoad, onSearchChange, onSearchReset, onSave, onUpdate, onDelete,
} = useCatalogCrud(resource.value)
</script>

<template>
  <section class="space-y-3">
    <div>
      <h2 class="text-lg font-medium">{{ t((route.meta.title as string) || '台账管理') }}</h2>
      <p class="mt-1 text-xs text-[var(--el-text-color-secondary)]">{{ t('数据按当前学校自动隔离') }}</p>
    </div>
    <tvue-crud
      :permission="permission"
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    />
  </section>
</template>
