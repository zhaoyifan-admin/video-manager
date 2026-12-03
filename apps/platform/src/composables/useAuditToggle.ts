import { ref, type Ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { t } from '@/locales'
import type { useAuditStore } from '@/stores/audit'

type AuditStore = ReturnType<typeof useAuditStore>

/**
 * 审计开关的 UI 交互（二次确认 + 调接口 + 提示），三个日志页共用。
 * 每次调用返回独立的 switching 状态，非全局单例。
 *
 * 关键约束：Element Plus 的 el-switch 在 before-change 返回 true 后会自行调用
 * handleChange()，按当前 checked 取反 emit 新值来更新 v-model。因此 before-change
 * 绝不能提前修改 v-model 绑定的值（audit.enabled），否则 handleChange 基于已更新
 * 的值再取反，会把状态改回去（表现为开关回弹 / 状态不更新）。
 * 正确分工：before-change 只做确认；@change 收到目标值后再调接口，失败时回滚。
 */
export function useAuditToggle(audit: AuditStore): {
  switching: Ref<boolean>
  onBeforeToggle: () => Promise<boolean>
  onChange: (val: boolean) => Promise<void>
} {
  const switching = ref(false)

  // before-change 无参（Element Plus 2.x 以 beforeChange() 调用），只做二次确认；
  // 不修改 audit.enabled，由 Element Plus 自行更新 v-model。
  const onBeforeToggle = async (): Promise<boolean> => {
    if (audit.enabled) {
      try {
        await ElMessageBox.confirm(
          t('关闭后三类日志将停止记录，确认关闭？'), t('提示'),
          { type: 'warning', confirmButtonText: t('确认关闭'), cancelButtonText: t('取消') },
        )
      } catch {
        return false
      }
    }
    return true
  }

  // @change 在 v-model 更新后触发，val 即目标值；调接口，失败则回滚到原状态。
  const onChange = async (val: boolean): Promise<void> => {
    switching.value = true
    try {
      await audit.toggle(val)
      ElMessage.success(val ? t('日志记录已开启') : t('日志记录已关闭'))
    } catch (err) {
      audit.enabled = !val
      ElMessage.error((err as Error).message || t('操作失败'))
    } finally {
      switching.value = false
    }
  }

  return { switching, onBeforeToggle, onChange }
}
