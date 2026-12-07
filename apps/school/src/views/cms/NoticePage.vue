<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { publishNotice } from '@/api'

const { t } = useI18n()

const pageRef = ref<InstanceType<typeof SchoolResourcePage> | null>(null)
const dialogVisible = ref(false)
const submitting = ref(false)
const form = ref({
  noticeTitle: '',
  noticeType: 'NOTICE',
  content: '',
  publishDate: new Date().toISOString().slice(0, 10),
  needReadConfirm: false,
})

const submit = async (): Promise<void> => {
  if (!form.value.noticeTitle.trim()) {
    ElMessage.warning(t('请填写公告标题'))
    return
  }
  submitting.value = true
  try {
    await publishNotice({
      notice_title: form.value.noticeTitle,
      notice_type: form.value.noticeType,
      notice_content: form.value.content,
      need_read_confirm: form.value.needReadConfirm ? 1 : 0,
    })
    ElMessage.success(t('公告已发布'))
    dialogVisible.value = false
    form.value.noticeTitle = ''
    form.value.content = ''
    pageRef.value?.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <SchoolResourcePage ref="pageRef" resource="cms_notice">
    <template #actions>
      <el-button type="primary" @click="dialogVisible = true">{{ t('发布公告') }}</el-button>
    </template>
  </SchoolResourcePage>

  <el-dialog v-model="dialogVisible" :title="t('发布校园公告')" width="min(92vw, 560px)">
    <el-form label-position="top">
      <el-form-item :label="t('公告标题')">
        <el-input v-model="form.noticeTitle" :placeholder="t('请输入公告标题')" />
      </el-form-item>
      <el-form-item :label="t('公告类型')">
        <el-select v-model="form.noticeType" class="w-full">
          <el-option value="NOTICE" :label="t('通知公告')" />
          <el-option value="ACTIVITY" :label="t('活动通知')" />
          <el-option value="EMERGENCY" :label="t('紧急通知')" />
          <el-option value="RECRUIT" :label="t('招生通知')" />
        </el-select>
      </el-form-item>
      <el-form-item :label="t('发布时间')">
        <el-date-picker v-model="form.publishDate" type="date" value-format="YYYY-MM-DD" class="!w-full" />
      </el-form-item>
      <el-form-item :label="t('公告正文')">
        <el-input v-model="form.content" type="textarea" :rows="6" />
      </el-form-item>
      <el-form-item>
        <el-checkbox v-model="form.needReadConfirm">{{ t('需要阅读回执') }}</el-checkbox>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">{{ t('取消') }}</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">
        {{ t('发布') }}
      </el-button>
    </template>
  </el-dialog>
</template>
