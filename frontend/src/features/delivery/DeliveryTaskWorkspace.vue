<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../../services/http'
import type { DeliveryStrategy } from '../../types/delivery'
import { getErrorMessage } from '../../utils/errors'

type Task = { id: number; task_no: string; strategy_id: number; decision_mode: string; status: string; created_at: string }
type Decision = { id: number; decision_type: string; decision_source: string; status: string; reasoning?: string; recommendation: Record<string, unknown> }
type Allocation = { id: number; task_product_id: number; allocated_budget: number; spent_amount: number }
type TaskProduct = { id: number; product_name_snapshot: string; priority: number; cost_snapshot: Record<string, string | number> }
type AccountConfig = { id: number; account_id: number; default_decision_mode: string; daily_budget_limit: number; total_budget_limit: number; product_budget_limit: number; min_roi: number; max_active_products: number; risk_config: Record<string, unknown> }
type BudgetPlan = { id: number; total_budget: number; daily_budget: number; allocation_mode: string; status: string }
type BudgetAdjustment = { id: number; adjustment_scope: string; previous_amount: number; new_amount: number; reason: string; created_at: string }
type Execution = { id: number; execution_no: string; status: string; result_snapshot: Record<string, unknown>; created_at: string }

const props = defineProps<{ strategies: DeliveryStrategy[] }>()
const accountConfig = ref<AccountConfig | null>(null)
const accountConfigForm = ref({ default_decision_mode: 'AI_ASSISTED', daily_budget_limit: 5000, total_budget_limit: 50000, product_budget_limit: 2000, min_roi: 1, max_active_products: 100 })
const accountConfigSaving = ref(false)
const activeStrategies = computed(() => props.strategies.filter(item => item.status === 'ACTIVE'))
const tasks = ref<Task[]>([])
const selectedTaskId = ref<number | null>(null)
const decisions = ref<Decision[]>([])
const allocations = ref<Allocation[]>([])
const taskProducts = ref<TaskProduct[]>([])
const budgetPlan = ref<BudgetPlan | null>(null)
const budgetAdjustments = ref<BudgetAdjustment[]>([])
const budgetPlanTotal = ref(0)
const budgetPlanDaily = ref(0)
const executions = ref<Execution[]>([])
const loading = ref(false)
const saving = ref(false)
const strategyId = ref<number | null>(null)
const totalBudget = ref(500)
const dailyBudget = ref(500)
const allocationMode = ref<'MANUAL' | 'PRIORITY' | 'AI_OPTIMIZED'>('PRIORITY')
const allocationReason = ref('人工预算分配调整')
const humanDecisionDialog = ref(false)
const humanDecisionSaving = ref(false)
const humanDecisionForm = ref({ reasoning: '' })

const selectedTask = computed(() => tasks.value.find(item => item.id === selectedTaskId.value) || null)
const selectedAccountId = computed(() => props.strategies.find(item => item.id === strategyId.value)?.account_id ?? null)

async function loadAccountConfig(accountId: number) {
  try {
    const { data } = await http.get<AccountConfig>(`/api/v1/delivery/accounts/${accountId}/config`)
    accountConfig.value = data
    accountConfigForm.value = {
      default_decision_mode: data.default_decision_mode,
      daily_budget_limit: Number(data.daily_budget_limit),
      total_budget_limit: Number(data.total_budget_limit),
      product_budget_limit: Number(data.product_budget_limit),
      min_roi: Number(data.min_roi),
      max_active_products: data.max_active_products,
    }
  } catch (error: unknown) { ElMessage.error(getErrorMessage(error, '读取账户投放风控配置失败')) }
}

async function saveAccountConfig() {
  if (!selectedAccountId.value) return
  accountConfigSaving.value = true
  try {
    const { data } = await http.put<AccountConfig>(`/api/v1/delivery/accounts/${selectedAccountId.value}/config`, accountConfigForm.value)
    accountConfig.value = data
    ElMessage.success('账户预算与风险边界已保存')
  } catch (error: unknown) { ElMessage.error(getErrorMessage(error, '保存账户风控配置失败')) }
  finally { accountConfigSaving.value = false }
}

