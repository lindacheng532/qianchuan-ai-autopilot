<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getErrorMessage } from '../../utils/errors'
import {
  createStore, getProducts, getStoreProducts, getStores, linkStoreProduct, unlinkStoreProduct, updateStore,
} from '../../services/api/products'
import {
  getLoginAccounts, linkLoginAccountStore, unlinkLoginAccountStore,
} from '../../services/api/accounts'
import type { LoginAccount } from '../../services/api/accounts'
import type { Product, Store, StoreCreatePayload, StoreProduct } from '../../types/product'

const props = defineProps<{ active: boolean }>()
const loading = ref(false)
const saving = ref(false)
const stores = ref<Store[]>([])
const loginAccounts = ref<LoginAccount[]>([])
const products = ref<Product[]>([])
const search = ref('')
const statusFilter = ref('ALL')
const dialogVisible = ref(false)
const associationVisible = ref(false)
const listingVisible = ref(false)
const editingStore = ref<Store | null>(null)
const selectedStore = ref<Store | null>(null)
const selectedLoginAccountId = ref<number | undefined>()
const selectedProductId = ref<number | undefined>()
const storeListings = ref<StoreProduct[]>([])
const form = ref<StoreCreatePayload>({
  platform: 'QIANCHUAN', external_store_id: '', store_name: '', status: 'ACTIVE', is_mock: true,
})

const filteredStores = computed(() => stores.value.filter(store =>
  (statusFilter.value === 'ALL' || store.status === statusFilter.value) &&
  (!search.value.trim() || [store.store_name, store.external_store_id]
    .some(value => value.toLowerCase().includes(search.value.trim().toLowerCase()))),
))
const ownerName = (store: Store) =>
  loginAccounts.value.find(account => account.id === store.login_account_id)?.display_name || '未关联登录账号'
const availableLoginAccounts = computed(() => loginAccounts.value.filter(account =>
  account.status === 'ACTIVE' && account.authorization_status !== 'REVOKED',
))
const availableProducts = computed(() => products.value.filter(product =>
  product.status === 'ACTIVE' && !storeListings.value.some(link =>
    link.product_id === product.id && link.listing_status === 'ACTIVE',
  ),
))

async function loadData() {
  loading.value = true
  try {
    const [storeRows, loginRows, productRows] = await Promise.all([
      getStores({ limit: 200 }), getLoginAccounts(), getProducts({ limit: 200 }),
    ])
    stores.value = storeRows
    loginAccounts.value = loginRows
    products.value = productRows
    if (selectedStore.value) selectedStore.value = storeRows.find(row => row.id === selectedStore.value?.id) || null
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '店铺管理数据加载失败'))
  } finally { loading.value = false }
}
watch(() => props.active, active => { if (active) loadData() }, { immediate: true })

function openCreate() {
  editingStore.value = null
  form.value = { platform: 'QIANCHUAN', external_store_id: '', store_name: '', status: 'ACTIVE', is_mock: true }
  dialogVisible.value = true
}
function openEdit(store: Store) {
  editingStore.value = store
  form.value = {
    platform: store.platform, external_store_id: store.external_store_id,
    store_name: store.store_name, status: store.status, is_mock: store.is_mock,
  }
  dialogVisible.value = true
}
async function saveStore() {
  saving.value = true
  try {
    if (editingStore.value) {
      await updateStore(editingStore.value.id, { store_name: form.value.store_name, status: form.value.status })
      ElMessage.success('店铺信息已更新')
    } else {
      await createStore(form.value)
      ElMessage.success('店铺已创建')
    }
    dialogVisible.value = false
    await loadData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存店铺失败'))
  } finally { saving.value = false }
}

async function openAssociation(store: Store) {
  selectedStore.value = store
  selectedLoginAccountId.value = store.login_account_id || undefined
  associationVisible.value = true
}
async function saveAssociation() {
  if (!selectedStore.value) return
  saving.value = true
  try {
    if (selectedStore.value.login_account_id && selectedStore.value.login_account_id !== selectedLoginAccountId.value) {
      await unlinkLoginAccountStore(selectedStore.value.login_account_id, selectedStore.value.id)
    }
    if (selectedLoginAccountId.value && selectedLoginAccountId.value !== selectedStore.value.login_account_id) {
      await linkLoginAccountStore(selectedLoginAccountId.value, selectedStore.value.id)
    }
    associationVisible.value = false
    await loadData()
    ElMessage.success(selectedLoginAccountId.value ? '店铺归属已更新' : '店铺已解除登录账号关联')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '更新店铺归属失败'))
    await loadData()
  } finally { saving.value = false }
}

