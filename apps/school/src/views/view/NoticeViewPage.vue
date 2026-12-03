<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { getVisibleNotice, listVisibleNotices } from '../../api'
import { useSchoolCrud } from '../../composables/useSchoolCrud'
import type { NoticeItem } from '../../types'
import { useNoticeStore } from '../../stores/notices'

const { t } = useI18n()
const notices = useNoticeStore()
const detail = ref<NoticeItem | null>(null)
const visible = ref(false)

const { data, search, page, option, onLoad, onSearchChange, onSearchReset } = useSchoolCrud<NoticeItem>({
  api: { list: listVisibleNotices },
  searchKeys: ['title'],
  extra: { addBtn: false, editBtn: false, delBtn: false, menuWidth: 90 },
  columns: () => [
    { label: t('标题'), prop: 'title', search: true, minWidth: 220 },
    { label: t('分类'), prop: 'category', width: 120 },
    { label: t('发布人'), prop: 'publisherName', width: 120 },
    { label: t('发布时间'), prop: 'publishAt', width: 170 },
    { label: t('已读'), prop: 'isRead', type: 'switch', width: 80 },
  ],
})

const openDetail = async (row: NoticeItem): Promise<void> => {
  try {
    detail.value = await getVisibleNotice(row.id)
    visible.value = true
    void notices.refresh()
    await onLoad(page, search)
  } catch {
    // 详情加载失败不弹窗
  }
}
</script>

<template>
  <section class="space-y-3">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('我的通知') }}</h2>
      <p class="mt-1 text-xs text-nf-muted">{{ t('仅显示面向您所在组织、角色或账号发布的通知') }}</p>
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
        <el-button link type="primary" @click="openDetail(row as NoticeItem)">{{ t('查看') }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="visible" :title="detail?.title || t('通知详情')" width="680px">
      <div class="mb-4 flex flex-wrap gap-4 text-xs text-nf-muted">
        <span>{{ detail?.category }}</span>
        <span>{{ detail?.publisherName }}</span>
        <span>{{ detail?.publishAt }}</span>
      </div>
      <div class="max-h-[60vh] overflow-auto whitespace-pre-wrap text-sm leading-7 text-nf-text">{{ detail?.contentMd }}</div>
    </el-dialog>
  </section>
</template>
