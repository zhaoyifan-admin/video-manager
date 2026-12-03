<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { getProfile, updateProfile } from '../api'
import type { SchoolProfile } from '../types'
import { can } from '../utils/permission'

const { t } = useI18n()
const loading = ref(true)
const saving = ref(false)
const profile = ref<SchoolProfile | null>(null)
const form = reactive<Record<string, unknown>>({})
const features = reactive<Record<string, boolean>>({})

const typeOptions = [
  { value: 'university', label: '大学' },
  { value: 'middle', label: '中学' },
  { value: 'primary', label: '小学' },
  { value: 'vocational', label: '职校' },
]
const termOptions = [
  { value: 'semester', label: '两学期' },
  { value: 'trimester', label: '三学期' },
]
const featureLabels: Record<string, string> = {
  'org.college': '启用学院层级',
  'org.major': '启用专业层级',
  'org.grade': '启用年级层级',
  'org.class': '启用班级层级',
  'schedule.by_person': '个人课表（走班/学分制）',
  'schedule.by_class': '班级课表（行政班）',
  'notice.read_receipt': '通知已读回执',
}

onMounted(async () => {
  try {
    const data = await getProfile()
    profile.value = data
    Object.assign(form, {
      schoolCode: data.schoolCode, schoolName: data.schoolName, schoolType: data.schoolType,
      educationSystem: data.educationSystem, termType: data.termType,
      weekStart: data.weekStart, principalUserId: data.principalUserId,
      status: data.status, remark: data.remark,
    })
    Object.keys(featureLabels).forEach((key) => { features[key] = !!data.features?.[key] })
  } finally {
    loading.value = false
  }
})

const save = async (): Promise<void> => {
  saving.value = true
  try {
    profile.value = await updateProfile({ ...form, features: { ...features } })
    ElMessage.success(t('已保存'))
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="space-y-5" v-loading="loading">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('学校档案') }}</h2>
        <p class="mt-1 text-xs text-nf-muted">{{ t('学校类型与功能开关决定组织层级和课表粒度') }}</p>
      </div>
      <el-button v-if="can('school:profile:update')" type="primary" :loading="saving" @click="save">{{ t('保存') }}</el-button>
    </div>

    <div class="grid gap-5 lg:grid-cols-2">
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <h3 class="mb-4 text-sm font-medium text-nf-text">{{ t('基本信息') }}</h3>
        <el-form label-position="top" :disabled="!can('school:profile:update')">
          <el-form-item :label="t('学校编码')">
            <el-input v-model="form.schoolCode" disabled />
          </el-form-item>
          <el-form-item :label="t('学校名称')">
            <el-input v-model="form.schoolName" />
          </el-form-item>
          <el-form-item :label="t('学校类型')">
            <el-select v-model="form.schoolType" class="w-full">
              <el-option v-for="item in typeOptions" :key="item.value" :value="item.value" :label="t(item.label)" />
            </el-select>
          </el-form-item>
          <div class="grid grid-cols-2 gap-4">
            <el-form-item :label="t('学制年数')">
              <el-input-number v-model.number="form.educationSystem" :min="1" :max="10" class="w-full" />
            </el-form-item>
            <el-form-item :label="t('周起始日')">
              <el-select v-model="form.weekStart" class="w-full">
                <el-option :value="1" :label="t('周一')" />
                <el-option :value="7" :label="t('周日')" />
              </el-select>
            </el-form-item>
          </div>
          <el-form-item :label="t('学期制度')">
            <el-select v-model="form.termType" class="w-full">
              <el-option v-for="item in termOptions" :key="item.value" :value="item.value" :label="t(item.label)" />
            </el-select>
          </el-form-item>
          <el-form-item :label="t('备注')">
            <el-input v-model="form.remark" type="textarea" :rows="3" />
          </el-form-item>
        </el-form>
      </div>

      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <h3 class="mb-1 text-sm font-medium text-nf-text">{{ t('功能开关') }}</h3>
        <p class="mb-4 text-xs text-nf-muted">{{ t('切换学校类型会补齐默认开关；已调整过的开关保留') }}</p>
        <div class="space-y-1">
          <div
            v-for="(label, key) in featureLabels"
            :key="key"
            class="flex items-center justify-between rounded-lg px-2 py-3 hover:bg-nf-hover"
          >
            <div>
              <div class="text-sm text-nf-text">{{ t(label) }}</div>
              <div class="mt-0.5 font-mono text-[10px] text-nf-muted">{{ key }}</div>
            </div>
            <el-switch v-model="features[key]" :disabled="!can('school:profile:update')" />
          </div>
        </div>
      </div>
    </div>
  </section>
</template>
