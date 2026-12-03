<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { createNotice, getNotice, listOrgs, listUserOptions, updateNotice } from '../api'
import type { AudienceItem, OrgItem } from '../types'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const saving = ref(false)
const noticeId = Number(route.query.id || 0)
const allFlag = ref(true)
const orgOptions = ref<Array<{ value: number; label: string }>>([])
const userOptions = ref<Array<{ value: number; label: string }>>([])
const form = reactive<Record<string, unknown>>({
  title: '', contentMd: '', category: 'general', publishMode: 'PUBLISHED',
  publishAt: '', expireAt: '', topFlag: false, orgIds: [], roleIds: [], userIds: [], excludeOrgIds: [],
})

const typeLabel = (type: string): string => ({ college: '学院', major: '专业', grade: '年级', class: '班级', dept: '部门' }[type] || type)
const flatten = (items: OrgItem[]): OrgItem[] => items.flatMap((item) => [item, ...flatten(item.children || [])])

onMounted(async () => {
  try {
    const [orgs, users] = await Promise.all([listOrgs(), listUserOptions()])
    orgOptions.value = flatten(orgs.tree || []).map((item) => ({
      value: item.id, label: `${item.orgName}（${t(typeLabel(item.orgType))}）`,
    }))
    userOptions.value = (users || []).map((item) => ({ value: Number(item.value), label: item.label }))
  } catch {
    // 受众候选失败时仍可手工填写角色 ID
  }
  if (noticeId) {
    try {
      const notice = await getNotice(noticeId)
      Object.assign(form, {
        title: notice.title, contentMd: notice.contentMd, category: notice.category,
        publishAt: notice.publishAt, expireAt: notice.expireAt, topFlag: notice.topFlag,
        publishMode: notice.status === 'SCHEDULED' ? 'SCHEDULED' : 'PUBLISHED',
      })
      const audience: AudienceItem[] = notice.audience || []
      allFlag.value = audience.some((item) => item.targetType === 'ALL')
      form.orgIds = audience.filter((item) => item.targetType === 'ORG' && !item.excludeFlag).map((item) => item.targetId)
      form.excludeOrgIds = audience.filter((item) => item.targetType === 'ORG' && item.excludeFlag).map((item) => item.targetId)
      form.roleIds = audience.filter((item) => item.targetType === 'ROLE').map((item) => item.targetId)
      form.userIds = audience.filter((item) => item.targetType === 'USER').map((item) => item.targetId)
    } catch (error) {
      ElMessage.error((error as Error).message)
    }
  }
})

const buildAudience = (): AudienceItem[] => {
  const rows: AudienceItem[] = []
  if (allFlag.value) rows.push({ targetType: 'ALL', targetId: 0, excludeFlag: false })
  for (const id of (form.orgIds as number[]) || []) rows.push({ targetType: 'ORG', targetId: id, excludeFlag: false })
  for (const id of (form.excludeOrgIds as number[]) || []) rows.push({ targetType: 'ORG', targetId: id, excludeFlag: true })
  for (const id of (form.roleIds as number[]) || []) rows.push({ targetType: 'ROLE', targetId: id, excludeFlag: false })
  for (const id of (form.userIds as number[]) || []) rows.push({ targetType: 'USER', targetId: id, excludeFlag: false })
  return rows
}

