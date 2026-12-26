import http from '../http'
import type { Diagnosis } from '../../types/domain'

export async function getAlertDiagnosis(alertId: number): Promise<Diagnosis> {
  return (await http.get<Diagnosis>(`/api/v1/diagnostics/alerts/${alertId}`)).data
}