async function loadTasks() {
  loading.value = true
  try {
    tasks.value = (await http.get<Task[]>('/api/v1/delivery/tasks')).data
    if (!tasks.value.some(item => item.id === selectedTaskId.value)) selectedTaskId.value = tasks.value[0]?.id ?? null
    if (selectedTaskId.value) await loadTaskDetails(selectedTaskId.value)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取投放任务失败'))
  } finally { loading.value = false }
}

async function loadTaskDetails(id: number) {
  const [decisionResult, allocationResult, executionResult, budgetResult, adjustmentResult, taskProductResult] = await Promise.all([
    http.get<Decision[]>(`/api/v1/delivery/tasks/${id}/decisions`),
    http.get<Allocation[]>(`/api/v1/delivery/tasks/${id}/budget/allocations`),
    http.get<Execution[]>(`/api/v1/delivery/tasks/${id}/executions`),
    http.get<BudgetPlan>(`/api/v1/delivery/tasks/${id}/budget`),
    http.get<BudgetAdjustment[]>(`/api/v1/delivery/tasks/${id}/budget/adjustments`),
    http.get<TaskProduct[]>(`/api/v1/delivery/tasks/${id}/products`),
  ])
  decisions.value = decisionResult.data
  allocations.value = allocationResult.data
  executions.value = executionResult.data
  budgetPlan.value = budgetResult.data
  budgetPlanTotal.value = Number(budgetResult.data.total_budget)
  budgetPlanDaily.value = Number(budgetResult.data.daily_budget)
  budgetAdjustments.value = adjustmentResult.data
  taskProducts.value = taskProductResult.data
}

async function deleteTask(task: Task) {
  try {
    await ElMessageBox.confirm(
      `确定删除任务「${task.task_no}」及其预算、决策和商品快照吗？此操作不可恢复。已有执行记录的任务不允许删除。`,
      '删除投放任务',
      { confirmButtonText: '确认删除', cancelButtonText: '取消', type: 'warning' },
    )
    await http.delete(`/api/v1/delivery/tasks/${task.id}`)
    ElMessage.success('投放任务已删除')
    if (selectedTaskId.value === task.id) selectedTaskId.value = null
    await loadTasks()
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(getErrorMessage(error, '删除投放任务失败'))
    }
  }
}

function taskProductName(taskProductId: number) {
  return taskProducts.value.find(item => item.id === taskProductId)?.product_name_snapshot || `任务商品 #${taskProductId}`
}

function taskProductCost(taskProductId: number) {
  const product = taskProducts.value.find(item => item.id === taskProductId)
  if (!product || !Object.keys(product.cost_snapshot || {}).length) return '暂无成本快照'
  const cost = product.cost_snapshot
  return `成本 v${cost.version || '—'} · 采购 ¥${cost.purchase_cost || 0} · 包装 ¥${cost.packaging_cost || 0} · 运费 ¥${cost.shipping_cost || 0}`
}

async function createTask() {
  if (!strategyId.value) { ElMessage.warning('请选择已启用的策略'); return }
  saving.value = true
  try {
    const { data } = await http.post<Task>('/api/v1/delivery/tasks', {
      strategy_id: strategyId.value, total_budget: totalBudget.value,
      daily_budget: dailyBudget.value, allocation_mode: allocationMode.value,
    })
    ElMessage.success('模拟投放任务已创建')
    await loadTasks()
    selectedTaskId.value = data.id
    await loadTaskDetails(data.id)
  } catch (error: unknown) { ElMessage.error(getErrorMessage(error, '创建投放任务失败')) }
  finally { saving.value = false }
}

function openHumanDecisionDialog() {
  if (!selectedTaskId.value || !budgetPlan.value) return
  humanDecisionForm.value = { reasoning: '' }
  humanDecisionDialog.value = true
}

async function createHumanDecision() {
  if (!selectedTaskId.value) return
  if (!humanDecisionForm.value.reasoning.trim()) {
    ElMessage.warning('请填写人工决策说明')
    return
  }
  humanDecisionSaving.value = true
  try {
    await http.post(`/api/v1/delivery/tasks/${selectedTaskId.value}/decisions/manual`, {
      reasoning: humanDecisionForm.value.reasoning.trim(),
    })
    humanDecisionDialog.value = false
    ElMessage.success('人工决策已创建并确认')
    await loadTaskDetails(selectedTaskId.value)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '创建人工决策失败'))
  } finally { humanDecisionSaving.value = false }
}

