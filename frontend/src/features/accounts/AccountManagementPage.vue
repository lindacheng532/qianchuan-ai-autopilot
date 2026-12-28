<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getErrorMessage } from '../../utils/errors'
import {
  createAccount, createLoginAccount, getAccountStores, getAccounts, getLoginAccountAdvertiserAccounts,
  getLoginAccounts, linkLoginAccountAdvertiserAccount, linkLoginAccountStore,
  unlinkLoginAccountAdvertiserAccount, unlinkLoginAccountStore, updateAccount, updateLoginAccount,
} from '../../services/api/accounts'
import type { AccountStore, LoginAccount } from '../../services/api/accounts'
import type { Account } from '../../types/domain'

const props = defineProps<{ active: boolean }>()
const activeTab = ref('login')
const loading = ref(false)
const saving = ref(false)
const loginAccounts = ref<LoginAccount[]>([])
const advertiserAccounts = ref<Account[]>([])
const stores = ref<AccountStore[]>([])
const loginDialogVisible = ref(false)
const advertiserDialogVisible = ref(false)
const associationVisible = ref(false)
const editingLogin = ref<LoginAccount | null>(null)
const editingAdvertiser = ref<Account | null>(null)
const selectedLogin = ref<LoginAccount | null>(null)
const linkedAdvertiserAccounts = ref<Account[]>([])
const selectedAdvertiserId = ref<number | undefined>()
const selectedStoreId = ref<number | undefined>()
const loginForm = ref({ login_name: '', display_name: '', remark: '' })
const advertiserForm = ref({ account_id: '', account_name: '' })

const availableAdvertiserAccounts = computed(() => advertiserAccounts.value.filter(account =>
  account.status === 'ACTIVE' && !linkedAdvertiserAccounts.value.some(link => link.id === account.id),
))
const linkedStores = computed(() => stores.value.filter(store => store.login_account_id === selectedLogin.value?.id))
const availableStores = computed(() => stores.value.filter(store =>
  store.status === 'ACTIVE' && (store.login_account_id === null || store.login_account_id === selectedLogin.value?.id),
))

async function loadData() {
  loading.value = true
  try {
    const [loginRows, accountRows, storeRows] = await Promise.all([
      getLoginAccounts(), getAccounts(), getAccountStores(),
    ])
    loginAccounts.value = loginRows
    advertiserAccounts.value = accountRows
    stores.value = storeRows
    if (selectedLogin.value) {
      selectedLogin.value = loginRows.find(row => row.id === selectedLogin.value?.id) || null
    }
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '账号管理数据加载失败'))
  } finally {
    loading.value = false
  }
}

watch(() => props.active, active => { if (active) loadData() }, { immediate: true })

function openCreateLogin() {
  editingLogin.value = null
  loginForm.value = { login_name: '', display_name: '', remark: '' }
  loginDialogVisible.value = true
}

function openEditLogin(row: LoginAccount) {
  editingLogin.value = row
  loginForm.value = { login_name: row.login_name, display_name: row.display_name, remark: row.remark || '' }
  loginDialogVisible.value = true
}

async function saveLogin() {
  saving.value = true
  try {
    if (editingLogin.value) {
      await updateLoginAccount(editingLogin.value.id, {
        display_name: loginForm.value.display_name,
        remark: loginForm.value.remark || null,
      })
      ElMessage.success('登录账号信息已更新')
    } else {
      await createLoginAccount({
        login_name: loginForm.value.login_name,
        display_name: loginForm.value.display_name,
        remark: loginForm.value.remark || null,
        is_mock: true,
      })
      ElMessage.success('登录账号已添加')
    }
    loginDialogVisible.value = false
    await loadData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存登录账号失败'))
  } finally { saving.value = false }
}

async function toggleLoginStatus(row: LoginAccount) {
  const nextStatus = row.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'INACTIVE' ? '停用后不能再关联新的店铺或广告账户，是否继续？' : '确定重新启用此登录账号？',
      '确认账号状态变更',
      { type: 'warning' },
    )
    await updateLoginAccount(row.id, { status: nextStatus })
    await loadData()
    ElMessage.success(nextStatus === 'ACTIVE' ? '账号已启用' : '账号已停用')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '更新账号状态失败'))
  }
}

async function toggleAdvertiserStatus(row: Account) {
  const nextStatus = row.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'INACTIVE' ? '停用后该广告账户不能用于新增关联和后续投放任务，是否继续？' : '确定重新启用此广告账户？',
      '确认广告账户状态变更',
      { type: 'warning' },
    )
    await updateAccount(row.id, { status: nextStatus })
    await loadData()
    ElMessage.success(nextStatus === 'ACTIVE' ? '广告账户已启用' : '广告账户已停用')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '更新广告账户状态失败'))
  }
}

