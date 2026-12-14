<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { handleWarning } from '@/api'

const { t } = useI18n()

/** 组件 ref：拿 SchoolResourcePage defineExpose 的 reload（crud.reload），处置提交后重拉列表。 */
const pageRef = ref<{ reload: () => Promise<void> } | null>(null)

const LEVEL_LABELS: Record<string, string> = {
  HIGH: '高', MEDIUM: '中', LOW: '低',
}

const dialogVisible = ref(false)
const current = ref<Record<string, unknown> | null>(null)
const handleRemark = ref('')
const handleResult = ref('RESOLVED')
const submitting = ref(false)

const openHandle = (row: Record<string, unknown>): void => {
  current.value = row
  handleRemark.value = ''
  handleResult.value = 'RESOLVED'
  dialogVisible.value = true
}

const submit = async (): Promise<void> => {
  if (!current.value) return
  submitting.value = true
  try {
    await handleWarning(Number(current.value.id), {
      handle_result: handleResult.value,
      handle_remark: handleRemark.value,
    })
    ElMessage.success(t('预警已处置'))
    dialogVisible.value = false
    await pageRef.value?.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <!-- 刷新走台账 crud 内置 refreshBtn，页面不再手写刷新按钮 -->
  <SchoolResourcePage ref="pageRef" resource="dwt_warn_record" />

  <el-dialog v-model="dialogVisible" :title="t('预警处置')" width="min(92vw, 460px)">
    <el-form label-position="top">
      <el-form-item :label="t('处置结果')">
        <el-select v-model="handleResult" class="w-full">
          <el-option value="RESOLVED" :label="t('已解决')" />
          <el-option value="IGNORED" :label="t('已忽略')" />
          <el-option value="FOLLOWING" :label="t('持续跟进')" />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('处置说明')">
        <el-input v-model="handleRemark" type="textarea" :rows="4" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">{{ t('提交') }}</el-button>
    </template>
  </el-dialog>
</template>
