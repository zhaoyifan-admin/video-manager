<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import { dropCourse, listMySelections, listTerms } from '../../api'
import type { RecordItem } from '../../types/extended'

const { t } = useI18n()
const courses = ref<RecordItem[]>([])
const terms = ref<RecordItem[]>([])
const selectedTerm = ref<number>(0)

const load = async (): Promise<void> => {
  try {
    const termData = await listTerms()
    terms.value = termData.items as unknown as RecordItem[]
    if (!selectedTerm.value && terms.value.length) selectedTerm.value = Number(terms.value[0].id)
    const data = await listMySelections(selectedTerm.value || undefined)
    courses.value = data.items as RecordItem[]
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doDrop = async (row: RecordItem): Promise<void> => {
  try {
    await dropCourse(Number(row.id))
    ElMessage.success(t('已退选'))
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

onMounted(() => { void load() })
</script>

<template>
  <section class="space-y-3">
    <div class="flex items-center justify-between">
      <div>
        <h2 class="text-lg font-medium">{{ t('我的选课') }}</h2>
        <p class="mt-1 text-xs text-[var(--el-text-color-secondary)]">{{ t('个人课表与选课记录') }}</p>
      </div>
      <el-select v-model="selectedTerm" :placeholder="t('学期')" clearable size="small" class="w-48" @change="load">
        <el-option v-for="term in terms" :key="String(term.id)" :label="String(term.termName)" :value="Number(term.id)" />
      </el-select>
    </div>
    <el-table :data="courses" size="small" stripe>
      <el-table-column prop="courseName" :label="t('课程')" min-width="160" />
      <el-table-column prop="courseType" :label="t('类型')" width="110" />
      <el-table-column prop="credit" :label="t('学分')" width="90" />
      <el-table-column prop="streamStatus" :label="t('状态')" width="110" />
      <el-table-column :label="t('操作')" width="90">
        <template #default="{ row }">
          <el-button v-if="row.streamStatus === 'SELECTED'" link type="warning" size="small" @click="doDrop(row as RecordItem)">{{ t('退选') }}</el-button>
        </template>
      </el-table-column>
    </el-table>
    <div v-if="!courses.length" class="py-10 text-center text-sm text-[var(--el-text-color-secondary)]">{{ t('暂无选课记录') }}</div>
  </section>
</template>
