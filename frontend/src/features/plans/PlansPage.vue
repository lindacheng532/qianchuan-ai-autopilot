<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { updateMockPlanData } from '../../services/api/plans'
import { formatTime, money, roiText } from '../../utils/formatters'
import { getErrorMessage } from '../../utils/errors'
import type { Account, MockPlanUpdate, Plan } from '../../types/domain'

const props = defineProps<{
  accounts: Account[]
  plans: Plan[]
  active: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

const planAccountFilter = ref<number | null>(null)
const planStatusFilter = ref('ALL')
const mockDialogVisible = ref(false)
const savingMock = ref(false)
const selectedMockPlan = ref<Plan | null>(null)
const mockForm = ref<MockPlanUpdate>({ spend: 120, roi: 1.2, data_age_minutes: 0, status: 'RUNNING' })

const filteredPlans = computed(() => props.plans.filter(plan =>
  (planAccountFilter.value == null || plan.account_id === planAccountFilter.value) &&
  (planStatusFilter.value === 'ALL' || plan.status === planStatusFilter.value)
))

const accountName = (accountId: number) =>
  props.accounts.find(account => account.id === accountId)?.account_name || '未知账户'

function rateText(numerator: number, denominator: number) {
  return denominator > 0 ? `${(numerator / denominator * 100).toFixed(2)}%` : '—'
}

function unitCostText(cost: string, count: number) {
  return count > 0 ? `¥${(Number(cost) / count).toFixed(2)}` : '—'
}

function openMockDialog(plan: Plan) {
  if (!props.accounts.find(account => account.id === plan.account_id)?.is_mock) {
    ElMessage.warning('安全限制：仅支持修改 Mock 账户下的计划')
    return
  }
  selectedMockPlan.value = plan
  mockForm.value = {
    spend: Number(plan.spend),
    roi: Number(plan.roi),
    data_age_minutes: Math.max(0, Math.floor((Date.now() - new Date(plan.data_updated_at).getTime()) / 60000)),
    status: plan.status === 'PAUSED' ? 'PAUSED' : 'RUNNING',
  }
  mockDialogVisible.value = true
}

async function saveMockData() {
  if (!selectedMockPlan.value) return
  savingMock.value = true
  try {
    await updateMockPlanData(selectedMockPlan.value.plan_id, mockForm.value)
    ElMessage.success('Mock 数据已更新')
    mockDialogVisible.value = false
    emit('refresh')
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '更新 Mock 数据失败'))
  } finally {
    savingMock.value = false
  }
}
</script>

