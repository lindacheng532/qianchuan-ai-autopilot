<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import type { Account, Plan, Alert, Rule } from './types/domain'
import { getHealth } from './services/api/system'
import { getAccounts } from './services/api/accounts'
import { getPlans, updateMockPlanData } from './services/api/plans'
import { getAlerts } from './services/api/alerts'
import { getRules, createRule, updateRule } from './services/api/rules'
import { runMonitoringOnce } from './services/api/monitoring'
import { navigationItems } from './app/navigation'
import { money, roiText, operatorText, planScopeText, formatTime } from './utils/formatters'
import OperationLogsPage from './features/operation-logs/OperationLogsPage.vue'
import AnalyticsPage from './features/analytics/AnalyticsPage.vue'
import AlertCenterPage from './features/alerts/AlertCenterPage.vue'
const apiStatus = ref('检测中')
const loading = ref(false)
const monitorLoading = ref(false)
const savingRule = ref(false)
const mockDialogVisible = ref(false)
const savingMock = ref(false)
const selectedMockPlan = ref<Plan | null>(null)
const mockForm = ref({ spend: 120, roi: 1.2, data_age_minutes: 0, status: 'RUNNING' })
const accounts = ref<Account[]>([])
const plans = ref<Plan[]>([])
const alerts = ref<Alert[]>([])
const rules = ref<Rule[]>([])
const dialogVisible = ref(false)
const editingRuleId = ref<number | null>(null)
const activeSection = ref('overview')
const planAccountFilter = ref<number | null>(null)
const planStatusFilter = ref('ALL')
const ruleForm = ref({
  name: 'ROI 止损规则', interval_minutes: 10, stat_window: 'TODAY',
  min_spend: 100, roi_operator: 'LT', roi_threshold: 1.5, action_type: 'PAUSE',
  enabled: true, auto_execute: false, data_max_age_minutes: 30,
  cooldown_minutes: 60, priority: 100, account_ids: [] as number[], ad_plan_ids: [] as number[],
})

const runningPlans = computed(() => plans.value.filter(p => p.status === 'RUNNING').length)
const openAlerts = computed(() => alerts.value.filter(a => a.status === 'OPEN').length)
const filteredPlans = computed(() => plans.value.filter(p =>
  (planAccountFilter.value == null || p.account_id === planAccountFilter.value) &&
  (planStatusFilter.value === 'ALL' || p.status === planStatusFilter.value)
))
const availableRulePlans = computed(() => plans.value.filter(p =>
  ruleForm.value.account_ids.length === 0 || ruleForm.value.account_ids.includes(p.account_id)
))

const accountName = (accountId: number) =>
  accounts.value.find(account => account.id === accountId)?.account_name || '未知账户'
async function loadDashboard(silent = false) {
  if (!silent) loading.value = true
  try {
    const [health, accountData, planData, alertData, ruleData] = await Promise.all([
      getHealth(), getAccounts(), getPlans(), getAlerts(), getRules(),
    ])
    apiStatus.value = health.status === 'ok' ? '系统运行正常' : '系统异常'
    accounts.value = accountData
    plans.value = planData
    alerts.value = alertData
    rules.value = ruleData
  } catch {
    apiStatus.value = '连接异常'
    if (!silent) ElMessage.error('读取后台数据失败，请检查服务状态')
  } finally { loading.value = false }
}

async function runMonitor() {
  monitorLoading.value = true
  try {
    const result = await runMonitoringOnce()
    ElMessage.success(`本轮检查完成：检查 ${result.plans_checked} 项，新增 ${result.alerts_created} 条告警`)
    await loadDashboard(true)
  } catch { ElMessage.error('执行监控检查失败') }
  finally { monitorLoading.value = false }
}

function openRuleDialog(rule?: Rule) {
  editingRuleId.value = rule?.id ?? null
  ruleForm.value = rule ? {
    name: rule.name, interval_minutes: rule.interval_minutes, stat_window: rule.stat_window,
    min_spend: Number(rule.min_spend), roi_operator: rule.roi_operator,
    roi_threshold: Number(rule.roi_threshold), action_type: rule.action_type,
    enabled: rule.enabled, auto_execute: false, data_max_age_minutes: rule.data_max_age_minutes,
    cooldown_minutes: rule.cooldown_minutes, priority: rule.priority,
    account_ids: [...(rule.account_ids || [])], ad_plan_ids: [...(rule.ad_plan_ids || [])],
  } : {
    name: 'ROI 止损规则', interval_minutes: 10, stat_window: 'TODAY', min_spend: 100,
    roi_operator: 'LT', roi_threshold: 1.5, action_type: 'PAUSE', enabled: true,
    auto_execute: false, data_max_age_minutes: 30, cooldown_minutes: 60, priority: 100,
    account_ids: [], ad_plan_ids: [],
  }
  dialogVisible.value = true
}

