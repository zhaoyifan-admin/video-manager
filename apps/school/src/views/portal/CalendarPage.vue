<script setup lang="ts">
import { computed, onMounted, reactive, ref, type ComputedRef, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createResource,
  deleteResource,
  fetchCalendar,
  fetchResources,
  updateResource,
  type ResourceMeta,
} from '@/api'
import { useCrudSearch } from '@/utils/crud'
import { hasPermission } from '@/utils/permission'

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

/** 月份查询条件单一真源：v-model:search 绑 crud 内置搜索区（month 为 hide:true 虚拟搜索列），默认当月。 */
const search = reactive<Record<string, unknown>>({
  month: new Date().toISOString().slice(0, 7),
})
const schedules = ref<ScheduleRow[]>([])
const holidays = ref<HolidayRow[]>([])
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const month = String(search.month || new Date().toISOString().slice(0, 7))
    const data = await fetchCalendar(month)
    schedules.value = (data.schedules as ScheduleRow[]) || []
    holidays.value = (data.holidays as HolidayRow[]) || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

// 首载、内置搜索区、内置刷新按钮统一走 crud 内置链路：
// @on-load 首载；月份为虚拟搜索列（search-change/search-reset，重置回落当月）；
// 内置刷新按钮仅 emit refresh-change（源码核实无内部重拉），绑 onLoad 完成重拉；done 由 useCrudSearch 内部必调。
const { onLoad, onSearchChange, onSearchReset } = useCrudSearch(load, undefined, search)

/** 月度日程：tvue-crud 可管理（新增/编辑/删除走组件内置 row 弹窗，写入 cal_schedule 台账通用接口）。
 *  查询条件走 crud 内置搜索区：month 为 hide:true 虚拟搜索列（type:'month' 月选择器）；
 *  刷新走内置 refreshBtn（默认开启），refresh-change 事件接 onLoad 重拉；
 *  提醒分钟/内容仅进表单（hide:true 不占表格列）；类型/状态列内置 dicData 值转文案。 */
const scheduleOption = {
  card: true,
  menu: true,
  menuWidth: 110,
  searchMenuSpan: 6,
  column: [
    { label: t('月份'), prop: 'month', hide: true, search: true, type: 'month', valueFormat: 'YYYY-MM' },
    { label: t('日程标题'), prop: 'schedule_title', minWidth: 180, overHidden: true, required: true },
    {
      label: t('类型'),
      prop: 'schedule_type',
      width: 110,
      type: 'select',
      dicData: [
        { value: 'CLASS', label: t('课程') },
        { value: 'EXAM', label: t('考试') },
        { value: 'ACTIVITY', label: t('活动') },
        { value: 'MEETING', label: t('会议') },
        { value: 'DEADLINE', label: t('截止') },
        { value: 'OTHER', label: t('其他') },
      ],
      value: 'OTHER',
      required: true,
    },
    { label: t('开始时间'), prop: 'start_time', width: 160, type: 'datetime', valueFormat: 'YYYY-MM-DD HH:mm:ss', required: true },
    { label: t('结束时间'), prop: 'end_time', width: 160, type: 'datetime', valueFormat: 'YYYY-MM-DD HH:mm:ss', required: true },
    {
      label: t('状态'),
      prop: 'status',
      width: 100,
      type: 'select',
      dicData: [
        { value: 'DRAFT', label: t('草稿') },
        { value: 'PUBLISHED', label: t('已发布') },
        { value: 'CANCELED', label: t('已取消') },
      ],
      value: 'PUBLISHED',
      required: true,
    },
    { label: t('提前提醒(分钟)'), prop: 'remind_before', hide: true, type: 'number', value: 0 },
    { label: t('说明'), prop: 'content', hide: true, type: 'textarea', overHidden: true },
  ],
}

/** 节假日列表：tvue-crud 可管理（新增/编辑/删除走组件内置 row 弹窗，写入 cal_holiday 台账通用接口）。
 *  窄面板紧凑配置：关卡片壳/搜索/刷新/列设置（刷新由页面 on-load 统一承担）；
 *  节假日类别/天数/说明仅进表单（hide:true 不占表格列）。
 *  day_type 取值与表定义一致：OFF 放假 / WORK 调休上班（修正旧 DAY_OFF/WORKDAY 错值）。 */
const holidayOption = {
  card: false,
  menu: true,
  menuWidth: 110,
  searchShow: false,
  refreshBtn: false,
  columnBtn: false,
  gridBtn: false,
  queryViewBtn: false,
  dataToolsBtn: false,
  column: [
    { label: t('节假日'), prop: 'holiday_name', minWidth: 110, overHidden: true, required: true },
    { label: t('日期'), prop: 'holiday_date', width: 100, type: 'date', valueFormat: 'YYYY-MM-DD', required: true },
    {
      label: t('类型'),
      prop: 'day_type',
      width: 90,
      type: 'select',
      dicData: [
        { value: 'OFF', label: t('放假') },
        { value: 'WORK', label: t('调休上班') },
      ],
      required: true,
    },
    {
      label: t('节假日类别'),
      prop: 'holiday_type',
      hide: true,
      type: 'select',
      dicData: [
        { value: 'LEGAL', label: t('法定节假日') },
        { value: 'TRADITIONAL', label: t('传统节日') },
        { value: 'SCHOOL', label: t('校庆') },
        { value: 'SPECIAL', label: t('特殊安排') },
      ],
      value: 'LEGAL',
      required: true,
    },
    { label: t('天数'), prop: 'days', hide: true, type: 'number', value: 1 },
    { label: t('说明'), prop: 'description', hide: true, type: 'textarea', overHidden: true },
  ],
}

