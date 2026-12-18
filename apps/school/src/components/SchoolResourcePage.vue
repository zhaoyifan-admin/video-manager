<script setup lang="ts">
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

const crud = useSchoolCrud(props.resource)

/** 对外暴露列表重载能力，供业务定制页在写操作后刷新数据。 */
defineExpose({ reload: crud.reload })
</script>

<template>
  <!-- 页面形态对齐主系统：console-page 外壳 + tvue-crud 内置搜索区/分页/增删改/刷新，
       页面自身不手写查询、刷新、重置按钮。 -->
  <div class="console-page">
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
      @refresh-change="crud.onLoad"
      @row-save="crud.onSave"
      @row-update="crud.onUpdate"
      @row-del="crud.onDelete"
    >
      <!-- 业务定制页在此追加专属动作（业务动作，非刷新） -->
      <template #top-menu>
        <slot name="actions" :reload="crud.onLoad" :meta="crud.meta.value" />
      </template>
    </tvue-crud>
  </div>
</template>
