<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  assignOrgMembers, createOrg, createParentLink, createTerm, deleteOrg, deleteParentLink,
  listOrgMembers, listOrgs, listParentLinks, listTerms, listUserOptions, updateOrg, updateTerm,
} from '../api'
import type { OrgItem, OrgMember, OptionItem, TermItem } from '../types'
import { can } from '../utils/permission'

const { t } = useI18n()
const loading = ref(false)
const tree = ref<OrgItem[]>([])
const flat = ref<OrgItem[]>([])
const selected = ref<OrgItem | null>(null)
const keyword = ref('')

const typeLabel = (type: string): string => ({
  college: '学院', major: '专业', grade: '年级', class: '班级', dept: '行政部门',
}[type] || type)

const orgDialog = ref(false)
const orgForm = reactive<Record<string, unknown>>({})
const editing = ref(false)

const memberDialog = ref(false)
const members = ref<OrgMember[]>([])
const userOptions = ref<OptionItem[]>([])
const selectedUsers = ref<number[]>([])
const memberType = ref('STUDENT')

const termDialog = ref(false)
const terms = ref<TermItem[]>([])
const termForm = reactive<Record<string, unknown>>({})

const parentDialog = ref(false)
const parentLinks = ref<Array<Record<string, unknown> & { id: number }>>([])
const parentForm = reactive<Record<string, unknown>>({ parentUserId: 0, studentUserId: 0, relation: 'parent' })

const parentOptions = computed(() => [
  { value: 0, label: t('顶级组织') },
  ...flat.value.filter((item) => item.id !== Number(orgForm.id || 0)).map((item) => ({
    value: item.id, label: `${item.orgName}（${t(typeLabel(item.orgType))}）`,
  })),
])

const flatten = (items: OrgItem[]): OrgItem[] => items.flatMap((item) => [item, ...flatten(item.children || [])])

const load = async (): Promise<void> => {
  loading.value = true
  try {
    const [orgResult, termResult] = await Promise.all([listOrgs({ keyword: keyword.value }), listTerms()])
    tree.value = orgResult.tree || []
    flat.value = flatten(tree.value)
    terms.value = termResult.items || []
    if (selected.value) {
      selected.value = flat.value.find((item) => item.id === selected.value?.id) || null
    }
  } finally {
    loading.value = false
  }
}

onMounted(() => { void load() })

const onNodeClick = (node: OrgItem): void => { selected.value = node }

const openCreate = (parentId = 0): void => {
  editing.value = false
  Object.keys(orgForm).forEach((key) => delete orgForm[key])
  Object.assign(orgForm, { orgType: 'class', parentId, orgName: '', orgCode: '', sortNo: 0, status: true })
  orgDialog.value = true
}

const openEdit = (): void => {
  if (!selected.value) return
  editing.value = true
  Object.assign(orgForm, {
    id: selected.value.id, orgName: selected.value.orgName,
    orgCode: selected.value.orgCode, sortNo: selected.value.sortNo, status: selected.value.status,
  })
  orgDialog.value = true
}

