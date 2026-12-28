import http from '../http'
import type { Account } from '../../types/domain'

export type LoginAccount = {
  id: number
  platform: string
  login_name: string
  display_name: string
  external_user_id: string | null
  status: 'ACTIVE' | 'INACTIVE'
  authorization_status: 'UNAUTHORIZED' | 'AUTHORIZED' | 'EXPIRED' | 'REVOKED'
  authorization_method: string
  authorized_at: string | null
  token_expires_at: string | null
  remark: string | null
  is_mock: boolean
}

export type DiscoveredStore = {
  external_store_id: string
  store_name: string
  platform: string
  status: string
  is_mock: boolean
  already_bound: boolean
  bound_elsewhere: boolean
}

export type AccountStore = {
  id: number
  external_store_id: string
  store_name: string
  platform: string
  status: string
  is_mock: boolean
  login_account_id: number | null
}

export type LoginAccountPayload = {
  platform?: string
  login_name: string
  display_name: string
  external_user_id?: string | null
  remark?: string | null
  is_mock?: boolean
}

export async function getAccounts(): Promise<Account[]> {
  return (await http.get<Account[]>('/api/v1/accounts')).data
}

export async function createAccount(payload: {
  account_id: string; account_name: string; platform?: string; status?: string; is_mock?: boolean
}): Promise<Account> {
  return (await http.post<Account>('/api/v1/accounts', payload)).data
}

export async function updateAccount(accountId: number, payload: { account_name?: string; status?: string }): Promise<Account> {
  return (await http.patch<Account>(`/api/v1/accounts/${accountId}`, payload)).data
}

export async function getLoginAccounts(): Promise<LoginAccount[]> {
  return (await http.get<LoginAccount[]>('/api/v1/accounts/login-accounts')).data
}

export async function createLoginAccount(payload: LoginAccountPayload): Promise<LoginAccount> {
  return (await http.post<LoginAccount>('/api/v1/accounts/login-accounts', payload)).data
}

export async function updateLoginAccount(loginAccountId: number, payload: {
  display_name?: string; status?: string; remark?: string | null
}): Promise<LoginAccount> {
  return (await http.patch<LoginAccount>(`/api/v1/accounts/login-accounts/${loginAccountId}`, payload)).data
}

export async function getLoginAccountAdvertiserAccounts(loginAccountId: number): Promise<Account[]> {
  return (await http.get<Account[]>(`/api/v1/accounts/login-accounts/${loginAccountId}/advertiser-accounts`)).data
}

export async function linkLoginAccountAdvertiserAccount(loginAccountId: number, advertiserAccountId: number): Promise<void> {
  await http.post(`/api/v1/accounts/login-accounts/${loginAccountId}/advertiser-accounts/${advertiserAccountId}`)
}

export async function unlinkLoginAccountAdvertiserAccount(loginAccountId: number, advertiserAccountId: number): Promise<void> {
  await http.delete(`/api/v1/accounts/login-accounts/${loginAccountId}/advertiser-accounts/${advertiserAccountId}`)
}

export async function getAccountStores(): Promise<AccountStore[]> {
  return (await http.get<AccountStore[]>('/api/v1/accounts/stores')).data
}

export async function linkLoginAccountStore(loginAccountId: number, storeId: number): Promise<void> {
  await http.post(`/api/v1/accounts/login-accounts/${loginAccountId}/stores/${storeId}`)
}

export async function unlinkLoginAccountStore(loginAccountId: number, storeId: number): Promise<void> {
  await http.delete(`/api/v1/accounts/login-accounts/${loginAccountId}/stores/${storeId}`)
}

export async function getAvailableStores(loginAccountId: number): Promise<DiscoveredStore[]> {
  return (await http.get<DiscoveredStore[]>(`/api/v1/accounts/login-accounts/${loginAccountId}/available-stores`)).data
}

export async function bindDiscoveredStore(loginAccountId: number, payload: {
  external_store_id: string; store_name: string
}): Promise<AccountStore> {
  return (await http.post<AccountStore>(`/api/v1/accounts/login-accounts/${loginAccountId}/stores/bind`, payload)).data
}
