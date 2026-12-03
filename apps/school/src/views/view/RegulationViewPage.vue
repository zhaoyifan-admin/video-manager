<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getVisibleRegulation, listVisibleRegulations } from '../../api'
import { useSchoolCrud } from '../../composables/useSchoolCrud'
import type { RegulationItem, RegulationVersion } from '../../types'

const { t } = useI18n()
const detail = ref<RegulationVersion | null>(null)
const visible = ref(false)

const { data, search, page, option, onLoad, onSearchChange, onSearchReset } = useSchoolCrud<RegulationItem>({
  api: { list: listVisibleRegulations },
  searchKeys: ['title'],
  extra: { addBtn: false, editBtn: false, delBtn: false, menuWidth: 90 },
  columns: () => [
    { label: t('章程标题'), prop: 'title', search: true, minWidth: 240 },
    { label: t('分类'), prop: 'category', width: 140 },
    { label: t('当前版本'), prop: 'versionNo', width: 120 },
    { label: t('生效日期'), prop: 'effectiveFrom', width: 130 },
  ],
})

const openDetail = async (row: RegulationItem): Promise<void> => {
  try {
    detail.value = await getVisibleRegulation(row.id)
    visible.value = true
  } catch {
    // 未生效章程不展示
  }
}
</script>

<template>
  <section class="space-y-3">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('规章制度') }}</h2>
      <p class="mt-1 text-xs text-nf-muted">{{ t('仅显示当前生效版本，历史版本由管理端归档保留') }}</p>
    </div>
    <tvue-crud
      :option="option"
      :data="data"
      :page="page"
      v-model:search="search"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
    >
      <template #menu="{ row }">
        <el-button link type="primary" @click="openDetail(row as RegulationItem)">{{ t('查看') }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="visible" :title="detail?.versionNo || t('章程正文')" width="720px">
      <div v-if="detail" class="max-h-[60vh] overflow-auto whitespace-pre-wrap text-sm leading-7 text-nf-text">{{ detail.contentMd }}</div>
    </el-dialog>
  </section>
</template>