<template>
  <section v-if="props.active" id="plans" class="content-section">
    <div class="section-heading">
      <div>
        <div class="eyebrow">CAMPAIGN MONITORING</div>
        <h2>广告计划</h2>
        <p>快速查看各账户计划状态、消耗与 ROI 表现。</p>
      </div>
      <span class="section-count">{{ filteredPlans.length }} 个计划</span>
    </div>
    <div class="filter-bar">
      <el-select v-model="planAccountFilter" placeholder="全部账户" clearable class="filter-select">
        <el-option v-for="account in props.accounts" :key="account.id" :label="account.account_name" :value="account.id" />
      </el-select>
      <el-segmented v-model="planStatusFilter" :options="[{label:'全部',value:'ALL'},{label:'投放中',value:'RUNNING'},{label:'已暂停',value:'PAUSED'}]" />
    </div>
    <div class="table-card">
      <el-table class="data-table" :fit="true" height="520" :data="filteredPlans" stripe empty-text="没有符合条件的广告计划">
        <el-table-column label="计划" min-width="230">
          <template #default="scope"><div class="plan-cell"><strong>{{ scope.row.plan_name }}</strong><span>{{ scope.row.plan_id }} · {{ scope.row.product_name }}</span></div></template>
        </el-table-column>
        <el-table-column label="每日预算" width="115" align="right"><template #default="scope">{{ scope.row.daily_budget == null ? "—" : `¥${money(scope.row.daily_budget)}` }}</template></el-table-column>
        <el-table-column label="来源" width="100"><template #default="scope"><el-tag v-if="scope.row.is_mock" type="warning" effect="plain">Mock</el-tag><el-tag v-else type="success" effect="plain">平台</el-tag></template></el-table-column>
        <el-table-column label="来源任务" min-width="160"><template #default="scope">{{ scope.row.delivery_task_id ? `任务 #${scope.row.delivery_task_id}` : "平台同步" }}</template></el-table-column>
        <el-table-column label="执行记录" min-width="150"><template #default="scope">{{ scope.row.delivery_execution_id ? `执行 #${scope.row.delivery_execution_id}` : "—" }}</template></el-table-column>
        <el-table-column label="账户" min-width="130"><template #default="scope">{{ accountName(scope.row.account_id) }}</template></el-table-column>
        <el-table-column label="状态" width="105">
          <template #default="scope"><span class="status-dot" :class="scope.row.status === 'RUNNING' ? 'is-running' : 'is-paused'">{{ scope.row.status === 'RUNNING' ? '投放中' : '已暂停' }}</span></template>
        </el-table-column>
        <el-table-column label="展现量" width="105" align="right"><template #default="scope">{{ (scope.row.impressions ?? 0).toLocaleString() }}</template></el-table-column>
        <el-table-column label="点击量" width="95" align="right"><template #default="scope">{{ (scope.row.clicks ?? 0).toLocaleString() }}</template></el-table-column>
        <el-table-column label="点击率" width="90" align="right"><template #default="scope">{{ rateText(scope.row.clicks ?? 0, scope.row.impressions ?? 0) }}</template></el-table-column>
        <el-table-column label="千展 CPM" width="105" align="right"><template #default="scope">{{ unitCostText(String(Number(scope.row.spend) * 1000), scope.row.impressions ?? 0) }}</template></el-table-column>
        <el-table-column label="转化订单" width="100" align="right"><template #default="scope">{{ (scope.row.conversion_orders ?? 0).toLocaleString() }}</template></el-table-column>
        <el-table-column label="CPA" width="90" align="right"><template #default="scope">{{ unitCostText(scope.row.spend, scope.row.conversion_orders ?? 0) }}</template></el-table-column>
        <el-table-column label="消耗" width="115" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
        <el-table-column label="成交金额" width="120" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
        <el-table-column label="ROI" width="95" align="right">
          <template #default="scope"><strong :class="{ 'roi-low': Number(scope.row.roi) < 1.5 && Number(scope.row.spend) >= 100 }">{{ Number(scope.row.spend) > 0 ? roiText(scope.row.roi) : '—' }}</strong></template>
        </el-table-column>
        <el-table-column label="数据更新时间" min-width="155"><template #default="scope">{{ formatTime(scope.row.data_updated_at) }}</template></el-table-column>
        <el-table-column label="Mock 测试" width="115" fixed="right">
          <template #default="scope"><el-button v-if="scope.row.is_mock" link type="primary" @click="openMockDialog(scope.row)">编辑测试数据</el-button><span v-else>—</span></template>
        </el-table-column>
      </el-table>
    </div>
  </section>

  <el-dialog v-model="mockDialogVisible" title="Mock 数据测试面板" width="560px" destroy-on-close>
    <div v-if="selectedMockPlan" class="dialog-intro">
      当前计划：<strong>{{ selectedMockPlan.plan_name }}</strong>（{{ selectedMockPlan.plan_id }}）
      <p>仅修改本地 Mock 数据；成交金额将按消耗 × ROI 自动计算。</p>
    </div>
    <el-form :model="mockForm" label-position="top">
      <div class="form-two-col">
        <el-form-item label="当天累计消耗（元）"><el-input-number v-model="mockForm.spend" :min="0" :precision="2" :step="20" /></el-form-item>
        <el-form-item label="ROI"><el-input-number v-model="mockForm.roi" :min="0" :precision="2" :step="0.1" /></el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="数据距现在（分钟）"><el-input-number v-model="mockForm.data_age_minutes" :min="0" :max="10080" /><small>0 表示刚刚更新；大于规则时效将触发数据过期告警。</small></el-form-item>
        <el-form-item label="计划状态"><el-select v-model="mockForm.status"><el-option label="投放中" value="RUNNING" /><el-option label="已暂停" value="PAUSED" /></el-select></el-form-item>
      </div>
    </el-form>
    <div class="safety-callout"><span class="safety-icon">✓</span><div><strong>只改 Mock 数据</strong><p>保存不会执行暂停、恢复或其他广告平台操作。</p></div></div>
    <template #footer>
      <el-button @click="mockDialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="savingMock" @click="saveMockData">保存测试数据</el-button>
    </template>
  </el-dialog>
</template>
