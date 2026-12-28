<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { Account } from '../../types/domain'
import type {
  DeliveryProduct, DeliveryStrategy, DeliveryStrategyProduct, StrategyCreatePayload,
} from '../../types/delivery'
import {
  addStrategyProduct, changeDeliveryStrategyStatus, createDeliveryStrategy, deleteDeliveryStrategy, getDeliveryAccountConfig,
  getDeliveryProducts, getDeliveryStrategies, getProductAccountLinks,
  getStrategyProducts, removeStrategyProduct, updateDeliveryStrategy,
  updateStrategyProduct,
} from '../../services/api/delivery'
import { getErrorMessage } from '../../utils/errors'
import DeliveryTaskWorkspace from './DeliveryTaskWorkspace.vue'

const props = defineProps<{ accounts: Account[]; active: boolean }>()
const strategies = ref<DeliveryStrategy[]>([])
const productNames = ref<Record<number, string>>({})
const selectedStrategyId = ref<number | null>(null)
const strategyProducts = ref<DeliveryStrategyProduct[]>([])
const loading = ref(false)
const detailLoading = ref(false)
const saving = ref(false)
const productSaving = ref(false)
const dialogVisible = ref(false)
const productDialogVisible = ref(false)
const editingId = ref<number | null>(null)
const availableProducts = ref<Array<DeliveryProduct & { account_product_id: number }>>([])
const selectedProductId = ref<number | null>(null)
const productPriority = ref(100)
const productTargetRoi = ref<number | null>(null)

const form = ref({
  name: '',
  account_id: null as number | null,
  decision_mode: 'AI_ASSISTED' as StrategyCreatePayload['decision_mode'],
  objective: 'ROI' as StrategyCreatePayload['objective'],
  description: '',
  target_roi: 3,
  daily_budget: 500,
})

const selectedStrategy = computed(() =>
  strategies.value.find(item => item.id === selectedStrategyId.value) || null
)
const activeAccounts = computed(() => props.accounts.filter(item => item.status === 'ACTIVE'))
const activeProductCount = computed(() =>
  strategyProducts.value.filter(item => item.status === 'ACTIVE').length
)
const modeLabel = (mode: string) => ({
  AI_AUTO: 'AI 自动决策', AI_ASSISTED: 'AI 辅助决策', MANUAL: '人工决策',
}[mode] || mode)
const statusLabel = (status: string) => ({
  DRAFT: '草稿', ACTIVE: '运行中', PAUSED: '已暂停', ARCHIVED: '已归档',
}[status] || status)
const statusType = (status: string): 'success' | 'warning' | 'info' => ({
  DRAFT: 'info', ACTIVE: 'success', PAUSED: 'warning', ARCHIVED: 'info',
} as Record<string, 'success' | 'warning' | 'info'>)[status] || 'info'

function accountName(id: number) {
  return props.accounts.find(item => item.id === id)?.account_name || `账户 #${id}`
}

async function loadStrategies() {
  loading.value = true
  try {
    strategies.value = await getDeliveryStrategies()
    if (!strategies.value.some(item => item.id === selectedStrategyId.value)) {
      selectedStrategyId.value = strategies.value[0]?.id ?? null
    }
    if (selectedStrategyId.value) await loadStrategyProducts(selectedStrategyId.value)
    else strategyProducts.value = []
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取投放策略失败'))
  } finally {
    loading.value = false
  }
}

async function loadStrategyProducts(id: number) {
  detailLoading.value = true
  try {
    strategyProducts.value = await getStrategyProducts(id)
    const strategy = strategies.value.find(item => item.id === id)
    if (strategy) {
      const products = await getDeliveryProducts(strategy.account_id)
      productNames.value = Object.fromEntries(products.map(item => [item.id, item.product_name]))
    }
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取策略商品失败'))
  } finally {
    detailLoading.value = false
  }
}

function selectStrategy(row: DeliveryStrategy) {
  selectedStrategyId.value = row.id
  loadStrategyProducts(row.id)
}

async function openCreateDialog() {
  editingId.value = null
  form.value = {
    name: '', account_id: activeAccounts.value[0]?.id ?? null,
    decision_mode: 'AI_ASSISTED', objective: 'ROI', description: '',
    target_roi: 3, daily_budget: 500,
  }
  if (form.value.account_id) {
    try {
      const accountConfig = await getDeliveryAccountConfig(form.value.account_id)
      form.value.decision_mode = accountConfig.default_decision_mode
    } catch (error: unknown) {
      ElMessage.error(getErrorMessage(error, '读取账户默认决策模式失败'))
    }
  }
  dialogVisible.value = true
}

