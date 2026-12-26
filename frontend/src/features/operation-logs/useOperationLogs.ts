import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getOperationLogs } from '../../services/api/operationLogs'
import type { OperationLog } from '../../types/domain'\nimport { getErrorMessage } from '../../utils/errors'

/**
 * Owns operation-log query state and pagination.
 * The page component only binds these refs and invokes the actions.
 */
export function useOperationLogs() {
  const operationLogs = ref<OperationLog[]>([])
  const operationLogsTotal = ref(0)
  const operationLogsLoading = ref(false)
  const logAccountFilter = ref<number | null>(null)
  const logPlanFilter = ref('')
  const logOperationFilter = ref('ALL')
  const logResultFilter = ref('ALL')
  const logPage = ref(1)
  const logPageSize = ref(20)

  async function loadOperationLogs() {
    operationLogsLoading.value = true
    try {
      const response = await getOperationLogs({
        account_id: logAccountFilter.value ?? undefined,
        plan_id: logPlanFilter.value.trim() || undefined,
        operation: logOperationFilter.value === 'ALL' ? undefined : logOperationFilter.value,
        result: logResultFilter.value === 'ALL' ? undefined : logResultFilter.value,
        page: logPage.value,
        page_size: logPageSize.value,
      })
      operationLogs.value = response.items
      operationLogsTotal.value = response.total
    } catch (error: any) {
      ElMessage.error(error?.response?.data?.detail || '读取操作日志失败')
    } finally {
      operationLogsLoading.value = false
    }
  }

  function applyLogFilters() {
    logPage.value = 1
    return loadOperationLogs()
  }

  function resetLogFilters() {
    logAccountFilter.value = null
    logPlanFilter.value = ''
    logOperationFilter.value = 'ALL'
    logResultFilter.value = 'ALL'
    return applyLogFilters()
  }

  return {
    operationLogs,
    operationLogsTotal,
    operationLogsLoading,
    logAccountFilter,
    logPlanFilter,
    logOperationFilter,
    logResultFilter,
    logPage,
    logPageSize,
    loadOperationLogs,
    applyLogFilters,
    resetLogFilters,
  }
}