function openCreateAdvertiser() {
  editingAdvertiser.value = null
  advertiserForm.value = { account_id: '', account_name: '' }
  advertiserDialogVisible.value = true
}

function openEditAdvertiser(row: Account) {
  editingAdvertiser.value = row
  advertiserForm.value = { account_id: row.account_id, account_name: row.account_name }
  advertiserDialogVisible.value = true
}

async function saveAdvertiser() {
  saving.value = true
  try {
    if (editingAdvertiser.value) {
      await updateAccount(editingAdvertiser.value.id, { account_name: advertiserForm.value.account_name })
      ElMessage.success('广告账户信息已更新')
    } else {
      await createAccount({
        account_id: advertiserForm.value.account_id,
        account_name: advertiserForm.value.account_name,
        platform: 'QIANCHUAN',
        status: 'ACTIVE',
        is_mock: true,
      })
      ElMessage.success('广告账户已添加')
    }
    advertiserDialogVisible.value = false
    await loadData()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '保存广告账户失败'))
  } finally { saving.value = false }
}

async function openAssociations(row: LoginAccount) {
  selectedLogin.value = row
  associationVisible.value = true
  selectedAdvertiserId.value = undefined
  selectedStoreId.value = undefined
  try {
    linkedAdvertiserAccounts.value = await getLoginAccountAdvertiserAccounts(row.id)
    stores.value = await getAccountStores()
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '读取账号关联失败'))
  }
}

async function addAdvertiserLink() {
  if (!selectedLogin.value || !selectedAdvertiserId.value) return
  saving.value = true
  try {
    await linkLoginAccountAdvertiserAccount(selectedLogin.value.id, selectedAdvertiserId.value)
    linkedAdvertiserAccounts.value = await getLoginAccountAdvertiserAccounts(selectedLogin.value.id)
    selectedAdvertiserId.value = undefined
    ElMessage.success('广告账户关联成功')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '关联广告账户失败'))
  } finally { saving.value = false }
}

async function removeAdvertiserLink(accountId: number) {
  if (!selectedLogin.value) return
  try {
    await ElMessageBox.confirm('仅解除登录账号与广告账户的关联，不会删除广告账户。是否继续？', '解除关联', { type: 'warning' })
    await unlinkLoginAccountAdvertiserAccount(selectedLogin.value.id, accountId)
    linkedAdvertiserAccounts.value = await getLoginAccountAdvertiserAccounts(selectedLogin.value.id)
    ElMessage.success('已解除关联')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '解除关联失败'))
  }
}

async function addStoreLink() {
  if (!selectedLogin.value || !selectedStoreId.value) return
  saving.value = true
  try {
    await linkLoginAccountStore(selectedLogin.value.id, selectedStoreId.value)
    stores.value = await getAccountStores()
    selectedStoreId.value = undefined
    ElMessage.success('店铺关联成功')
  } catch (error) {
    ElMessage.error(getErrorMessage(error, '关联店铺失败'))
  } finally { saving.value = false }
}

async function removeStoreLink(storeId: number) {
  if (!selectedLogin.value) return
  try {
    await ElMessageBox.confirm('解除后店铺仍会保留，可重新关联到其他登录账号。是否继续？', '解除店铺关联', { type: 'warning' })
    await unlinkLoginAccountStore(selectedLogin.value.id, storeId)
    stores.value = await getAccountStores()
    ElMessage.success('已解除店铺关联')
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(getErrorMessage(error, '解除店铺关联失败'))
  }
}
</script>

