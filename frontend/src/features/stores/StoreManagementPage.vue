<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getErrorMessage } from '../../utils/errors'
import {
  bindDiscoveredStore, getAvailableStores, getLoginAccounts, getAccountStores,
  unlinkLoginAccountStore,
} from '../../services/api/accounts'
import type { AccountStore, DiscoveredStore, LoginAccount } from '../../services/api/accounts'
import { syncStoreProducts } from '../../services/api/products'

const props = defineProps<{ active: boolean }>()
const loading = ref(false)
const saving = ref(false)
const loginAccounts = ref<LoginAccount[]>([])
const stores = ref<AccountStore[]>([])
const discoveryVisible = ref(false)
const selectedLoginAccount = ref<LoginAccount | null>(null)
const discoveredStores = ref<DiscoveredStore[]>([])
const discoveryLoading = ref(false)
const unbindingStoreId = ref<string | null>(null)
const search = ref('')

const filteredStores = computed(() => stores.value.filter(store =>
  !search.value.trim() || [store.store_name, store.external_store_id]
    .some(value => value.toLowerCase().includes(search.value.trim().toLowerCase())),
))
const ownerName = (store: AccountStore) =>
  loginAccounts.value.find(account => account.id === store.login_account_id)?.display_name || '未关联登录账号'

async function loadData() {
  loading.value = true
  try {
    const [loginRows, storeRows] = await Promise.all([getLoginAccounts(), getAccountStores()])
    loginAccounts.value = loginRows
    stores.value = storeRows.filter(store => store.login_account_id !== null)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '店铺管理数据加载失败'))
  } finally { loading.value = false }
}
watch(() => props.active, active => { if (active) loadData() }, { immediate: true })

async function openDiscovery(account: LoginAccount) {
  selectedLoginAccount.value = account
  discoveryVisible.value = true
  discoveryLoading.value = true
  discoveredStores.value = []
  try {
    discoveredStores.value = await getAvailableStores(account.id)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '获取店铺列表失败'))
  } finally { discoveryLoading.value = false }
}

async function bindStore(store: DiscoveredStore) {
  if (!selectedLoginAccount.value) return
  saving.value = true
  try {
    const boundStore = await bindDiscoveredStore(selectedLoginAccount.value.id, {
      external_store_id: store.external_store_id,
      store_name: store.store_name,
    })
    await loadData()
    try {
      const syncedProducts = await syncStoreProducts(boundStore.id)
      ElMessage.success(store.is_mock
        ? `Mock 店铺已绑定，并同步了 ${syncedProducts.length} 条演示商品`
        : `店铺已绑定，并同步了 ${syncedProducts.length} 条商品`)
    } catch (syncError) {
      ElMessage.warning(`店铺已绑定，但商品同步失败：${getErrorMessage(syncError, '请稍后重试')}`)
    }
    discoveredStores.value = await getAvailableStores(selectedLoginAccount.value.id)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '绑定店铺失败'))
  } finally { saving.value = false }
}

async function unbindStore(store: AccountStore): Promise<boolean> {
  if (store.login_account_id === null) return false
  try {
    await ElMessageBox.confirm(
      '解除绑定只会取消 AutoPilot 与该店铺的关联，不会删除抖音店铺或历史商品资料。是否继续？',
      '确认解除绑定',
      { type: 'warning' },
    )
    await unlinkLoginAccountStore(store.login_account_id, store.id)
    await loadData()
    ElMessage.success('店铺已解除绑定')
    return true
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '解除绑定失败'))
    return false
  }
}

async function unbindDiscoveredStore(store: DiscoveredStore) {
  const loginAccount = selectedLoginAccount.value
  if (!loginAccount) return
  const boundStore = stores.value.find(item =>
    item.external_store_id === store.external_store_id
    && item.login_account_id === loginAccount.id,
  )
  if (!boundStore) {
    try {
      discoveredStores.value = await getAvailableStores(loginAccount.id)
    } catch (error) {
      ElMessage.error(getErrorMessage(error, '刷新店铺列表失败'))
    }
    return
  }

  unbindingStoreId.value = store.external_store_id
  try {
    if (await unbindStore(boundStore)) {
      discoveredStores.value = await getAvailableStores(loginAccount.id)
    }
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '刷新店铺列表失败'))
  } finally {
    unbindingStoreId.value = null
  }
}

