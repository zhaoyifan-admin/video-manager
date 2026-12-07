<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { fetchMessages } from '@/api'

const { t } = useI18n()

interface MessageRow {
  id: number
  title: string
  content: string
  send_time: string
  read_time: string
  status: string
}

const rows = ref<MessageRow[]>([])
const unread = ref(0)
const loading = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await fetchMessages()
    rows.value = (data.records as MessageRow[]) || []
    unread.value = Number(data.unread || 0)
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('消息中心') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">
          {{ t('站内消息与通知的回执状态') }}
          <span v-if="unread" class="ml-1 text-[var(--nf-warn-text)]">{{ unread }} {{ t('条未读') }}</span>
        </p>
      </div>
      <el-button :loading="loading" @click="load">{{ t('刷新') }}</el-button>
    </div>

    <div class="space-y-3">
      <article
        v-for="row in rows"
        :key="row.id"
        class="rounded-xl border border-nf-border bg-nf-card p-4"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <h3 class="truncate text-sm font-medium text-nf-text">
              <span v-if="!row.read_time" class="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[var(--nf-danger-text)]" />
              {{ row.title }}
            </h3>
            <p class="mt-1.5 whitespace-pre-wrap text-xs text-nf-text-muted">{{ row.content }}</p>
            <p class="mt-2 text-xs text-nf-text-muted">
              {{ row.send_time }}
              <span v-if="row.read_time" class="ml-2">{{ t('已读') }} {{ row.read_time }}</span>
            </p>
          </div>
          <el-tag v-if="!row.read_time" size="small" type="warning" effect="plain">
            {{ t('未读') }}
          </el-tag>
        </div>
      </article>
      <el-empty v-if="!loading && !rows.length" :description="t('暂无消息')" />
    </div>
  </section>
</template>
