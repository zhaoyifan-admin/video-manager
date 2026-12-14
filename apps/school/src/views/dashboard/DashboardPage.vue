<script setup lang="ts">
import {computed, onMounted, ref} from 'vue'
import {useRouter} from 'vue-router'
import {useI18n} from 'vue-i18n'
import {type DashboardData, fetchDashboard} from '@/api'
import AppIcon from '@/components/AppIcon.vue'

const { t } = useI18n()
const router = useRouter()
const data = ref<DashboardData | null>(null)
const loading = ref(true)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    data.value = await fetchDashboard()
  } catch {
    data.value = null
  } finally {
    loading.value = false
  }
}

onMounted(load)

const cards = computed(() => {
  const stats = data.value?.stats
  if (!stats) return []
  return [
    // 图标语义 + 色块配色（与主系统工作台 wb-stat 同口径）；bg 为卡片浅色底（alpha .07），warn/danger 走主题语义变量，双主题自适应
    { label: t('在校学生'), value: stats.students, icon: 'el-icon-user', color: '#409eff', tint: 'rgba(64, 158, 255, .12)', bg: 'rgba(64, 158, 255, .07)', tone: 'primary' },
    { label: t('在职教师'), value: stats.teachers, icon: 'el-icon-avatar', color: '#67c23a', tint: 'rgba(103, 194, 58, .12)', bg: 'rgba(103, 194, 58, .07)', tone: 'primary' },
    { label: t('教学班级'), value: stats.classes, icon: 'el-icon-management', color: '#7c5cff', tint: 'rgba(124, 92, 255, .12)', bg: 'rgba(124, 92, 255, .07)', tone: 'primary' },
    { label: t('校园空间'), value: stats.spaces, icon: 'el-icon-office-building', color: '#13a8a8', tint: 'rgba(19, 168, 168, .12)', bg: 'rgba(19, 168, 168, .07)', tone: 'primary' },
    { label: t('课表安排'), value: stats.schedules, icon: 'el-icon-calendar', color: '#d48806', tint: 'rgba(212, 136, 6, .12)', bg: 'rgba(212, 136, 6, .07)', tone: 'primary' },
    { label: t('资产台账'), value: stats.assets, icon: 'el-icon-box', color: '#1d5fa8', tint: 'rgba(29, 95, 168, .12)', bg: 'rgba(29, 95, 168, .07)', tone: 'primary' },
    { label: t('待处理报修'), value: stats.pendingRepairs, icon: 'el-icon-tools', color: 'var(--nf-warn-text)', tint: 'var(--nf-warn-bg)', bg: 'var(--nf-warn-bg)', tone: 'warn' },
    { label: t('未处理预警'), value: stats.pendingWarnings, icon: 'el-icon-warning', color: 'var(--nf-danger-text)', tint: 'var(--nf-danger-bg)', bg: 'var(--nf-danger-bg)', tone: 'danger' },
    { label: t('我的待办'), value: stats.todoTasks, icon: 'el-icon-finished', color: 'var(--nf-warn-text)', tint: 'var(--nf-warn-bg)', bg: 'var(--nf-warn-bg)', tone: 'warn' },
    { label: t('发布公告'), value: stats.myNotices, icon: 'el-icon-bell', color: '#409eff', tint: 'rgba(64, 158, 255, .12)', bg: 'rgba(64, 158, 255, .07)', tone: 'primary' },
  ]
})

const go = (path: string): void => {
  void router.push(path)
}

const weekdayText = (value: unknown): string => {
  const names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  const index = Number(value)
  return names[index - 1] || ''
}
</script>