async function reviewDecision(row: Decision, approved: boolean) {
  try {
    await ElMessageBox.confirm(approved ? '确认批准该 AI 投放建议？' : '确认拒绝该 AI 投放建议？', '决策审核', { type: 'warning' })
    await http.post(`/api/v1/delivery/decisions/${row.id}/review`, { approved, comment: approved ? '人工审核通过' : '人工审核拒绝' })
    ElMessage.success(approved ? '决策已批准' : '决策已拒绝')
    if (selectedTaskId.value) await loadTaskDetails(selectedTaskId.value)
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getErrorMessage(error, '审核失败'))
  }
}

async function saveBudgetPlan() {
  if (!selectedTaskId.value) return
  saving.value = true
  try {
    await http.patch(`/api/v1/delivery/tasks/${selectedTaskId.value}/budget`, {
      total_budget: budgetPlanTotal.value, daily_budget: budgetPlanDaily.value,
      reason: allocationReason.value || '人工调整预算计划',
    })
    ElMessage.success('任务预算计划已调整')
    await loadTaskDetails(selectedTaskId.value)
  } catch (error: unknown) { ElMessage.error(getErrorMessage(error, '调整预算计划失败')) }
  finally { saving.value = false }
}

async function saveAllocations() {
  if (!selectedTaskId.value) return
  saving.value = true
  try {
    await http.put(`/api/v1/delivery/tasks/${selectedTaskId.value}/budget/allocations`, {
      reason: allocationReason.value,
      allocations: allocations.value.map(row => ({ allocation_id: row.id, allocated_budget: Number(row.allocated_budget) })),
    })
    ElMessage.success('商品预算分配已保存')
    await loadTaskDetails(selectedTaskId.value)
  } catch (error: unknown) { ElMessage.error(getErrorMessage(error, '保存预算分配失败')) }
  finally { saving.value = false }
}