function openEditDialog(strategy: DeliveryStrategy) {
  editingId.value = strategy.id
  const config = strategy.rule_config || {}
  form.value = {
    name: strategy.name,
    account_id: strategy.account_id,
    decision_mode: strategy.decision_mode,
    objective: strategy.objective,
    description: strategy.description || '',
    target_roi: Number(config.target_roi ?? 3),
    daily_budget: Number(config.daily_budget ?? 500),
  }
  dialogVisible.value = true
}

async function saveStrategy() {
  if (!form.value.name.trim()) {
    ElMessage.warning('请填写策略名称')
    return
  }
  if (!form.value.account_id) {
    ElMessage.warning('请选择广告账户')
    return
  }
  saving.value = true
  try {
    const payload: StrategyCreatePayload = {
      name: form.value.name.trim(),
      account_id: form.value.account_id,
      decision_mode: form.value.decision_mode,
      objective: form.value.objective,
      description: form.value.description.trim() || null,
      rule_config: {
        target_roi: form.value.target_roi,
        daily_budget: form.value.daily_budget,
      },
    }
    const saved = editingId.value
      ? await updateDeliveryStrategy(editingId.value, {
        name: payload.name, decision_mode: payload.decision_mode,
        objective: payload.objective, description: payload.description,
        rule_config: payload.rule_config,
      })
      : await createDeliveryStrategy(payload)
    ElMessage.success(editingId.value ? '策略已更新' : '策略已创建')
    dialogVisible.value = false
    await loadStrategies()
    selectedStrategyId.value = saved.id
    await loadStrategyProducts(saved.id)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '保存策略失败'))
  } finally {
    saving.value = false
  }
}

async function changeStatus(strategy: DeliveryStrategy, status: 'ACTIVE' | 'PAUSED' | 'ARCHIVED') {
  const action = status === 'ACTIVE' ? '启用' : status === 'PAUSED' ? '暂停' : '归档'
  try {
    await ElMessageBox.confirm(`确定要${action}策略「${strategy.name}」吗？`, `${action}策略`, {
      confirmButtonText: '确定', cancelButtonText: '取消', type: status === 'ARCHIVED' ? 'warning' : 'info',
    })
    await changeDeliveryStrategyStatus(strategy.id, status)
    ElMessage.success(`策略已${action}`)
    await loadStrategies()
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(getErrorMessage(error, `${action}策略失败`))
    }
  }
}

async function deleteStrategy(strategy: DeliveryStrategy) {
  try {
    await ElMessageBox.confirm(
      `确定删除策略「${strategy.name}」吗？仅允许删除没有关联投放任务的非运行中策略，此操作不可恢复。`,
      '删除投放策略',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' },
    )
    await deleteDeliveryStrategy(strategy.id)
    ElMessage.success('投放策略已删除')
    if (selectedStrategyId.value === strategy.id) {
      selectedStrategyId.value = null
      strategyProducts.value = []
    }
    await loadStrategies()
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(getErrorMessage(error, '删除投放策略失败'))
    }
  }
}

async function openProductDialog() {
  if (!selectedStrategy.value) return
  selectedProductId.value = null
  productPriority.value = 100
  productTargetRoi.value = null
  productDialogVisible.value = true
  try {
    const products = await getDeliveryProducts(selectedStrategy.value.account_id)
    const linked = await Promise.all(products.map(async product => {
      const links = await getProductAccountLinks(product.id)
      const accountLink = links.find(link =>
        link.account_id === selectedStrategy.value?.account_id && link.status === 'ACTIVE'
      )
      return accountLink ? { ...product, account_product_id: accountLink.id } : null
    }))
    const usedIds = new Set(strategyProducts.value.map(item => item.account_product_id))
    availableProducts.value = linked.filter(
      (item): item is DeliveryProduct & { account_product_id: number } =>
        item !== null && !usedIds.has(item.account_product_id)
    )
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取账户商品失败'))
    productDialogVisible.value = false
  }
}

async function saveStrategyProduct() {
  if (!selectedStrategy.value || !selectedProductId.value) {
    ElMessage.warning('请选择要加入策略的商品')
    return
  }
  const product = availableProducts.value.find(item => item.id === selectedProductId.value)
  if (!product) return
  productSaving.value = true
  try {
    await addStrategyProduct(selectedStrategy.value.id, {
      account_product_id: product.account_product_id,
      priority: productPriority.value,
      target_roi: productTargetRoi.value,
    })
    ElMessage.success('商品已加入策略')
    productDialogVisible.value = false
    await loadStrategyProducts(selectedStrategy.value.id)
    await loadStrategies()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '添加商品失败'))
  } finally {
    productSaving.value = false
  }
}

