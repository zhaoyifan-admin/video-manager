<script setup lang="ts">
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useI18n } from 'vue-i18n'
import {
  assignMentorGroups, listMentorGroups, listUserOptions, toggleMentorGroup,
} from '../api'
import { useSchoolCrud } from '../composables/useSchoolCrud'
import { crudPermission } from '../utils/permission'
import type { OptionItem } from '../types'
import type { RecordItem } from '../types/extended'

const { t } = useI18n()
const permission = crudPermission({ addBtn: 'school:mentor:assign' })
const userOptions = ref<OptionItem[]>([])
const showAssign = ref(false)
const form = reactive({ mentorId: 0, mentorType: 'ACADEMIC', termId: 0, studentIds: [] as number[] })

const crud = useSchoolCrud<RecordItem>({
  api: { list: listMentorGroups },
  searchKeys: [],
  permission: crudPermission({ delBtn: 'school:mentor:delete' }),
  extra: { addBtn: false, editBtn: false, menuWidth: 120 },
  columns: () => [
    { label: t('导师'), prop: 'mentorName', width: 130 },
    { label: t('学生'), prop: 'studentName', width: 130 },
    { label: t('导师类型'), prop: 'mentorType', width: 120 },
    { label: t('状态'), prop: 'status', type: 'switch', width: 90 },
  ],
})

const loadUsers = async (): Promise<void> => {
  try {
    userOptions.value = await listUserOptions()
  } catch { userOptions.value = [] }
}

const openAssign = async (): Promise<void> => {
  await loadUsers()
  Object.assign(form, { mentorId: 0, mentorType: 'ACADEMIC', termId: 0, studentIds: [] })
  showAssign.value = true
}

const saveAssign = async (): Promise<void> => {
  try {
    const result = await assignMentorGroups({ ...form })
    showAssign.value = false
    ElMessage.success(`${t('已分配')} ${result.created} ${t('名学生')}`)
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}

const doToggle = async (row: RecordItem): Promise<void> => {
  try {
    await toggleMentorGroup(Number(row.id))
    await crud.reload()
  } catch (error) {
    ElMessage.error((error as Error).message)
  }
}
</script>

<template>
  <section class="space-y-3">
    <div class="flex justify-end">
      <el-button v-permission="'school:mentor:assign'" type="primary" size="small" @click="openAssign">{{ t('分配导师') }}</el-button>
    </div>
    <tvue-crud
      :permission="permission"
      :option="crud.option"
      :data="crud.data"
      :page="crud.page"
      v-model:search="crud.search"
      @on-load="crud.onLoad"
      @search-change="crud.onSearchChange"
      @search-reset="crud.onSearchReset"
    >
      <template #menu="{ row }">
        <el-button link type="warning" size="small" @click="doToggle(row as RecordItem)">
          {{ row.status ? t('解除') : t('恢复') }}
        </el-button>
      </template>
    </tvue-crud>

    <el-dialog v-model="showAssign" :title="t('分配导师')" width="520px">
      <el-form :model="form" label-width="90px">
        <el-form-item :label="t('导师')">
          <el-select v-model="form.mentorId" filterable class="w-full">
            <el-option v-for="user in userOptions" :key="String(user.value)" :label="user.label" :value="Number(user.value)" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('导师类型')">
          <el-select v-model="form.mentorType" class="w-full">
            <el-option label="学业导师 ACADEMIC" value="ACADEMIC" />
            <el-option label="论文导师 THESIS" value="THESIS" />
            <el-option label="班主任 HEAD_TEACHER" value="HEAD_TEACHER" />
            <el-option label="辅导员 COUNSELOR" value="COUNSELOR" />
          </el-select>
        </el-form-item>
        <el-form-item :label="t('学生')">
          <el-select v-model="form.studentIds" filterable multiple class="w-full">
            <el-option v-for="user in userOptions" :key="String(user.value)" :label="user.label" :value="Number(user.value)" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button size="small" @click="showAssign = false">{{ t('取消') }}</el-button>
        <el-button type="primary" size="small" @click="saveAssign">{{ t('保存') }}</el-button>
      </template>
    </el-dialog>
  </section>
</template>