const submit = async (): Promise<void> => {
  if (!form.title || !form.contentMd) {
    ElMessage.warning(t('请填写标题与正文'))
    return
  }
  saving.value = true
  try {
    const payload = {
      title: form.title, contentMd: form.contentMd, category: form.category,
      publishAt: form.publishMode === 'SCHEDULED' ? form.publishAt : null,
      expireAt: form.expireAt, topFlag: !!form.topFlag,
      status: form.publishMode, audience: buildAudience(),
    }
    if (noticeId) await updateNotice(noticeId, payload)
    else await createNotice(payload)
    ElMessage.success(t('已保存'))
    router.push('/notices')
  } catch (error) {
    ElMessage.error((error as Error).message)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex items-center justify-between">
      <h2 class="text-lg font-medium text-nf-text">{{ noticeId ? t('编辑通知') : t('发布通知') }}</h2>
      <el-button @click="router.back()">{{ t('返回') }}</el-button>
    </div>

    <div class="grid gap-4 lg:grid-cols-[1fr_360px]">
      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <el-form label-position="top">
          <el-form-item :label="t('标题')" required><el-input v-model="form.title" maxlength="200" /></el-form-item>
          <div class="grid grid-cols-2 gap-4">
            <el-form-item :label="t('分类')">
              <el-input v-model="form.category" placeholder="general" />
            </el-form-item>
            <el-form-item :label="t('发布方式')">
              <el-select v-model="form.publishMode" class="w-full">
                <el-option value="PUBLISHED" :label="t('立即发布')" />
                <el-option value="SCHEDULED" :label="t('定时发布')" />
                <el-option value="DRAFT" :label="t('保存草稿')" />
              </el-select>
            </el-form-item>
          </div>
          <div v-if="form.publishMode === 'SCHEDULED'" class="grid grid-cols-2 gap-4">
            <el-form-item :label="t('发布时间')">
              <el-date-picker v-model="form.publishAt" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" class="w-full" />
            </el-form-item>
          </div>
          <el-form-item :label="t('截止时间')">
            <el-date-picker v-model="form.expireAt" type="datetime" value-format="YYYY-MM-DD HH:mm:ss" class="w-full" />
          </el-form-item>
          <el-form-item :label="t('正文（Markdown）')" required>
            <el-input v-model="form.contentMd" type="textarea" :rows="14" />
          </el-form-item>
          <el-form-item :label="t('置顶')"><el-switch v-model="form.topFlag" /></el-form-item>
        </el-form>
        <el-button type="primary" :loading="saving" @click="submit">{{ t('保存') }}</el-button>
      </div>

      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <h3 class="mb-4 text-sm font-medium text-nf-text">{{ t('发布范围') }}</h3>
        <div class="space-y-4">
          <div class="flex items-center justify-between">
            <span class="text-sm text-nf-text">{{ t('全校可见') }}</span>
            <el-switch v-model="allFlag" />
          </div>
          <div>
            <div class="mb-2 text-xs text-nf-muted">{{ t('指定组织') }}</div>
            <el-select v-model="form.orgIds" multiple filterable collapse-tags :placeholder="t('学院/年级/班级')" class="w-full">
              <el-option v-for="item in orgOptions" :key="item.value" :value="item.value" :label="item.label" />
            </el-select>
          </div>
          <div>
            <div class="mb-2 text-xs text-nf-muted">{{ t('排除组织') }}</div>
            <el-select v-model="form.excludeOrgIds" multiple filterable collapse-tags :placeholder="t('例如全院除某班')" class="w-full">
              <el-option v-for="item in orgOptions" :key="item.value" :value="item.value" :label="item.label" />
            </el-select>
          </div>
          <div>
            <div class="mb-2 text-xs text-nf-muted">{{ t('指定用户 ID') }}</div>
            <el-select v-model="form.userIds" multiple filterable collapse-tags :placeholder="t('按用户发布')" class="w-full">
              <el-option v-for="item in userOptions" :key="item.value" :value="item.value" :label="item.label" />
            </el-select>
          </div>
          <div>
            <div class="mb-2 text-xs text-nf-muted">{{ t('指定角色 ID') }}</div>
            <el-select v-model="form.roleIds" multiple filterable allow-create default-first-option :placeholder="t('输入角色 ID 后回车')" class="w-full" />
          </div>
          <p class="text-[11px] leading-5 text-nf-muted">{{ t('多类受众任一命中即可见；排除项优先级更高') }}</p>
        </div>
      </div>
    </div>
  </section>
</template>