/** 台账资源：URL 与写权限码来自资源目录（/meta/resources），与 SchoolResourcePage 同源。 */
const scheduleMeta = ref<ResourceMeta | null>(null)
const holidayMeta = ref<ResourceMeta | null>(null)

const scheduleUrl = computed(() => scheduleMeta.value?.url || '')
const holidayUrl = computed(() => holidayMeta.value?.url || '')

const resourcePermission = (meta: Ref<ResourceMeta | null>) => (key: string): boolean => {
  const codes = meta.value?.permissions
  if (!codes) return true
  const code =
    key === 'addBtn' ? codes.create :
    key === 'editBtn' ? codes.update :
    key === 'delBtn' ? codes.delete : null
  return code ? hasPermission(code) : true
}

const schedulePermission = resourcePermission(scheduleMeta)
const holidayPermission = resourcePermission(holidayMeta)

onMounted(async () => {
  try {
    const all = await fetchResources()
    scheduleMeta.value = all.find((item) => item.name === 'cal_schedule') || null
    holidayMeta.value = all.find((item) => item.name === 'cal_holiday') || null
  } catch {
    scheduleMeta.value = null
    holidayMeta.value = null
  }
})

const stripResource = (form: Record<string, unknown>): Record<string, unknown> => {
  const payload = { ...form }
  ;['id', 'create_by', 'create_time', 'update_by', 'update_time', 'customer_id', 'del_flag'].forEach(
    (key) => delete payload[key],
  )
  return payload
}

/** 通用资源写入工厂：日程与节假日共用同一套 row 弹窗提交链路，保存/删除后 onLoad 按月重拉。 */
const makeSave = (url: ComputedRef<string>, label: string) =>
  async (form: Record<string, unknown>, done: () => void, loading?: () => void): Promise<void> => {
    if (!url.value) {
      ElMessage.error(t(`${label}台账资源未登记，无法新增`))
      loading?.()
      return
    }
    try {
      await createResource(url.value, stripResource(form))
      ElMessage.success(t('已新增'))
      done()
      await onLoad(undefined)
    } catch (error) {
      ElMessage.error((error as Error).message)
      loading?.()
    }
  }

const makeUpdate = (url: ComputedRef<string>, label: string) =>
  async (form: Record<string, unknown> & { id: number }, _index: number, done: () => void, loading?: () => void): Promise<void> => {
    if (!url.value) {
      ElMessage.error(t(`${label}台账资源未登记，无法修改`))
      loading?.()
      return
    }
    try {
      await updateResource(url.value, form.id, stripResource(form))
      ElMessage.success(t('已更新'))
      done()
      await onLoad(undefined)
    } catch (error) {
      ElMessage.error((error as Error).message)
      loading?.()
    }
  }

const makeDel = (url: ComputedRef<string>, label: string) =>
  async (row: Record<string, unknown> & { id: number }, done: () => void): Promise<void> => {
    try {
      await ElMessageBox.confirm(t(`确认删除该${label}？`), t('提示'), { type: 'warning' })
    } catch {
      return
    }
    try {
      await deleteResource(url.value, row.id)
      ElMessage.success(t('已删除'))
      done()
      await onLoad(undefined)
    } catch (error) {
      if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
    }
  }

const onScheduleSave = makeSave(scheduleUrl, '校历日程')
const onScheduleUpdate = makeUpdate(scheduleUrl, '校历日程')
const onScheduleDel = makeDel(scheduleUrl, '校历日程')

const onHolidaySave = makeSave(holidayUrl, '节假日')
const onHolidayUpdate = makeUpdate(holidayUrl, '节假日')
const onHolidayDel = makeDel(holidayUrl, '节假日')
</script>

<template>
  <section class="space-y-2">
    <div>
      <h2 class="text-lg font-medium text-nf-text">{{ t('校历日程') }}</h2>
      <p class="mt-1 text-xs text-nf-text-muted">{{ t('按月查看校园日程安排与节假日') }}</p>
    </div>

    <div class="grid gap-2 lg:grid-cols-[1fr_320px]">
      <article class="rounded-xl" v-loading="loading">
        <tvue-crud
          :option="scheduleOption"
          :data="schedules"
          v-model:search="search"
          :permission="schedulePermission"
          @on-load="onLoad"
          @search-change="onSearchChange"
          @search-reset="onSearchReset"
          @refresh-change="onLoad"
          @row-save="onScheduleSave"
          @row-update="onScheduleUpdate"
          @row-del="onScheduleDel"
        />
      </article>

      <article class="rounded-xl bg-nf-card p-4">
        <h3 class="mb-3 text-sm font-medium text-nf-text">{{ t('节假日安排') }}</h3>
        <!-- 列表数据由日程 on-load 一并拉取（此处不绑 @on-load 防双首载）；新增/编辑/删除走组件内置 row 弹窗，保存后 onLoad 按月重拉 -->
        <tvue-crud
          :option="holidayOption"
          :data="holidays"
          :permission="holidayPermission"
          @row-save="onHolidaySave"
          @row-update="onHolidayUpdate"
          @row-del="onHolidayDel"
        />
      </article>
    </div>
  </section>
</template>