<template>
  <section v-if="props.active" class="content-section account-management" v-loading="loading">
    <div class="section-heading">
      <div>
        <div class="eyebrow">ACCOUNT MANAGEMENT</div>
        <h2>账号管理</h2>
        <p>分别管理千川登录账号与广告账户，并维护登录账号对应的店铺和广告账户关系。</p>
      </div>
      <el-button @click="loadData">刷新</el-button>
    </div>

    <div class="account-summary-grid">
      <div class="account-summary-card"><span>千川登录账号</span><strong>{{ loginAccounts.length }}</strong><small>用于管理抖音 / 千川后台身份</small></div>
      <div class="account-summary-card"><span>广告账户</span><strong>{{ advertiserAccounts.length }}</strong><small>用于承载广告计划与投放数据</small></div>
      <div class="account-summary-card"><span>已关联店铺</span><strong>{{ stores.filter(store => store.login_account_id !== null).length }}</strong><small>店铺归属一个登录账号</small></div>
    </div>

    <div class="account-toolbar">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="千川登录账号" name="login" />
        <el-tab-pane label="千川广告账户" name="advertiser" />
      </el-tabs>
      <el-button v-if="activeTab === 'login'" type="primary" @click="openCreateLogin">添加登录账号</el-button>
      <el-button v-else type="primary" @click="openCreateAdvertiser">添加广告账户</el-button>
    </div>

    <div v-if="activeTab === 'login'" class="table-card account-table-card">
      <el-table :data="loginAccounts" height="520" stripe empty-text="暂无登录账号，请先添加">
        <el-table-column label="登录账号" min-width="230">
          <template #default="scope"><div class="account-cell"><strong>{{ scope.row.display_name }}</strong><span>{{ scope.row.login_name }}</span></div></template>
        </el-table-column>
        <el-table-column label="授权状态" width="130">
          <template #default="scope"><el-tag :type="scope.row.authorization_status === 'AUTHORIZED' ? 'success' : 'warning'" effect="plain">{{ scope.row.authorization_status === 'AUTHORIZED' ? '已授权' : '未授权' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="账号状态" width="110">
          <template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template>
        </el-table-column>
        <el-table-column label="备注" prop="remark" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" width="230" fixed="right">
          <template #default="scope">
            <div class="account-row-actions">
              <el-button link type="primary" @click="openAssociations(scope.row)">关联管理</el-button>
              <el-button link @click="openEditLogin(scope.row)">编辑</el-button>
              <el-button link :type="scope.row.status === 'ACTIVE' ? 'danger' : 'success'" @click="toggleLoginStatus(scope.row)">{{ scope.row.status === 'ACTIVE' ? '停用' : '启用' }}</el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>
      <p class="account-footnote">当前仅维护登录身份资料，官方 OAuth 授权流程尚未接入；不会采集或保存明文密码、Cookie。</p>
    </div>

    <div v-else class="table-card account-table-card">
      <el-table :data="advertiserAccounts" height="520" stripe empty-text="暂无广告账户，请先添加">
        <el-table-column label="广告账户" min-width="240">
          <template #default="scope"><div class="account-cell"><strong>{{ scope.row.account_name }}</strong><span>{{ scope.row.account_id }}</span></div></template>
        </el-table-column>
        <el-table-column label="平台" width="120"><template #default="scope">{{ scope.row.platform || 'QIANCHUAN' }}</template></el-table-column>
        <el-table-column label="数据来源" width="110"><template #default="scope"><el-tag :type="scope.row.is_mock ? 'warning' : 'success'" effect="plain">{{ scope.row.is_mock ? 'Mock' : '真实数据' }}</el-tag></template></el-table-column>
        <el-table-column label="状态" width="100"><template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" effect="plain">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template></el-table-column>
        <el-table-column label="操作" width="160" fixed="right"><template #default="scope"><div class="account-row-actions"><el-button link @click="openEditAdvertiser(scope.row)">编辑</el-button><el-button link :type="scope.row.status === 'ACTIVE' ? 'danger' : 'success'" @click="toggleAdvertiserStatus(scope.row)">{{ scope.row.status === 'ACTIVE' ? '停用' : '启用' }}</el-button></div></template></el-table-column>
      </el-table>
      <p class="account-footnote">广告账户与登录账号是不同实体；一个登录账号可关联多个广告账户。</p>
    </div>
  </section>

  <el-dialog v-model="loginDialogVisible" :title="editingLogin ? '编辑登录账号' : '添加千川登录账号'" width="560px" destroy-on-close>
    <el-form label-position="top">
      <el-form-item label="登录标识" required><el-input v-model="loginForm.login_name" :disabled="!!editingLogin" maxlength="128" placeholder="手机号、邮箱或平台登录标识" /></el-form-item>
      <el-form-item label="账号显示名称" required><el-input v-model="loginForm.display_name" maxlength="128" placeholder="例如：主运营账号" /></el-form-item>
      <el-form-item label="备注"><el-input v-model="loginForm.remark" maxlength="255" type="textarea" :rows="2" /></el-form-item>
      <div class="account-safety-note">添加资料不会登录抖音或千川后台。OAuth 授权能力将在官方应用接入后开放。</div>
    </el-form>
    <template #footer><el-button @click="loginDialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" :disabled="!loginForm.login_name.trim() || !loginForm.display_name.trim()" @click="saveLogin">保存</el-button></template>
  </el-dialog>

  <el-dialog v-model="advertiserDialogVisible" :title="editingAdvertiser ? '编辑广告账户' : '添加千川广告账户'" width="560px" destroy-on-close>
    <el-form label-position="top">
      <el-form-item label="广告账户 ID" required><el-input v-model="advertiserForm.account_id" :disabled="!!editingAdvertiser" maxlength="64" placeholder="千川广告账户 ID" /></el-form-item>
      <el-form-item label="广告账户名称" required><el-input v-model="advertiserForm.account_name" maxlength="128" /></el-form-item>
      <div class="account-safety-note">手动添加的账户先以 Mock / 待接入方式管理，不代表已完成平台授权。</div>
    </el-form>
    <template #footer><el-button @click="advertiserDialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" :disabled="!advertiserForm.account_id.trim() || !advertiserForm.account_name.trim()" @click="saveAdvertiser">保存</el-button></template>
  </el-dialog>

  <el-drawer v-model="associationVisible" :title="selectedLogin ? selectedLogin.display_name + ' · 关联管理' : '关联管理'" size="720px" destroy-on-close>
    <template v-if="selectedLogin">
      <div class="association-section">
        <div class="association-heading"><div><h3>关联广告账户</h3><p>一个登录账号可以关联多个广告账户。</p></div></div>
        <div class="association-add">
          <el-select v-model="selectedAdvertiserId" clearable filterable placeholder="选择待关联的广告账户">
            <el-option v-for="account in availableAdvertiserAccounts" :key="account.id" :label="account.account_name + ' · ' + account.account_id" :value="account.id" />
          </el-select>
          <el-button type="primary" :disabled="!selectedAdvertiserId" :loading="saving" @click="addAdvertiserLink">添加关联</el-button>
        </div>
        <el-table :data="linkedAdvertiserAccounts" stripe empty-text="尚未关联广告账户">
          <el-table-column label="广告账户" min-width="220"><template #default="scope"><div class="account-cell"><strong>{{ scope.row.account_name }}</strong><span>{{ scope.row.account_id }}</span></div></template></el-table-column>
          <el-table-column label="状态" width="100"><template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template></el-table-column>
          <el-table-column label="操作" width="90"><template #default="scope"><el-button link type="danger" @click="removeAdvertiserLink(scope.row.id)">解除</el-button></template></el-table-column>
        </el-table>
      </div>
      <el-divider />
      <div class="association-section">
        <div class="association-heading"><div><h3>归属店铺</h3><p>每个店铺归属一个千川登录账号。</p></div></div>
        <div class="association-add">
          <el-select v-model="selectedStoreId" clearable filterable placeholder="选择待关联的店铺">
            <el-option v-for="store in availableStores" :key="store.id" :label="store.store_name + ' · ' + store.external_store_id" :value="store.id" />
          </el-select>
          <el-button type="primary" :disabled="!selectedStoreId" :loading="saving" @click="addStoreLink">关联店铺</el-button>
        </div>
        <el-table :data="linkedStores" stripe empty-text="尚未关联店铺">
          <el-table-column label="店铺" min-width="220"><template #default="scope"><div class="account-cell"><strong>{{ scope.row.store_name }}</strong><span>{{ scope.row.external_store_id }}</span></div></template></el-table-column>
          <el-table-column label="状态" width="100"><template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'">{{ scope.row.status === 'ACTIVE' ? '启用' : '停用' }}</el-tag></template></el-table-column>
          <el-table-column label="操作" width="90"><template #default="scope"><el-button link type="danger" @click="removeStoreLink(scope.row.id)">解除</el-button></template></el-table-column>
        </el-table>
      </div>
    </template>
  </el-drawer>
