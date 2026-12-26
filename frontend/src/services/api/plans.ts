import http from '../http'
import type { MockPlanUpdate, Plan } from '../../types/domain'

export async function getPlans(): Promise<Plan[]> {
  return (await http.get<Plan[]>('/api/v1/plans')).data
}

export async function updateMockPlanData(planId: string, payload: MockPlanUpdate): Promise<void> {
  await http.patch(`/api/v1/plans/${encodeURIComponent(planId)}/mock-data`, payload)
}
