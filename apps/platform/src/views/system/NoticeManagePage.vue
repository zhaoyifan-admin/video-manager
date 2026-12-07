<template>
  <div class="console-page">
    <tvue-crud
        ref="crudRef"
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
    >
      <template #status="{ row }">
        <el-tag :type="statusTag(row.status)" size="small">{{ statusText(row.status) }}</el-tag>
      </template>
      <template #menu="{ row, index }">
        <el-button link type="primary" @click="openContent(row as NoticeItem)">{{ t("正文") }}</el-button>
        <el-button v-if="(row as NoticeItem).status !== 'PUBLISHED'"
                   v-permission="'system:notice:publish'" link type="primary" @click="doPublish(row as NoticeItem)">
          {{ t("发布") }}
        </el-button>
        <el-button v-if="(row as NoticeItem).status !== 'WITHDRAWN'" v-permission="'system:notice:withdraw'" link
                   type="warning" @click="doWithdraw(row as NoticeItem)">{{ t("撤回") }}
        </el-button>
        <el-button v-if="(row as NoticeItem).status !== 'WITHDRAWN'" v-permission="'system:notice:update'" link
                   type="primary" @click="openForm(row as NoticeItem, index as number)">{{ t("编辑") }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="contentVisible" :title="contentTarget?.title || t('公告正文')" width="640px">
      <div class="whitespace-pre-wrap text-sm leading-6" style="color: var(--nf-text-primary)">
        {{ contentTarget?.contentMd }}
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {crudPermission} from '@/utils/permission'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {reactive, ref} from 'vue'
import {ElMessage, ElMessageBox} from 'element-plus'
import {
  createNotice, deleteNotice, listNotices, publishNotice, updateNotice, withdrawNotice,
  type NoticeItem,
} from '@/api'

const permission = crudPermission({
  addBtn: 'system:notice:create',
  editBtn: 'system:notice:update',
  delBtn: 'system:notice:delete',
})

const crudRef = ref<{ rowEdit?: (row: unknown, index: number) => void }>()
const data = ref<NoticeItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})
const noticeTypes = [
  {label: t("通知"), value: 'NOTICE'},
  {label: t("公告"), value: 'ANNOUNCEMENT'},
]
const statuses = [
  {label: t("草稿"), value: 'DRAFT'},
  {label: t("定时发布"), value: 'SCHEDULED'},
  {label: t("已发布"), value: 'PUBLISHED'},
  {label: t("已撤回"), value: 'WITHDRAWN'},
]
const publishModes = statuses.filter((item) => item.value !== 'WITHDRAWN')

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, index: true, page: true,
  rowKey: 'id', menuWidth: 230, menuAlign: 'right', searchSpan: 6,
  addBtn: true, editBtn: false, delBtn: true,
  viewBtn: false, copyBtn: false, refreshBtn: false, columnBtn: false,
  gridBtn: false, dataToolsBtn: false, queryViewBtn: false, excelBtn: false, importBtn: false,
  addBtnText: t('新增公告'), delBtnText: t('删除'),
  addTitle: t('新增公告'), editTitle: t('编辑公告'), labelWidth: 100, span: 24,
  saveBtnText: t('保存'), updateBtnText: t('保存'), cancelBtnText: t('取消'),
  column: [
    {
      label: t("标题"), prop: 'title', search: true, searchSpan: 6,
      rules: [{required: true, message: t('请输入公告标题'), trigger: 'blur'}],
    },
    {
      label: t("类型"), prop: 'noticeType', type: 'select', dicData: noticeTypes,
      search: true, searchSpan: 6,
      rules: [{required: true, message: t('请选择公告类型'), trigger: 'change'}],
    },
    {
      label: t("状态"), prop: 'status', type: 'select', dicData: publishModes,
      search: true, searchSpan: 6,
      // 发布方式只在新增时录入；编辑保持原状态，由发布/撤回按钮单独驱动。
      editDisplay: false,
    },
    {
      label: t("发布时间"), prop: 'publishAt', type: 'datetime',
      format: 'YYYY-MM-DD HH:mm:ss', valueFormat: 'YYYY-MM-DD HH:mm:ss',
      tip: t('仅定时发布时填写；选择立即发布时以保存时刻为准'),
    },
    {label: t("已读"), prop: 'readCount', addDisplay: false, editDisplay: false},
    {label: t("发布人"), prop: 'publisherName', addDisplay: false, editDisplay: false},
    {
      label: t("撤回时间"), prop: 'withdrawAt', type: 'datetime', hide: true, addDisplay: false,
      format: 'YYYY-MM-DD HH:mm:ss', valueFormat: 'YYYY-MM-DD HH:mm:ss',
    },
    {
      label: t("正文"), prop: 'contentMd', type: 'textarea', hide: true, rows: 8,
      rules: [{required: true, message: t('请输入公告正文'), trigger: 'blur'}],
    },
  ],
})

const statusText = (status: string): string =>
    statuses.find((item) => item.value === status)?.label || status
const statusTag = (status: string): 'success' | 'warning' | 'info' | 'danger' => {
  if (status === 'PUBLISHED') return 'success'
  if (status === 'SCHEDULED') return 'warning'
  if (status === 'WITHDRAWN') return 'danger'
  return 'info'
}

const fetchRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage;
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listNotices({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'title'),
      noticeType: params?.noticeType, status: params?.status,
    })
    data.value = result.items
    page.total = result.total
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)
const reload = (): Promise<void> => onLoad(page, search)

const onDelete = async (row: NoticeItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除公告「')}${row.title}${t('」？已读记录也会一并删除。')}`, t("提示"), {type: 'warning'})
    await deleteNotice(row.id)
    ElMessage.success(t("公告已删除"))
    done?.()
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const doPublish = async (row: NoticeItem): Promise<void> => {
  try {
    await publishNotice(row.id)
    ElMessage.success(t("公告已发布"))
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doWithdraw = async (row: NoticeItem): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认撤回公告「')}${row.title}」？`, t("提示"), {type: 'warning'})
    await withdrawNotice(row.id)
    ElMessage.success(t("公告已撤回"))
    await reload()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const contentVisible = ref(false)
const contentTarget = ref<NoticeItem | null>(null)
const openContent = (row: NoticeItem): void => {
  contentTarget.value = row
  contentVisible.value = true
}

/** 行内编辑按钮按状态自行判定可见性，因此走 tvue 的 rowEdit 打开内置表单。 */
const openForm = (row: NoticeItem, index: number): void => {
  crudRef.value?.rowEdit?.(row, index)
}

const noticePayload = (row: Record<string, unknown>): Record<string, unknown> => ({
  title: String(row.title || '').trim(),
  noticeType: row.noticeType || 'NOTICE',
  contentMd: String(row.contentMd || '').trim(),
  publishAt: row.publishAt || null,
  withdrawAt: row.withdrawAt || null,
  status: row.status || 'DRAFT',
})

// tvue 内置 rules 负责非空校验；跨字段的「定时发布必须填时间」在保存回调中兜底。
const onSave = async (row: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  if (row.status === 'SCHEDULED' && !row.publishAt) {
    ElMessage.warning(t('定时发布请选择发布时间'))
    loading?.()
    return
  }
  try {
    await createNotice(noticePayload(row))
    ElMessage.success(t("公告已保存"))
    done()
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}

const onUpdate = async (
    row: Record<string, unknown>, _index: number, done: () => void, loading?: () => void,
): Promise<void> => {
  try {
    await updateNotice(Number(row.id), noticePayload(row))
    ElMessage.success(t("公告已更新"))
    done()
    await reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}
</script>
