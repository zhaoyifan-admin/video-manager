<template>
  <div class="console-page">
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
      <template #read="{ row }">
        <el-tag :type="(row as MyNoticeItem).read ? 'info' : 'danger'" size="small">
          {{ (row as MyNoticeItem).read ? t('已读') : t('未读') }}
        </el-tag>
      </template>
      <template #menu="{ row }">
        <el-button link type="primary" @click="openDetail(row as MyNoticeItem)">{{ t("查看") }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="detailVisible" :title="detail?.title || t('公告详情')" width="640px">
      <div class="flex items-center gap-3 mb-3 text-xs">
        <span>{{ detail?.noticeType === 'ANNOUNCEMENT' ? t('公告') : t('通知') }}</span>
        <span>{{ detail?.publisherName || t('系统') }}</span>
        <span>{{ detail?.publishAt }}</span>
      </div>
      <div class="whitespace-pre-wrap text-sm leading-7" style="color: var(--nf-text-primary)">{{
          detail?.contentMd
        }}
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import {t} from '@/locales'
import {queryValue, useCrudSearch} from '@/utils/crud'
import {reactive, ref, watchEffect} from 'vue'
import {ElMessage} from 'element-plus'
import {listMyNotices, type MyNoticeItem} from '@/api'
import {useNoticeStore} from '@/stores/notices'
import {crudPermission} from '@/utils/permission'

const notices = useNoticeStore()
const data = ref<MyNoticeItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({currentPage: 1, pageSize: 10, total: 0})

const permission = crudPermission({
  optionFileBtn: 'system:notice:option-file',
})

const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 80, index: true, searchSpan: 6,
  addBtn: false, editBtn: false, delBtn: false, overHidden: true,
  // 子系统用各自前缀：school → /school/api、property → /property/api、platform/video → /api
  optionFileUrl: '/api/system/option-files?key=system-main-notices',
  optionFileUploadUrl: '/api/system/option-files?key=system-main-notices',
  column: [
    {label: t("标题"), prop: 'title', search: true},
    {label: t("类型"), prop: 'noticeType'},
    {label: t("状态"), prop: 'read'},
    {label: t("发布时间"), prop: 'publishAt'},
    {label: t("发布人"), prop: 'publisherName'},
  ],
})

const fetchRows = async (paged: {
  currentPage: number;
  pageSize: number
}, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) {
    page.currentPage = paged.currentPage;
    page.pageSize = paged.pageSize
  }
  try {
    const result = await listMyNotices({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'title'),
    })
    data.value = result.items
    page.total = result.total
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    done?.()
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(fetchRows, page, search)

const detailVisible = ref(false)
const detail = ref<MyNoticeItem | null>(null)

const openDetail = async (row: MyNoticeItem): Promise<void> => {
  detail.value = row
  detailVisible.value = true
  if (!row.read) {
    try {
      await notices.markRead(row.id)
      row.read = true
    } catch (error) {
      ElMessage.error((error as Error).message)
    }
  }
}
</script>