async function openListings(store: Store) {
  selectedStore.value = store
  listingVisible.value = true
  selectedProductId.value = undefined
  await loadListings()
}
async function loadListings() {
  if (!selectedStore.value) return
  try { storeListings.value = await getStoreProducts(selectedStore.value.id) }
  catch (error) { ElMessage.error(getErrorMessage(error, '店铺商品加载失败')) }
}
async function addListing() {
  if (!selectedStore.value || !selectedProductId.value) return
  saving.value = true
  try {
    await linkStoreProduct(selectedStore.value.id, selectedProductId.value)
    selectedProductId.value = undefined
    await loadListings()
    ElMessage.success('商品已关联到店铺')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '关联商品失败'))
  } finally { saving.value = false }
}
async function removeListing(productId: number) {
  if (!selectedStore.value) return
  try {
    await ElMessageBox.confirm('下架只会停用店铺与商品的关联，不会删除商品。是否继续？', '确认下架', { type: 'warning' })
    await unlinkStoreProduct(selectedStore.value.id, productId)
    await loadListings()
    ElMessage.success('商品已下架')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '下架失败'))
  }
}
function dateText(value: string) {
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}
</script>

<template>
  <section v-if="props.active" class="content-section store-management" v-loading="loading">
    <div class="section-heading">
      <div>
        <div class="eyebrow">STORE OPERATIONS</div>
        <h2>店铺管理</h2>
        <p>管理店铺资料、千川登录账号归属，以及店铺内的商品上架关系。</p>
      </div>
      <div class="store-heading-actions">
        <span class="section-count">{{ stores.length }} 个店铺</span>
        <el-button @click="loadData">刷新</el-button>
        <el-button type="primary" @click="openCreate">新增店铺</el-button>
      </div>
    </div>

    <div class="store-summary-grid">
      <div class="store-summary-card"><span>店铺总数</span><strong>{{ stores.length }}</strong></div>
      <div class="store-summary-card"><span>已关联登录账号</span><strong>{{ stores.filter(store => store.login_account_id !== null).length }}</strong></div>
      <div class="store-summary-card"><span>未关联登录账号</span><strong>{{ stores.filter(store => store.login_account_id === null).length }}</strong></div>
    </div>

    <div class="store-filter-bar">
      <el-input v-model="search" clearable placeholder="搜索店铺名称或店铺 ID" />
      <el-segmented v-model="statusFilter" :options="[{label:'全部',value:'ALL'},{label:'启用',value:'ACTIVE'},{label:'停用',value:'INACTIVE'}]" />
    </div>

    <div class="table-card store-table-card">
      <el-table :data="filteredStores" height="540" stripe empty-text="暂无店铺，请先新增">
        <el-table-column label="店铺" min-width="220">
          <template #default="scope"><div class="store-cell"><strong>{{ scope.row.store_name }}</strong><span>{{ scope.row.external_store_id }}</span></div></template>
        </el-table-column>
        <el-table-column label="登录账号归属" min-width="180">
          <template #default="scope"><div class="store-cell"><strong>{{ ownerName(scope.row) }}</strong><span>{{ scope.row.login_account_id ? loginAccounts.find(row => row.id === scope.row.login_account_id)?.login_name : '可在此分配登录账号' }}</span></div></template>
        </el-table-column>
        <el-table-column label="授权状态" width="120">
          <template #default="scope">
            <el-tag v-if="scope.row.login_account_id" :type="loginAccounts.find(row => row.id === scope.row.login_account_id)?.authorization_status === 'AUTHORIZED' ? 'success' : 'warning'" effect="plain">
              {{ loginAccounts.find(row => row.id === scope.row.login_account_id)?.authorization_status === 'AUTHORIZED' ? '已授权' : '未授权' }}
            </el-tag>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="平台" width="110" prop="platform" />
        <el-table-column label="状态" width="95"><template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template></el-table-column>
        <el-table-column label="数据来源" width="100"><template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'" effect="plain">{{ scope.row.is_mock ? 'Mock' : '真实数据' }}</el-tag></template></el-table-column>
        <el-table-column label="更新时间" min-width="155"><template #default="scope">{{ dateText(scope.row.updated_at) }}</template></el-table-column>
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="scope"><div class="store-row-actions">
            <el-button link type="primary" @click="openAssociation(scope.row)">账号归属</el-button>
            <el-button link type="primary" @click="openListings(scope.row)">管理商品</el-button>
            <el-button link @click="openEdit(scope.row)">编辑</el-button>
          </div></template>
        </el-table-column>
      </el-table>
      <p class="store-footnote">店铺归属一个千川登录账号；解除关联只改变归属关系，不删除店铺或商品历史。</p>
    </div>
  </section>

  <el-dialog v-model="dialogVisible" :title="editingStore ? '编辑店铺' : '新增店铺'" width="560px" destroy-on-close>
    <el-form :model="form" label-position="top">
      <el-form-item label="店铺名称" required><el-input v-model="form.store_name" maxlength="160" /></el-form-item>
      <el-form-item label="外部店铺 ID" required><el-input v-model="form.external_store_id" :disabled="!!editingStore" maxlength="96" /></el-form-item>
      <div class="store-form-grid">
        <el-form-item label="平台"><el-select v-model="form.platform" :disabled="!!editingStore"><el-option label="千川" value="QIANCHUAN" /></el-select></el-form-item>
        <el-form-item label="状态"><el-select v-model="form.status"><el-option label="启用" value="ACTIVE" /><el-option label="停用" value="INACTIVE" /></el-select></el-form-item>
      </div>
      <div class="store-note">当前为 Mock 店铺资料，不代表已完成平台授权或店铺数据同步。</div>
    </el-form>
    <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" :disabled="!form.store_name.trim() || !form.external_store_id.trim()" @click="saveStore">保存店铺</el-button></template>
  </el-dialog>

  <el-dialog v-model="associationVisible" :title="selectedStore ? selectedStore.store_name + ' · 登录账号归属' : '登录账号归属'" width="560px" destroy-on-close>
    <el-form label-position="top">
      <el-form-item label="归属千川登录账号">
        <el-select v-model="selectedLoginAccountId" clearable filterable placeholder="选择登录账号；清空表示解除归属" style="width:100%">
          <el-option v-for="account in availableLoginAccounts" :key="account.id" :label="account.display_name + ' · ' + account.login_name" :value="account.id" />
        </el-select>
      </el-form-item>
      <div class="store-note">一个店铺只能归属一个登录账号。停用账号不会自动删除店铺资料。</div>
    </el-form>
    <template #footer><el-button @click="associationVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveAssociation">保存归属</el-button></template>
  </el-dialog>

  <el-drawer v-model="listingVisible" :title="selectedStore ? selectedStore.store_name + ' · 商品管理' : '店铺商品管理'" size="720px" destroy-on-close>
    <div class="store-listing-add">
      <el-select v-model="selectedProductId" clearable filterable placeholder="选择要上架的商品">
        <el-option v-for="product in availableProducts" :key="product.id" :label="product.product_name + ' · ' + product.external_product_id" :value="product.id" />
      </el-select>
      <el-button type="primary" :disabled="!selectedProductId" :loading="saving" @click="addListing">关联商品</el-button>
    </div>
    <el-table :data="storeListings" stripe empty-text="该店铺暂无商品">
      <el-table-column label="商品" min-width="230"><template #default="scope"><div class="store-cell"><strong>{{ scope.row.product?.product_name || ('商品 #' + scope.row.product_id) }}</strong><span>{{ scope.row.product?.external_product_id || '—' }}</span></div></template></el-table-column>
      <el-table-column label="上架状态" width="110"><template #default="scope"><el-tag :type="scope.row.listing_status === 'ACTIVE' ? 'success' : 'info'">{{ scope.row.listing_status === 'ACTIVE' ? '已上架' : '已下架' }}</el-tag></template></el-table-column>
      <el-table-column label="上架时间" min-width="155"><template #default="scope">{{ scope.row.listed_at ? dateText(scope.row.listed_at) : '—' }}</template></el-table-column>
      <el-table-column label="操作" width="90"><template #default="scope"><el-button v-if="scope.row.listing_status === 'ACTIVE'" link type="danger" @click="removeListing(scope.row.product_id)">下架</el-button><span v-else>—</span></template></el-table-column>
    </el-table>
  </el-drawer>
