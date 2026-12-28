import http from '../http'
import type {
  AccountProduct,
  Product,
  ProductCost,
  ProductCostPayload,
  ProductCreatePayload,
  ProductStore,
  ProductUpdatePayload,
  Store,
  StoreCreatePayload,
  StoreProduct,
} from '../../types/product'

export async function getStores(params: { search?: string; status?: string; platform?: string; offset?: number; limit?: number } = {}): Promise<Store[]> {
  return (await http.get<Store[]>('/api/v1/stores', { params })).data
}

export async function createStore(payload: StoreCreatePayload): Promise<Store> {
  return (await http.post<Store>('/api/v1/stores', payload)).data
}

export async function updateStore(storeId: number, payload: { store_name?: string; status?: string }): Promise<Store> {
  return (await http.patch<Store>(`/api/v1/stores/${storeId}`, payload)).data
}

export async function getProducts(params: { search?: string; status?: string; store_id?: number; linked_store_only?: boolean; offset?: number; limit?: number } = {}): Promise<Product[]> {
  return (await http.get<Product[]>('/api/v1/products', { params })).data
}

export async function createProduct(payload: ProductCreatePayload): Promise<Product> {
  return (await http.post<Product>('/api/v1/products', payload)).data
}

export async function updateProduct(productId: number, payload: ProductUpdatePayload): Promise<Product> {
  return (await http.patch<Product>(`/api/v1/products/${productId}`, payload)).data
}

export async function getProductCosts(productId: number): Promise<ProductCost[]> {
  return (await http.get<ProductCost[]>(`/api/v1/products/${productId}/costs`)).data
}

export async function createProductCost(productId: number, payload: ProductCostPayload): Promise<ProductCost> {
  return (await http.post<ProductCost>(`/api/v1/products/${productId}/costs`, payload)).data
}

export async function getStoreProducts(storeId: number): Promise<StoreProduct[]> {
  return (await http.get<StoreProduct[]>(`/api/v1/stores/${storeId}/products`)).data
}

export async function linkStoreProduct(storeId: number, productId: number): Promise<StoreProduct> {
  return (await http.post<StoreProduct>(`/api/v1/stores/${storeId}/products/${productId}`, {})).data
}

export async function unlinkStoreProduct(storeId: number, productId: number): Promise<StoreProduct> {
  return (await http.delete<StoreProduct>(`/api/v1/stores/${storeId}/products/${productId}`)).data
}

export async function getProductStores(productId: number): Promise<ProductStore[]> {
  return (await http.get<ProductStore[]>(`/api/v1/products/${productId}/stores`)).data
}

export async function getProductAccounts(productId: number): Promise<AccountProduct[]> {
  return (await http.get<AccountProduct[]>(`/api/v1/products/${productId}/accounts`)).data
}

export async function linkProductAccount(productId: number, accountId: number): Promise<void> {
  await http.post(`/api/v1/products/${productId}/accounts/${accountId}`)
}

export async function unlinkProductAccount(productId: number, accountId: number): Promise<void> {
  await http.delete(`/api/v1/products/${productId}/accounts/${accountId}`)
}

export async function syncStoreProducts(storeId: number): Promise<StoreProduct[]> {
  return (await http.post<StoreProduct[]>(`/api/v1/stores/${storeId}/sync-products`)).data
}
