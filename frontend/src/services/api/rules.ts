import http from '../http'
import type { Rule } from '../../types/domain'

export async function getRules(): Promise<Rule[]> {
  return (await http.get<Rule[]>('/api/v1/rules')).data
}

export async function createRule(payload: Record<string, unknown>): Promise<void> {
  await http.post('/api/v1/rules', payload)
}

export async function updateRule(ruleId: number, payload: Record<string, unknown>): Promise<void> {
  await http.put(`/api/v1/rules/${ruleId}`, payload)
}
