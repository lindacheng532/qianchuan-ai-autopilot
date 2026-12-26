import http from '../http'
import type { OperationLog } from '../../types/domain'

export interface OperationLogFilters {
  account_id?: number
  plan_id?: string
  operation?: string
  result?: string
  page: number
  page_size: number
}

export interface OperationLogPage {
  items: OperationLog[]
  total: number
}

export async function getOperationLogs(params: OperationLogFilters): Promise<OperationLogPage> {
  return (await http.get<OperationLogPage>('/api/v1/operation-logs', { params })).data
}