<template>
  <section class="space-y-2 overflow-auto w-full h-full">
    <header class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('智慧校园工作台') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">
          <template v-if="data?.term">
            {{ t('当前学期') }}：{{ data.term.term_name }}
          </template>
          <template v-else>{{ t('尚未设置当前学期') }}</template>
        </p>
      </div>
      <el-button :loading="loading" @click="load">
        {{ t('刷新') }}
      </el-button>
    </header>

    <el-skeleton v-if="loading && !data" :rows="4" animated />

    <template v-else>
      <div class="grid grid-cols-2 gap-2 lg:grid-cols-5">
        <article
          v-for="card in cards"
          :key="card.label"
          class="flex items-center gap-2 rounded-xl px-4 py-3.5 transition duration-200 hover:-translate-y-0.5 hover:shadow-lg"
          :style="{ background: card.bg }"
        >
          <span
            class="grid h-9 w-9 flex-none place-items-center rounded-[9px]"
            :style="{ color: card.color, background: card.tint }"
          >
            <AppIcon :name="card.icon" :size="18" />
          </span>
          <div class="min-w-0">
            <p class="truncate text-xs text-nf-text-muted font-bold">{{ card.label }}</p>
            <p
              class="mt-0.5 text-xl font-medium leading-7 tabular-nums"
              :class="{
                'text-[var(--nf-warn-text)]': card.tone === 'warn',
                'text-[var(--nf-danger-text)]': card.tone === 'danger',
                'text-nf-text': card.tone === 'primary',
              }"
            >
              {{ card.value ?? 0 }}
            </p>
          </div>
        </article>
      </div>

      <div class="grid gap-2 lg:grid-cols-3">
        <article class="rounded-xl bg-nf-card p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-sm font-medium text-nf-text">{{ t('我的待办') }}</h3>
            <el-link type="primary" :underline="false" @click="go('/portal/todo')">
              {{ t('全部') }}
            </el-link>
          </div>
          <el-empty v-if="!data?.todos?.length" :description="t('暂无待办')" :image-size="60" />
          <ul v-else class="space-y-2">
            <li
              v-for="todo in data.todos"
              :key="String(todo.id)"
              class="flex items-center justify-between gap-2 rounded-lg bg-nf-bg-subtle px-3 py-2"
            >
              <div class="min-w-0">
                <p class="truncate text-sm text-nf-text">{{ todo.task_name }}</p>
                <p class="mt-0.5 truncate text-xs text-nf-text-muted">{{ todo.biz_title }}</p>
              </div>
              <el-button link type="primary" @click="go('/portal/todo')">
                {{ t('处理') }}
              </el-button>
            </li>
          </ul>
        </article>

        <article class="rounded-xl bg-nf-card p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-sm font-medium text-nf-text">{{ t('今日课表') }}</h3>
            <el-link type="primary" :underline="false" @click="go('/academic/schedules')">
              {{ t('课表') }}
            </el-link>
          </div>
          <el-empty v-if="!data?.todaySchedule?.length" :description="t('今日无课')" :image-size="60" />
          <ul v-else class="space-y-2">
            <li
              v-for="row in data.todaySchedule"
              :key="String(row.id)"
              class="rounded-lg bg-nf-bg-subtle px-3 py-2"
            >
              <div class="flex items-center justify-between gap-2">
                <p class="truncate text-sm text-nf-text">{{ row.course_name || t('未命名课程') }}</p>
                <span class="shrink-0 text-xs text-nf-text-muted">
                  {{ weekdayText(row.weekday) }} {{ row.period_name || row.period_seq }}
                </span>
              </div>
              <p class="mt-0.5 truncate text-xs text-nf-text-muted">
                {{ row.class_name || '—' }} · {{ row.space_name || t('待定教室') }}
              </p>
            </li>
          </ul>
        </article>

        <article class="rounded-xl bg-nf-card p-4">
          <div class="mb-3 flex items-center justify-between">
            <h3 class="text-sm font-medium text-nf-text">{{ t('最新公告') }}</h3>
            <el-link type="primary" :underline="false" @click="go('/cms/notices')">
              {{ t('全部') }}
            </el-link>
          </div>
          <el-empty v-if="!data?.notices?.length" :description="t('暂无公告')" :image-size="60" />
          <ul v-else class="space-y-2">
            <li
              v-for="notice in data.notices"
              :key="String(notice.id)"
              class="rounded-lg bg-nf-bg-subtle px-3 py-2"
            >
              <div class="flex items-center gap-2">
                <el-tag v-if="notice.topFlag" size="small" type="danger" effect="plain">
                  {{ t('置顶') }}
                </el-tag>
                <p class="truncate text-sm text-nf-text">{{ notice.notice_title }}</p>
              </div>
              <p class="mt-0.5 text-xs text-nf-text-muted">
                {{ notice.publish_date }} · {{ t('浏览') }} {{ notice.view_count ?? 0 }}
              </p>
            </li>
          </ul>
        </article>
      </div>

      <article class="rounded-xl bg-nf-card p-4">
        <div class="mb-3 flex items-center justify-between">
          <h3 class="text-sm font-medium text-nf-text">{{ t('校园论坛热帖') }}</h3>
          <el-link type="primary" :underline="false" @click="go('/cms/topics')">
            {{ t('进入论坛') }}
          </el-link>
        </div>
        <el-empty v-if="!data?.hotTopics?.length" :description="t('暂无话题')" :image-size="60" />
        <div v-else class="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
          <div
            v-for="topic in data.hotTopics"
            :key="String(topic.id)"
            class="rounded-lg bg-nf-bg-subtle px-3 py-2"
          >
            <p class="truncate text-sm text-nf-text">{{ topic.title }}</p>
            <p class="mt-0.5 text-xs text-nf-text-muted">
              {{ topic.author_name || t('匿名') }} ·
              {{ t('回复') }} {{ topic.reply_count ?? 0 }} ·
              {{ t('点赞') }} {{ topic.like_count ?? 0 }}
            </p>
          </div>
        </div>
      </article>
    </template>
  </section>
</template>