async function saveProductPriority(row: DeliveryStrategyProduct, value: number) {
  try {
    await updateStrategyProduct(row.strategy_id, row.id, { priority: value })
    ElMessage.success('商品优先级已更新')
    await loadStrategyProducts(row.strategy_id)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '更新商品优先级失败'))
  }
}

async function toggleStrategyProduct(row: DeliveryStrategyProduct) {
  try {
    await updateStrategyProduct(row.strategy_id, row.id, {
      status: row.status === 'ACTIVE' ? 'INACTIVE' : 'ACTIVE',
    })
    ElMessage.success('商品状态已更新')
    await loadStrategyProducts(row.strategy_id)
    await loadStrategies()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '更新商品状态失败'))
  }
}

async function deleteStrategyProduct(row: DeliveryStrategyProduct) {
  try {
    await ElMessageBox.confirm('移除后该商品不会参与此策略的新投放任务。', '移除策略商品', {
      confirmButtonText: '确认移除', cancelButtonText: '取消', type: 'warning',
    })
    await removeStrategyProduct(row.strategy_id, row.id)
    ElMessage.success('商品已移除')
    await loadStrategyProducts(row.strategy_id)
    await loadStrategies()
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(getErrorMessage(error, '移除商品失败'))
    }
  }
}

watch(() => props.active, active => {
  if (active) loadStrategies()
})
onMounted(() => {
  if (props.active) loadStrategies()
})
</script>

