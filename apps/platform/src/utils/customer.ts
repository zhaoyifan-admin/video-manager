/**
 * 归属客户统一展示口径。
 *
 * 平台侧存在两个 id：0 为平台内置角色模板，1 为 sys_customer 中的平台运营方。
 * 两者在「归属客户」列必须同名，否则用户会把同一平台归属误认为两个客户。
 * 角色的「内置」属性由独立的「内置」列表达，不在这里重复编码。
 */
export interface CustomerChoice {
  id: number
  name: string
}

type Translate = (key: string) => string

const PLATFORM_OPERATOR_ID = 1
const PLATFORM_TEMPLATE_ID = 0

/**
 * 构造下拉/表格共用的客户选项。
 * @param customers 接口返回的客户列表（通常已过滤到本客户可见范围）
 * @param translate 当前语言的翻译函数
 * @param withTemplates 是否补入角色模板的 0 号归属（仅平台超管可见）
 */
export const asCustomerChoices = (
  customers: Array<{ id: number; name: string }>,
  translate: Translate,
  withTemplates = false,
): CustomerChoice[] => {
  const choices: CustomerChoice[] = withTemplates
    ? [{ id: PLATFORM_TEMPLATE_ID, name: translate('平台运营方') }]
    : []
  const seen = new Set(choices.map(({ id }) => id))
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
