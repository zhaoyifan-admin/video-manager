<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { createWorkflow, listWorkflow, transitionWorkflow, updateWorkflow } from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { RecordItem } from '../types/extended'

const route = useRoute()
const { t } = useI18n()
const kind = computed(() => (route.meta.mode === 'document' ? 'document' : 'approval'))
const permission = crudPermission({ addBtn: 'school:office:submit', editBtn: 'school:office:submit' })
const showForm = ref(false)
const editing = ref(false)
const form = reactive({ id: 0, title: '', docNo: '', docType: 'NOTICE', approvalType: 'LEAVE', reason: '', content: '', submit: false })

const statusTag = (status: string): string => ({
  DRAFT: 'info', SUBMITTED: 'warning', APPROVED: 'success', REJECTED: 'danger', ARCHIVED: 'info',
}[status] || 'info')

const crud = useSchoolCrud<RecordItem>({
  api: {
    list: (params) => listWorkflow(kind.value, params),
    create: (data) => createWorkflow(kind.value, data),
    update: (id, data) => updateWorkflow(kind.value, id, data),
  },
  searchKeys: ['title'],
  permission,
  extra: { menuWidth: 260 },
  columns: () => kind.value === 'document'
    ? [
        { label: t('文号'), prop: 'docNo', width: 130 },
        { label: t('标题'), prop: 'title', search: true, minWidth: 180 },
        { label: t('类型'), prop: 'docType', width: 110 },
        { label: t('状态'), prop: 'streamStatus', width: 120 },
      ]
    : [
        { label: t('标题'), prop: 'title', search: true, minWidth: 180 },
        { label: t('审批类型'), prop: 'approvalType', width: 120 },
        { label: t('状态'), prop: 'streamStatus', width: 120 },
      ],
})

const openCreate = (): void => {
  editing.value = false
  Object.assign(form, { id: 0, title: '', docNo: '', docType: 'NOTICE', approvalType: 'LEAVE', reason: '', content: '', submit: false })
  showForm.value = true
}

const openEdit = (row: RecordItem): void => {
  editing.value = true
  Object.assign(form, {
    id: Number(row.id), title: String(row.title || ''), docNo: String(row.docNo || ''),
    docType: String(row.docType || 'NOTICE'), approvalType: String(row.approvalType || 'LEAVE'),
    reason: String(row.reason || ''), content: String(row.contentMd || ''), submit: false,
  })
  showForm.value = true
}

const payload = (): Record<string, unknown> => kind.value === 'document'
  ? { title: form.title, docNo: form.docNo, docType: form.docType, contentMd: form.content, submit: form.submit ? 1 : 0 }
  : { title: form.title, approvalType: form.approvalType, reason: form.reason, submit: form.submit ? 1 : 0 }

const save = async (): Promise<void> => {
  try {
    if (editing.value) await updateWorkflow(kind.value, form.id, payload())
    else await createWorkflow(kind.value, payload())
    showForm.value = false
    ElMessage.success(t('已保存'))
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doTransition = async (row: RecordItem, action: string): Promise<void> => {
  try {
    await transitionWorkflow(kind.value, Number(row.id), action)
    ElMessage.success(t('操作成功'))
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex justify-end">
      <el-button v-permission="'school:office:submit'" type="primary" size="small" @click="openCreate">
        {{ t('新建') }}
      </el-button>
    </div>
    <tvue-crud
      :permission="permission"
      :option="crud.option"
      :data="crud.data"
      :page="crud.page"
      v-model:search="crud.search"
      @on-load="crud.onLoad"
      @search-change="crud.onSearchChange"
      @search-reset="crud.onSearchReset"
    >
      <template #streamStatus="{ row }">
        <el-tag :type="statusTag(String(row.streamStatus))" size="small">{{ row.streamStatus }}</el-tag>
      </template>
      <template #menu="{ row }">
        <template v-if="row.streamStatus === 'DRAFT'">
          <el-button v-permission="'school:office:submit'" link type="primary" size="small" @click="openEdit(row as RecordItem)">{{ t('编辑') }}</el-button>
          <el-button v-permission="'school:office:submit'" link type="warning" size="small" @click="doTransition(row as RecordItem, 'submit')">{{ t('提交') }}</el-button>
        </template>
        <template v-if="row.streamStatus === 'SUBMITTED'">
          <el-button v-permission="'school:office:approve'" link type="success" size="small" @click="doTransition(row as RecordItem, 'approve')">{{ t('通过') }}</el-button>
          <el-button v-permission="'school:office:approve'" link type="danger" size="small" @click="doTransition(row as RecordItem, 'reject')">{{ t('退回') }}</el-button>
        </template>
        <el-button v-if="row.streamStatus === 'APPROVED' && kind === 'document'" v-permission="'school:office:approve'" link type="info" size="small" @click="doTransition(row as RecordItem, 'archive')">{{ t('归档') }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="showForm" :title="`${editing ? t('编辑') : t('新建')}${kind === 'document' ? t('公文') : t('审批')}`" width="520px">
      <el-form :model="form" label-width="90px">
        <el-form-item v-if="kind === 'document'" :label="t('文号')"><el-input v-model="form.docNo" /></el-form-item>
        <el-form-item :label="t('标题')"><el-input v-model="form.title" /></el-form-item>
        <template v-if="kind === 'document'">
          <el-form-item :label="t('类型')"><el-input v-model="form.docType" /></el-form-item>
          <el-form-item :label="t('正文')"><el-input v-model="form.content" type="textarea" :rows="4" /></el-form-item>
        </template>
        <template v-else>
          <el-form-item :label="t('审批类型')">
            <el-select v-model="form.approvalType" class="w-full">
              <el-option label="请假 LEAVE" value="LEAVE" />
              <el-option label="用章 SEAL" value="SEAL" />
              <el-option label="采购 PURCHASE" value="PURCHASE" />
              <el-option label="其他 OTHER" value="OTHER" />
            </el-select>
          </el-form-item>
          <el-form-item :label="t('事由')"><el-input v-model="form.reason" type="textarea" :rows="3" /></el-form-item>
        </template>
        <el-form-item v-if="!editing" :label="t('提交')"><el-switch v-model="form.submit" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button size="small" @click="showForm = false">{{ t('取消') }}</el-button>
        <el-button type="primary" size="small" @click="save">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
