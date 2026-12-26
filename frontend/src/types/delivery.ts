export type DecisionMode = 'AI_AUTO' | 'AI_ASSISTED' | 'MANUAL'
export type DeliveryObjective = 'ROI' | 'GMV' | 'ORDERS'
export type StrategyStatus = 'DRAFT' | 'ACTIVE' | 'PAUSED' | 'ARCHIVED'

export interface DeliveryStrategy {
  id: number
  name: string
  account_id: number
  decision_mode: DecisionMode
  objective: DeliveryObjective
  status: StrategyStatus
  rule_config: Record<string, unknown>
  version: number
  description: string | null
  is_mock: boolean
  created_at: string
  updated_at: string
}

export interface DeliveryStrategyProduct {
  id: number
  strategy_id: number
  account_product_id: number
  product_id: number
  priority: number
  target_roi: string | null
  status: 'ACTIVE' | 'INACTIVE'
  created_at: string
}

export interface DeliveryProduct {
  id: number
  platform: string
  external_product_id: string
  product_name: string
  product_code: string | null
  category: string | null
  status: string
  is_mock: boolean
}

export interface AccountProduct {
  id: number
  account_id: number
  product_id: number
  status: string
}

export interface StrategyCreatePayload {
  name: string
  account_id: number
  decision_mode: DecisionMode
  objective: DeliveryObjective
  description: string | null
  rule_config: Record<string, unknown>
}

export interface StrategyProductPayload {
  account_product_id: number
  priority: number
  target_roi: number | null
}
