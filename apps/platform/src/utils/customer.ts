/**
 * 归属客户统一展示口径。
 *
 * 只包含 sys_customer 中的真实客户（含平台运营方 id=1），每条数据都有迹可查。
 * 「平台角色模板」虚拟归属(customer_id=0)已取消：内置角色统一归属平台运营方，
 * 跨客户复用角色走 sys_customer_role 登记记录查询。
 * 角色的「内置」属性由独立的「内置」列表达，不在这里重复编码。
 */
export interface CustomerChoice {
  id: number
  name: string
}

type Translate = (key: string) => string

const PLATFORM_OPERATOR_ID = 1

/**
 * 构造下拉/表格共用的客户选项。
 * @param customers 接口返回的客户列表（通常已过滤到本客户可见范围）
 * @param translate 当前语言的翻译函数
 */
export const asCustomerChoices = (
  customers: Array<{ id: number; name: string }>,
  translate: Translate,
): CustomerChoice[] => {
  const choices: CustomerChoice[] = []
  const seen = new Set<number>()
  customers.forEach(({ id, name }) => {
    if (seen.has(id)) return
    seen.add(id)
    choices.push({
      id,
      name: id === PLATFORM_OPERATOR_ID ? translate('平台运营方') : name,
    })
  })
  return choices
}
