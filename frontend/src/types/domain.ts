// Shared frontend domain and API response types.

export type Account = { id: number; account_id: string; account_name: string; platform?: string; status: string; is_mock: boolean }
export type Plan = { id: number; account_id: number; plan_id: string; plan_name: string; product_name: string; product_id?: number | null; delivery_task_id?: number | null; delivery_execution_id?: number | null; daily_budget?: string | null; status: string; spend: string; revenue: string; roi: string; impressions?: number; clicks?: number; conversion_orders?: number; stat_window: string; data_updated_at: string; is_mock?: boolean }
export type Alert = { id: number; account_id: number; plan_id: string; rule_id: number | null; level: string; title: string; message: string; status: string; created_at: string }
export type Rule = { id: number; name: string; is_mock: boolean; interval_minutes: number; stat_window: string; min_spend: string; roi_operator: string; roi_threshold: string; action_type: string; budget_decrease_percent: string; min_daily_budget: string; enabled: boolean; auto_execute: boolean; data_max_age_minutes: number; cooldown_minutes: number; priority: number; version: number; account_ids: number[] | null; ad_plan_ids: number[] | null }
export type OperationLog = { id: number; account_id: number; account_name: string; plan_id: string; operation: string; result: string; detail: Record<string, unknown>; created_at: string }
export type AnalyticsPlan = { id: number; account_id: number; account_name: string; plan_id: string; plan_name: string; product_name: string; product_id: number | null; status: string; spend: string; revenue: string; roi: string | null; impressions: number; clicks: number; conversion_orders: number; ctr: string | null; cpm: string | null; cpc: string | null; conversion_rate: string | null; cpa: string | null; average_order_value: string | null; stat_window: string; data_updated_at: string; data_age_minutes: number; data_freshness: string }
export type AnalyticsAccount = { account_id: number; account_name: string; plan_count: number; running_plan_count: number; total_spend: string; total_revenue: string; overall_roi: string | null; impressions: number; clicks: number; conversion_orders: number; ctr: string | null; cpm: string | null; cpc: string | null; conversion_rate: string | null; cpa: string | null; average_order_value: string | null }
export type AnalyticsData = { stat_window: string; freshness_threshold_minutes: number; summary: { account_count: number; plan_count: number; running_plan_count: number; total_spend: string; total_revenue: string; overall_roi: string | null; impressions: number; clicks: number; conversion_orders: number; ctr: string | null; cpm: string | null; cpc: string | null; conversion_rate: string | null; cpa: string | null; average_order_value: string | null }; accounts: AnalyticsAccount[]; plans: AnalyticsPlan[]; read_only: boolean }
export type MetricSnapshot = { id: number; account_id: number; account_name: string; ad_plan_id: number; plan_id: string; plan_name: string; stat_window: string; spend: string; revenue: string; roi: string | null; impressions: number; clicks: number; conversion_orders: number; ctr: string | null; cpm: string | null; cpc: string | null; conversion_rate: string | null; cpa: string | null; average_order_value: string | null; source_updated_at: string | null; captured_at: string; capture_bucket: string; quality_status: string; quality_flags: string[]; is_mock: boolean }
export type MetricSnapshotData = { items: MetricSnapshot[]; total: number; limit: number; start_at: string; end_at: string; read_only: boolean; metric_semantics: string }
export type Diagnosis = { alert_id: number; alert_status: string; account_name: string | null; plan_id: string; plan_name: string | null; diagnosis_type: string; summary: string; evidence: { label: string; value: string | number }[]; recommendations: string[]; limitations: string[]; generated_at: string; mode: string }

export interface MockPlanUpdate {
  spend: number
  roi: number
  data_age_minutes: number
  status: 'RUNNING' | 'PAUSED'
}

export interface RulePayload {
  name: string
  is_mock: boolean
  interval_minutes: number
  stat_window: string
  min_spend: number
  roi_operator: string
  roi_threshold: number
  action_type: string
  budget_decrease_percent: number
  min_daily_budget: number
  enabled: boolean
  auto_execute: boolean
  data_max_age_minutes: number
  cooldown_minutes: number
  priority: number
  account_ids: number[]
  ad_plan_ids: number[]
}

export type ProductAnalyticsStore = { store_id: number; store_name: string; listing_status: string; is_mock: boolean }
export type ProductAnalyticsItem = {
  product_id: number
  product_name: string
  external_product_id: string
  category: string | null
  product_status: string
  is_mock: boolean
  stores: ProductAnalyticsStore[]
  advertiser_accounts: string[]
  plan_count: number
  spend: string
  revenue: string
  roi: string | null
  impressions: number
  clicks: number
  conversion_orders: number
  ctr: string | null
  cpm: string | null
  cpc: string | null
  conversion_rate: string | null
  cpa: string | null
  average_order_value: string | null
  has_mock_data: boolean
  cost_version: number | null
  purchase_cost: string | null
  packaging_cost: string | null
  shipping_cost: string | null
  other_cost: string | null
  direct_unit_cost: string | null
  platform_commission_rate: string | null
  cost_effective_from: string | null
  cost_effective_to: string | null
  cost_available: boolean
  sales_metrics_available: boolean
}
export type ProductAnalyticsData = {
  summary: { product_count: number; products_with_cost: number; total_spend: string; total_revenue: string; overall_roi: string | null; impressions: number; clicks: number; conversion_orders: number; ctr: string | null; cpm: string | null; cpc: string | null; conversion_rate: string | null; cpa: string | null; average_order_value: string | null }
  items: ProductAnalyticsItem[]
  read_only: boolean
  sales_metrics_available: boolean
  metric_semantics: string
}