<template>
  <section v-if="props.active" class="content-section delivery-center">
    <div class="section-heading">
      <div>
        <div class="eyebrow">AI DELIVERY CONTROL</div>
        <h2>AI 投放中心</h2>
        <p>统一管理投放策略、商品优先级与决策模式。当前仅运行模拟链路，不会调用真实千川投放接口。</p>
      </div>
      <el-button type="primary" size="large" @click="openCreateDialog">＋ 新建策略</el-button>
    </div>

    <div class="delivery-safety">
      <span class="safety-mark">✓</span>
      <div><strong>模拟执行安全模式</strong><p>策略配置和商品关联会真实保存；真实广告投放操作尚未接入，所有策略均标记为 Mock。</p></div>
      <el-tag type="success" effect="light">真实投放关闭</el-tag>
    </div>

    <div class="delivery-summary">
      <article><span>策略总数</span><strong>{{ strategies.length }}</strong><small>全部账户</small></article>
      <article><span>运行中</span><strong>{{ strategies.filter(item => item.status === 'ACTIVE').length }}</strong><small>已启用策略</small></article>
      <article><span>待配置</span><strong>{{ strategies.filter(item => item.status === 'DRAFT').length }}</strong><small>草稿策略</small></article>
      <article><span>关联商品</span><strong>{{ strategyProducts.filter(item => item.status === 'ACTIVE').length }}</strong><small>当前选中策略</small></article>
    </div>

    <div class="delivery-workspace">
      <div class="delivery-strategy-panel">
        <div class="delivery-panel-heading"><div><strong>投放策略</strong><span>{{ strategies.length }} 条</span></div><el-button text type="primary" @click="loadStrategies">刷新</el-button></div>
        <div v-loading="loading" class="delivery-strategy-list">
          <button
            v-for="item in strategies" :key="item.id"
            class="delivery-strategy-item" :class="{ selected: selectedStrategyId === item.id }"
            @click="selectStrategy(item)"
          >
            <div class="delivery-strategy-item-top"><strong>{{ item.name }}</strong><el-tag :type="statusType(item.status)" size="small" effect="light">{{ statusLabel(item.status) }}</el-tag></div>
            <span>{{ accountName(item.account_id) }}</span>
            <div class="delivery-strategy-item-bottom"><span>{{ modeLabel(item.decision_mode) }}</span><span>v{{ item.version }}</span></div>
          </button>
          <el-empty v-if="!loading && strategies.length === 0" description="还没有投放策略" :image-size="70">
            <el-button type="primary" @click="openCreateDialog">创建第一条策略</el-button>
          </el-empty>
        </div>
      </div>

      <div class="delivery-detail-panel" v-loading="detailLoading">
        <template v-if="selectedStrategy">
          <div class="delivery-detail-heading">
            <div><div class="delivery-detail-kicker">STRATEGY DETAILS · #{{ selectedStrategy.id }}</div><h3>{{ selectedStrategy.name }}</h3><p>{{ selectedStrategy.description || '暂无策略描述' }}</p></div>
            <el-dropdown trigger="click">
              <el-button>策略操作 </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item :disabled="selectedStrategy.status === 'ACTIVE' || selectedStrategy.status === 'ARCHIVED'" @click="openEditDialog(selectedStrategy)">编辑策略</el-dropdown-item>
                  <el-dropdown-item v-if="selectedStrategy.status === 'DRAFT' || selectedStrategy.status === 'PAUSED'" :disabled="activeProductCount === 0" @click="changeStatus(selectedStrategy, 'ACTIVE')">启用策略</el-dropdown-item>
                  <el-dropdown-item v-if="selectedStrategy.status === 'ACTIVE'" @click="changeStatus(selectedStrategy, 'PAUSED')">暂停策略</el-dropdown-item>
                  <el-dropdown-item v-if="selectedStrategy.status !== 'ARCHIVED'" divided @click="changeStatus(selectedStrategy, 'ARCHIVED')">归档策略</el-dropdown-item>
                  <el-dropdown-item v-if="selectedStrategy.status !== 'ACTIVE'" divided @click="deleteStrategy(selectedStrategy)">删除策略</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
          <div class="delivery-detail-metrics">
            <div><span>所属账户</span><strong>{{ accountName(selectedStrategy.account_id) }}</strong></div>
            <div><span>决策模式</span><strong>{{ modeLabel(selectedStrategy.decision_mode) }}</strong></div>
            <div><span>优化目标</span><strong>{{ selectedStrategy.objective === 'ROI' ? '目标 ROI' : selectedStrategy.objective === 'GMV' ? '成交金额' : '订单量' }}</strong></div>
            <div><span>目标 ROI / 日预算</span><strong>{{ selectedStrategy.rule_config.target_roi ?? '—' }} / ¥{{ selectedStrategy.rule_config.daily_budget ?? '—' }}</strong></div>
          </div>

          <div class="delivery-products-heading">
            <div><strong>策略商品</strong><span>{{ activeProductCount }} 个有效商品</span></div>
            <el-button type="primary" plain :disabled="selectedStrategy.status === 'ACTIVE' || selectedStrategy.status === 'ARCHIVED'" @click="openProductDialog">＋ 添加商品</el-button>
          </div>
          <el-table :data="strategyProducts" class="data-table delivery-products-table" stripe empty-text="该策略还没有关联商品">
            <el-table-column label="商品" min-width="210">
              <template #default="scope"><div class="delivery-product-cell"><strong>{{ productNames[scope.row.product_id] || `商品 #${scope.row.product_id}` }}</strong><span>账户商品关联 ID：{{ scope.row.account_product_id }}</span></div></template>
            </el-table-column>
            <el-table-column label="优先级" width="145">
              <template #default="scope"><el-input-number :model-value="scope.row.priority" :min="1" :max="10000" size="small" controls-position="right" :disabled="selectedStrategy.status === 'ACTIVE' || selectedStrategy.status === 'ARCHIVED'" @change="(value: number | undefined) => value && saveProductPriority(scope.row, value)" /></template>
            </el-table-column>
            <el-table-column label="目标 ROI" width="105"><template #default="scope">{{ scope.row.target_roi ?? '继承策略' }}</template></el-table-column>
            <el-table-column label="状态" width="95"><template #default="scope"><el-tag :type="scope.row.status === 'ACTIVE' ? 'success' : 'info'" size="small">{{ scope.row.status === 'ACTIVE' ? '有效' : '停用' }}</el-tag></template></el-table-column>
            <el-table-column label="操作" width="145" fixed="right">
              <template #default="scope"><div class="delivery-row-actions"><el-button link type="primary" :disabled="selectedStrategy.status === 'ACTIVE' || selectedStrategy.status === 'ARCHIVED'" @click="toggleStrategyProduct(scope.row)">{{ scope.row.status === 'ACTIVE' ? '停用' : '启用' }}</el-button><el-button link type="danger" :disabled="selectedStrategy.status === 'ACTIVE' || selectedStrategy.status === 'ARCHIVED'" @click="deleteStrategyProduct(scope.row)">移除</el-button></div></template>
            </el-table-column>
          </el-table>
          <div class="delivery-footer-note">策略版本 v{{ selectedStrategy.version }} · 修改策略配置或商品关联会生成新版本；历史任务将使用创建时的配置快照。</div>
        </template>
        <el-empty v-else description="选择一条策略查看详情，或创建新的投放策略" />
      </div>
    </div>

    <DeliveryTaskWorkspace :strategies="strategies" />
  </section>

  <el-dialog v-model="dialogVisible" :title="editingId ? '编辑投放策略' : '新建投放策略'" width="650px" destroy-on-close>
    <el-form :model="form" label-position="top">
      <el-form-item label="策略名称"><el-input v-model="form.name" maxlength="100" placeholder="例如：主推商品 ROI 稳定增长策略" /></el-form-item>
      <div class="form-two-col">
        <el-form-item label="广告账户"><el-select v-model="form.account_id" :disabled="!!editingId" placeholder="选择广告账户"><el-option v-for="account in activeAccounts" :key="account.id" :label="account.account_name" :value="account.id" /></el-select></el-form-item>
        <el-form-item label="决策模式"><el-select v-model="form.decision_mode"><el-option label="AI 自动决策" value="AI_AUTO" /><el-option label="AI 辅助决策" value="AI_ASSISTED" /><el-option label="人工决策" value="MANUAL" /></el-select></el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="优化目标"><el-select v-model="form.objective"><el-option label="ROI 优先" value="ROI" /><el-option label="成交金额优先" value="GMV" /><el-option label="订单量优先" value="ORDERS" /></el-select></el-form-item>
        <el-form-item label="目标 ROI"><el-input-number v-model="form.target_roi" :min="0" :precision="2" :step="0.1" /></el-form-item>
      </div>
      <el-form-item label="每日预算（元）"><el-input-number v-model="form.daily_budget" :min="0" :precision="2" :step="50" /></el-form-item>
      <el-form-item label="策略说明"><el-input v-model="form.description" type="textarea" :rows="3" maxlength="1000" show-word-limit placeholder="描述策略适用范围和预期目标" /></el-form-item>
      <div class="delivery-mode-hints">
        <div><strong>AI 自动决策</strong><span>按规则校验后进入模拟执行，不调用真实平台。</span></div>
        <div><strong>AI 辅助决策</strong><span>生成建议，需人工审核确认后再模拟执行。</span></div>
        <div><strong>人工决策</strong><span>由人工制定和确认策略，不自动生成决策。</span></div>
      </div>
    </el-form>
    <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" :loading="saving" @click="saveStrategy">保存策略</el-button></template>
  </el-dialog>

  <el-dialog v-model="productDialogVisible" title="添加策略商品" width="560px" destroy-on-close>
    <el-form label-position="top">
      <el-form-item label="选择商品">
        <el-select v-model="selectedProductId" filterable placeholder="选择该账户下已关联的有效商品" style="width:100%">
          <el-option v-for="item in availableProducts" :key="item.id" :label="`${item.product_name}（${item.external_product_id}）`" :value="item.id" />
        </el-select>
        <small class="delivery-form-help">只展示当前广告账户下已关联且有效的商品。</small>
      </el-form-item>
      <div class="form-two-col">
        <el-form-item label="投放优先级"><el-input-number v-model="productPriority" :min="1" :max="10000" /></el-form-item>
        <el-form-item label="商品目标 ROI（选填）"><el-input-number v-model="productTargetRoi" :min="0" :precision="2" :step="0.1" placeholder="继承策略" /></el-form-item>
      </div>
      <el-empty v-if="availableProducts.length === 0" description="当前账户没有可添加的商品，请先在商品中心关联商品" :image-size="72" />
    </el-form>
    <template #footer><el-button @click="productDialogVisible = false">取消</el-button><el-button type="primary" :disabled="availableProducts.length === 0" :loading="productSaving" @click="saveStrategyProduct">添加商品</el-button></template>
  </el-dialog>
