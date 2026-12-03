<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { fetchDashboardOverview } from '../api'
import type { DashboardOverview } from '../types'

const { t } = useI18n()
const router = useRouter()
const overview = ref<DashboardOverview | null>(null)
const loading = ref(true)

onMounted(async () => {
  try {
    overview.value = await fetchDashboardOverview()
  } finally {
    loading.value = false
  }
})

const schoolTypeLabel = (type: string): string => ({
  university: t('大学'), middle: t('中学'), primary: t('小学'), vocational: t('职校'),
}[type] || type)

const shortcuts = [
  { title: '校园通知', desc: '发布与查看校内通知', path: '/notices', color: 'from-sky-500/20 to-cyan-500/5' },
  { title: '章程通告', desc: '制度文件与版本管理', path: '/regulations', color: 'from-indigo-500/20 to-violet-500/5' },
  { title: '课程表', desc: '排课、调课与课表查看', path: '/schedules', color: 'from-amber-500/20 to-orange-500/5' },
  { title: '组织架构', desc: '学院年级班级与成员', path: '/organizations', color: 'from-emerald-500/20 to-teal-500/5' },
]
</script>

<template>
  <section class="space-y-6" v-loading="loading">
    <div>
      <h2 class="text-xl font-semibold text-nf-text">{{ t('校务首页') }}</h2>
      <p class="mt-1 text-sm text-nf-muted">
        {{ overview?.schoolName || t('校务平台') }} · {{ overview ? schoolTypeLabel(overview.schoolType) : '' }} · {{ overview?.date || '' }}
      </p>
    </div>

    <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <div class="text-xs text-nf-muted">{{ t('学校类型') }}</div>
        <div class="mt-2 text-2xl font-semibold text-nf-text">{{ overview ? schoolTypeLabel(overview.schoolType) : '—' }}</div>
        <div class="mt-1 text-xs text-nf-muted">{{ t('学制') }} {{ overview?.educationSystem || '—' }} {{ t('年') }}</div>
      </div>
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <div class="text-xs text-nf-muted">{{ t('未读通知') }}</div>
        <div class="mt-2 text-2xl font-semibold text-sky-500">{{ overview?.unread ?? 0 }}</div>
        <div class="mt-1 text-xs text-nf-muted">{{ t('点击查看我的通知') }}</div>
      </div>
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <div class="text-xs text-nf-muted">{{ t('今日课程') }}</div>
        <div class="mt-2 text-2xl font-semibold text-nf-text">{{ overview?.todaySchedules ?? 0 }}</div>
        <div class="mt-1 text-xs text-nf-muted">{{ t('全校今日安排节次') }}</div>
      </div>
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <div class="text-xs text-nf-muted">{{ t('学期制度') }}</div>
        <div class="mt-2 text-2xl font-semibold text-nf-text">{{ overview?.termType === 'trimester' ? t('三学期') : t('两学期') }}</div>
        <div class="mt-1 text-xs text-nf-muted">{{ t('可在学校档案中调整') }}</div>
      </div>
    </div>

    <div>
      <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('快捷入口') }}</h3>
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <button
          v-for="item in shortcuts"
          :key="item.path"
          type="button"
          class="rounded-xl border border-nf-line bg-gradient-to-br p-5 text-left transition-transform hover:-translate-y-0.5"
          :class="item.color"
          @click="router.push(item.path)"
        >
          <div class="text-sm font-medium text-nf-text">{{ t(item.title) }}</div>
          <div class="mt-2 text-xs text-nf-muted">{{ t(item.desc) }}</div>
        </button>
      </div>
    </div>
  </section>
</template>