async function saveRule() {
  if (!ruleForm.value.name.trim()) { ElMessage.warning('请填写规则名称'); return }
  savingRule.value = true
  try {
    const payload = { ...ruleForm.value, auto_execute: false }
    if (editingRuleId.value) {
      await updateRule(editingRuleId.value, payload)
      ElMessage.success('规则已更新')
    } else {
      await createRule(payload)
      ElMessage.success('规则已创建')
    }
    dialogVisible.value = false
    await loadDashboard(true)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存规则失败')
  } finally { savingRule.value = false }
}

function openMockDialog(plan: Plan) {
  if (!accounts.value.find(a => a.id === plan.account_id)?.is_mock) {
    ElMessage.warning('安全限制：仅支持修改 Mock 账户下的计划')
    return
  }
  selectedMockPlan.value = plan
  mockForm.value = {
    spend: Number(plan.spend), roi: Number(plan.roi),
    data_age_minutes: Math.max(0, Math.floor((Date.now() - new Date(plan.data_updated_at).getTime()) / 60000)),
    status: plan.status,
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
    await loadDashboard(true)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '更新 Mock 数据失败')
  } finally { savingMock.value = false }
}

function goTo(section: string) {
  activeSection.value = section
  window.scrollTo({ top: 0, behavior: 'smooth' })
}
function onRuleAccountsChange(ids: number[]) {
  ruleForm.value.account_ids = ids
  if (!ids.length) {
    // Clearing the account selection explicitly means all accounts and all plans.
    ruleForm.value.ad_plan_ids = []
    return
  }
  const allowed = new Set(plans.value.filter(p => ids.includes(p.account_id)).map(p => p.id))
  ruleForm.value.ad_plan_ids = ruleForm.value.ad_plan_ids.filter(id => allowed.has(id))
}
onMounted(() => {
  loadDashboard()
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <a class="brand" href="#" @click.prevent="goTo('overview')"><span class="brand-mark">Q</span><span>千川 AutoPilot</span></a>
        <nav class="main-nav">
          <button v-for="item in navigationItems" :key="item.id" :class="{active:activeSection===item.id}" @click="goTo(item.id)">{{ item.label }}</button>
        </nav>
        <div class="top-actions"><span class="system-state"><i></i>{{ apiStatus }}</span><el-button class="refresh-button" text :loading="loading" @click="loadDashboard()">刷新</el-button></div>
      </div>
    </header>

    <main v-loading="loading" class="main-content">
      <section v-if="activeSection === 'overview'" id="overview" class="hero-section">
        <div class="eyebrow">QIANCHUAN · PERSONAL CONSOLE</div>
        <div class="hero-heading">
          <div><h1>让每一笔投放，<br>都清晰可控。</h1><p class="hero-copy">多账户统一监控，及时发现异常，把决策权留在自己手中。</p></div>
          <div class="hero-actions"><el-button type="primary" size="large" :loading="monitorLoading" @click="runMonitor">立即检查 <span class="button-arrow">↗</span></el-button><span class="safe-note"><i></i>安全模式 · 仅告警，不自动操作</span></div>
        </div>
        <div class="hero-panel">
          <div class="hero-panel-top"><div><span class="panel-kicker">TODAY OVERVIEW</span><h2>今日投放概况</h2></div><span class="date-pill">当天累计 · Mock 数据</span></div>
          <div class="metric-grid">
            <div class="metric-item"><span>广告账户</span><strong>{{ accounts.length }}</strong><small>已接入账户</small></div>
            <div class="metric-item"><span>投放中计划</span><strong>{{ runningPlans }}</strong><small>当前运行中</small></div>
            <div class="metric-item"><span>启用规则</span><strong>{{ rules.filter(r => r.enabled).length }}</strong><small>自动轮巡监控</small></div>
            <div class="metric-item metric-alert"><span>待处理告警</span><strong>{{ openAlerts }}</strong><small>需要你关注</small></div>
          </div>
        </div>
      </section>

      <AnalyticsPage :accounts="accounts" :active="activeSection === 'analytics'" />


      <section v-if="activeSection === 'plans'" id="plans" class="content-section">
        <div class="section-heading"><div><div class="eyebrow">CAMPAIGN MONITORING</div><h2>广告计划</h2><p>快速查看各账户计划状态、消耗与 ROI 表现。</p></div><span class="section-count">{{ filteredPlans.length }} 个计划</span></div>
        <div class="filter-bar">
          <el-select v-model="planAccountFilter" placeholder="全部账户" clearable class="filter-select"><el-option v-for="account in accounts" :key="account.id" :label="account.account_name" :value="account.id" /></el-select>
          <el-segmented v-model="planStatusFilter" :options="[{label:'全部',value:'ALL'},{label:'投放中',value:'RUNNING'},{label:'已暂停',value:'PAUSED'}]" />
        </div>
        <div class="table-card">
          <el-table class="data-table" :fit="true" height="520" :data="filteredPlans" stripe empty-text="没有符合条件的广告计划">
            <el-table-column label="计划" min-width="230"><template #default="scope"><div class="plan-cell"><strong>{{ scope.row.plan_name }}</strong><span>{{ scope.row.plan_id }} · {{ scope.row.product_name }}</span></div></template></el-table-column>
            <el-table-column label="账户" min-width="130"><template #default="scope">{{ accountName(scope.row.account_id) }}</template></el-table-column>
            <el-table-column label="状态" width="105"><template #default="scope"><span class="status-dot" :class="scope.row.status === 'RUNNING' ? 'is-running' : 'is-paused'">{{ scope.row.status === 'RUNNING' ? '投放中' : '已暂停' }}</span></template></el-table-column>
            <el-table-column label="消耗" width="115" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
            <el-table-column label="成交金额" width="120" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
            <el-table-column label="ROI" width="95" align="right"><template #default="scope"><strong :class="{ 'roi-low': Number(scope.row.roi) < 1.5 && Number(scope.row.spend) >= 100 }">{{ roiText(scope.row.roi) }}</strong></template></el-table-column>
            <el-table-column label="数据更新时间" min-width="155"><template #default="scope">{{ formatTime(scope.row.data_updated_at) }}</template></el-table-column>
            <el-table-column label="Mock 测试" width="115" fixed="right"><template #default="scope"><el-button v-if="scope.row.is_mock" link type="primary" @click="openMockDialog(scope.row)">编辑测试数据</el-button><span v-else>—</span></template></el-table-column>
          </el-table>
        </div>
      </section>

      <section v-if="activeSection === 'rules'" id="rules" class="content-section">
        <div class="section-heading"><div><div class="eyebrow">AUTOMATION RULES</div><h2>监控规则</h2><p>按账户或计划指定监控范围，每条规则独立配置阈值和频率。</p></div><el-button type="primary" size="large" @click="openRuleDialog()">＋ 新建规则</el-button></div>
        <div class="rule-grid">
          <article v-for="rule in rules" :key="rule.id" class="rule-card">
            <div class="rule-card-top"><span class="rule-icon">⌁</span><el-tag :type="rule.enabled ? 'success' : 'info'" effect="light" round>{{ rule.enabled ? '运行中' : '已停用' }}</el-tag></div>
            <h3>{{ rule.name }}</h3><p class="rule-scope">{{ planScopeText(rule) }}</p>
            <div class="rule-condition"><span>消耗 ≥ ¥{{ money(rule.min_spend) }}</span><b>·</b><span>ROI {{ operatorText(rule.roi_operator) }} {{ roiText(rule.roi_threshold) }}</span></div>
            <div class="rule-meta"><span>每 {{ rule.interval_minutes }} 分钟检查</span><span>版本 v{{ rule.version }}</span></div>
            <div class="rule-card-bottom"><span class="safe-label">仅告警 · 自动执行关闭</span><el-button text type="primary" @click="openRuleDialog(rule)">编辑规则 →</el-button></div>
          </article>
          <div v-if="rules.length === 0" class="empty-panel">还没有监控规则，创建第一条规则开始盯盘。</div>
        </div>
      </section>

      <AlertCenterPage :alerts="alerts" :accounts="accounts" :active="activeSection === 'alerts'" @refresh="loadDashboard(true)" />

      <OperationLogsPage :accounts="accounts" :active="activeSection === 'logs'" />
     <footer v-if="activeSection === 'overview'" class="footer"><span>千川 AutoPilot</span><span>安全优先 · 当前仅使用本地 Mock 数据</span></footer>
    </main>


    <el-dialog v-model="dialogVisible" :title="editingRuleId ? '编辑监控规则' : '创建监控规则'" width="680px" class="rule-dialog" destroy-on-close>
      <div class="dialog-intro">定义这条规则需要关注的投放范围和触发条件。</div>
      <el-form :model="ruleForm" label-position="top" class="rule-form">
        <el-form-item label="规则名称"><el-input v-model="ruleForm.name" maxlength="128" placeholder="例如：主账户 ROI 止损" /></el-form-item>
        <div class="form-two-col">
          <el-form-item label="监控账户"><el-select :model-value="ruleForm.account_ids" multiple clearable collapse-tags collapse-tags-tooltip placeholder="全部账户" @update:model-value="onRuleAccountsChange"><el-option v-for="account in accounts" :key="account.id" :label="account.account_name" :value="account.id" /></el-select><small v-if="ruleForm.account_ids.length">已选择 {{ ruleForm.account_ids.length }} 个账户；点击输入框中的 × 清空，将切换为全部账户。</small><small v-else class="scope-all-hint">当前范围：全部账户。选择账户可缩小监控范围。</small></el-form-item>
          <el-form-item label="指定计划"><el-select v-model="ruleForm.ad_plan_ids" multiple clearable collapse-tags collapse-tags-tooltip placeholder="不选则监控所选账户全部计划"><el-option v-for="plan in availableRulePlans" :key="plan.id" :label="`${plan.plan_name}（${plan.plan_id}）`" :value="plan.id" /></el-select><small>可选；留空表示所选账户下全部计划。</small></el-form-item>
        </div>
        <div class="form-two-col">
          <el-form-item label="轮巡间隔"><el-input-number v-model="ruleForm.interval_minutes" :min="1" :max="1440" /><small>每隔多少分钟检查一次。</small></el-form-item>
          <el-form-item label="统计周期"><el-select v-model="ruleForm.stat_window"><el-option label="当天累计" value="TODAY" /></el-select><small>与平台报表统计口径保持一致。</small></el-form-item>
        </div>
        <div class="form-two-col">
          <el-form-item label="最低消耗（元）"><el-input-number v-model="ruleForm.min_spend" :min="0" :precision="2" :step="10" /></el-form-item>
          <el-form-item label="ROI 判断条件"><div class="inline-number"><el-select v-model="ruleForm.roi_operator"><el-option label="小于" value="LT" /><el-option label="小于等于" value="LTE" /><el-option label="大于" value="GT" /><el-option label="大于等于" value="GTE" /></el-select><el-input-number v-model="ruleForm.roi_threshold" :min="0" :precision="2" :step="0.1" /></div></el-form-item>
        </div>
        <div class="form-two-col">
          <el-form-item label="数据最大时效（分钟）"><el-input-number v-model="ruleForm.data_max_age_minutes" :min="1" :max="1440" /><small>超过时效只生成数据异常告警。</small></el-form-item>
          <el-form-item label="告警冷却（分钟）"><el-input-number v-model="ruleForm.cooldown_minutes" :min="0" :max="10080" /><small>用于后续告警频率控制。</small></el-form-item>
        </div>
        <div class="form-two-col">
          <el-form-item label="优先级"><el-input-number v-model="ruleForm.priority" :min="1" :max="10000" /><small>数值越小，优先级越高。</small></el-form-item>
          <el-form-item label="规则状态"><el-switch v-model="ruleForm.enabled" inline-prompt active-text="启用" inactive-text="停用" /></el-form-item>
        </div>
        <div class="safety-callout"><span class="safety-icon">✓</span><div><strong>安全保护已开启</strong><p>当前规则只生成告警，不会暂停、修改或恢复任何广告计划。自动执行暂不可用。</p></div></div>
      </el-form>
      <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" :loading="savingRule" @click="saveRule">保存规则</el-button></template>
    </el-dialog>
  </div>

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
      <template #footer><el-button @click="mockDialogVisible = false">取消</el-button><el-button type="primary" :loading="savingMock" @click="saveMockData">保存测试数据</el-button></template>
    </el-dialog>
</template>


