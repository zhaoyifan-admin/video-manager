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
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    >
      <template #enabled="{ row }">
        <el-tag :type="row.enabled ? 'success' : 'danger'" size="small">
          {{ row.enabled ? t('启用') : t('停用') }}
        </el-tag>
      </template>
    </tvue-crud>
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { crudPermission } from '../../utils/permission'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createPost, deletePost, listPosts, updatePost, type PostItem } from '../../api'

const data = ref<PostItem[]>([])
const search = reactive<Record<string, unknown>>({})
const page = reactive({ currentPage: 1, pageSize: 10, total: 0 })
const permission = crudPermission({
  addBtn: 'system:post:create',
  editBtn: 'system:post:update',
  delBtn: 'system:post:delete',
})
const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 150, index: true, searchSpan: 6,
  column: [
    { label: t("岗位编码"), prop: 'code', search: true, width: 140 },
    { label: t("岗位名称"), prop: 'name', search: true, span: 12 },
    { label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true },
    { label: t("用户数"), prop: 'userCount', addDisplay: false, editDisplay: false, width: 90 },
    { label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true },
    { label: t("备注"), prop: 'remark', type: 'textarea', span: 24 },
  ],
})

const fetchRows = async (paged: { currentPage: number; pageSize: number }, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  if (paged) { page.currentPage = paged.currentPage; page.pageSize = paged.pageSize }
  try {
    const result = await listPosts({
      page: page.currentPage, pageSize: page.pageSize,
      keyword: queryValue(params, 'keyword', 'code', 'name'),
    })
    data.value = result.items
    page.total = result.total
  } finally { done?.() }
}

const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(fetchRows, page, search)
const onSave = async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
  try {
    await createPost(form)
    ElMessage.success(t("岗位已创建"))
    done()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}
const onUpdate = async (
  form: Record<string, unknown> & { id: number },
  _index: number,
  done: () => void,
  loading?: () => void,
): Promise<void> => {
  try {
    const { id, ...payload } = form
    await updatePost(id, payload)
    ElMessage.success(t("岗位已更新"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
    loading?.()
  }
}
const onDelete = async (row: PostItem, index: number, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除岗位「')}${row.name}」？`, t("提示"), { type: 'warning' })
    await deletePost(row.id)
    ElMessage.success(t("岗位已删除"))
    done?.()
    await onLoad(page, search)
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}
</script>
