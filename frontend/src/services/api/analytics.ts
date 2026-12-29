import http from '../http'
import type { AnalyticsData, MetricSnapshotData, ProductAnalyticsData } from '../../types/domain'

export interface AnalyticsFilters {
  account_id?: number
  status?: string
  is_mock?: boolean
}

export interface SnapshotFilters {
  account_id?: number
  ad_plan_id: number
  start_at: string
  end_at: string
  limit: number
  is_mock?: boolean
}

export async function getPlanAnalytics(params: AnalyticsFilters): Promise<AnalyticsData> {
  return (await http.get<AnalyticsData>('/api/v1/analytics/plans', { params })).data
}

export async function getMetricSnapshots(params: SnapshotFilters): Promise<MetricSnapshotData> {
  return (await http.get<MetricSnapshotData>('/api/v1/analytics/snapshots', { params })).data
}

export async function getProductAnalytics(params: { account_id?: number; status?: string; is_mock?: boolean }): Promise<ProductAnalyticsData> {
  return (await http.get<ProductAnalyticsData>('/api/v1/analytics/products', { params })).data
}