async function syncProducts(store: AccountStore) {
  saving.value = true
  try {
    const rows = await syncStoreProducts(store.id)
    ElMessage.success(`商品同步完成：读取到 ${rows.length} 条商品关联（当前为 Mock 演示数据）`)
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '商品同步失败'))
  } finally { saving.value = false }
}

</script>

<template>
  <section v-if="props.active" class="content-section store-management" v-loading="loading">
    <div class="section-heading">
      <div>
        <div class="eyebrow">STORE OPERATIONS</div>
        <h2>店铺管理</h2>
        <p>从已添加的抖音登录账号获取店铺，选择后绑定；绑定后可同步店铺商品。</p>
      </div>
      <div class="store-heading-actions">
        <span class="section-count">{{ stores.length }} 个已绑定店铺</span>
        <el-button @click="loadData">刷新</el-button>
      </div>
    </div>

    <div class="store-section-heading">
      <div><h3>登录账号</h3><p>从登录账号获取其可访问的店铺，不再手动创建店铺资料。</p></div>
    </div>
    <div class="table-card store-table-card">
      <el-table :data="loginAccounts" stripe empty-text="请先在账号管理中添加千川登录账号">
        <el-table-column label="登录账号" min-width="220">
          <template #default="scope"><div class="store-cell"><strong>{{ scope.row.display_name }}</strong><span>{{ scope.row.login_name }}</span></div></template>
        </el-table-column>
        <el-table-column label="授权状态" width="125">
          <template #default="scope">
            <el-tag :type="scope.row.authorization_status === 'AUTHORIZED' ? 'success' : 'warning'" effect="plain">
              {{ scope.row.authorization_status === 'AUTHORIZED' ? '已授权' : scope.row.is_mock ? 'Mock 模式' : '未授权' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="数据来源" width="105">
          <template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'" effect="plain">{{ scope.row.is_mock ? 'Mock' : '官方账号' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="状态" width="95">
          <template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="scope"><el-button type="primary" link :disabled="scope.row.status !== 'ACTIVE' || !scope.row.is_mock" @click="openDiscovery(scope.row)">{{ scope.row.is_mock ? '获取模拟店铺' : '官方接口待接入' }}</el-button></template>
        </el-table-column>
      </el-table>
    </div>

    <div class="store-section-heading store-bound-heading">
      <div><h3>已绑定店铺</h3><p>店铺资料来自账号店铺列表；商品同步后会自动进入商品管理。</p></div>
    </div>
    <div class="store-summary-grid">
      <div class="store-summary-card"><span>已绑定店铺</span><strong>{{ stores.length }}</strong></div>
      <div class="store-summary-card"><span>真实店铺</span><strong>{{ stores.filter(store => !store.is_mock).length }}</strong></div>
      <div class="store-summary-card"><span>Mock 店铺</span><strong>{{ stores.filter(store => store.is_mock).length }}</strong></div>
    </div>
    <div class="store-filter-bar"><el-input v-model="search" clearable placeholder="搜索店铺名称或店铺 ID" /></div>
    <div class="table-card store-table-card">
      <el-table :data="filteredStores" stripe empty-text="暂无已绑定店铺，请从上方登录账号获取店铺">
        <el-table-column label="店铺" min-width="230">
          <template #default="scope"><div class="store-cell"><strong>{{ scope.row.store_name }}</strong><span>{{ scope.row.external_store_id }}</span></div></template>
        </el-table-column>
        <el-table-column label="所属登录账号" min-width="180">
          <template #default="scope"><div class="store-cell"><strong>{{ ownerName(scope.row) }}</strong><span>{{ loginAccounts.find(row => row.id === scope.row.login_account_id)?.login_name || '—' }}</span></div></template>
        </el-table-column>
        <el-table-column label="店铺状态" width="110">
          <template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'">{{ scope.row.status === 'ACTIVE' ? '营业中' : '停用' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="数据来源" width="100">
          <template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'">{{ scope.row.is_mock ? 'Mock' : '真实数据' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="操作" width="190" fixed="right">
          <template #default="scope"><div class="store-row-actions">
            <el-button link type="primary" :disabled="!scope.row.is_mock" :loading="saving" @click="syncProducts(scope.row)">{{ scope.row.is_mock ? '同步商品' : '官方接口待接入' }}</el-button>
            <el-button link type="danger" @click="unbindStore(scope.row)">解除绑定</el-button>
          </div></template>
        </el-table-column>
      </el-table>
    </div>
    <p class="store-footnote">当前 Mock 账号返回演示店铺和演示商品；真实抖音店铺列表及商品同步需待官方 OAuth 与开放接口接入后启用。</p>
  </section>

  <el-dialog v-model="discoveryVisible" :title="selectedLoginAccount ? selectedLoginAccount.display_name + ' · 获取店铺' : '获取店铺'" width="680px" destroy-on-close>
    <div class="store-discovery-note">系统正在读取该登录账号可访问的店铺。当前若为 Mock 账号，展示的是模拟数据，不代表真实抖音店铺。</div>
    <el-table v-loading="discoveryLoading" :data="discoveredStores" stripe empty-text="没有发现可绑定的店铺">
      <el-table-column label="店铺名称" min-width="230">
        <template #default="scope"><div class="store-cell"><strong>{{ scope.row.store_name }}</strong><span>{{ scope.row.external_store_id }}</span></div></template>
      </el-table-column>
      <el-table-column label="来源" width="100"><template #default="scope"><el-tag type="warning" effect="plain">{{ scope.row.is_mock ? 'Mock' : '官方' }}</el-tag></template></el-table-column>
      <el-table-column label="操作" width="120">
        <template #default="scope">
          <el-button
            v-if="scope.row.already_bound"
            type="danger"
            link
            :loading="unbindingStoreId === scope.row.external_store_id"
            :disabled="unbindingStoreId !== null && unbindingStoreId !== scope.row.external_store_id"
            @click="unbindDiscoveredStore(scope.row)"
          >解除绑定</el-button>
          <el-button v-else type="primary" link :loading="saving" @click="bindStore(scope.row)">绑定店铺</el-button>
        </template>
      </el-table-column>
    </el-table>
    <template #footer><el-button @click="discoveryVisible = false">关闭</el-button></template>
  </el-dialog>
</template>

<style scoped>
.store-management { padding-bottom: 30px; }
.store-heading-actions { display:flex; align-items:center; gap:12px; }
.store-section-heading { display:flex; justify-content:space-between; align-items:center; margin:24px 0 12px; }
.store-section-heading h3 { margin:0 0 5px; color:#202938; font-size:15px; }
.store-section-heading p { margin:0; color:#9298a3; font-size:11px; }
.store-bound-heading { margin-top:30px; }
.store-summary-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; margin:18px 0; }
.store-summary-card { display:grid; gap:8px; padding:17px 19px; border:1px solid #e9edf3; border-radius:12px; background:#fff; }
.store-summary-card span { color:#687386; font-size:12px; }
.store-summary-card strong { color:#202938; font-size:26px; }
.store-filter-bar { display:flex; justify-content:flex-end; gap:14px; margin-bottom:14px; }
.store-filter-bar .el-input { max-width:360px; }
.store-table-card { padding:14px; }
.store-cell { display:grid; gap:5px; min-width:0; }
.store-cell strong { color:#273244; font-size:13px; font-weight:600; }
.store-cell span { color:#929baa; font-size:11px; overflow-wrap:anywhere; }
.store-row-actions { display:flex; align-items:center; gap:5px; white-space:nowrap; }
.store-footnote { margin:13px 3px 0; color:#9298a3; font-size:11px; line-height:1.6; }
.store-discovery-note { margin-bottom:14px; padding:11px 13px; border-radius:9px; color:#687386; background:#f4f6f9; font-size:12px; line-height:1.6; }
@media(max-width:700px) { .store-summary-grid { grid-template-columns:1fr; } .store-heading-actions { flex-wrap:wrap; } .store-filter-bar { flex-direction:column; } .store-filter-bar .el-input { max-width:none; } }
</style>
