<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage } from 'element-plus'
import { addComment, fetchTopicDetail, likeTopic } from '@/api'

const { t } = useI18n()

interface Topic {
  id: number
  title: string
  content: string
  author_name: string
  reply_count: number
  view_count: number
  like_count: number
  is_top: number
  status: string
  publish_time: string
}

interface Comment {
  id: number
  content: string
  author_name: string
  reply_time: string
  like_count: number
}

const topics = ref<Topic[]>([])
const loading = ref(false)
const keyword = ref('')
const detailVisible = ref(false)
const current = ref<Topic | null>(null)
const comments = ref<Comment[]>([])
const liked = ref(false)
const replyText = ref('')
const submitting = ref(false)

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const { listResource } = await import('@/api')
    const result = await listResource<Topic>('/api/cms/topics', {
      pageNum: 1,
      pageSize: 50,
      ...(keyword.value ? { keyword: keyword.value } : {}),
    })
    topics.value = result.records || []
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    loading.value = false
  }
}

onMounted(load)

const openDetail = async (topic: Topic): Promise<void> => {
  current.value = topic
  replyText.value = ''
  try {
    const data = await fetchTopicDetail(topic.id)
    current.value = (data.topic as Topic) || topic
    comments.value = (data.comments as Comment[]) || []
    liked.value = Boolean(data.liked)
    detailVisible.value = true
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const toggleLike = async (): Promise<void> => {
  if (!current.value) return
  try {
    const data = await likeTopic(current.value.id)
    liked.value = Boolean(data.liked)
    current.value.like_count = Math.max(0, (current.value.like_count || 0) + (liked.value ? 1 : -1))
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const submitReply = async (): Promise<void> => {
  if (!current.value || !replyText.value.trim()) {
    ElMessage.warning(t('请输入回复内容'))
    return
  }
  submitting.value = true
  try {
    await addComment(current.value.id, { content: replyText.value })
    replyText.value = ''
    ElMessage.success(t('已回复'))
    const data = await fetchTopicDetail(current.value.id)
    comments.value = (data.comments as Comment[]) || []
    current.value = (data.topic as Topic) || current.value
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('校园论坛') }}</h2>
        <p class="mt-1 text-xs text-nf-text-muted">{{ t('围绕校园生活的讨论区，支持回复与点赞') }}</p>
      </div>
      <div class="flex items-center gap-2">
        <el-input
          v-model="keyword"
          class="w-56"
          clearable
          :placeholder="t('搜索话题')"
          @keyup.enter="load"
          @clear="load"
        />
        <el-button :loading="loading" @click="load">{{ t('搜索') }}</el-button>
      </div>
    </div>

    <div class="space-y-3">
      <article
        v-for="topic in topics"
        :key="topic.id"
        class="rounded-xl border border-nf-border bg-nf-card p-4"
      >
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <el-tag v-if="topic.is_top" size="small" type="danger" effect="plain">
                {{ t('置顶') }}
              </el-tag>
              <h3 class="truncate text-sm font-medium text-nf-text">{{ topic.title }}</h3>
            </div>
            <p class="mt-1.5 line-clamp-2 text-xs text-nf-text-muted">
              {{ topic.content || t('暂无内容') }}
            </p>
            <p class="mt-2 text-xs text-nf-text-muted">
              {{ topic.author_name || t('匿名') }} ·
              {{ topic.publish_time || '' }} ·
              {{ t('回复') }} {{ topic.reply_count ?? 0 }} ·
              {{ t('浏览') }} {{ topic.view_count ?? 0 }} ·
              {{ t('点赞') }} {{ topic.like_count ?? 0 }}
            </p>
          </div>
          <el-button link type="primary" @click="openDetail(topic)">{{ t('查看详情') }}</el-button>
        </div>
      </article>

      <el-empty v-if="!loading && !topics.length" :description="t('暂无话题')" />
    </div>

    <el-dialog v-model="detailVisible" :title="current?.title || t('话题详情')" width="min(94vw, 640px)">
      <div v-if="current" class="space-y-4">
        <p class="whitespace-pre-wrap text-sm text-nf-text">{{ current.content }}</p>
        <div class="flex items-center gap-3 text-xs text-nf-text-muted">
          <span>{{ current.author_name || t('匿名') }}</span>
          <span>{{ t('回复') }} {{ current.reply_count ?? 0 }}</span>
          <span>{{ t('浏览') }} {{ current.view_count ?? 0 }}</span>
        </div>

        <el-divider />

        <div class="space-y-2">
          <p class="text-sm font-medium text-nf-text">{{ t('全部回复') }}</p>
          <div
            v-for="comment in comments"
            :key="comment.id"
            class="rounded-lg bg-nf-bg-subtle px-3 py-2"
          >
            <p class="text-sm text-nf-text">{{ comment.content }}</p>
            <p class="mt-1 text-xs text-nf-text-muted">
              {{ comment.author_name || t('匿名') }} · {{ comment.reply_time || '' }}
            </p>
          </div>
          <el-empty v-if="!comments.length" :description="t('暂无回复')" :image-size="60" />
        </div>

        <div class="space-y-2">
          <el-input
            v-model="replyText"
            type="textarea"
            :rows="3"
            :placeholder="t('写下你的看法…')"
          />
          <div class="flex justify-end gap-2">
            <el-button @click="toggleLike">{{ liked ? t('已点赞') : t('点赞') }}</el-button>
            <el-button type="primary" :loading="submitting" @click="submitReply">
              {{ t('发表回复') }}
            </el-button>
          </div>
        </div>
      </div>
    </el-dialog>
  </section>
</template>
