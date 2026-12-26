import http from '../http'
import type { Alert } from '../../types/domain'

export async function getAlerts(): Promise<Alert[]> {
  return (await http.get<Alert[]>('/api/v1/alerts')).data
}

export async function transitionAlert(alertId: number, action: 'acknowledge' | 'resolve'): Promise<Alert> {
  return (await http.post<Alert>(`/api/v1/alerts/${alertId}/${action}`)).data
}

export async function batchTransitionAlerts(alertIds: number[], action: 'acknowledge' | 'resolve') {
  return (await http.post('/api/v1/alerts/batch-transition', {
    alert_ids: alertIds,
    action,
  })).data
}
