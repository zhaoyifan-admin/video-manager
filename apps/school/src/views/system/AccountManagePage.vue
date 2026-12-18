<script setup lang="ts">
import {fetchSchoolAccounts, SchoolAccount} from "@/api";
import {reactive, ref} from "vue";
import {useI18n} from "vue-i18n";
import {useCrudSearch} from "@/utils/crud";
import {ElMessage} from "element-plus";

const {t} = useI18n()
const data = ref<SchoolAccount[]>([])
const search = reactive<Record<string, unknown>>({})

// const permission = (key: string, row: SchoolAccount): boolean => {
//   if ((key === 'editBtn' || key === 'delBtn') && row?.isSubsystemAdmin) return false
//   return true
// }

// const permission = crudPermission({
//   addBtn: 'school:system:account:create',
//   editBtn: 'school:system:account:update',
//   delBtn: 'school:system:account:delete',
// })

const option = reactive<Record<string, unknown>>({
  card: true, menuWidth: 320,
  column: [
    {
      label: t('关键字'), prop: 'keyword', hide: true,
      addDisplay: false, editDisplay: false, search: true, searchPlaceholder: t('账号'),
    },
    {label: t('账号'), prop: 'username', required: true, editDisabled: true},
    {label: t('密码'), prop: 'password', hide: true, type: 'password'},
    {label: t('姓名'), prop: 'displayName', required: true},
    {label: t('手机号'), prop: 'phone', hide: true},
    {label: t('邮箱'), prop: 'email', hide: true},
    {label: t('状态'), prop: 'enabled', width: 80, type: 'switch'},
    {
      label: t('角色'), prop: 'roleIds', hide: true,
      type: 'select', multiple: true, dicUrl: '/school/system-admin/roles',
    },
    {label: t('账号类型'), prop: 'accountType', width: 150},
    {label: t('已分配角色'), prop: 'roleCodes'},
  ],
})

async function load(): Promise<void> {
  try {
    const keyword = String(search.keyword || '').trim()
    // 账号接口只返回 roleCodes，crud 内置编辑弹窗的 roleIds 多选需由角色字典映射回填
    data.value = await fetchSchoolAccounts(keyword ? {keyword} : {})
  } catch (e) {
    ElMessage.error((e as Error).message || t('加载失败'))
  } finally {
  }
}

const {onLoad, onSearchChange, onSearchReset} = useCrudSearch(load, undefined, search)
</script>

<template>
  <div class="w-full h-full overflow-auto">
    <tvue-crud
        v-model:search="search"
        :option="option"
        :data="data"
        @on-load="onLoad"></tvue-crud>
  </div>
</template>
