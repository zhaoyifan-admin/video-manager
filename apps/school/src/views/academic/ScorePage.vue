<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import SchoolResourcePage from '@/components/SchoolResourcePage.vue'
import { fetchScoreStatistics } from '@/api'

const { t } = useI18n()

interface Bucket {
  label: string
  count: number
  ratio: number
}

const statistics = ref<Record<string, unknown> | null>(null)
const buckets = ref<Bucket[]>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchScoreStatistics({})
    statistics.value = data
    const raw = (data.buckets || data.distribution || data.scoreBuckets) as Bucket[] | undefined
    buckets.value = Array.isArray(raw) ? raw : []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <SchoolResourcePage resource="edu_score">
    <template #extra>
      <article class="rounded-xl border border-nf-border bg-nf-card p-4">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="text-sm font-medium text-nf-text">{{ t('分数段分布') }}</h3>
          <el-button :loading="loading" size="small" @click="load">{{ t('刷新') }}</el-button>
        </div>
        <div v-if="buckets.length" class="space-y-2">
          <div v-for="bucket in buckets" :key="bucket.label" class="flex items-center gap-3">
            <span class="w-16 shrink-0 text-xs text-nf-text-muted">{{ bucket.label }}</span>
            <div class="h-5 flex-1 overflow-hidden rounded bg-nf-bg-subtle">
              <div
                class="h-full rounded bg-emerald-500/70"
                :style="{ width: `${Math.min(100, Number(bucket.ratio || 0))}%` }"
              />
            </div>
            <span class="w-12 shrink-0 text-right text-xs tabular-nums text-nf-text">
              {{ bucket.count }}
            </span>
          </div>
        </div>
        <el-empty v-else :description="t('暂无成绩统计数据')" :image-size="60" />
      </article>
    </template>
  </SchoolResourcePage>
</template>