</template>

<style scoped>
.account-management { padding-bottom: 30px; }
.account-summary-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 22px 0 24px; }
.account-summary-card { padding: 17px 19px; border: 1px solid #e9edf3; border-radius: 12px; background: #fff; display: grid; gap: 7px; }
.account-summary-card span { color: #687386; font-size: 12px; }
.account-summary-card strong { color: #202938; font-size: 26px; line-height: 1.1; }
.account-summary-card small { color: #9aa2ae; font-size: 11px; }
.account-toolbar { display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 14px; }
.account-toolbar :deep(.el-tabs__header) { margin: 0; }
.account-table-card { min-height: 570px; padding: 14px; }
.account-cell { display: grid; gap: 5px; min-width: 0; }
.account-cell strong { color: #273244; font-size: 13px; font-weight: 600; }
.account-cell span { color: #929baa; font-size: 11px; overflow-wrap: anywhere; }
.account-row-actions { display: flex; align-items: center; gap: 7px; white-space: nowrap; }
.account-footnote { margin: 13px 3px 0; color: #9298a3; font-size: 11px; line-height: 1.6; }
.account-safety-note { padding: 11px 13px; border-radius: 9px; color: #687386; background: #f4f6f9; font-size: 11px; line-height: 1.6; }
.association-section { margin-bottom: 22px; }
.association-heading { display: flex; justify-content: space-between; margin-bottom: 13px; }
.association-heading h3 { margin: 0 0 5px; color: #202938; font-size: 15px; }
.association-heading p { margin: 0; color: #9298a3; font-size: 11px; }
.association-add { display: flex; gap: 10px; margin-bottom: 13px; }
.association-add .el-select { flex: 1; min-width: 0; }
@media (max-width: 700px) {
  .account-summary-grid { grid-template-columns: 1fr; }
  .account-toolbar { align-items: flex-start; }
  .association-add { align-items: stretch; flex-direction: column; }
}
</style>
