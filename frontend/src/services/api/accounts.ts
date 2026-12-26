import http from '../http'
import type { Account } from '../../types/domain'

export async function getAccounts(): Promise<Account[]> {
  return (await http.get<Account[]>('/api/v1/accounts')).data
}
