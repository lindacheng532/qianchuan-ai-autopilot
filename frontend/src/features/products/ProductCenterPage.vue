<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getErrorMessage } from '../../utils/errors'
import {
  getProductAccounts, getProductCosts, getProducts, getStores,
  getStoreProducts, linkProductAccount, unlinkProductAccount,
  createProductCost,
} from '../../services/api/products'
import type { Account } from '../../types/domain'
import type { AccountProduct, Product, ProductCost, ProductCostPayload, Store, StoreProduct } from '../../types/product'

const props = defineProps<{ accounts: Account[]; active: boolean }>()
const loading = ref(false)
const saving = ref(false)
const products = ref<Product[]>([])
const stores = ref<Store[]>([])
const search = ref('')
const statusFilter = ref('ALL')
const storeListings = ref<StoreProduct[]>([])
const storeFilter = ref<number | undefined>()
const detailVisible = ref(false)
const costDialogVisible = ref(false)
const selectedProduct = ref<Product | null>(null)
const costs = ref<ProductCost[]>([])
const accountLinks = ref<AccountProduct[]>([])
const selectedAccountId = ref<number | undefined>()
const productStoreIds = ref<Set<number>>(new Set())

function localDateTimeString() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 19)
}
const costForm = ref<ProductCostPayload>({
  purchase_cost: 0, packaging_cost: 0, shipping_cost: 0,
  platform_commission_rate: 0, other_cost: 0,
  effective_from: localDateTimeString(), change_reason: '',
})
const filteredProducts = computed(() => products.value.filter(product =>
  (!storeFilter.value || productStoreIds.value.has(product.id)) &&
  (statusFilter.value === 'ALL' || !storeFilter.value ||
    storeListings.value.find(row => row.product_id === product.id)?.listing_status === statusFilter.value) &&
  (!search.value.trim() || [product.product_name, product.external_product_id, product.product_code, product.category]
    .some(value => value?.toLowerCase().includes(search.value.trim().toLowerCase()))),
))
const activeAccounts = computed(() => props.accounts.filter(account => account.status === 'ACTIVE'))
const activeAccountLinks = computed(() => accountLinks.value.filter(link => link.status === 'ACTIVE'))
const availableAccounts = computed(() => activeAccounts.value.filter(account =>
  !activeAccountLinks.value.some(link => link.account_id === account.id),
))

async function loadData() {
  loading.value = true
  try {
    const [productRows, storeRows] = await Promise.all([
      getProducts({ limit: 200, linked_store_only: true }), getStores({ limit: 200 }),
    ])
    products.value = productRows
    stores.value = storeRows.filter(store => store.login_account_id !== null)
    if (storeFilter.value) await loadStoreProductIds(storeFilter.value)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '商品中心数据加载失败'))
  } finally { loading.value = false }
}
async function loadStoreProductIds(storeId: number) {
  try {
    const rows = await getStoreProducts(storeId)
    storeListings.value = rows
    productStoreIds.value = new Set(rows.map(row => row.product_id))
  } catch {
    productStoreIds.value = new Set()
    storeListings.value = []
  }
}
watch(() => props.active, active => { if (active) loadData() }, { immediate: true })
watch(storeFilter, async value => {
  if (value) await loadStoreProductIds(value)
  else {
    productStoreIds.value = new Set()
    storeListings.value = []
  }
})

