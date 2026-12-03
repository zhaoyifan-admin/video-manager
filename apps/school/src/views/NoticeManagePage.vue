<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listNotices, withdrawNotice } from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { NoticeItem } from '../types'

const { t } = useI18n()
const router = useRouter()
const permission = crudPermission({ delBtn: 'school:notice:withdraw' })

const { data, search, page, option, onLoad, onSearchChange, onSearchReset } = useSchoolCrud<NoticeItem>({
  api: { list: listNotices },
  searchKeys: ['title'],
  permission,
  extra: { addBtn: false, editBtn: false, delBtn: false, menuWidth: 160 },
  columns: () => [
    { label: t('标题'), prop: 'title', search: true, minWidth: 200 },
    { label: t('分类'), prop: 'category', width: 110 },
    { label: t('状态'), prop: 'status', width: 110 },
    { label: t('置顶'), prop: 'topFlag', type: 'switch', width: 80 },
    { label: t('已读'), prop: 'readCount', width: 80 },
    { label: t('发布人'), prop: 'publisherName', width: 120 },
    { label: t('发布时间'), prop: 'publishAt', width: 160 },
  ],
})

const statusTag = (status: string): string => ({
  DRAFT: 'info', SCHEDULED: 'warning', PUBLISHED: 'success', WITHDRAWN: 'danger',
}[status] || 'info')

const doWithdraw = async (row: NoticeItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(t('确认撤回该通知？'), t('提示'), { type: 'warning' })
    await withdrawNotice(row.id)
    ElMessage.success(t('已撤回'))
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex justify-end gap-2">
      <el-button v-permission="'school:notice:create'" type="primary" size="small" @click="router.push('/notices/create')">
        {{ t('发布通知') }}
      </el-button>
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
    >
      <template #status="{ row }">
        <el-tag :type="statusTag(String(row.status))" size="small">{{ row.status }}</el-tag>
      </template>
      <template #menu="{ row }">
        <el-button v-if="['DRAFT','SCHEDULED'].includes(row.status)" v-permission="'school:notice:update'" link type="primary" @click="router.push(`/notices/create?id=${row.id}`)">
          {{ t('编辑') }}
        </el-button>
        <el-button v-if="row.status !== 'WITHDRAWN'" v-permission="'school:notice:withdraw'" link type="warning" @click="doWithdraw(row as NoticeItem)">
          {{ t('撤回') }}
        </el-button>
      </template>
    </tvue-crud>
  </section>
</template>
