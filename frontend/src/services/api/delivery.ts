import http from '../http'
import type {
  AccountProduct,
  DeliveryProduct,
  DeliveryStrategy,
  DeliveryStrategyProduct,
  StrategyCreatePayload,
  StrategyProductPayload,
} from '../../types/delivery'

export async function getDeliveryStrategies(params: { account_id?: number; status?: string } = {}) {
  return (await http.get<DeliveryStrategy[]>('/api/v1/delivery/strategies', { params })).data
}

export async function createDeliveryStrategy(payload: StrategyCreatePayload) {
  return (await http.post<DeliveryStrategy>('/api/v1/delivery/strategies', payload)).data
}

export async function updateDeliveryStrategy(id: number, payload: Partial<StrategyCreatePayload>) {
  return (await http.patch<DeliveryStrategy>(`/api/v1/delivery/strategies/${id}`, payload)).data
}

export async function changeDeliveryStrategyStatus(id: number, status: 'ACTIVE' | 'PAUSED' | 'ARCHIVED') {
  return (await http.patch<DeliveryStrategy>(`/api/v1/delivery/strategies/${id}/status`, { status })).data
}

export async function getStrategyProducts(strategyId: number) {
  return (await http.get<DeliveryStrategyProduct[]>(`/api/v1/delivery/strategies/${strategyId}/products`)).data
}

export async function addStrategyProduct(strategyId: number, payload: StrategyProductPayload) {
  return (await http.post<DeliveryStrategyProduct>(`/api/v1/delivery/strategies/${strategyId}/products`, payload)).data
}

export async function updateStrategyProduct(strategyId: number, productId: number, payload: Partial<Pick<DeliveryStrategyProduct, 'priority' | 'target_roi' | 'status'>>) {
  return (await http.patch<DeliveryStrategyProduct>(`/api/v1/delivery/strategies/${strategyId}/products/${productId}`, payload)).data
}

export async function removeStrategyProduct(strategyId: number, productId: number) {
  return (await http.delete<DeliveryStrategyProduct>(`/api/v1/delivery/strategies/${strategyId}/products/${productId}`)).data
}

export async function getDeliveryProducts(accountId: number) {
  return (await http.get<DeliveryProduct[]>('/api/v1/products', { params: { account_id: accountId, status: 'ACTIVE', limit: 200 } })).data
}

export async function getProductAccountLinks(productId: number) {
  return (await http.get<AccountProduct[]>(`/api/v1/products/${productId}/accounts`)).data
}


export async function getDeliveryAccountConfig(accountId: number) {
  return (await http.get<{ default_decision_mode: 'AI_AUTO' | 'AI_ASSISTED' | 'MANUAL' }>(
    `/api/v1/delivery/accounts/${accountId}/config`,
  )).data
}


export async function deleteDeliveryStrategy(id: number) {
  return (await http.delete<{ deleted: boolean }>(`/api/v1/delivery/strategies/${id}`)).data
}
