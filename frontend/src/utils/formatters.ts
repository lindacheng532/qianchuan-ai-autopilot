import type { Rule } from '../types/domain'

export const money = (value: string | number) => Number(value || 0).toFixed(2)
export const roiText = (value: string | number) => Number(value || 0).toFixed(2)

const operatorLabels: Record<string, string> = { LT: '<', LTE: '≤', GT: '>', GTE: '≥' }
export const operatorText = (value: string) => operatorLabels[value] || value

export const planScopeText = (rule: Rule) => rule.ad_plan_ids?.length
  ? `指定 ${rule.ad_plan_ids.length} 个计划`
  : rule.account_ids?.length ? `指定 ${rule.account_ids.length} 个账户` : '全部账户 / 计划'

export const alertStatusLabel = (status: string) =>
  status === 'OPEN' ? '待处理' : status === 'ACKNOWLEDGED' ? '已确认' : status === 'RESOLVED' ? '已关闭' : status

export const operationLabel = (operation: string) =>
  operation === 'ACKNOWLEDGE_ALERT' ? '确认告警' : operation === 'RESOLVE_ALERT' ? '关闭告警' : operation

export const logDetailText = (detail: Record<string, unknown>) => {
  const title = typeof detail.title === 'string' ? detail.title : ''
  const from = typeof detail.from_status === 'string' ? detail.from_status : ''
  const to = typeof detail.to_status === 'string' ? detail.to_status : ''
  if (title && from && to) return `${title} · ${alertStatusLabel(from)} → ${alertStatusLabel(to)}`
  return JSON.stringify(detail || {})
}

export const formatTime = (value: string) => {
  if (!value) return '—'
  // MySQL DATETIME is stored as UTC without a timezone suffix; parse it as UTC,
  // then let the browser display it in the user's local timezone.
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
    ? value
    : value.replace(' ', 'T') + 'Z'
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

export function utcTimestamp(value: string) {
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : value.replace(' ', 'T') + 'Z'
  return new Date(normalized).getTime()
}
