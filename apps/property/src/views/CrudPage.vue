<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { usePropertyCrud, type CrudResource } from '../composables/usePropertyCrud'

const route = useRoute()
const { t } = useI18n()
const resource = computed(() => (route.meta.resource as CrudResource) || 'communities')
const {
  data, search, page, option, permission,
  onLoad, onSearchChange, onSearchReset, onSave, onUpdate, onDelete,
} = usePropertyCrud(resource.value)
</script>

<template>
  <section class="space-y-4">
    <div>
      <h2 class="text-lg font-medium">{{ t((route.meta.title as string) || '空间档案') }}</h2>
      <p class="mt-1 text-xs text-[#757575]">{{ t('数据范围按项目所属部门自动过滤') }}</p>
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