</template>

<style scoped>
.delivery-center { padding-bottom: 58px; }
.delivery-safety { display:flex; align-items:center; gap:13px; margin:22px 0; padding:15px 18px; border:1px solid #dcefe5; border-radius:15px; background:#f5fbf7; }
.safety-mark { display:grid; place-items:center; width:28px; height:28px; flex:none; border-radius:50%; color:#16834a; background:#e1f4e8; font-weight:800; }
.delivery-safety strong { color:#24583b; font-size:12px; }
.delivery-safety p { margin:4px 0 0; color:#688172; font-size:11px; }
.delivery-safety .el-tag { margin-left:auto; }
.delivery-summary { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:13px; margin-bottom:20px; }
.delivery-summary article { padding:17px 19px; border:1px solid #e9ebf0; border-radius:15px; background:#fff; }
.delivery-summary span,.delivery-summary small { display:block; color:#858d9b; font-size:11px; }
.delivery-summary strong { display:block; margin:8px 0 4px; color:#202938; font-size:27px; font-weight:700; }
.delivery-workspace { display:grid; grid-template-columns:minmax(240px, .78fr) minmax(0, 2fr); gap:17px; align-items:start; }
.delivery-strategy-panel,.delivery-detail-panel { min-width:0; min-height:470px; border:1px solid #e8eaf0; border-radius:16px; background:#fff; overflow:hidden; }
.delivery-panel-heading { display:flex; align-items:center; justify-content:space-between; padding:17px 18px; border-bottom:1px solid #edf0f4; }
.delivery-panel-heading strong,.delivery-products-heading strong { color:#253044; font-size:13px; }
.delivery-panel-heading span,.delivery-products-heading span { margin-left:8px; color:#8a93a3; font-size:11px; }
.delivery-strategy-list { padding:9px; }
.delivery-strategy-item { display:block; width:100%; margin-bottom:7px; padding:13px; border:1px solid transparent; border-radius:12px; background:#fff; text-align:left; cursor:pointer; transition:.16s ease; }
.delivery-strategy-item:hover { background:#f8faff; }
.delivery-strategy-item.selected { border-color:#cfe2fb; background:#f3f8ff; }
.delivery-strategy-item-top,.delivery-strategy-item-bottom { display:flex; align-items:center; justify-content:space-between; gap:8px; }
.delivery-strategy-item-top strong { min-width:0; overflow:hidden; color:#263247; font-size:12px; text-overflow:ellipsis; white-space:nowrap; }
.delivery-strategy-item>span { display:block; margin-top:8px; color:#737e90; font-size:11px; }
.delivery-strategy-item-bottom { margin-top:11px; color:#8a93a3; font-size:10px; }
.delivery-detail-panel { padding:21px; }
.delivery-detail-heading { display:flex; align-items:flex-start; justify-content:space-between; gap:14px; }
.delivery-detail-kicker { color:#8a95a7; font-size:9px; font-weight:700; letter-spacing:1px; }
.delivery-detail-heading h3 { margin:7px 0 5px; color:#202938; font-size:19px; }
.delivery-detail-heading p { margin:0; color:#818b9a; font-size:11px; }
.delivery-detail-metrics { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin:20px 0 24px; padding:15px; border-radius:13px; background:#f7f8fa; }
.delivery-detail-metrics span,.delivery-detail-metrics strong { display:block; }
.delivery-detail-metrics span { color:#8b94a3; font-size:10px; }
.delivery-detail-metrics strong { margin-top:7px; color:#2b3546; font-size:12px; overflow-wrap:anywhere; }
.delivery-products-heading { display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:12px; }
.delivery-products-table { width:100%; }
.delivery-product-cell strong,.delivery-product-cell span { display:block; }
.delivery-product-cell strong { color:#303b4d; font-size:11px; }
.delivery-product-cell span { margin-top:4px; color:#9099a8; font-size:10px; }
.delivery-row-actions { display:flex; align-items:center; gap:5px; white-space:nowrap; }
.delivery-footer-note { margin-top:15px; color:#9099a8; font-size:10px; line-height:1.6; }
.delivery-mode-hints { display:grid; gap:8px; margin-top:7px; padding:12px; border-radius:12px; background:#f7f8fa; }
.delivery-mode-hints strong,.delivery-mode-hints span { display:block; }
.delivery-mode-hints strong { color:#465267; font-size:11px; }
.delivery-mode-hints span,.delivery-form-help { margin-top:3px; color:#8993a3; font-size:10px; line-height:1.5; }
@media(max-width:900px) {
 .delivery-workspace { grid-template-columns:1fr; }
 .delivery-summary { grid-template-columns:repeat(2,minmax(0,1fr)); }
 .delivery-detail-metrics { grid-template-columns:repeat(2,minmax(0,1fr)); }
}
@media(max-width:600px) {
 .delivery-safety { align-items:flex-start; flex-wrap:wrap; }
 .delivery-safety .el-tag { margin-left:41px; }
 .delivery-summary { gap:8px; }
 .delivery-summary article { padding:13px; }
 .delivery-detail-panel { padding:14px; }
 .delivery-detail-heading { flex-direction:column; }
 .delivery-detail-metrics { padding:12px; }
}
</style>
