<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getErrorMessage } from '../../utils/errors'
import {
  createProduct, createProductCost, getProductAccounts, getProductCosts,
  getProducts, getStores, linkProductAccount, unlinkProductAccount, updateProduct,
} from '../../services/api/products'
import type { Account } from '../../types/domain'
import type {
  AccountProduct, Product, ProductCost, ProductCostPayload, ProductCreatePayload, Store,
} from '../../types/product'

const props = defineProps<{ accounts: Account[]; active: boolean }>()

type ProductForm = ProductCreatePayload

const loading = ref(false)
const saving = ref(false)
const products = ref<Product[]>([])
const stores = ref<Store[]>([])
const search = ref('')
const statusFilter = ref('ALL')
const storeFilter = ref<number | undefined>()
const productDialogVisible = ref(false)
const costDialogVisible = ref(false)
const detailVisible = ref(false)
const productEditing = ref<Product | null>(null)
const selectedProduct = ref<Product | null>(null)
const costs = ref<ProductCost[]>([])
const accountLinks = ref<AccountProduct[]>([])
const selectedAccountId = ref<number | undefined>()

function localDateTimeString() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 19)
}

const emptyProductForm = (): ProductForm => ({
  platform: 'QIANCHUAN', external_product_id: '', product_name: '',
  product_code: '', category: '', status: 'ACTIVE', cover_image_url: '', is_mock: true,
})
const productForm = ref<ProductForm>(emptyProductForm())
const storeForm = ref<StoreForm>(emptyStoreForm())
const costForm = ref<ProductCostPayload>({
  purchase_cost: 0, packaging_cost: 0, shipping_cost: 0,
  platform_commission_rate: 0, other_cost: 0,
  effective_from: localDateTimeString(),
  change_reason: '',
})

const filteredProducts = computed(() => products.value.filter(product =>
  (statusFilter.value === 'ALL' || product.status === statusFilter.value) &&
  (!storeFilter.value || productStoreIds.value.has(product.id)) &&
  (!search.value.trim() || [product.product_name, product.external_product_id, product.product_code, product.category]
    .some(value => value?.toLowerCase().includes(search.value.trim().toLowerCase())))
))
const productStoreIds = ref<Set<number>>(new Set())
const activeAccounts = computed(() => props.accounts.filter(account => account.status === 'ACTIVE'))
const activeAccountLinks = computed(() => accountLinks.value.filter(link => link.status === 'ACTIVE'))
const availableAccounts = computed(() => activeAccounts.value.filter(account =>
  !activeAccountLinks.value.some(link => link.account_id === account.id)
))


async function loadData() {
  loading.value = true
  try {
    const [productRows, storeRows] = await Promise.all([getProducts({ limit: 200 }), getStores({ limit: 200 })])
    products.value = productRows
    stores.value = storeRows
    if (storeFilter.value) await loadStoreProductIds(storeFilter.value)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '商品中心数据加载失败'))
  } finally {
    loading.value = false
  }
}

async function loadStoreProductIds(storeId: number) {
  try {
    const rows = await getStoreProducts(storeId)
    productStoreIds.value = new Set(rows.filter(row => row.listing_status === 'ACTIVE').map(row => row.product_id))
  } catch {
    productStoreIds.value = new Set()
  }
}

watch(() => props.active, active => { if (active) loadData() }, { immediate: true })
watch(storeFilter, async value => {
  if (value) await loadStoreProductIds(value)
  else productStoreIds.value = new Set()
})

function openCreateProduct() {
  productEditing.value = null
  productForm.value = emptyProductForm()
  productDialogVisible.value = true
}

function openEditProduct(product: Product) {
  productEditing.value = product
  productForm.value = {
    platform: product.platform, external_product_id: product.external_product_id,
    product_name: product.product_name, product_code: product.product_code || '',
    category: product.category || '', status: product.status,
    cover_image_url: product.cover_image_url || '', is_mock: product.is_mock,
  }
  productDialogVisible.value = true
}