async function openProductDetail(product: Product) {
  selectedProduct.value = product
  detailVisible.value = true
  selectedAccountId.value = undefined
  await loadProductDetail()
}
async function loadProductDetail() {
  if (!selectedProduct.value) return
  try {
    const [costRows, accountRows] = await Promise.all([
      getProductCosts(selectedProduct.value.id),
      getProductAccounts(selectedProduct.value.id),
    ])
    costs.value = costRows
    accountLinks.value = accountRows
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '商品详情加载失败'))
  }
}
function openCostDialog() {
  costForm.value = {
    purchase_cost: 0, packaging_cost: 0, shipping_cost: 0,
    platform_commission_rate: 0, other_cost: 0,
    effective_from: localDateTimeString(), change_reason: '',
  }
  costDialogVisible.value = true
}
async function saveCost() {
  if (!selectedProduct.value) return
  saving.value = true
  try {
    await createProductCost(selectedProduct.value.id, costForm.value)
    ElMessage.success('成本版本已新增')
    costDialogVisible.value = false
    await loadProductDetail()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '新增成本版本失败'))
  } finally { saving.value = false }
}
async function addAccountLink() {
  if (!selectedProduct.value || !selectedAccountId.value) return
  saving.value = true
  try {
    await linkProductAccount(selectedProduct.value.id, selectedAccountId.value)
    selectedAccountId.value = undefined
    await loadProductDetail()
    ElMessage.success('广告账户关联成功')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '关联广告账户失败'))
  } finally { saving.value = false }
}
async function removeAccountLink(accountId: number) {
  if (!selectedProduct.value) return
  try {
    await ElMessageBox.confirm('解除关联不会删除广告账户或商品数据，是否继续？', '解除广告账户关联', { type: 'warning' })
    await unlinkProductAccount(selectedProduct.value.id, accountId)
    await loadProductDetail()
    ElMessage.success('已解除关联')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '解除关联失败'))
  }
}
function listingStatusForProduct(productId: number) {
  if (!storeFilter.value) return null
  return storeListings.value.find(row => row.product_id === productId)?.listing_status || null
}
function money(value: string | number | null | undefined) {
  return Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
function dateText(value: string | null | undefined) {
  return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'
}
</script>

<template>
  <section v-if="props.active" class="content-section product-center" v-loading="loading">
    <div class="section-heading product-heading">
      <div>
        <div class="eyebrow">PRODUCT OPERATIONS</div>
        <h2>商品管理</h2>
        <p>商品信息来自店铺同步；选择具体店铺后查看该店铺的上下架状态。本页面维护成本及广告账户关联。</p>
      </div>
      <div class="product-heading-actions">
        <span class="section-count">{{ products.length }} 个同步商品 · {{ stores.length }} 个已绑定店铺</span>
        <el-button @click="loadData">刷新</el-button>
      </div>
    </div>

    <div class="filter-bar product-filters">
      <el-input v-model="search" clearable placeholder="搜索商品名称、商品 ID、编码或类目" class="product-search" />
      <el-select v-model="storeFilter" clearable placeholder="全部店铺" class="product-filter-select">
        <el-option v-for="store in stores" :key="store.id" :label="store.store_name" :value="store.id" />
      </el-select>
      <el-segmented v-model="statusFilter" :disabled="!storeFilter" :options="[{ label: '全部状态', value: 'ALL' }, { label: '店铺在售', value: 'ACTIVE' }, { label: '店铺已下架', value: 'INACTIVE' }]" />
    </div>
    <div class="table-card product-table-card">
      <el-table class="data-table" :data="filteredProducts" height="540" stripe empty-text="暂无商品，请先在店铺管理中绑定店铺并同步商品">
        <el-table-column label="商品" min-width="240">
          <template #default="scope"><div class="plan-cell"><strong>{{ scope.row.product_name }}</strong><span>{{ scope.row.external_product_id }}</span></div></template>
        </el-table-column>
        <el-table-column label="商品编码 / 类目" min-width="160">
          <template #default="scope"><div class="plan-cell"><strong>{{ scope.row.product_code || '—' }}</strong><span>{{ scope.row.category || '未分类' }}</span></div></template>
        </el-table-column>
        <el-table-column label="店铺上下架" width="125">
          <template #default="scope">
            <el-tag v-if="listingStatusForProduct(scope.row.id) === 'ACTIVE'" type="success" effect="plain">店铺在售</el-tag>
            <el-tag v-else-if="listingStatusForProduct(scope.row.id) === 'INACTIVE'" type="info" effect="plain">店铺已下架</el-tag>
            <span v-else class="product-muted">选择店铺查看</span>
          </template>
        </el-table-column>
        <el-table-column label="数据来源" width="100">
          <template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'" effect="plain">{{ scope.row.is_mock ? 'Mock' : '真实数据' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="更新时间" min-width="155"><template #default="scope">{{ dateText(scope.row.updated_at) }}</template></el-table-column>
        <el-table-column label="操作" width="130" fixed="right">
          <template #default="scope"><el-button link type="primary" @click="openProductDetail(scope.row)">成本 / 账户</el-button></template>
        </el-table-column>
      </el-table>
    </div>
    <p class="product-footnote">商品名称、商品 ID、平台状态不在 AutoPilot 中手动编辑；采购成本等本地经营资料可在商品详情中维护。当前演示数据为 Mock。</p>
  </section>

  <el-drawer v-model="detailVisible" :title="selectedProduct?.product_name || '商品详情'" size="680px" destroy-on-close>
    <template v-if="selectedProduct">
      <div class="product-detail-meta">
        <span>{{ selectedProduct.external_product_id }}</span>
        <el-tag :type="selectedProduct.is_mock ? 'warning' : 'success'">{{ selectedProduct.is_mock ? 'Mock 数据' : '真实数据' }}</el-tag>
        <el-tag v-if="listingStatusForProduct(selectedProduct.id) === 'ACTIVE'" type="success">店铺在售</el-tag>
        <el-tag v-else-if="listingStatusForProduct(selectedProduct.id) === 'INACTIVE'" type="info">店铺已下架</el-tag>
        <span v-else class="product-muted">选择店铺查看上下架状态</span>
      </div>
      <div class="product-detail-section">
        <div class="product-subheading"><div><h3>成本版本</h3><p>按生效时间保留历史记录，不覆盖旧成本。</p></div><el-button type="primary" size="small" @click="openCostDialog">新增成本版本</el-button></div>
        <el-table :data="costs" size="small" stripe empty-text="尚未录入成本">
          <el-table-column label="版本" width="65"><template #default="scope">V{{ scope.row.version }}</template></el-table-column>
          <el-table-column label="采购 / 包装 / 物流" min-width="160"><template #default="scope">¥{{ money(scope.row.purchase_cost) }} / {{ money(scope.row.packaging_cost) }} / {{ money(scope.row.shipping_cost) }}</template></el-table-column>
          <el-table-column label="佣金" width="75"><template #default="scope">{{ (Number(scope.row.platform_commission_rate) * 100).toFixed(2) }}%</template></el-table-column>
          <el-table-column label="生效时间" min-width="155"><template #default="scope">{{ dateText(scope.row.effective_from) }}</template></el-table-column>
          <el-table-column label="结束时间" min-width="155"><template #default="scope">{{ dateText(scope.row.effective_to) }}</template></el-table-column>
        </el-table>
      </div>
      <div class="product-detail-section">
        <div class="product-subheading"><div><h3>关联广告账户</h3><p>一个商品可以关联多个广告账户。</p></div></div>
        <div class="product-link-form">
          <el-select v-model="selectedAccountId" placeholder="选择广告账户" clearable>
            <el-option v-for="account in availableAccounts" :key="account.id" :label="account.account_name" :value="account.id" />
          </el-select>
          <el-button type="primary" :disabled="!selectedAccountId" :loading="saving" @click="addAccountLink">关联账户</el-button>
        </div>
        <el-table :data="activeAccountLinks" size="small" stripe empty-text="暂无关联广告账户">
          <el-table-column label="广告账户" min-width="180"><template #default="scope"><div class="plan-cell"><strong>{{ scope.row.account.account_name }}</strong><span>{{ scope.row.account.account_id }}</span></div></template></el-table-column>
          <el-table-column label="操作" width="90"><template #default="scope"><el-button link type="danger" @click="removeAccountLink(scope.row.account_id)">解除关联</el-button></template></el-table-column>
        </el-table>
      </div>
    </template>
  </el-drawer>

  <el-dialog v-model="costDialogVisible" title="新增成本版本" width="620px" destroy-on-close>
    <el-form :model="costForm" label-position="top">
      <div class="product-form-grid">
        <el-form-item label="采购成本（元）"><el-input-number v-model="costForm.purchase_cost" :min="0" :precision="2" :step="1" /></el-form-item>
        <el-form-item label="包装成本（元）"><el-input-number v-model="costForm.packaging_cost" :min="0" :precision="2" :step="0.5" /></el-form-item>
        <el-form-item label="物流成本（元）"><el-input-number v-model="costForm.shipping_cost" :min="0" :precision="2" :step="0.5" /></el-form-item>
        <el-form-item label="其他成本（元）"><el-input-number v-model="costForm.other_cost" :min="0" :precision="2" :step="0.5" /></el-form-item>
        <el-form-item label="平台佣金比例"><el-input-number v-model="costForm.platform_commission_rate" :min="0" :max="1" :precision="5" :step="0.005" /><small>填写 0.05 代表 5%</small></el-form-item>
        <el-form-item label="生效时间" required><el-date-picker v-model="costForm.effective_from" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" placeholder="选择生效时间" /></el-form-item>
      </div>
      <el-form-item label="变更原因"><el-input v-model="costForm.change_reason" maxlength="255" placeholder="例如：供应商调价" /></el-form-item>
      <div class="product-safety-note">新增版本不会删除历史成本；后续版本会自动结束上一版本的有效期。</div>
    </el-form>
    <template #footer><el-button @click="costDialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveCost">保存成本版本</el-button></template>
  </el-dialog>
</template>

<style scoped>
.product-center { padding-top: 48px; }
.product-heading { align-items: center; }
.product-heading-actions { display: flex; align-items: center; gap: 14px; }
.product-filters { display:flex; justify-content:flex-start; flex-wrap:wrap; gap:12px; margin:24px 0 14px; }
.product-search { width:min(360px,100%); }
.product-filter-select { width:190px; }
.product-table-card { height:570px; padding:14px; }
.product-muted { color:#9298a3; font-size:11px; }
.product-footnote { margin:13px 3px 0; color:#9298a3; font-size:11px; line-height:1.6; }
.product-detail-meta { display:flex; align-items:center; gap:12px; margin-bottom:24px; color:#8b93a1; font-size:12px; }
.product-detail-section { margin-bottom:30px; }
.product-subheading { display:flex; justify-content:space-between; align-items:center; gap:14px; margin-bottom:13px; }
.product-subheading h3 { margin:0 0 5px; color:#202938; font-size:15px; }
.product-subheading p { margin:0; color:#9298a3; font-size:11px; }
.product-link-form { display:flex; align-items:center; gap:10px; margin-bottom:13px; }
.product-link-form .el-select { flex:1; min-width:0; }
.product-form-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:0 18px; }
.product-form-grid .el-input-number, .product-form-grid .el-select, .product-form-grid .el-date-editor { width:100%; }
.product-safety-note { padding:11px 13px; border-radius:10px; color:#687386; background:#f4f6f9; font-size:11px; line-height:1.6; }
@media(max-width:700px) { .product-heading-actions { width:100%; justify-content:space-between; } .product-form-grid { grid-template-columns:1fr; } .product-filter-select,.product-search { width:100%; } .product-link-form { align-items:stretch; flex-direction:column; } }
</style>
