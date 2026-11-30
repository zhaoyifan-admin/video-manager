<template>
  <div class="console-page">
    <tvue-crud
      :option="option"
      :data="data"
      @on-load="onLoad"
      @search-change="onSearchChange"
      @search-reset="onSearchReset"
      @row-save="onSave"
      @row-update="onUpdate"
      @row-del="onDelete"
    />
  </div>
</template>

<script setup lang="ts">
import { t } from '@/locales'
import { queryValue, useCrudSearch } from '@/utils/crud'
import { reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { createDepartment, deleteDepartment, listDepartments, updateDepartment, type DeptItem } from '../../api'

const data = ref<DeptItem[]>([])
const option = reactive<Record<string, unknown>>({
  card: true, border: false, stripe: true, menuWidth: 150, index: true,
  column: [
    { label: t("部门编码"), prop: 'code', search: true, width: 140 },
    { label: t("部门名称"), prop: 'name', search: true, span: 12 },
    { label: t("父级ID"), prop: 'parentId', type: 'number', span: 12 },
    { label: t("负责人ID"), prop: 'leaderUserId', type: 'number', span: 12, hide: true },
    { label: t("排序"), prop: 'sortNo', type: 'number', span: 12, hide: true },
    { label: t("用户数"), prop: 'userCount', addDisplay: false, editDisplay: false, width: 90 },
    { label: t("祖先路径"), prop: 'ancestorPath', addDisplay: false, editDisplay: false, hide: true },
    { label: t("状态"), prop: 'enabled', type: 'switch', span: 12, value: true },
  ],
})

const filterDepts = (nodes: DeptItem[], kw: string): DeptItem[] =>
  nodes.reduce<DeptItem[]>((result, node) => {
    const children = filterDepts(node.children || [], kw)
    if (node.code.includes(kw) || node.name.includes(kw) || children.length) {
      result.push({ ...node, children })
    }
    return result
  }, [])

const onLoad = async (_paged: unknown, params: Record<string, unknown>, done?: () => void): Promise<void> => {
  try {
    const items = (await listDepartments()).items
    const kw = queryValue(params, 'keyword', 'code', 'name')
    data.value = kw ? filterDepts(items, kw) : items
  } finally { done?.() }
}
const { onSearchChange, onSearchReset } = useCrudSearch(onLoad)
const onSave = async (form: Record<string, unknown>, done: () => void): Promise<void> => {
  try {
    await createDepartment(form)
    ElMessage.success(t("部门已创建"))
    done()
    await onLoad(null, {})
  } catch (error) { ElMessage.error((error as Error).message) }
}
const onUpdate = async (form: Record<string, unknown> & { id: number }, done: () => void): Promise<void> => {
  try {
    const { id, ...payload } = form
    await updateDepartment(id, payload)
    ElMessage.success(t("部门已更新"))
    done()
    await onLoad(null, {})
  } catch (error) { ElMessage.error((error as Error).message) }
}
const onDelete = async (row: DeptItem, done: () => void): Promise<void> => {
  try {
    await ElMessageBox.confirm(`${t('确认删除部门「')}${row.name}」？`, t("提示"), { type: 'warning' })
    await deleteDepartment(row.id)
    ElMessage.success(t("部门已删除"))
    done?.()
    await onLoad(null, {})
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}
</script>