</template>

<style scoped>
.store-management { padding-bottom: 30px; }
.store-heading-actions { display:flex; align-items:center; gap:12px; }
.store-summary-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; margin:22px 0; }
.store-summary-card { display:grid; gap:8px; padding:17px 19px; border:1px solid #e9edf3; border-radius:12px; background:#fff; }
.store-summary-card span { color:#687386; font-size:12px; }
.store-summary-card strong { color:#202938; font-size:26px; }
.store-filter-bar { display:flex; justify-content:space-between; gap:14px; margin-bottom:14px; }
.store-filter-bar .el-input { max-width:360px; }
.store-table-card { min-height:580px; padding:14px; }
.store-cell { display:grid; gap:5px; min-width:0; }
.store-cell strong { color:#273244; font-size:13px; font-weight:600; }
.store-cell span { color:#929baa; font-size:11px; overflow-wrap:anywhere; }
.store-row-actions { display:flex; align-items:center; gap:5px; white-space:nowrap; }
.store-footnote { margin:13px 3px 0; color:#9298a3; font-size:11px; line-height:1.6; }
.store-form-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.store-note { padding:11px 13px; border-radius:9px; color:#687386; background:#f4f6f9; font-size:11px; line-height:1.6; }
.store-listing-add { display:flex; gap:10px; margin-bottom:16px; }
.store-listing-add .el-select { flex:1; min-width:0; }
@media(max-width:700px) { .store-summary-grid { grid-template-columns:1fr; } .store-heading-actions { flex-wrap:wrap; } .store-filter-bar,.store-listing-add { flex-direction:column; } .store-filter-bar .el-input { max-width:none; } }
</style>
