<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchCalendar } from '@/api'

const { t } = useI18n()

interface ScheduleRow {
  id: number
  schedule_title: string
  schedule_type: string
  start_time: string
  end_time: string
  content: string
}

interface HolidayRow {
  holiday_name: string
  holiday_date: string
  holiday_type: string
  day_type: string
}

const month = ref(new Date().toISOString().slice(0, 7))
const schedules = ref<ScheduleRow[]>([])
const holidays = ref<HolidayRow[]>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchCalendar(month.value)
    schedules.value = (data.schedules as ScheduleRow[]) || []
    holidays.value = (data.holidays as HolidayRow[]) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)

/** 月度日程：tvue-crud 纯只读。 */
const scheduleOption = {
  addBtn: false,
  editBtn: false,
  delBtn: false,
  menu: false,
  column: [
    { label: t('日程标题'), prop: 'schedule_title', minWidth: 180, overHidden: true },
    { label: t('类型'), prop: 'schedule_type', width: 120 },
    { label: t('开始时间'), prop: 'start_time', width: 170 },
    { label: t('结束时间'), prop: 'end_time', width: 170 },
    { label: t('说明'), prop: 'content', minWidth: 180, overHidden: true },
  ],
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('校历日程') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('按月查看校园日程安排与节假日') }}</p>
      </div>
      <div class="flex items-center gap-2">
        <el-date-picker
          v-model="month"
          type="month"
          value-format="YYYY-MM"
          class="!w-40"
          @change="load"
        />
        <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
      </div>
    </div>

    <div class="grid gap-4 lg:grid-cols-[1fr_320px]">
      <article class="rounded-xl bg-nf-card" v-loading="loading">
        <tvue-crud :option="scheduleOption" :data="schedules" />
      </article>

      <article class="rounded-xl bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('节假日安排') }}</h3>
        <el-empty v-if="!holidays.length" :description="t('本月无节假日')" :image-size="60" />
        <ul v-else class="space-y-2">
          <li
            v-for="holiday in holidays"
            :key="holiday.holiday_date"
            class="rounded-lg bg-nf-bg-subtle px-3 py-2"
          >
            <p class="text-sm text-nf-text">{{ holiday.holiday_name }}</p>
            <p class="mt-0.5 text-xs text-nf-text-muted">
              {{ holiday.holiday_date }} · {{ holiday.day_type === 'DAY_OFF' ? t('放假') : t('调休上班') }}
            </p>
          </li>
        </ul>
      </article>
    </div>
  </section>
</template>
