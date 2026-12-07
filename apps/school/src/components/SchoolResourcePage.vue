<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useSchoolCrud } from '@/composables/useSchoolCrud'
import type { ResourceMeta } from '@/api'

const props = defineProps<{
  /** 资源表名，对应后端 /meta/resources 的 name 字段 */
  resource: string
}>()

/** 插槽作用域：业务定制页可拿到列表重载方法与资源元数据。 */
defineSlots<{
  actions?: (props: {
    reload: (page?: unknown, params?: Record<string, unknown>, done?: () => void) => void
    meta: ResourceMeta | null
  }) => void
  extra?: (props: {
    reload: (page?: unknown, params?: Record<string, unknown>, done?: () => void) => void
    meta: ResourceMeta | null
  }) => void
}>()

const route = useRoute()
const { t } = useI18n()

const crud = useSchoolCrud(props.resource)

const title = computed(() => (route.meta.title as string) || crud.meta.value?.label || '')

/** 对外暴露列表重载能力，供业务定制页在写操作后刷新数据。 */
defineExpose({ reload: crud.reload })
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ title }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">
          {{ crud.meta.value?.label || '' }}
          <span v-if="crud.meta.value" class="ml-2 opacity-60">{{ crud.meta.value.domain }}</span>
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2">
        <!-- 业务定制页在此追加专属动作 -->
        <slot name="actions" :reload="crud.onLoad" :meta="crud.meta.value" />
        <el-input
          v-model="crud.keyword.value"
          class="w-56"
          clearable
          :placeholder="t('按关键字搜索')"
          @keyup.enter="crud.onKeywordSearch()"
          @clear="crud.onKeywordSearch()"
        />
        <el-button :loading="crud.loading.value" @click="crud.onKeywordSearch()">
          {{ t('搜索') }}
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="crud.errorMessage.value"
      class="!rounded-lg"
      type="error"
      :title="crud.errorMessage.value"
      :closable="false"
      show-icon
    />

    <!-- 业务定制页在此追加统计或辅助面板 -->
    <slot name="extra" :reload="crud.onLoad" :meta="crud.meta.value" />

    <tvue-crud
      v-if="crud.meta.value"
      :permission="crud.permission"
      :option="crud.option"
      :data="crud.data.value"
      :page="crud.page"
      v-model:search="crud.search"
      @on-load="crud.onLoad"
      @search-change="crud.onSearchChange"
      @search-reset="crud.onSearchReset"
      @row-save="crud.onSave"
      @row-update="crud.onUpdate"
      @row-del="crud.onDelete"
    />
  </section>
</template>
