export type Store = {
  id: number
  platform: string
  external_store_id: string
  store_name: string
  status: 'ACTIVE' | 'INACTIVE'
  is_mock: boolean
  login_account_id: number | null
  created_at: string
  updated_at: string
}

export type Product = {
  id: number
  platform: string
  external_product_id: string
  product_name: string
  product_code: string | null
  category: string | null
  status: 'ACTIVE' | 'INACTIVE'
  cover_image_url: string | null
  is_mock: boolean
  created_at: string
  updated_at: string
}

export type ProductCost = {
  id: number
  product_id: number
  version: number
  purchase_cost: string
  packaging_cost: string
  shipping_cost: string
  platform_commission_rate: string
  other_cost: string
  effective_from: string
  effective_to: string | null
  change_reason: string | null
  created_at: string
}

export type StoreProduct = {
  id: number
  store_id: number
  product_id: number
  external_listing_id: string | null
  listing_status: 'ACTIVE' | 'INACTIVE'
  listed_at: string | null
  unlisted_at: string | null
  created_at: string
  product?: Product
}

export type ProductStore = StoreProduct & { store: Store }

export type AccountProduct = {
  id: number
  account_id: number
  product_id: number
  status: string
  first_promoted_at: string | null
  last_promoted_at: string | null
  created_at: string
  account: { id: number; account_id: string; account_name: string; status: string; is_mock: boolean }
}

export type ProductCreatePayload = {
  platform: string
  external_product_id: string
  product_name: string
  product_code?: string | null
  category?: string | null
  status: 'ACTIVE' | 'INACTIVE'
  cover_image_url?: string | null
  is_mock: boolean
}

export type ProductUpdatePayload = Partial<Pick<ProductCreatePayload, 'product_name' | 'product_code' | 'category' | 'status' | 'cover_image_url'>>

export type StoreCreatePayload = {
  platform: string
  external_store_id: string
  store_name: string
  status: 'ACTIVE' | 'INACTIVE'
  is_mock: boolean
}

export type ProductCostPayload = {
  purchase_cost: number
  packaging_cost: number
  shipping_cost: number
  platform_commission_rate: number
  other_cost: number
  effective_from: string
  effective_to?: string | null
  change_reason?: string | null
}
