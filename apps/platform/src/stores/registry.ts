import { defineStore } from 'pinia'
import { createResourceRegistry } from '@video-manager/shared'
import {
  getComponentOptions, getFormOptions, listActiveSubsystems, listCustomerSubscriptions,
  listCustomers, listDepartments, listMenus, listRoleOptions,
} from '@/api'

/**
 * 会话级公共资源缓存：同一接口跨页面只请求一次。
 * - 登录成功后预热（见 prewarm）；各项接口有权限码，低权限账号失败静默跳过
 *   （ensure 失败不缓存，进页时按需补拉）
 * - 写操作成功后由各管理页定向失效（invalidate / invalidatePrefix）
 * - 登出 resetAuth 时 resetAll 清空
 */
const registry = createResourceRegistry()

export const useRegistryStore = defineStore('registry', () => {
  /** 已登记且启用的子系统（切换器/工作台/菜单管理共用）。 */
  const ensureActiveSubsystems = () => registry.ensure('subsystems-active', listActiveSubsystems)
  /** 客户下拉选项（角色/用户管理表单用；客户管理页本体列表不走此缓存）。 */
  const ensureCustomerOptions = () =>
    registry.ensure('customer-options', () => listCustomers({ pageNum: 1, pageSize: 200, status: 1 }))
  /** 部门树（授权弹窗/表单候选用；部门管理页本体不走此缓存）。 */
  const ensureDepartments = () => registry.ensure('departments', listDepartments)
  /** 部门/岗位/角色打包表单选项（用户管理、物业台账页共用）。 */
  const ensureFormOptions = () => registry.ensure('form-options', getFormOptions)
  /** 客户订阅系统列表（授权弹窗/订阅弹窗用，按客户键控）。 */
  const ensureSubscriptions = (customerId: number) =>
    registry.ensure(`subscriptions:c${customerId}`, () => listCustomerSubscriptions(customerId))
  /** 菜单管理树（角色授权弹窗分组用，按系统键控；菜单管理页本体编辑列表不走此缓存）。 */
  const ensureMenuTree = (subCode: string) =>
    registry.ensure(`menus-tree:${subCode}`, () => listMenus(subCode))
  /** 组件标识候选（按系统 + 路径类型键控）。 */
  const ensureComponentOptions = (subCode: string, pathType?: 'DIR' | 'MENU') =>
    registry.ensure(
      `component-options:${subCode}:${pathType || 'ALL'}`,
      () => getComponentOptions(subCode, pathType),
    )
  /** 角色分配下拉选项（按客户键控，用户管理表单用）。 */
  const ensureRoleOptions = (customerId: number) =>
    registry.ensure(`role-options:c${customerId}`, () => listRoleOptions(customerId))

  /** 登录预热：并行拉取高频资源，失败静默跳过。 */
  const prewarm = (): void => {
    void ensureActiveSubsystems().catch(() => {})
    void ensureFormOptions().catch(() => {})
    void ensureDepartments().catch(() => {})
    void ensureCustomerOptions().catch(() => {})
  }

  return {
    prewarm,
    ensureActiveSubsystems,
    ensureCustomerOptions,
    ensureDepartments,
    ensureFormOptions,
    ensureSubscriptions,
    ensureMenuTree,
    ensureComponentOptions,
    ensureRoleOptions,
    invalidate: registry.invalidate,
    invalidatePrefix: registry.invalidatePrefix,
    resetAll: registry.resetAll,
  }
})
