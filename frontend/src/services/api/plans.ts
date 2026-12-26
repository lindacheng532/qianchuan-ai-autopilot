import http from '../http'
import type { Plan } from '../../types/domain'

export async function getPlans(): Promise<Plan[]> {
  return (await http.get<Plan[]>('/api/v1/plans')).data
}

export async function updateMockPlanData(planId: string, payload: Record<string, unknown>): Promise<void> {
  await http.patch(`/api/v1/plans/${encodeURIComponent(planId)}/mock-data`, payload)
}