const saveOrg = async (): Promise<void> => {
  try {
    if (editing.value) await updateOrg(Number(orgForm.id), orgForm)
    else await createOrg(orgForm)
    ElMessage.success(t('已保存'))
    orgDialog.value = false
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const removeOrg = async (): Promise<void> => {
  if (!selected.value) return
  try {
    await ElMessageBox.confirm(t('确认删除该组织？'), t('提示'), { type: 'warning' })
    await deleteOrg(selected.value.id)
    selected.value = null
    await load()
  } catch (error) {
    if ((error as Error).message !== 'cancel') ElMessage.error((error as Error).message)
  }
}

const openMembers = async (): Promise<void> => {
  if (!selected.value) return
  memberDialog.value = true
  const [memberResult, options] = await Promise.all([
    listOrgMembers(selected.value.id), listUserOptions(),
  ])
  members.value = memberResult.items || []
  userOptions.value = options
}

const saveMembers = async (): Promise<void> => {
  if (!selected.value) return
  try {
    await assignOrgMembers(selected.value.id, { userIds: selectedUsers.value, memberType: memberType.value })
    ElMessage.success(t('成员已更新'))
    memberDialog.value = false
    await load()
    await openMembers()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const openTerms = (): void => {
  Object.keys(termForm).forEach((key) => delete termForm[key])
  Object.assign(termForm, { termName: '', startDate: '', endDate: '', status: true })
  termDialog.value = true
}

const saveTerm = async (): Promise<void> => {
  try {
    if (termForm.startDate && termForm.endDate) {
      await createTerm(termForm)
      ElMessage.success(t('学期已新增'))
      await load()
    }
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const toggleTerm = async (term: TermItem): Promise<void> => {
  try {
    await updateTerm(term.id, { status: !term.status })
    await load()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const openParents = async (): Promise<void> => {
  parentDialog.value = true
  try {
    parentLinks.value = (await listParentLinks()).items || []
  } catch (error) { ElMessage.error((error as Error).message) }
}

const saveParent = async (): Promise<void> => {
  try {
    await createParentLink(parentForm)
    ElMessage.success(t('关联已新增'))
    await openParents()
  } catch (error) { ElMessage.error((error as Error).message) }
}

const removeParent = async (id: number): Promise<void> => {
  try {
    await deleteParentLink(id)
    await openParents()
  } catch (error) { ElMessage.error((error as Error).message) }
}
</script>

<template>
  <section class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 class="text-lg font-medium text-nf-text">{{ t('组织架构') }}</h2>
        <p class="mt-1 text-xs text-nf-muted">{{ t('大学：学院→专业→班级；中学：年级→班级') }}</p>
      </div>
      <div class="flex gap-2">
        <el-input v-model="keyword" :placeholder="t('搜索组织')" clearable class="w-48" @keyup.enter="load" />
        <el-button @click="load">{{ t('查询') }}</el-button>
        <el-button v-if="can('school:term:manage')" @click="openTerms">{{ t('学期管理') }}</el-button>
        <el-button v-if="can('school:org:member')" @click="openParents">{{ t('家长关联') }}</el-button>
        <el-button v-if="can('school:org:create')" type="primary" @click="openCreate()">{{ t('新增顶级') }}</el-button>
      </div>
    </div>

    <div class="grid gap-4 lg:grid-cols-[minmax(280px,380px)_1fr]" v-loading="loading">
      <div class="rounded-xl border border-nf-line bg-nf-card p-4">
        <el-tree
          :data="tree"
          node-key="id"
          :props="{ label: 'orgName', children: 'children' }"
          :expand-on-click-node="false"
          highlight-current
          @node-click="onNodeClick"
        >
          <template #default="{ data }">
            <div class="flex w-full items-center justify-between pr-2 text-sm">
              <span class="text-nf-text">{{ data.orgName }}</span>
              <span class="text-[10px] text-nf-muted">{{ t(typeLabel(data.orgType)) }}</span>
            </div>
          </template>
        </el-tree>
      </div>

      <div class="rounded-xl border border-nf-line bg-nf-card p-5">
        <template v-if="selected">
          <h3 class="text-base font-medium text-nf-text">{{ selected.orgName }}</h3>
          <div class="mt-3 grid gap-3 text-xs text-nf-muted sm:grid-cols-2">
            <div>{{ t('编码') }}：{{ selected.orgCode || '—' }}</div>
            <div>{{ t('类型') }}：{{ t(typeLabel(selected.orgType)) }}</div>
            <div>{{ t('成员数') }}：{{ selected.memberCount || 0 }}</div>
            <div>{{ t('关联部门') }}：{{ selected.deptId || '—' }}</div>
          </div>
          <div class="mt-6 flex flex-wrap gap-2">
            <el-button v-if="can('school:org:create')" @click="openCreate(selected.id)">{{ t('新增子级') }}</el-button>
            <el-button v-if="can('school:org:update')" @click="openEdit">{{ t('编辑') }}</el-button>
            <el-button v-if="can('school:org:member')" @click="openMembers">{{ t('成员') }}</el-button>
            <el-button v-if="can('school:org:delete')" type="danger" plain @click="removeOrg">{{ t('删除') }}</el-button>
          </div>
        </template>
        <div v-else class="grid h-40 place-items-center text-sm text-nf-muted">{{ t('请选择左侧组织节点') }}</div>
      </div>
    </div>

    <el-dialog v-model="orgDialog" :title="editing ? t('编辑组织') : t('新增组织')" width="480px">
      <el-form label-position="top">
        <el-form-item :label="t('组织名称')"><el-input v-model="orgForm.orgName" /></el-form-item>
        <el-form-item v-if="!editing" :label="t('组织类型')">
          <el-select v-model="orgForm.orgType" class="w-full">
            <el-option v-for="type in ['college','major','grade','class','dept']" :key="type" :value="type" :label="t(typeLabel(type))" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="!editing" :label="t('上级组织')">
          <el-select v-model="orgForm.parentId" class="w-full">
            <el-option v-for="item in parentOptions" :key="item.value" :value="item.value" :label="item.label" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('组织编码')"><el-input v-model="orgForm.orgCode" :disabled="editing" /></el-form-item>
        <el-form-item :label="t('排序')"><el-input-number v-model.number="orgForm.sortNo" :min="0" class="w-full" /></el-form-item>
        <el-form-item :label="t('状态')"><el-switch v-model="orgForm.status" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="orgDialog = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="saveOrg">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="memberDialog" :title="t('组织成员')" width="520px">
      <div class="mb-3 flex items-center gap-3">
        <el-select v-model="memberType" class="w-36">
          <el-option value="STUDENT" :label="t('学生')" />
          <el-option value="TEACHER" :label="t('教师')" />
          <el-option value="ADMIN" :label="t('管理员')" />
        </el-select>
        <el-select v-model="selectedUsers" multiple filterable :placeholder="t('选择用户')" class="flex-1">
          <el-option v-for="item in userOptions" :key="item.value" :value="item.value" :label="item.label" />
        </el-select>
      </div>
      <div class="flex flex-wrap gap-2">
        <el-tag v-for="item in members" :key="item.id" size="small">{{ item.username || item.userId }} · {{ item.memberType }}</el-tag>
        <span v-if="!members.length" class="text-xs text-nf-muted">{{ t('暂无成员') }}</span>
      </div>
      <template #footer>
        <el-button @click="memberDialog = false">{{ t('取消') }}</el-button>
        <el-button type="primary" @click="saveMembers">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="parentDialog" :title="t('家长关联')" width="560px">
      <div class="space-y-2">
        <div v-for="link in parentLinks" :key="link.id" class="flex items-center justify-between rounded-lg border border-nf-line px-3 py-2 text-sm">
          <span class="text-nf-text">{{ link.parentName || link.parentUserId }} → {{ link.studentName || link.studentUserId }}</span>
          <el-button link type="danger" @click="removeParent(link.id)">{{ t('移除') }}</el-button>
        </div>
        <div v-if="!parentLinks.length" class="py-3 text-center text-xs text-nf-muted">{{ t('暂无关联') }}</div>
      </div>
      <el-divider />
      <div class="grid grid-cols-2 gap-3">
        <el-input-number v-model.number="parentForm.parentUserId" :min="1" :placeholder="t('家长用户 ID')" class="w-full" />
        <el-input-number v-model.number="parentForm.studentUserId" :min="1" :placeholder="t('学生用户 ID')" class="w-full" />
      </div>
      <template #footer>
        <el-button @click="parentDialog = false">{{ t('关闭') }}</el-button>
        <el-button type="primary" @click="saveParent">{{ t('新增关联') }}</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="termDialog" :title="t('学期管理')" width="560px">
      <div class="space-y-3">
        <div v-for="term in terms" :key="term.id" class="flex items-center justify-between rounded-lg border border-nf-line px-3 py-2 text-sm">
          <span class="text-nf-text">{{ term.termName }}</span>
          <span class="text-xs text-nf-muted">{{ term.startDate }} ~ {{ term.endDate }}</span>
          <el-switch :model-value="term.status" :disabled="!can('school:term:manage')" @change="toggleTerm(term)" />
        </div>
      </div>
      <el-divider />
      <el-form label-position="top">
        <el-form-item :label="t('学期名称')"><el-input v-model="termForm.termName" placeholder="2026-2027 学年第一学期" /></el-form-item>
        <div class="grid grid-cols-2 gap-3">
          <el-form-item :label="t('开始日期')"><el-date-picker v-model="termForm.startDate" type="date" value-format="YYYY-MM-DD" class="w-full" /></el-form-item>
          <el-form-item :label="t('结束日期')"><el-date-picker v-model="termForm.endDate" type="date" value-format="YYYY-MM-DD" class="w-full" /></el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="termDialog = false">{{ t('关闭') }}</el-button>
        <el-button type="primary" @click="saveTerm">{{ t('新增学期') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
