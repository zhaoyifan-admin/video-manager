import { defineStore } from 'pinia'
import { createResourceRegistry } from '@video-manager/shared'
import {
  getFormOptions, getPropertyDictOptions, listAssetOptions, listBillingOptions,
} from '@/api'

/**
 * 会话级公共资源缓存：字典、部门/表单选项、资产与收费候选下拉，
 * 多个台账/收费页面共用同一份结果，写操作成功后由调用方定向失效。
 */
const registry = createResourceRegistry()

export const useRegistryStore = defineStore('registry', () => {
  /** 物业字典项（prop_* 分组，台账/收费页共用）。 */
  const ensureDictOptions = () => registry.ensure('prop-dict-options', getPropertyDictOptions)
  /** 部门树表单选项（项目「归属部门」用）。 */
  const ensureFormOptions = () => registry.ensure('form-options', getFormOptions)
  /** 资产候选下拉（项目/楼栋/单元/房屋，按资源类型键控）。 */
  const ensureAssetOptions = (type: Parameters<typeof listAssetOptions>[0]) =>
    registry.ensure(`asset-options:${type}`, () => listAssetOptions(type))
  /** 收费候选下拉（项目/收费项目/账单/房屋/业主，按资源类型键控）。 */
  const ensureBillingOptions = (type: Parameters<typeof listBillingOptions>[0]) =>
    registry.ensure(`billing-options:${type}`, () => listBillingOptions(type))

  return {
    ensureDictOptions,
    ensureFormOptions,
    ensureAssetOptions,
    ensureBillingOptions,
    invalidate: registry.invalidate,
    invalidatePrefix: registry.invalidatePrefix,
    resetAll: registry.resetAll,
  }
})