async function saveProduct() {
  saving.value = true
  try {
    if (productEditing.value) {
      const { product_name, product_code, category, status, cover_image_url } = productForm.value
      await updateProduct(productEditing.value.id, { product_name, product_code: product_code || null, category: category || null, status, cover_image_url: cover_image_url || null })
      ElMessage.success('商品信息已更新')
    } else {
      await createProduct({ ...productForm.value, product_code: productForm.value.product_code || null, category: productForm.value.category || null, cover_image_url: productForm.value.cover_image_url || null })
      ElMessage.success('商品已创建')
    }
    productDialogVisible.value = false
    await loadData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存商品失败'))
  } finally { saving.value = false }
}

async function openProductDetail(product: Product) {
  selectedProduct.value = product
  detailVisible.value = true
  await loadProductDetail()
}

async function loadProductDetail() {
  if (!selectedProduct.value) return
  try {
    const [costRows, accountRows] = await Promise.all([
      getProductCosts(selectedProduct.value.id), getProductAccounts(selectedProduct.value.id),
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
    effective_from: new Date().toISOString().slice(0, 19), change_reason: '',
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
        <p>统一管理商品资料、成本版本及其广告账户关联，为投放决策提供准确的商品基础数据。</p>
      </div>
      <div class="product-heading-actions">
        <span class="section-count">{{ products.length }} 个商品 · {{ stores.length }} 个可筛选店铺</span>
        <el-button @click="loadData">刷新</el-button>
      </div>
    </div>

    <div class="product-toolbar">
      <el-button type="primary" @click="openCreateProduct">新增商品</el-button>
    </div>

    <template>
      <div class="filter-bar product-filters">
        <el-input v-model="search" clearable placeholder="搜索商品名称、商品 ID、编码或类目" class="product-search" />
        <el-select v-model="storeFilter" clearable placeholder="全部店铺" class="product-filter-select">
          <el-option v-for="store in stores" :key="store.id" :label="store.store_name" :value="store.id" />
        </el-select>
        <el-segmented v-model="statusFilter" :options="[{ label: '全部', value: 'ALL' }, { label: '启用', value: 'ACTIVE' }, { label: '停用', value: 'INACTIVE' }]" />
      </div>
      <div class="table-card product-table-card">
        <el-table class="data-table" :data="filteredProducts" height="520" stripe empty-text="暂无商品，先创建一个商品">
          <el-table-column label="商品" min-width="230">
            <template #default="scope">
              <div class="plan-cell"><strong>{{ scope.row.product_name }}</strong><span>{{ scope.row.external_product_id }}</span></div>
            </template>
          </el-table-column>
          <el-table-column label="商品编码 / 类目" min-width="160">
            <template #default="scope"><div class="plan-cell"><strong>{{ scope.row.product_code || '—' }}</strong><span>{{ scope.row.category || '未分类' }}</span></div></template>
          </el-table-column>
          <el-table-column label="平台" width="110" prop="platform" />
          <el-table-column label="状态" width="90">
            <template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template>
          </el-table-column>
          <el-table-column label="数据来源" width="100">
            <template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'" effect="plain">{{ scope.row.is_mock ? 'Mock' : '真实数据' }}</el-tag></template>
          </el-table-column>
          <el-table-column label="更新时间" min-width="155"><template #default="scope">{{ dateText(scope.row.updated_at) }}</template></el-table-column>
          <el-table-column label="操作" width="190" fixed="right">
            <template #default="scope">
              <div class="product-row-actions">
                <el-button link type="primary" @click="openProductDetail(scope.row)">成本 / 账户</el-button>
                <el-button link @click="openEditProduct(scope.row)">编辑</el-button>
              </div>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <p class="product-footnote">商品创建和成本维护当前使用本地 Mock 数据；不会触发千川广告投放操作。</p>
    </template>

  </section>

  <el-dialog v-model="productDialogVisible" :title="productEditing ? '编辑商品' : '新增商品'" width="620px" destroy-on-close>
    <el-form :model="productForm" label-position="top">
      <div class="product-form-grid">
        <el-form-item label="商品名称" required><el-input v-model="productForm.product_name" maxlength="200" placeholder="请输入商品名称" /></el-form-item>
        <el-form-item label="外部商品 ID" required><el-input v-model="productForm.external_product_id" :disabled="!!productEditing" maxlength="96" placeholder="平台商品唯一编号" /></el-form-item>
        <el-form-item label="商品编码"><el-input v-model="productForm.product_code" maxlength="96" /></el-form-item>
        <el-form-item label="商品类目"><el-input v-model="productForm.category" maxlength="96" /></el-form-item>
        <el-form-item label="平台"><el-select v-model="productForm.platform" :disabled="!!productEditing"><el-option label="千川" value="QIANCHUAN" /></el-select></el-form-item>
        <el-form-item label="状态"><el-select v-model="productForm.status"><el-option label="启用" value="ACTIVE" /><el-option label="停用" value="INACTIVE" /></el-select></el-form-item>
      </div>
      <el-form-item label="商品封面 URL"><el-input v-model="productForm.cover_image_url" placeholder="可选，填写图片地址" /></el-form-item>
      <div class="product-safety-note">当前为 Mock 商品数据，不会自动同步平台商品或创建广告。</div>
    </el-form>
    <template #footer><el-button @click="productDialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" :disabled="!productForm.product_name.trim() || !productForm.external_product_id.trim()" @click="saveProduct">保存商品</el-button></template>
  </el-dialog>



  <el-drawer v-model="detailVisible" :title="selectedProduct?.product_name || '商品详情'" size="680px" destroy-on-close>
    <template v-if="selectedProduct">
      <div class="product-detail-meta"><span>{{ selectedProduct.external_product_id }}</span><el-tag :type="selectedProduct.is_mock ? 'warning' : 'success'">{{ selectedProduct.is_mock ? 'Mock 数据' : '真实数据' }}</el-tag></div>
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
      <div class="product-safety-note">新增版本不会删除历史成本；如果是后续版本，系统会自动结束上一版本的有效期。</div>
    </el-form>
    <template #footer><el-button @click="costDialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveCost">保存成本版本</el-button></template>
  </el-dialog>


</template>

<style scoped>
.product-center { padding-top: 48px; }
.product-heading { align-items: center; }
.product-heading-actions { display: flex; align-items: center; gap: 14px; }
.product-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin: 25px 0 14px; border-bottom: 1px solid #e8e9ed; }
.product-tabs { flex: 1; min-width: 0; }
.product-tabs :deep(.el-tabs__header) { margin: 0; }
.product-tabs :deep(.el-tabs__nav-wrap::after) { display: none; }
.product-tabs :deep(.el-tabs__item) { height: 43px; font-size: 13px; }
.product-tabs :deep(.el-tabs__active-bar) { height: 2px; }
.product-filters { justify-content: flex-start; flex-wrap: wrap; }
.product-search { width: min(360px, 100%); }
.product-filter-select { width: 190px; }
.product-table-card { height: 570px; }
.product-row-actions { display: flex; align-items: center; gap: 6px; white-space: nowrap; }
.product-footnote { margin: 13px 3px 0; color: #9298a3; font-size: 11px; line-height: 1.6; }
.product-form-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 18px; }
.product-form-grid .el-input-number, .product-form-grid .el-select, .product-form-grid .el-date-editor { width: 100%; }
.product-safety-note { padding: 11px 13px; border-radius: 10px; color: #687386; background: #f4f6f9; font-size: 11px; line-height: 1.6; }
.product-detail-meta { display: flex; align-items: center; gap: 12px; margin-bottom: 24px; color: #8b93a1; font-size: 12px; }
.product-detail-section { margin-bottom: 30px; }
.product-subheading { display: flex; justify-content: space-between; align-items: center; gap: 14px; margin-bottom: 13px; }
.product-subheading h3 { margin: 0 0 5px; color: #202938; font-size: 15px; }
.product-subheading p { margin: 0; color: #9298a3; font-size: 11px; }
.product-link-form { display: flex; align-items: center; gap: 10px; margin-bottom: 13px; }
.product-link-form .el-select { flex: 1; min-width: 0; }
.listing-link-form { margin-bottom: 17px; }
@media (max-width: 700px) {
  .product-heading-actions { width: 100%; justify-content: space-between; }
  .product-toolbar { align-items: center; }
  .product-form-grid { grid-template-columns: 1fr; }
  .product-filter-select, .product-search { width: 100%; }
  .product-link-form { align-items: stretch; flex-direction: column; }
}
</style>