async function executeDecision(row: Decision) {
  try {
    await ElMessageBox.confirm('这将运行本地模拟执行，不会向千川平台发送任何请求。', '模拟执行确认', { type: 'warning' })
    const key = `delivery-${row.id}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
    await http.post(`/api/v1/delivery/decisions/${row.id}/execute`, {}, { headers: { 'Idempotency-Key': key } })
    ElMessage.success('模拟执行完成')
    if (selectedTaskId.value) await loadTaskDetails(selectedTaskId.value)
    await loadTasks()
  } catch (error: unknown) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(getErrorMessage(error, '模拟执行失败'))
  }
}

watch(selectedAccountId, accountId => {
  if (accountId) loadAccountConfig(accountId)
  else accountConfig.value = null
}, { immediate: true })

onMounted(() => { loadTasks() })

watch(() => props.strategies, rows => {
  if (!strategyId.value) strategyId.value = rows.find(item => item.status === 'ACTIVE')?.id ?? null
}, { immediate: true })

watch(strategyId, id => {
  const strategy = props.strategies.find(item => item.id === id)
  const configuredDaily = Number(strategy?.rule_config?.daily_budget ?? 0)
  if (configuredDaily > 0) dailyBudget.value = configuredDaily
}, { immediate: true })
</script>

<template>
  <section class="task-workspace">
    <div class="task-heading">
      <div><div class="eyebrow">TASKS · BUDGET · DECISIONS</div><h3>投放任务与执行</h3><p>从策略生成任务、分配预算、审核决策并查看模拟执行记录。</p></div>
      <el-button @click="loadTasks" :loading="loading">刷新任务</el-button>
    </div>
    <div class="task-create-row">
      <el-select v-model="strategyId" placeholder="选择已启用策略" style="min-width:220px">
        <el-option v-for="item in activeStrategies" :key="item.id" :label="item.name" :value="item.id" />
      </el-select>
      <el-input-number v-model="totalBudget" :min="1" :precision="2" controls-position="right" />
      <el-input-number v-model="dailyBudget" :min="1" :max="accountConfig?.daily_budget_limit" :precision="2" controls-position="right" />
      <el-select v-model="allocationMode" style="width:145px">
        <el-option label="按优先级分配" value="PRIORITY" />
        <el-option label="AI 优化分配" value="AI_OPTIMIZED" />
        <el-option label="手动分配" value="MANUAL" />
      </el-select>
      <el-button type="primary" :loading="saving" :disabled="!activeStrategies.length" @click="createTask">创建模拟任务</el-button>
    </div>
    <div class="task-create-hint">每日预算默认读取所选策略配置，可按需调整，但不能超过广告账户的每日预算上限；任务总预算是本次任务累计预算上限。</div>
    <div v-if="accountConfig" class="account-guardrails">
      <div class="account-guardrails-heading"><strong>账户级预算与风控边界</strong><span>任务与商品预算不得突破此处限制</span></div>
      <div class="account-guardrails-fields">
        <label>默认决策模式<el-select v-model="accountConfigForm.default_decision_mode" size="small"><el-option label="AI 自动决策" value="AI_AUTO" /><el-option label="AI 辅助决策" value="AI_ASSISTED" /><el-option label="人工决策" value="MANUAL" /></el-select></label>
        <label>每日预算上限<el-input-number v-model="accountConfigForm.daily_budget_limit" :min="1" :precision="2" size="small" /></label>
        <label>总预算上限<el-input-number v-model="accountConfigForm.total_budget_limit" :min="1" :precision="2" size="small" /></label>
        <label>单商品预算上限<el-input-number v-model="accountConfigForm.product_budget_limit" :min="1" :precision="2" size="small" /></label>
        <label>最低 ROI<el-input-number v-model="accountConfigForm.min_roi" :min="0" :precision="2" size="small" /></label>
        <label>最大投放商品数<el-input-number v-model="accountConfigForm.max_active_products" :min="1" :max="10000" size="small" /></label>
        <el-button size="small" type="primary" :loading="accountConfigSaving" @click="saveAccountConfig">保存账户边界</el-button>
      </div>
    </div>

    <div class="task-content-grid">
      <div class="task-list-panel">
        <div class="task-panel-title">任务列表 <span>{{ tasks.length }} 条</span></div>
        <div v-for="task in tasks" :key="task.id" class="task-list-item" :class="{ selected: selectedTaskId === task.id }">
          <button class="task-list-select" type="button" @click="selectedTaskId = task.id; loadTaskDetails(task.id)">
            <strong>{{ task.task_no }}</strong><span>{{ task.decision_mode }} · {{ task.status }}</span>
          </button>
          <el-button class="task-delete-button" link type="danger" size="small" :disabled="!['DRAFT', 'PENDING', 'CANCELLED'].includes(task.status)" :title="['DRAFT', 'PENDING', 'CANCELLED'].includes(task.status) ? '删除任务' : '已开始执行或已完成的任务不可删除'" @click.stop="deleteTask(task)">删除</el-button>
        </div>
        <el-empty v-if="!tasks.length" description="暂无投放任务" :image-size="65" />
      </div>
      <div class="task-detail-panel" v-loading="loading">
        <template v-if="selectedTask">
          <div class="task-panel-title">任务详情 <span>{{ selectedTask.task_no }}</span></div>
          <div class="task-subtitle">任务预算计划</div>
          <div v-if="budgetPlan" class="budget-plan-row">
            <label>总预算 <el-input-number v-model="budgetPlanTotal" :min="1" :precision="2" size="small" :disabled="selectedTask.status !== 'PENDING'" /></label>
            <label>每日预算 <el-input-number v-model="budgetPlanDaily" :min="1" :precision="2" size="small" :disabled="selectedTask.status !== 'PENDING'" /></label>
            <el-button size="small" type="primary" :loading="saving" :disabled="selectedTask.status !== 'PENDING'" @click="saveBudgetPlan">调整预算计划</el-button>
          </div>
          <div class="task-subtitle">决策记录</div>
          <div v-for="decision in decisions" :key="decision.id" class="decision-card">
            <div><strong>{{ decision.decision_source === 'AI' ? 'AI 建议' : '人工决策' }} · {{ decision.decision_type }}</strong><el-tag size="small" :type="decision.status === 'APPROVED' || decision.status === 'EXECUTED' ? 'success' : decision.status === 'REJECTED' || decision.status === 'FAILED' ? 'danger' : 'warning'">{{ decision.status }}</el-tag></div>
            <p>{{ decision.reasoning || '暂无说明' }}</p>
            <div class="decision-actions">
              <template v-if="decision.status === 'PENDING_REVIEW'"><el-button size="small" type="success" @click="reviewDecision(decision, true)">批准</el-button><el-button size="small" type="danger" plain @click="reviewDecision(decision, false)">拒绝</el-button></template>
              <el-button v-if="decision.status === 'APPROVED'" size="small" type="primary" @click="executeDecision(decision)">模拟执行</el-button>
            </div>
          </div>
          <div v-if="selectedTask.decision_mode === 'MANUAL' && !decisions.length" class="decision-actions">
            <el-button size="small" type="primary" @click="openHumanDecisionDialog">制定人工决策</el-button>
          </div>
          <el-empty v-if="!decisions.length" description="该模式尚无决策记录" :image-size="55" />
          <div class="task-subtitle">商品预算分配</div>
          <div v-for="row in allocations" :key="row.id" class="allocation-row">
            <span>{{ taskProductName(row.task_product_id) }}<small class="allocation-cost">{{ taskProductCost(row.task_product_id) }}</small></span><el-input-number v-model="row.allocated_budget" :min="0" :precision="2" size="small" controls-position="right" />
          </div>
          <div v-if="allocations.length" class="allocation-save"><el-input v-model="allocationReason" size="small" placeholder="调整原因" /><el-button size="small" type="primary" :loading="saving" @click="saveAllocations">保存预算</el-button></div>
          <div class="task-subtitle">预算调整历史</div>
          <div v-for="item in budgetAdjustments" :key="item.id" class="execution-row">
            <strong>{{ item.adjustment_scope === 'PLAN' ? '计划预算' : '商品预算' }}</strong>
            <span>¥{{ item.previous_amount }} → ¥{{ item.new_amount }}</span>
            <span>{{ item.reason }}</span>
          </div>
          <el-empty v-if="!budgetAdjustments.length" description="暂无预算调整记录" :image-size="45" />
          <div class="task-subtitle">模拟执行记录</div>
          <div v-for="execution in executions" :key="execution.id" class="execution-row"><strong>{{ execution.execution_no }}</strong><el-tag size="small" type="success">{{ execution.status }}</el-tag><span>{{ execution.result_snapshot.message || '模拟执行记录' }}</span></div>
          <el-empty v-if="!executions.length" description="暂无执行记录" :image-size="50" />
        </template>
        <el-empty v-else description="选择任务查看预算、决策与执行记录" :image-size="65" />
      </div>
    </div>
    <el-dialog v-model="humanDecisionDialog" title="确认人工投放方案" width="560px" append-to-body>
      <el-form label-position="top">
        <el-alert title="本次决策将确认当前任务预算计划，不会在此处修改预算。" type="info" :closable="false" />
        <div v-if="budgetPlan" class="human-decision-plan">
          <div><span>任务总预算</span><strong>¥{{ Number(budgetPlan.total_budget).toFixed(2) }}</strong></div>
          <div><span>每日预算</span><strong>¥{{ Number(budgetPlan.daily_budget).toFixed(2) }}</strong></div>
          <div><span>预算分配方式</span><strong>{{ budgetPlan.allocation_mode }}</strong></div>
          <div><span>参与商品</span><strong>{{ allocations.length }} 个</strong></div>
          <div v-for="row in allocations" :key="row.id" class="human-decision-allocation">
            <span>{{ taskProductName(row.task_product_id) }}</span>
            <strong>¥{{ Number(row.allocated_budget).toFixed(2) }}</strong>
          </div>
        </div>
        <el-form-item label="人工决策说明" required>
          <el-input v-model="humanDecisionForm.reasoning" type="textarea" :rows="3" maxlength="1000" show-word-limit placeholder="说明确认该投放方案的依据和执行安排" />
        </el-form-item>
        <el-alert title="提交后保存为已确认的人工决策；执行仍需单独点击“模拟执行”，不会调用千川接口。" type="warning" :closable="false" />
      </el-form>
      <template #footer>
        <el-button @click="humanDecisionDialog = false">取消</el-button>
        <el-button type="primary" :loading="humanDecisionSaving" @click="createHumanDecision">确认人工决策</el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.task-workspace{margin-top:20px;padding:22px;border:1px solid #e8eaf0;border-radius:16px;background:#fff}
.task-heading{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}
.task-heading h3{margin:6px 0;color:#202938;font-size:18px}.task-heading p,.task-create-hint{margin:0;color:#858e9d;font-size:11px}
.task-create-row{display:flex;align-items:center;flex-wrap:wrap;gap:9px;margin-top:18px}
.task-create-hint{margin-top:8px}
.account-guardrails{margin-top:15px;padding:14px;border:1px solid #e8edf4;border-radius:11px;background:#f9fbfd}.account-guardrails-heading{display:flex;align-items:center;gap:10px;margin-bottom:12px}.account-guardrails-heading strong{font-size:11px;color:#344054}.account-guardrails-heading span{font-size:10px;color:#8b94a3}.account-guardrails-fields{display:flex;align-items:flex-end;flex-wrap:wrap;gap:10px}.account-guardrails-fields label{display:flex;flex-direction:column;gap:5px;color:#657084;font-size:10px}
.task-content-grid{display:grid;grid-template-columns:minmax(210px,.7fr) minmax(0,2fr);gap:14px;margin-top:18px}
.task-list-panel,.task-detail-panel{min-width:0;padding:14px;border:1px solid #edf0f4;border-radius:12px}
.task-panel-title{display:flex;justify-content:space-between;gap:8px;margin-bottom:12px;color:#344054;font-size:12px;font-weight:700}
.task-panel-title span{color:#8b94a3;font-weight:400}
.task-list-item{display:flex;align-items:center;gap:6px;width:100%;padding:7px 8px;margin-bottom:7px;border:1px solid transparent;border-radius:9px;background:#f8f9fb}
.task-list-item.selected{border-color:#cfe2fb;background:#f1f7ff}
.task-list-select{flex:1;min-width:0;padding:4px 3px;border:0;background:transparent;text-align:left;cursor:pointer}
.task-list-select strong,.task-list-select span{display:block;overflow-wrap:anywhere}.task-list-select strong{font-size:11px;color:#344054}.task-list-select span{margin-top:5px;font-size:10px;color:#8b94a3}
.task-delete-button{flex:none}
.task-subtitle{margin:16px 0 9px;color:#465267;font-size:11px;font-weight:700}
.budget-plan-row{display:flex;align-items:center;flex-wrap:wrap;gap:10px;padding:10px;border:1px solid #edf0f4;border-radius:9px}.budget-plan-row label{display:flex;align-items:center;gap:7px;color:#657084;font-size:10px}
.decision-card{padding:12px;margin-bottom:8px;border:1px solid #edf0f4;border-radius:10px}
.decision-card>div:first-child{display:flex;justify-content:space-between;gap:8px}.decision-card strong{font-size:11px;color:#344054}.decision-card p{font-size:10px;line-height:1.5;color:#7c8797}
.decision-actions{display:flex;gap:7px}
.allocation-row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:7px 0;border-bottom:1px solid #f0f1f4;font-size:10px;color:#657084}.allocation-cost{display:block;margin-top:3px;color:#98a1af;font-size:9px}
.allocation-save{display:flex;gap:8px;margin-top:10px}
.execution-row{display:flex;align-items:center;flex-wrap:wrap;gap:9px;padding:8px 0;border-bottom:1px solid #f0f1f4;font-size:10px;color:#657084}.execution-row strong{color:#344054}
.human-decision-plan{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:14px 0;padding:14px;border:1px solid #e8edf4;border-radius:10px;background:#f8fafc}
.human-decision-plan>div{display:flex;justify-content:space-between;gap:10px;font-size:12px;color:#667085}
.human-decision-plan strong{color:#344054}
.human-decision-plan .human-decision-allocation{grid-column:1/-1;padding-top:8px;border-top:1px solid #e8edf4}
@media(max-width:760px){.task-content-grid{grid-template-columns:1fr}.task-workspace{padding:14px}.task-heading{flex-direction:column}.task-create-row>*{max-width:100%}}
</style>
