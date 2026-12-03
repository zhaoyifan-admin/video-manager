<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { addRegulationVersion, createRegulation, getRegulation, listRegulations } from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { RegulationItem, RegulationVersion } from '../types'

const { t } = useI18n()
const permission = crudPermission({ addBtn: 'school:regulation:create' })
const detail = ref<(RegulationItem & { versions: RegulationVersion[] }) | null>(null)
const versionDialog = ref(false)
const createDialog = ref(false)
const versionForm = reactive<Record<string, unknown>>({ versionNo: '', contentMd: '', effectiveFrom: '', changeNote: '' })
const createForm = reactive<Record<string, unknown>>({
  title: '', category: '学校章程', orgId: 0, versionNo: 'V1.0', contentMd: '', effectiveFrom: '',
})

const submitCreate = async (): Promise<void> => {
  if (!createForm.title || !createForm.contentMd || !createForm.effectiveFrom) {
    ElMessage.warning(t('请填写标题、首版正文与生效日期'))
    return
  }
  try {
    await createRegulation(createForm)
    ElMessage.success(t('章程已创建'))
    createDialog.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const { data, search, page, option, onLoad, onSearchChange, onSearchReset } = useSchoolCrud<RegulationItem>({
  api: { list: listRegulations },
  searchKeys: ['title'],
  permission,
  extra: { menuWidth: 120, addBtn: false, deleteBtn: false, editBtn: false },
  columns: () => [
    { label: t('章程标题'), prop: 'title', search: true, minWidth: 240 },
    { label: t('分类'), prop: 'category', width: 130 },
    { label: t('当前版本'), prop: 'versionNo', width: 120 },
    { label: t('生效日期'), prop: 'effectiveFrom', width: 130 },
    { label: t('状态'), prop: 'status', type: 'switch', width: 90 },
  ],
})

const openVersions = async (row: RegulationItem): Promise<void> => {
  try {
    detail.value = await getRegulation(row.id)
    versionDialog.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const submitVersion = async (): Promise<void> => {
  if (!detail.value || !versionForm.versionNo || !versionForm.contentMd || !versionForm.effectiveFrom) {
    ElMessage.warning(t('请填写版本号、正文与生效日期'))
    return
  }
  try {
    await addRegulationVersion(detail.value.id, versionForm)
    ElMessage.success(t('新版本已生效，旧版本已归档'))
    versionDialog.value = false
    await onLoad(page, search)
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex justify-end">
      <el-button v-permission="'school:regulation:create'" type="primary" size="small" @click="createDialog = true">{{ t('新建章程') }}</el-button>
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
      <template #menu="{ row }">
        <el-button link type="primary" @click="openVersions(row as RegulationItem)">{{ t('版本管理') }}</el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="createDialog" :title="t('新建章程')" width="640px">
      <el-form label-position="top">
        <div class="grid grid-cols-2 gap-4">
          <el-form-item :label="t('标题')"><el-input v-model="createForm.title" /></el-form-item>
          <el-form-item :label="t('分类')"><el-input v-model="createForm.category" /></el-form-item>
          <el-form-item :label="t('版本号')"><el-input v-model="createForm.versionNo" /></el-form-item>
          <el-form-item :label="t('生效日期')">
            <el-date-picker v-model="createForm.effectiveFrom" type="date" value-format="YYYY-MM-DD" class="w-full" />
          </el-form-item>
        </div>
        <el-form-item :label="t('适用组织 ID（0=全校）')"><el-input-number v-model.number="createForm.orgId" :min="0" class="w-full" /></el-form-item>
        <el-form-item :label="t('首版正文')"><el-input v-model="createForm.contentMd" type="textarea" :rows="6" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="submitCreate">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="versionDialog" :title="`${t('版本管理')} · ${detail?.title || ''}`" width="760px">
      <div class="space-y-2">
        <div
          v-for="version in detail?.versions || []"
          :key="version.id"
          class="flex items-center justify-between rounded-lg border border-nf-line px-3 py-2 text-sm"
        >
          <span class="font-medium text-nf-text">{{ version.versionNo }}</span>
          <span class="text-xs text-nf-muted">{{ version.effectiveFrom }} ~ {{ version.effectiveTo || t('长期有效') }}</span>
          <el-tag :type="version.status === 'ACTIVE' ? 'success' : 'info'" size="small">{{ version.status }}</el-tag>
        </div>
        <div v-if="!detail?.versions?.length" class="py-4 text-center text-xs text-nf-muted">{{ t('暂无版本') }}</div>
      </div>
      <el-divider />
      <div v-permission="'school:regulation:version'">
        <h4 class="mb-3 text-sm font-medium text-nf-text">{{ t('新增版本（生效后旧版本自动归档）') }}</h4>
        <el-form label-position="top">
          <div class="grid grid-cols-2 gap-4">
            <el-form-item :label="t('版本号')"><el-input v-model="versionForm.versionNo" placeholder="V2.0" /></el-form-item>
            <el-form-item :label="t('生效日期')">
              <el-date-picker v-model="versionForm.effectiveFrom" type="date" value-format="YYYY-MM-DD" class="w-full" />
            </el-form-item>
          </div>
          <el-form-item :label="t('修订说明')"><el-input v-model="versionForm.changeNote" /></el-form-item>
          <el-form-item :label="t('正文')"><el-input v-model="versionForm.contentMd" type="textarea" :rows="6" /></el-form-item>
        </el-form>
        <el-button type="primary" @click="submitVersion">{{ t('发布新版本') }}</el-button>
      </div>
      <template #footer><el-button @click="versionDialog = false">{{ t('关闭') }}</el-button></template>
    </el-dialog>
  </section>
</template>
