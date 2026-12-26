<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import axios from 'axios'
import * as echarts from 'echarts'
import { ElMessage, ElMessageBox } from 'element-plus'

type Account = { id: number; account_id: string; account_name: string; status: string; is_mock: boolean }
type Plan = { id: number; account_id: number; plan_id: string; plan_name: string; product_name: string; status: string; spend: string; revenue: string; roi: string; stat_window: string; data_updated_at: string }
type Alert = { id: number; account_id: number; plan_id: string; rule_id: number | null; level: string; title: string; message: string; status: string; created_at: string }
type Rule = { id: number; name: string; interval_minutes: number; stat_window: string; min_spend: string; roi_operator: string; roi_threshold: string; action_type: string; enabled: boolean; auto_execute: boolean; data_max_age_minutes: number; cooldown_minutes: number; priority: number; version: number; account_ids: number[] | null; ad_plan_ids: number[] | null }
type OperationLog = { id: number; account_id: number; account_name: string; plan_id: string; operation: string; result: string; detail: Record<string, unknown>; created_at: string }
type AnalyticsPlan = { id: number; account_id: number; account_name: string; plan_id: string; plan_name: string; product_name: string; status: string; spend: string; revenue: string; roi: string; stat_window: string; data_updated_at: string; data_age_minutes: number; data_freshness: string }
type AnalyticsAccount = { account_id: number; account_name: string; plan_count: number; running_plan_count: number; total_spend: string; total_revenue: string; overall_roi: string | null }
type AnalyticsData = { stat_window: string; freshness_threshold_minutes: number; summary: { account_count: number; plan_count: number; running_plan_count: number; total_spend: string; total_revenue: string; overall_roi: string | null }; accounts: AnalyticsAccount[]; plans: AnalyticsPlan[]; read_only: boolean }
type MetricSnapshot = { id: number; account_id: number; account_name: string; ad_plan_id: number; plan_id: string; plan_name: string; stat_window: string; spend: string; revenue: string; roi: string; source_updated_at: string | null; captured_at: string; capture_bucket: string; quality_status: string; quality_flags: string[]; is_mock: boolean }
type MetricSnapshotData = { items: MetricSnapshot[]; total: number; limit: number; start_at: string; end_at: string; read_only: boolean; metric_semantics: string }
type Diagnosis = { alert_id: number; alert_status: string; account_name: string | null; plan_id: string; plan_name: string | null; diagnosis_type: string; summary: string; evidence: { label: string; value: string | number }[]; recommendations: string[]; limitations: string[]; generated_at: string; mode: string }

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
const alertStatusFilter = ref('OPEN')
const alertCurrentPage = ref(1)
const alertPageSize = ref(10)
const alertKeyword = ref('')
const alertLevelFilter = ref('ALL')
const selectedAlertIds = ref<number[]>([])
const selectedAlert = ref<Alert | null>(null)
const alertTableRef = ref<any>(null)
const alertDetailVisible = ref(false)
const diagnosisLoading = ref(false)
const diagnosisResult = ref<Diagnosis | null>(null)
const batchLoading = ref(false)
const analyticsLoading = ref(false)
const analyticsData = ref<AnalyticsData | null>(null)
const analyticsAccountFilter = ref<number | null>(null)
const analyticsStatusFilter = ref('ALL')
const snapshotLoading = ref(false)
const snapshotData = ref<MetricSnapshotData | null>(null)
const snapshotPlanFilter = ref<number | null>(null)
const snapshotRange = ref('7d')
const snapshotChartRef = ref<HTMLDivElement | null>(null)
let snapshotChart: echarts.ECharts | null = null
const operationLogs = ref<OperationLog[]>([])
const operationLogsTotal = ref(0)
const operationLogsLoading = ref(false)
const logAccountFilter = ref<number | null>(null)
const logPlanFilter = ref('')
const logOperationFilter = ref('ALL')
const logResultFilter = ref('ALL')
const logPage = ref(1)
const logPageSize = ref(20)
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
const filteredAlerts = computed(() => alerts.value.filter(a =>
  (alertStatusFilter.value === 'ALL' || a.status === alertStatusFilter.value) &&
  (alertLevelFilter.value === 'ALL' || a.level === alertLevelFilter.value) &&
  (!alertKeyword.value.trim() || `${a.title} ${a.message} ${a.plan_id}`.toLowerCase().includes(alertKeyword.value.trim().toLowerCase()))
))
const pagedAlerts = computed(() => {
  const start = (alertCurrentPage.value - 1) * alertPageSize.value
  return filteredAlerts.value.slice(start, start + alertPageSize.value)
})
const availableRulePlans = computed(() => plans.value.filter(p =>
  ruleForm.value.account_ids.length === 0 || ruleForm.value.account_ids.includes(p.account_id)
))
const money = (value: string | number) => Number(value || 0).toFixed(2)
const roiText = (value: string | number) => Number(value || 0).toFixed(2)
const operatorLabels: Record<string, string> = { LT: '<', LTE: '≤', GT: '>', GTE: '≥' }
const operatorText = (value: string) => operatorLabels[value] || value
const accountName = (id: number) => accounts.value.find(a => a.id === id)?.account_name || `账户 #${id}`
const planScopeText = (rule: Rule) => rule.ad_plan_ids?.length
  ? `指定 ${rule.ad_plan_ids.length} 个计划`
  : rule.account_ids?.length ? `指定 ${rule.account_ids.length} 个账户` : '全部账户 / 计划'
const alertStatusLabel = (status: string) => status === 'OPEN' ? '待处理' : status === 'ACKNOWLEDGED' ? '已确认' : status === 'RESOLVED' ? '已关闭' : status
const operationLabel = (operation: string) => operation === 'ACKNOWLEDGE_ALERT' ? '确认告警' : operation === 'RESOLVE_ALERT' ? '关闭告警' : operation
const logDetailText = (detail: Record<string, unknown>) => {
  const title = typeof detail.title === 'string' ? detail.title : ''
  const from = typeof detail.from_status === 'string' ? detail.from_status : ''
  const to = typeof detail.to_status === 'string' ? detail.to_status : ''
  if (title && from && to) return `${title} · ${alertStatusLabel(from)} → ${alertStatusLabel(to)}`
  return JSON.stringify(detail || {})
}
const formatTime = (value: string) => {
  if (!value) return '—'
  // MySQL DATETIME is stored as UTC without a timezone suffix; parse it as UTC,
  // then let the browser display it in the user's local timezone.
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
    ? value
    : value.replace(' ', 'T') + 'Z'
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { hour12: false })
}

async function loadDashboard(silent = false) {
  if (!silent) loading.value = true
  try {
    const [health, accountRes, planRes, alertRes, ruleRes] = await Promise.all([
      axios.get('/api/v1/health'), axios.get('/api/v1/accounts'), axios.get('/api/v1/plans'),
      axios.get('/api/v1/alerts'), axios.get('/api/v1/rules'),
    ])
    apiStatus.value = health.data.status === 'ok' ? '系统运行正常' : '系统异常'
    accounts.value = accountRes.data
    plans.value = planRes.data
    alerts.value = alertRes.data
    rules.value = ruleRes.data
  } catch {
    apiStatus.value = '连接异常'
    if (!silent) ElMessage.error('读取后台数据失败，请检查服务状态')
  } finally { loading.value = false }
}

async function loadAnalytics() {
  analyticsLoading.value = true
  try {
    const response = await axios.get('/api/v1/analytics/plans', { params: {
      account_id: analyticsAccountFilter.value ?? undefined,
      status: analyticsStatusFilter.value === 'ALL' ? undefined : analyticsStatusFilter.value,
    } })
    analyticsData.value = response.data
    const availablePlans = analyticsData.value?.plans || []
    if (!availablePlans.some(plan => plan.id === snapshotPlanFilter.value)) {
      snapshotPlanFilter.value = availablePlans[0]?.id ?? null
    }
    await loadSnapshotTrend()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '读取经营分析失败')
  } finally {
    analyticsLoading.value = false
  }
}

function utcTimestamp(value: string) {
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value) ? value : value.replace(' ', 'T') + 'Z'
  return new Date(normalized).getTime()
}

function renderSnapshotChart() {
  if (!snapshotChartRef.value) return
  const items = snapshotData.value?.items || []
  if (!items.length) { snapshotChart?.clear(); return }
  if (!snapshotChart) snapshotChart = echarts.init(snapshotChartRef.value)
  const warningPoints = items.filter(item => item.quality_status !== 'OK')
  snapshotChart.setOption({
    animation: false,
    color: ['#3478f6', '#20a477', '#e39a36'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        const rows = Array.isArray(params) ? params : [params]
        const timestamp = Number(rows[0]?.axisValue)
        const matched = items.find(item => utcTimestamp(item.captured_at) === timestamp)
        const heading = new Date(timestamp).toLocaleString('zh-CN', { hour12: false })
        const values = rows.map(row => `${row.marker}${row.seriesName}：${Number(row.value[1]).toFixed(2)}`).join('<br/>')
        const quality = matched?.quality_flags?.length ? `<br/>数据质量：${matched.quality_flags.join('、')}` : ''
        return `${heading}<br/>${values}${quality}`
      },
    },
    legend: { top: 8, right: 12, textStyle: { color: '#737780', fontSize: 11 } },
    grid: { left: 62, right: 62, top: 48, bottom: 42 },
    xAxis: { type: 'time', axisLabel: { color: '#858b96' }, axisLine: { lineStyle: { color: '#e6e9ef' } } },
    yAxis: [
      { type: 'value', name: '金额（元）', axisLabel: { color: '#858b96' }, splitLine: { lineStyle: { color: '#edf0f4' } } },
      { type: 'value', name: 'ROI', position: 'right', axisLabel: { color: '#858b96' }, splitLine: { show: false } },
    ],
    series: [
      { name: '消耗', type: 'line', smooth: 0.2, showSymbol: true, symbolSize: 5, yAxisIndex: 0, data: items.map(item => [utcTimestamp(item.captured_at), Number(item.spend)]), markPoint: { symbolSize: 42, label: { formatter: '异常' }, itemStyle: { color: '#df6b58' }, data: warningPoints.map(item => ({ coord: [utcTimestamp(item.captured_at), Number(item.spend)], name: item.quality_flags.join(',') })) } },
      { name: '成交金额', type: 'line', smooth: 0.2, showSymbol: true, symbolSize: 5, yAxisIndex: 0, data: items.map(item => [utcTimestamp(item.captured_at), Number(item.revenue)]) },
      { name: 'ROI', type: 'line', smooth: 0.2, showSymbol: true, symbolSize: 5, yAxisIndex: 1, data: items.map(item => [utcTimestamp(item.captured_at), Number(item.roi)]) },
    ],
  }, true)
}

async function loadSnapshotTrend() {
  if (!snapshotPlanFilter.value) {
    snapshotData.value = null
    await nextTick()
    renderSnapshotChart()
    return
  }
  snapshotLoading.value = true
  try {
    const endAt = new Date()
    const days = snapshotRange.value === '24h' ? 1 : snapshotRange.value === '30d' ? 30 : 7
    const startAt = new Date(endAt.getTime() - days * 24 * 60 * 60 * 1000)
    const response = await axios.get('/api/v1/analytics/snapshots', { params: {
      account_id: analyticsAccountFilter.value ?? undefined,
      ad_plan_id: snapshotPlanFilter.value,
      start_at: startAt.toISOString(),
      end_at: endAt.toISOString(),
      limit: 2000,
    } })
    snapshotData.value = response.data
    await nextTick()
    renderSnapshotChart()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '读取历史趋势失败')
  } finally {
    snapshotLoading.value = false
  }
}

async function loadOperationLogs() {
  operationLogsLoading.value = true
  try {
    const response = await axios.get('/api/v1/operation-logs', { params: {
      account_id: logAccountFilter.value ?? undefined,
      plan_id: logPlanFilter.value.trim() || undefined,
      operation: logOperationFilter.value === 'ALL' ? undefined : logOperationFilter.value,
      result: logResultFilter.value === 'ALL' ? undefined : logResultFilter.value,
      page: logPage.value,
      page_size: logPageSize.value,
    } })
    operationLogs.value = response.data.items
    operationLogsTotal.value = response.data.total
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '读取操作日志失败')
  } finally {
    operationLogsLoading.value = false
  }
}

function applyLogFilters() {
  logPage.value = 1
  loadOperationLogs()
}

async function runMonitor() {
  monitorLoading.value = true
  try {
    const result = await axios.post('/api/v1/monitor/run-once')
    ElMessage.success(`本轮检查完成：检查 ${result.data.plans_checked} 项，新增 ${result.data.alerts_created} 条告警`)
    await loadDashboard(true)
  } catch { ElMessage.error('执行监控检查失败') }
  finally { monitorLoading.value = false }
}

function openAlertDetail(alert: Alert) {
  selectedAlert.value = alert
  diagnosisResult.value = null
  alertDetailVisible.value = true
}

async function runAlertDiagnosis() {
  if (!selectedAlert.value) return
  diagnosisLoading.value = true
  diagnosisResult.value = null
  try {
    const response = await axios.get(`/api/v1/diagnostics/alerts/${selectedAlert.value.id}`)
    diagnosisResult.value = response.data
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '生成异常诊断失败')
  } finally {
    diagnosisLoading.value = false
  }
}

function onAlertSelectionChange(rows: Alert[]) {
  selectedAlertIds.value = rows.map(row => row.id)
}

function isAlertSelectable(row: Alert): boolean {
  return row.status !== 'RESOLVED'
}

async function batchUpdateAlerts(action: 'acknowledge' | 'resolve') {
  if (!selectedAlertIds.value.length) return
  if (action === 'acknowledge' && selectedAlertIds.value.some(id =>
    !alerts.value.some(alert => alert.id === id && alert.status === 'OPEN')
  )) {
    ElMessage.warning('只能批量确认待处理告警，请取消已确认或已关闭的告警')
    return
  }
  try {
    if (action === 'resolve') {
      await ElMessageBox.confirm(`确定关闭选中的 ${selectedAlertIds.value.length} 条告警吗？`, '批量关闭告警', {
        confirmButtonText: '确认关闭', cancelButtonText: '取消', type: 'warning',
      })
    }
    batchLoading.value = true
    const result = await axios.post('/api/v1/alerts/batch-transition', {
      alert_ids: selectedAlertIds.value, action,
    })
    selectedAlertIds.value = []
    alertTableRef.value?.clearSelection()
    ElMessage.success(`批量处理完成：更新 ${result.data.updated} 条，未变化 ${result.data.unchanged} 条`)
    await loadDashboard(true)
  } catch (error: any) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error?.response?.data?.detail || '批量处理失败')
  } finally {
    batchLoading.value = false
  }
}

async function updateAlert(alert: Alert, action: 'acknowledge' | 'resolve') {
  try {
    if (action === 'resolve') {
      await ElMessageBox.confirm('关闭后该告警将从待处理列表移出，确定继续吗？', '关闭告警', {
        confirmButtonText: '确认关闭', cancelButtonText: '再想想', type: 'warning',
      })
    }
    const response = await axios.post(`/api/v1/alerts/${alert.id}/${action}`)
    if (selectedAlert.value?.id === alert.id) selectedAlert.value = response.data
    ElMessage.success(action === 'acknowledge' ? '已确认，告警仍保留在记录中' : '告警已关闭')
    await loadDashboard(true)
  } catch (error: any) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error?.response?.data?.detail || '更新告警状态失败')
  }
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
      await axios.put(`/api/v1/rules/${editingRuleId.value}`, payload)
      ElMessage.success('规则已更新')
    } else {
      await axios.post('/api/v1/rules', payload)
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
    await axios.patch(`/api/v1/plans/${selectedMockPlan.value.plan_id}/mock-data`, mockForm.value)
    ElMessage.success('Mock 数据已更新')
    mockDialogVisible.value = false
    await loadDashboard(true)
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '更新 Mock 数据失败')
  } finally { savingMock.value = false }
}

function goTo(section: string) {
  if (section !== 'analytics') {
    snapshotChart?.dispose()
    snapshotChart = null
  }
  activeSection.value = section
  window.scrollTo({ top: 0, behavior: 'smooth' })
  if (section === 'logs') loadOperationLogs()
  if (section === 'analytics') loadAnalytics()
}
watch([alertStatusFilter, alertLevelFilter, alertKeyword, alerts], () => { alertCurrentPage.value = 1; selectedAlertIds.value = []; alertTableRef.value?.clearSelection() })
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
  window.addEventListener('resize', resizeSnapshotChart)
})
function resizeSnapshotChart() { snapshotChart?.resize() }
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeSnapshotChart)
  snapshotChart?.dispose()
  snapshotChart = null
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <a class="brand" href="#" @click.prevent="goTo('overview')"><span class="brand-mark">Q</span><span>千川 AutoPilot</span></a>
        <nav class="main-nav">
          <button v-for="item in [{id:'overview',label:'总览'},{id:'analytics',label:'经营分析'},{id:'plans',label:'广告计划'},{id:'rules',label:'监控规则'},{id:'alerts',label:'异常告警'},{id:'logs',label:'操作日志'}]" :key="item.id" :class="{active:activeSection===item.id}" @click="goTo(item.id)">{{ item.label }}</button>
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

      <section v-if="activeSection === 'analytics'" id="analytics" class="content-section analytics-section">
        <div class="section-heading"><div><div class="eyebrow">BUSINESS PERFORMANCE</div><h2>计划经营分析</h2><p>按当前统计窗口汇总账户与计划表现，并查看历史指标快照趋势；仅分析，不修改投放数据。</p></div><el-button :loading="analyticsLoading" @click="loadAnalytics">刷新分析</el-button></div>
        <div class="filter-bar">
          <el-select v-model="analyticsAccountFilter" clearable placeholder="全部账户" class="filter-select">
            <el-option v-for="account in accounts" :key="account.id" :label="account.account_name" :value="account.id" />
          </el-select>
          <el-segmented v-model="analyticsStatusFilter" :options="[{label:'全部状态',value:'ALL'},{label:'投放中',value:'RUNNING'},{label:'已暂停',value:'PAUSED'}]" />
          <el-button type="primary" @click="loadAnalytics">应用筛选</el-button>
        </div>
        <div v-loading="analyticsLoading" class="analytics-overview">
          <template v-if="analyticsData">
            <div class="analytics-kpis">
              <article><span>账户数</span><strong>{{ analyticsData.summary.account_count }}</strong></article>
              <article><span>计划数</span><strong>{{ analyticsData.summary.plan_count }}</strong></article>
              <article><span>投放中</span><strong>{{ analyticsData.summary.running_plan_count }}</strong></article>
              <article><span>总消耗</span><strong>¥{{ money(analyticsData.summary.total_spend) }}</strong></article>
              <article><span>总成交金额</span><strong>¥{{ money(analyticsData.summary.total_revenue) }}</strong></article>
              <article><span>整体 ROI</span><strong>{{ analyticsData.summary.overall_roi == null ? '—' : roiText(analyticsData.summary.overall_roi) }}</strong></article>
            </div>
            <div class="analytics-note">统计口径：当前存储统计窗口 · 数据新鲜度标记阈值 {{ analyticsData.freshness_threshold_minutes }} 分钟 · 整体 ROI = 总成交金额 ÷ 总消耗。过期数据会单独标记。</div>
            <div class="analytics-subheading"><h3>账户汇总</h3><span>{{ analyticsData.accounts.length }} 个账户</span></div>
            <div class="analytics-account-grid">
              <article v-for="account in analyticsData.accounts" :key="account.account_id" class="analytics-account-card">
                <div><strong>{{ account.account_name }}</strong><span>{{ account.plan_count }} 个计划 · {{ account.running_plan_count }} 个投放中</span></div>
                <div class="analytics-account-metrics"><span>消耗 <b>¥{{ money(account.total_spend) }}</b></span><span>成交 <b>¥{{ money(account.total_revenue) }}</b></span><span>ROI <b>{{ account.overall_roi == null ? '—' : roiText(account.overall_roi) }}</b></span></div>
              </article>
              <div v-if="!analyticsData.accounts.length" class="empty-panel">当前筛选下没有经营数据。</div>
            </div>
            <div class="analytics-subheading"><h3>计划明细</h3><span>{{ analyticsData.plans.length }} 条</span></div>
            <div class="table-card">
              <el-table class="data-table" :fit="true" height="520" :data="analyticsData.plans" stripe empty-text="暂无计划数据">
                <el-table-column label="计划" min-width="210"><template #default="scope"><div class="plan-cell"><strong>{{ scope.row.plan_name }}</strong><span>{{ scope.row.plan_id }} · {{ scope.row.product_name }}</span></div></template></el-table-column>
                <el-table-column prop="account_name" label="账户" min-width="125" />
                <el-table-column label="状态" width="95"><template #default="scope"><span class="status-dot" :class="scope.row.status === 'RUNNING' ? 'is-running' : 'is-paused'">{{ scope.row.status === 'RUNNING' ? '投放中' : '已暂停' }}</span></template></el-table-column>
                <el-table-column label="消耗" width="110" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
                <el-table-column label="成交金额" width="115" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
                <el-table-column label="ROI" width="85" align="right"><template #default="scope">{{ roiText(scope.row.roi) }}</template></el-table-column>
                <el-table-column label="数据时效" width="115"><template #default="scope"><el-tag :type="scope.row.data_freshness === 'FRESH' ? 'success' : 'warning'" effect="light" round>{{ scope.row.data_freshness === 'FRESH' ? '新鲜' : '已过期' }} · {{ scope.row.data_age_minutes }} 分钟</el-tag></template></el-table-column>
                <el-table-column label="更新时间" min-width="155"><template #default="scope">{{ formatTime(scope.row.data_updated_at) }}</template></el-table-column>
              </el-table>
            </div>
            <div class="analytics-subheading snapshot-heading"><h3>历史趋势</h3><span>每 30 分钟采集一次 · 仅展示原始观测值</span></div>
            <div class="snapshot-toolbar">
              <el-select v-model="snapshotPlanFilter" placeholder="选择广告计划" class="filter-select">
                <el-option v-for="plan in analyticsData.plans" :key="plan.id" :label="plan.plan_name + '（' + plan.plan_id + '）'" :value="plan.id" />
              </el-select>
              <el-segmented v-model="snapshotRange" :options="[{label:'近 24 小时',value:'24h'},{label:'近 7 天',value:'7d'},{label:'近 30 天',value:'30d'}]" />
              <el-button type="primary" :loading="snapshotLoading" @click="loadSnapshotTrend">查询趋势</el-button>
            </div>
            <div v-loading="snapshotLoading" class="snapshot-chart-card">
              <div ref="snapshotChartRef" class="snapshot-chart" v-show="!!snapshotData?.items.length"></div>
              <div v-if="!snapshotData?.items.length" class="empty-panel">暂无历史快照。定时采集任务每 30 分钟运行一次，首次采集后趋势图才会出现数据。</div>
            </div>
            <div class="analytics-note">口径说明：消耗、成交金额和 ROI 展示各采集时点的统计窗口累计值，不代表所选时间段的新增量。统计窗口变化、累计值回落、源数据过期或时间倒退会标记为质量异常，不据此计算负向增量。当前数据为 Mock。</div>
          </template>
          <div v-else class="empty-panel">点击“刷新分析”读取当前经营数据。</div>
        </div>
      </section>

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

      <section v-if="activeSection === 'alerts'" id="alerts" class="content-section alerts-section">
        <div class="section-heading"><div><div class="eyebrow">ATTENTION CENTER</div><h2>异常告警</h2><p>先确认，再处理；所有状态变更都会留下操作记录。</p></div><span class="alert-counter">{{ openAlerts }} 条待处理</span></div>
        <div class="filter-bar alert-filter-bar">
          <el-segmented v-model="alertStatusFilter" :options="[{label:'待处理',value:'OPEN'},{label:'已确认',value:'ACKNOWLEDGED'},{label:'已关闭',value:'RESOLVED'},{label:'全部',value:'ALL'}]" />
          <div class="alert-filter-tools">
            <el-input v-model="alertKeyword" clearable placeholder="搜索告警内容 / 计划 ID" class="alert-search" />
            <el-select v-model="alertLevelFilter" class="alert-level-filter" aria-label="告警级别">
              <el-option label="全部级别" value="ALL" /><el-option label="严重" value="CRITICAL" /><el-option label="警告" value="WARNING" /><el-option label="提示" value="INFO" />
            </el-select>
          </div>
        </div>
        <div class="batch-toolbar">
          <span>已选择 {{ selectedAlertIds.length }} 条</span>
          <div>
            <el-button size="small" :disabled="!selectedAlertIds.length || selectedAlertIds.some(id => !alerts.some(alert => alert.id === id && alert.status === 'OPEN')) || batchLoading" :loading="batchLoading" @click="batchUpdateAlerts('acknowledge')">批量确认</el-button>
            <el-button size="small" type="danger" plain :disabled="!selectedAlertIds.length || batchLoading" :loading="batchLoading" @click="batchUpdateAlerts('resolve')">批量关闭</el-button>
          </div>
        </div>
        <div class="table-card">
          <el-table class="data-table" :fit="true" height="520" ref="alertTableRef" :data="pagedAlerts" stripe empty-text="当前筛选下没有告警" @selection-change="onAlertSelectionChange">
            <el-table-column type="selection" width="46" :selectable="isAlertSelectable" />
            <el-table-column label="告警内容" min-width="240"><template #default="scope"><div class="alert-cell"><el-button class="alert-title-button" link type="primary" @click="openAlertDetail(scope.row)">{{ scope.row.title }}</el-button><span>{{ scope.row.message }}</span></div></template></el-table-column>
            <el-table-column prop="plan_id" label="计划 ID" min-width="125" />
            <el-table-column label="状态" width="105"><template #default="scope"><el-tag :type="scope.row.status === 'OPEN' ? 'danger' : scope.row.status === 'ACKNOWLEDGED' ? 'warning' : 'success'" effect="light" round>{{ alertStatusLabel(scope.row.status) }}</el-tag></template></el-table-column>
            <el-table-column label="发生时间" min-width="160"><template #default="scope">{{ formatTime(scope.row.created_at) }}</template></el-table-column>
            <el-table-column label="操作" width="220" fixed="right"><template #default="scope"><div class="alert-actions"><el-button link type="primary" @click="openAlertDetail(scope.row)">详情</el-button><el-button v-if="scope.row.status === 'OPEN'" link type="primary" @click="updateAlert(scope.row, 'acknowledge')">确认</el-button><el-button v-if="scope.row.status !== 'RESOLVED'" link type="success" @click="updateAlert(scope.row, 'resolve')">关闭</el-button></div></template></el-table-column>
          </el-table>
        </div>
        <div v-if="filteredAlerts.length" class="pagination-wrap">
          <span class="pagination-total">共 {{ filteredAlerts.length }} 条记录</span>
          <div class="pagination-controls">
            <el-pagination
              v-model:current-page="alertCurrentPage"
              :page-size="alertPageSize"
              :total="filteredAlerts.length"
              :pager-count="5"
              layout="prev, pager, next"
              hide-on-single-page
            />
            <el-select v-model="alertPageSize" class="pagination-size" size="small" aria-label="每页条数">
              <el-option :value="10" label="10 条/页" />
              <el-option :value="20" label="20 条/页" />
              <el-option :value="50" label="50 条/页" />
            </el-select>
          </div>
        </div>
      </section>
      <section v-if="activeSection === 'logs'" id="logs" class="content-section logs-section">
        <div class="section-heading"><div><div class="eyebrow">AUDIT TRAIL</div><h2>操作日志</h2><p>记录告警确认与关闭等人工操作；此页面只读，不会触发广告平台操作。</p></div><span class="section-count">共 {{ operationLogsTotal }} 条记录</span></div>
        <div class="filter-bar log-filter-bar">
          <el-select v-model="logAccountFilter" clearable placeholder="全部账户" class="filter-select">
            <el-option v-for="account in accounts" :key="account.id" :label="account.account_name" :value="account.id" />
          </el-select>
          <el-input v-model="logPlanFilter" clearable placeholder="计划 ID" class="log-plan-filter" @keyup.enter="applyLogFilters" />
          <el-select v-model="logOperationFilter" class="log-operation-filter">
            <el-option label="全部操作" value="ALL" /><el-option label="确认告警" value="ACKNOWLEDGE_ALERT" /><el-option label="关闭告警" value="RESOLVE_ALERT" />
          </el-select>
          <el-select v-model="logResultFilter" class="log-result-filter">
            <el-option label="全部结果" value="ALL" /><el-option label="成功" value="SUCCESS" />
          </el-select>
          <el-button type="primary" @click="applyLogFilters">筛选</el-button>
          <el-button @click="logAccountFilter = null; logPlanFilter = ''; logOperationFilter = 'ALL'; logResultFilter = 'ALL'; applyLogFilters()">重置</el-button>
        </div>
        <div v-loading="operationLogsLoading" class="table-card">
          <el-table class="data-table" :fit="true" height="520" :data="operationLogs" stripe empty-text="暂无操作记录">
            <el-table-column prop="created_at" label="发生时间" min-width="170"><template #default="scope">{{ formatTime(scope.row.created_at) }}</template></el-table-column>
            <el-table-column prop="account_name" label="账户" min-width="145" />
            <el-table-column prop="plan_id" label="计划 ID" min-width="125" />
            <el-table-column label="操作" width="115"><template #default="scope">{{ operationLabel(scope.row.operation) }}</template></el-table-column>
            <el-table-column label="结果" width="90"><template #default="scope"><el-tag :type="scope.row.result === 'SUCCESS' ? 'success' : 'danger'" effect="light" round>{{ scope.row.result === 'SUCCESS' ? '成功' : scope.row.result }}</el-tag></template></el-table-column>
            <el-table-column label="操作详情" min-width="280"><template #default="scope"><span class="log-detail-text">{{ logDetailText(scope.row.detail) }}</span></template></el-table-column>
            <el-table-column prop="id" label="日志编号" width="95" align="right"><template #default="scope">#{{ scope.row.id }}</template></el-table-column>
          </el-table>
        </div>
        <div v-if="operationLogsTotal" class="pagination-wrap">
          <span class="pagination-total">共 {{ operationLogsTotal }} 条记录</span>
          <div class="pagination-controls">
            <el-pagination v-model:current-page="logPage" :page-size="logPageSize" :total="operationLogsTotal" :pager-count="5" layout="prev, pager, next" @current-change="loadOperationLogs" hide-on-single-page />
            <el-select v-model="logPageSize" class="pagination-size" size="small" aria-label="每页条数" @change="logPage = 1; loadOperationLogs()">
              <el-option :value="20" label="20 条/页" /><el-option :value="50" label="50 条/页" /><el-option :value="100" label="100 条/页" />
            </el-select>
          </div>
        </div>
      </section>
      <footer v-if="activeSection === 'overview'" class="footer"><span>千川 AutoPilot</span><span>安全优先 · 当前仅使用本地 Mock 数据</span></footer>
    </main>

    <el-dialog v-model="alertDetailVisible" title="告警详情" width="560px" destroy-on-close>
      <div v-if="selectedAlert" class="alert-detail">
        <div class="alert-detail-heading">
          <el-tag :type="selectedAlert.status === 'OPEN' ? 'danger' : selectedAlert.status === 'ACKNOWLEDGED' ? 'warning' : 'success'" effect="light" round>{{ alertStatusLabel(selectedAlert.status) }}</el-tag>
          <span>{{ selectedAlert.level }}</span>
        </div>
        <h3>{{ selectedAlert.title }}</h3>
        <p class="alert-detail-message">{{ selectedAlert.message }}</p>
        <div class="alert-detail-grid">
          <div><small>计划 ID</small><strong>{{ selectedAlert.plan_id }}</strong></div>
          <div><small>账户</small><strong>{{ accountName(selectedAlert.account_id) }}</strong></div>
          <div><small>规则 ID</small><strong>{{ selectedAlert.rule_id ?? '—' }}</strong></div>
          <div><small>发生时间</small><strong>{{ formatTime(selectedAlert.created_at) }}</strong></div>
          <div><small>告警编号</small><strong>#{{ selectedAlert.id }}</strong></div>
        </div>
        <div class="diagnosis-actions">
          <el-button type="primary" plain :loading="diagnosisLoading" @click="runAlertDiagnosis">生成异常诊断</el-button>
          <span>只读分析 · 不会修改广告计划</span>
        </div>
        <div v-if="diagnosisResult" class="diagnosis-result">
          <div class="diagnosis-result-heading"><strong>诊断结果</strong><el-tag effect="plain" round>{{ diagnosisResult.diagnosis_type }}</el-tag></div>
          <p>{{ diagnosisResult.summary }}</p>
          <div v-if="diagnosisResult.evidence.length" class="diagnosis-evidence">
            <strong>判断依据</strong>
            <div v-for="item in diagnosisResult.evidence" :key="item.label"><span>{{ item.label }}</span><b>{{ item.value }}</b></div>
          </div>
          <div v-if="diagnosisResult.recommendations.length" class="diagnosis-list"><strong>建议排查</strong><ol><li v-for="item in diagnosisResult.recommendations" :key="item">{{ item }}</li></ol></div>
          <div v-if="diagnosisResult.limitations.length" class="diagnosis-limitations"><strong>诊断限制</strong><ul><li v-for="item in diagnosisResult.limitations" :key="item">{{ item }}</li></ul></div>
          <small>规则化诊断 · {{ formatTime(diagnosisResult.generated_at) }} · 仅供辅助判断</small>
        </div>
      </div>
      <template #footer>
        <el-button @click="alertDetailVisible = false">关闭</el-button>
        <el-button v-if="selectedAlert?.status === 'OPEN'" type="primary" @click="updateAlert(selectedAlert, 'acknowledge')">确认告警</el-button>
        <el-button v-if="selectedAlert && selectedAlert.status !== 'RESOLVED'" type="danger" plain @click="updateAlert(selectedAlert, 'resolve')">关闭告警</el-button>
      </template>
    </el-dialog>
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

<style>
:root { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Microsoft YaHei", sans-serif; color: #1d1d1f; background: #f5f5f7; font-synthesis: none; }
* { box-sizing: border-box; }
body { margin: 0; min-width: 320px; background: #f5f5f7; }
.app-shell { min-height: 100vh; color: #1d1d1f; }
.topbar { position: sticky; top: 0; z-index: 20; background: rgba(255,255,255,.82); backdrop-filter: saturate(180%) blur(20px); border-bottom: 1px solid rgba(0,0,0,.06); }
.topbar-inner { max-width: 1440px; min-height: 58px; margin: 0 auto; padding: 0 34px; display: flex; align-items: center; justify-content: space-between; gap: 28px; }
.brand { display: inline-flex; align-items: center; gap: 9px; color: #1d1d1f; text-decoration: none; font-size: 15px; font-weight: 650; white-space: nowrap; }
.brand-mark { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 8px; color: #fff; background: #0071e3; font-size: 15px; font-weight: 700; }
.main-nav { display: flex; align-items: center; gap: 30px; height: 58px; }
.main-nav button { height: 100%; padding: 0 2px; border: 0; border-bottom: 2px solid transparent; background: none; color: #6e6e73; font-size: 13px; cursor: pointer; }
.main-nav button:hover, .main-nav button.active { color: #1d1d1f; }
.main-nav button.active { border-bottom-color: #0071e3; }
.top-actions { display: flex; align-items: center; gap: 14px; white-space: nowrap; }
.system-state { display: inline-flex; align-items: center; gap: 7px; color: #6e6e73; font-size: 12px; }
.system-state i, .safe-note i { width: 7px; height: 7px; border-radius: 50%; background: #30b36b; display: inline-block; }
.refresh-button { color: #0071e3 !important; }
.main-content { max-width: 1320px; margin: 0 auto; padding: 0 34px 36px; }
.hero-section { padding: 76px 0 46px; scroll-margin-top: 80px; }
.eyebrow { color: #86868b; font-size: 10px; font-weight: 700; letter-spacing: .14em; }
.hero-heading { display: flex; justify-content: space-between; align-items: end; gap: 30px; margin-top: 20px; }
.hero-heading h1 { margin: 0; font-size: clamp(42px, 5.4vw, 68px); line-height: 1.08; letter-spacing: -.055em; font-weight: 700; }
.hero-copy { margin: 20px 0 0; color: #6e6e73; font-size: 17px; line-height: 1.7; }
.hero-actions { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; padding-bottom: 7px; }
.hero-actions .el-button { height: 46px; padding: 0 22px; border-radius: 24px; font-size: 14px; }
.button-arrow { margin-left: 12px; font-size: 18px; }
.safe-note { display: inline-flex; align-items: center; gap: 7px; color: #86868b; font-size: 11px; }
.hero-panel { margin-top: 54px; padding: 30px 34px 28px; border-radius: 25px; color: #fff; background: radial-gradient(ellipse at 85% 0%, rgba(49,112,202,.42), transparent 38%), linear-gradient(120deg, #161d2a, #222c3d 58%, #1b2433); box-shadow: 0 18px 45px rgba(20,32,52,.12); }
.hero-panel-top { display: flex; justify-content: space-between; align-items: start; gap: 20px; }
.panel-kicker { color: #9baac0; font-size: 9px; letter-spacing: .16em; font-weight: 700; }
.hero-panel h2 { margin: 8px 0 0; font-size: 20px; }
.date-pill { padding: 7px 12px; border: 1px solid rgba(255,255,255,.16); border-radius: 20px; color: #c1cad8; font-size: 11px; }
.metric-grid { display: grid; grid-template-columns: repeat(4,1fr); margin-top: 32px; }
.metric-item { display: flex; flex-direction: column; gap: 8px; padding: 0 26px; border-left: 1px solid rgba(255,255,255,.13); }
.metric-item:first-child { padding-left: 0; border-left: 0; }
.metric-item span { color: #b7c0ce; font-size: 12px; }
.metric-item strong { font-size: 38px; line-height: 1.1; letter-spacing: -.04em; font-weight: 650; font-variant-numeric: tabular-nums; }
.metric-item small { color: #8f9bad; font-size: 11px; }
.metric-alert strong { color: #ffb45d; }
.content-section { padding: 58px 0 8px; scroll-margin-top: 82px; }
.section-heading { display: flex; justify-content: space-between; align-items: end; gap: 20px; margin-bottom: 24px; }
.section-heading h2 { margin: 9px 0 7px; font-size: 32px; letter-spacing: -.04em; }
.section-heading p { margin: 0; color: #86868b; font-size: 13px; }
.section-count { color: #86868b; font-size: 12px; }
.filter-bar { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin: 0 0 14px; }
.filter-select { width: 210px; }
.table-card { overflow: hidden; padding: 5px 12px 8px; border: 1px solid rgba(0,0,0,.045); border-radius: 19px; background: #fff; box-shadow: 0 5px 20px rgba(0,0,0,.025); }
.el-table { --el-table-border-color: #f0f0f2; --el-table-header-bg-color: #fff; --el-table-row-hover-bg-color: #f8f8fa; color: #1d1d1f; }
.el-table th.el-table__cell { color: #86868b; font-size: 11px; font-weight: 600; }
.el-table td.el-table__cell { font-size: 12px; }
.el-table .cell { padding-top: 7px; padding-bottom: 7px; }
.plan-cell, .alert-cell { display: flex; flex-direction: column; gap: 5px; }
.plan-cell strong, .alert-cell strong { color: #1d1d1f; font-size: 12px; font-weight: 620; }
.plan-cell span, .alert-cell span { color: #86868b; font-size: 11px; line-height: 1.5; }
.status-dot { display: inline-flex; align-items: center; gap: 7px; color: #6e6e73; white-space: nowrap; }
.status-dot:before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: #b8b8bd; }
.status-dot.is-running:before { background: #30b36b; }
.status-dot.is-paused:before { background: #a1a1a6; }
.roi-low { color: #e34b4b; }
.analytics-overview { min-height: 180px; }
.snapshot-heading { margin-top: 34px; }
.snapshot-toolbar { display:flex; align-items:center; flex-wrap:wrap; gap:12px; margin:0 0 14px; }
.snapshot-chart-card { min-height:220px; padding:12px; border:1px solid rgba(0,0,0,.05); border-radius:18px; background:#fff; box-shadow:0 5px 20px rgba(0,0,0,.025); }
.snapshot-chart { width:100%; height:380px; }
.analytics-kpis { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; }
.analytics-kpis article,.analytics-account-card { padding: 19px 21px; border: 1px solid rgba(0,0,0,.05); border-radius: 16px; background: #fff; box-shadow: 0 5px 20px rgba(0,0,0,.025); }
.analytics-kpis article { display:flex; flex-direction:column; gap:9px; }
.analytics-kpis span,.analytics-account-card span { color:#86868b; font-size:11px; }
.analytics-kpis strong { color:#1d1d1f; font-size:27px; letter-spacing:-.03em; font-variant-numeric:tabular-nums; }
.analytics-note { margin:15px 2px 24px; color:#86868b; font-size:11px; line-height:1.7; }
.analytics-subheading { display:flex; align-items:center; justify-content:space-between; margin:25px 2px 13px; }
.analytics-subheading h3 { margin:0; font-size:17px; letter-spacing:-.02em; }
.analytics-subheading span { color:#86868b; font-size:11px; }
.analytics-account-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }
.analytics-account-card { display:flex; flex-direction:column; gap:17px; }
.analytics-account-card>div:first-child { display:flex; flex-direction:column; gap:5px; }
.analytics-account-card strong { font-size:14px; }
.analytics-account-metrics { display:flex; flex-wrap:wrap; gap:18px; }
.analytics-account-metrics b { display:block; margin-top:5px; color:#343438; font-size:13px; font-weight:650; }
.rule-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 16px; }
.rule-card { padding: 22px 24px 18px; border: 1px solid rgba(0,0,0,.045); border-radius: 19px; background: #fff; box-shadow: 0 5px 20px rgba(0,0,0,.025); transition: transform .2s ease, box-shadow .2s ease; }
.rule-card:hover { transform: translateY(-2px); box-shadow: 0 12px 28px rgba(0,0,0,.055); }
.rule-card-top, .rule-card-bottom { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.rule-icon { display: grid; place-items: center; width: 34px; height: 34px; border-radius: 11px; background: #edf5ff; color: #0071e3; font-size: 23px; }
.rule-card h3 { margin: 17px 0 5px; font-size: 18px; letter-spacing: -.025em; }
.rule-scope { margin: 0; color: #86868b; font-size: 11px; }
.rule-condition { display: flex; align-items: center; gap: 9px; margin-top: 20px; padding: 13px 14px; border-radius: 11px; background: #f5f5f7; color: #424245; font-size: 12px; }
.rule-condition b { color: #b0b0b5; }
.rule-meta { display: flex; justify-content: space-between; margin: 13px 0 17px; color: #86868b; font-size: 11px; }
.rule-card-bottom { border-top: 1px solid #f0f0f2; padding-top: 12px; }
.safe-label { color: #86868b; font-size: 10px; }
.rule-card-bottom .el-button { padding-right: 0; }
.empty-panel { grid-column: 1/-1; padding: 42px; border-radius: 18px; background: #fff; text-align: center; color: #86868b; font-size: 13px; }
.alert-counter { padding: 8px 13px; border-radius: 18px; color: #c34b35; background: #fff0ed; font-size: 11px; white-space: nowrap; }
.alert-actions { display: flex; align-items: center; gap: 5px; }
.alert-filter-bar { align-items: center; }
.alert-filter-tools { display: flex; align-items: center; gap: 10px; }
.alert-search { width: 240px; }
.alert-level-filter { width: 120px; }
.batch-toolbar { display: flex; align-items: center; justify-content: space-between; margin: 0 2px 12px; padding: 10px 13px; border: 1px solid rgba(0,0,0,.045); border-radius: 14px; background: rgba(255,255,255,.78); color: #86868b; font-size: 11px; }
.batch-toolbar > div { display: flex; gap: 7px; }
.alert-title-button { max-width: 100%; justify-content: flex-start; padding: 0 !important; font-weight: 620; white-space: normal; text-align: left; }
.log-plan-filter { width: 150px; }
.log-operation-filter { width: 145px; }
.log-result-filter { width: 120px; }
.log-detail-text { color: #6e6e73; font-size: 11px; line-height: 1.5; overflow-wrap: anywhere; }
.alert-detail-heading { display: flex; align-items: center; gap: 10px; color: #86868b; font-size: 11px; }
.alert-detail h3 { margin: 17px 0 8px; font-size: 19px; letter-spacing: -.02em; }
.alert-detail-message { margin: 0; color: #6e6e73; font-size: 13px; line-height: 1.75; white-space: pre-wrap; }
.alert-detail-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 17px; margin-top: 23px; padding-top: 19px; border-top: 1px solid #f0f0f2; }
.alert-detail-grid div { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.alert-detail-grid small { color: #a1a1a6; font-size: 10px; }
.alert-detail-grid strong { color: #424245; font-size: 12px; overflow-wrap: anywhere; }

.footer { display: flex; justify-content: space-between; gap: 16px; margin-top: 64px; padding: 22px 0 4px; border-top: 1px solid #e5e5e7; color: #a1a1a6; font-size: 10px; }
.dialog-intro { margin: -8px 0 22px; color: #86868b; font-size: 12px; }
.rule-form .el-form-item { margin-bottom: 18px; }
.rule-form .el-form-item__label { color: #424245; font-size: 12px; font-weight: 600; padding-bottom: 5px; }
.rule-form .el-select, .rule-form .el-input { width: 100%; }
.rule-form .el-input-number { width: 100%; }
.rule-form small { display: block; margin-top: 6px; color: #a1a1a6; font-size: 10px; line-height: 1.5; }
.form-two-col { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 18px; }
.inline-number { display: flex; width: 100%; gap: 8px; }
.inline-number .el-select { width: 46%; }
.inline-number .el-input-number { flex: 1; }
.safety-callout { display: flex; gap: 12px; margin-top: 5px; padding: 15px; border: 1px solid #d9eee1; border-radius: 13px; background: #f3fbf6; }
.safety-icon { display: grid; place-items: center; flex: 0 0 23px; height: 23px; border-radius: 50%; background: #d8f2e1; color: #168447; font-size: 13px; font-weight: 700; }
.safety-callout strong { color: #216b42; font-size: 12px; }
.safety-callout p { margin: 4px 0 0; color: #62816d; font-size: 11px; line-height: 1.6; }

.pagination-wrap { display: flex; align-items: center; justify-content: space-between; gap: 18px; margin: 16px 2px 0; padding: 12px 15px; border: 1px solid rgba(0,0,0,.045); border-radius: 16px; background: rgba(255,255,255,.82); box-shadow: 0 4px 18px rgba(0,0,0,.025); }
.pagination-total { color: #86868b; font-size: 11px; font-variant-numeric: tabular-nums; white-space: nowrap; }
.pagination-controls { display: flex; align-items: center; gap: 14px; }
.pagination-controls .el-pagination { --el-pagination-button-bg-color: #f5f5f7; --el-pagination-hover-color: #0071e3; --el-pagination-button-color: #424245; --el-pagination-button-disabled-bg-color: #f7f7f8; gap: 5px; }
.pagination-controls .el-pagination button, .pagination-controls .el-pager li { min-width: 29px; height: 29px; border-radius: 10px !important; font-size: 11px; }
.pagination-controls .el-pager li.is-active { color: #fff !important; background: #0071e3 !important; font-weight: 600; }
.pagination-size { width: 94px; }
.pagination-size .el-select__wrapper { min-height: 29px; border-radius: 10px; box-shadow: none; background: #f5f5f7; }
.scope-all-hint { color: #0071e3 !important; }
.content-section { padding-top: 42px; }
.table-card { padding: 3px 10px 6px; border-radius: 20px; }
.el-table th.el-table__cell { height: 42px; }
.el-table td.el-table__cell { height: 52px; }
.el-table__inner-wrapper:before { display: none; }
/* Button system: quiet Apple-like controls, no oversized shadows or default chunky borders. */
.el-button {
  --el-button-font-weight: 550;
  --el-button-border-radius: 999px;
  min-height: 34px;
  padding: 0 15px;
  border-radius: 999px !important;
  font-family: inherit;
  font-size: 12px;
  letter-spacing: -.01em;
  transition: color .16s ease, background-color .16s ease, border-color .16s ease, transform .16s ease, box-shadow .16s ease;
}
.el-button:not(.is-text):not(.is-link) {
  border: 1px solid #e5e5ea;
  color: #343438;
  background: #fff;
  box-shadow: 0 1px 2px rgba(0,0,0,.035);
}
.el-button:not(.is-text):not(.is-link):hover {
  color: #1d1d1f;
  border-color: #d2d2d7;
  background: #f9f9fb;
  box-shadow: 0 3px 9px rgba(0,0,0,.055);
  transform: translateY(-1px);
}
.el-button:not(.is-text):not(.is-link):active { transform: translateY(0) scale(.98); box-shadow: none; }
.el-button--primary:not(.is-text):not(.is-link) {
  color: #fff;
  border-color: #0071e3;
  background: #0071e3;
  box-shadow: 0 2px 5px rgba(0,113,227,.16);
}
.el-button--primary:not(.is-text):not(.is-link):hover {
  color: #fff;
  border-color: #0077ed;
  background: #0077ed;
  box-shadow: 0 4px 11px rgba(0,113,227,.2);
}
.el-button--primary:not(.is-text):not(.is-link):active { background: #0068d1; border-color: #0068d1; }
.el-button--danger:not(.is-text):not(.is-link) { color: #c93432; border-color: #f0d4d3; background: #fff; }
.el-button--danger:not(.is-text):not(.is-link):hover { color: #b42320; border-color: #e8b8b6; background: #fff7f6; }
.el-button.is-text, .el-button.is-link {
  min-height: 30px;
  padding: 0 8px;
  border: 0 !important;
  border-radius: 8px !important;
  background: transparent !important;
  box-shadow: none !important;
  transform: none !important;
  font-size: 12px;
}
.el-button.is-text:hover, .el-button.is-link:hover { background: rgba(0,113,227,.07) !important; }
.el-button.is-text:active, .el-button.is-link:active { background: rgba(0,113,227,.12) !important; }
.el-button--large { min-height: 40px; padding: 0 19px; font-size: 13px; }
.el-button--small { min-height: 29px; padding: 0 12px; font-size: 11px; }
.el-button.is-disabled, .el-button.is-disabled:hover { transform: none; box-shadow: none; }
.el-select__wrapper, .el-input__wrapper { border-radius: 11px; transition: box-shadow .16s ease, border-color .16s ease; }
.el-input-number .el-input__wrapper { border-radius: 11px; }
.el-button:focus-visible { outline: 3px solid rgba(0,113,227,.2); outline-offset: 2px; }

.el-dialog { border-radius: 20px !important; overflow: hidden; }
.el-dialog__header { padding: 23px 25px 10px !important; }
.el-dialog__title { font-size: 19px; font-weight: 650; }
.el-dialog__body { padding: 14px 25px 18px !important; }
.el-dialog__footer { padding: 12px 25px 22px !important; }
@media (max-width: 850px) {
  .topbar-inner { padding: 0 18px; gap: 14px; }
  .main-nav { gap: 15px; }
  .system-state { display: none; }
  .main-content { padding: 0 20px 28px; }
  .hero-section { padding-top: 56px; }
  .hero-heading { align-items: start; flex-direction: column; }
  .hero-actions { flex-direction: row; align-items: center; flex-wrap: wrap; }
  .hero-panel { margin-top: 35px; }
  .metric-item { padding: 0 16px; }
}
@media (max-width: 600px) {
  .topbar-inner { min-height: 54px; padding: 0 10px; gap: 8px; }
  .brand { font-size: 11px; gap: 5px; }
  .brand-mark { width: 22px; height: 22px; }
  .main-nav { gap: 9px; overflow-x: auto; }
  .main-nav button { font-size: 10px; white-space: nowrap; }
  .top-actions { gap: 0; }
  .refresh-button { font-size: 10px; padding: 5px; }
  .main-content { padding: 0 14px 24px; }
  .hero-section { padding: 43px 0 24px; }
  .hero-heading h1 { font-size: 42px; }
  .hero-copy { font-size: 13px; }
  .hero-actions { gap: 10px; }
  .safe-note { font-size: 10px; }
  .hero-panel { padding: 22px 18px; border-radius: 19px; }
  .hero-panel h2 { font-size: 17px; }
  .date-pill { font-size: 9px; padding: 6px 8px; }
  .metric-grid { grid-template-columns: repeat(2,1fr); row-gap: 22px; margin-top: 24px; }
  .metric-item { padding: 0 12px; }
  .metric-item:nth-child(odd) { padding-left: 0; border-left: 0; }
  .metric-item strong { font-size: 31px; }
  .content-section { padding-top: 43px; }
  .section-heading { align-items: start; flex-direction: column; gap: 14px; }
  .section-heading h2 { font-size: 27px; }
  .section-heading p { font-size: 11px; line-height: 1.6; }
  .filter-bar { align-items: stretch; flex-direction: column; }
  .filter-select { width: 100%; }
  .table-card { padding: 3px 5px; border-radius: 14px; }
  .pagination-wrap { align-items: flex-start; flex-direction: column; gap: 10px; padding: 11px 12px; border-radius: 13px; }
  .pagination-controls { width: 100%; justify-content: space-between; gap: 8px; }
  .pagination-controls .el-pagination { padding: 0; }
  .pagination-size { width: 86px; }
  .alert-filter-tools { width: 100%; }
  .log-filter-bar { align-items: stretch; flex-wrap: wrap; }
  .log-filter-bar .filter-select, .log-plan-filter, .log-operation-filter, .log-result-filter { width: 100%; }
  .alert-search { flex: 1; min-width: 0; }
  .alert-level-filter { flex: 0 0 108px; }
  .batch-toolbar { align-items: flex-start; gap: 9px; flex-direction: column; }
  .alert-detail-grid { grid-template-columns: 1fr; gap: 13px; }
  .rule-grid { grid-template-columns: 1fr; }
  .analytics-kpis { grid-template-columns: repeat(2,minmax(0,1fr)); }
  .analytics-account-grid { grid-template-columns: 1fr; }
  .snapshot-toolbar { align-items:stretch; flex-direction:column; }
  .snapshot-toolbar .filter-select { width:100%; }
  .snapshot-chart { height:300px; }
  .rule-card { padding: 18px; }
  .footer { flex-direction: column; gap: 7px; margin-top: 42px; }
  .form-two-col { grid-template-columns: 1fr; gap: 0; }
  .el-dialog { width: calc(100vw - 24px) !important; margin-top: 5vh !important; }
  .el-dialog__body { max-height: 70vh; overflow-y: auto; }
}

/* Refined control system: consistent sizing, clearer hierarchy and restrained feedback. */
.el-button:not(.is-text):not(.is-link) {
  height: 36px;
  min-height: 36px;
  padding: 0 17px;
  border-radius: 12px !important;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0;
}
.el-button:not(.is-text):not(.is-link) .el-icon { font-size: 14px; }
.el-button--primary:not(.is-text):not(.is-link) {
  background: linear-gradient(180deg, #1683f5 0%, #0671df 100%);
  border-color: #0671df;
  box-shadow: 0 2px 5px rgba(0, 113, 227, .17), inset 0 1px 0 rgba(255,255,255,.18);
}
.el-button--primary:not(.is-text):not(.is-link):hover {
  background: linear-gradient(180deg, #2990fb 0%, #0878e9 100%);
  border-color: #0878e9;
  box-shadow: 0 4px 10px rgba(0, 113, 227, .2);
}
.el-button--primary:not(.is-text):not(.is-link):active {
  background: #0068d1;
  border-color: #0068d1;
}
.el-button--danger:not(.is-text):not(.is-link) {
  color: #c93432;
  border-color: #f1d6d5;
  background: #fffafa;
}
.el-button--danger:not(.is-text):not(.is-link):hover {
  color: #b42320;
  border-color: #e9b9b7;
  background: #fff2f1;
}
.el-button.is-text, .el-button.is-link {
  height: 32px;
  min-height: 32px;
  padding: 0 10px;
  border-radius: 9px !important;
  font-weight: 600;
}
.el-button--large:not(.is-text):not(.is-link) {
  height: 42px;
  min-height: 42px;
  padding: 0 21px;
  border-radius: 13px !important;
  font-size: 13px;
}
.el-button--small:not(.is-text):not(.is-link) {
  height: 30px;
  min-height: 30px;
  padding: 0 13px;
  border-radius: 10px !important;
  font-size: 11px;
}
.el-button.is-disabled, .el-button.is-disabled:hover {
  opacity: .55;
  cursor: not-allowed;
}
.main-nav button {
  position: relative;
  padding: 0 10px;
  border-radius: 9px 9px 0 0;
  font-weight: 550;
  transition: color .16s ease, background-color .16s ease;
}
.main-nav button:hover { background: rgba(0, 113, 227, .045); }
.main-nav button.active { color: #006edb; font-weight: 650; }
.table-card {
  height: 552px;
  display: flex;
  flex-direction: column;
}
.table-card > .el-table {
  flex: 1;
  min-height: 0;
  width: 100%;
}
.table-card .el-table__inner-wrapper,
.table-card .el-table__body-wrapper {
  min-height: 0;
}
.table-card .el-table th.el-table__cell {
  background: #fafafc;
}
.table-card .el-table tr {
  transition: background-color .14s ease;
}
.table-card .el-table__body tr:hover > td.el-table__cell {
  background: #f6f9ff !important;
}


.diagnosis-actions{display:flex;align-items:center;gap:12px;margin-top:22px;padding-top:18px;border-top:1px solid #edf0f5}
.diagnosis-actions>span{font-size:12px;color:#8a93a3}
.diagnosis-result{margin-top:16px;padding:18px;border:1px solid #e7ebf2;border-radius:16px;background:#fafbfd}
.diagnosis-result-heading{display:flex;align-items:center;justify-content:space-between;gap:12px}
.diagnosis-result-heading strong,.diagnosis-evidence>strong,.diagnosis-list>strong,.diagnosis-limitations>strong{font-size:13px;color:#202938}
.diagnosis-result>p{margin:12px 0 16px;color:#39465a;font-size:13px;line-height:1.7}
.diagnosis-evidence,.diagnosis-list,.diagnosis-limitations{margin-top:14px}
.diagnosis-evidence>div{display:flex;justify-content:space-between;gap:16px;padding:8px 0;border-bottom:1px solid #edf0f5;font-size:12px}
.diagnosis-evidence>div span{color:#7b8494}.diagnosis-evidence>div b{color:#293548;text-align:right;font-weight:600}
.diagnosis-list ol,.diagnosis-limitations ul{padding-left:19px;margin:8px 0 0;color:#536074;font-size:12px;line-height:1.8}
.diagnosis-limitations{padding:12px;border-radius:12px;background:#f1f4f8}
.diagnosis-result>small{display:block;margin-top:14px;color:#8a93a3;font-size:11px}


/* Table layout refinement: preserve column widths and keep action controls readable. */
.table-card {
  min-width: 0;
  padding: 0;
  overflow: hidden;
  border: 1px solid #e8e9ed;
  border-radius: 16px;
  background: #fff;
}
.table-card > .data-table {
  width: 100%;
  min-width: 0;
  --el-table-border-color: #eceef2;
  --el-table-header-bg-color: #f5f6f8;
  --el-table-row-hover-bg-color: #f7f9fc;
}
.data-table .el-table__header-wrapper th.el-table__cell,
.data-table .el-table__fixed-header-wrapper th.el-table__cell {
  height: 46px;
  padding: 0 12px;
  color: #596273;
  background: #f5f6f8 !important;
  border-bottom: 1px solid #e8eaf0;
  font-size: 12px;
  font-weight: 650;
  white-space: nowrap;
}
.data-table td.el-table__cell {
  height: 58px;
  padding: 7px 12px;
}
.data-table .cell {
  padding: 0;
  line-height: 1.45;
  overflow: visible;
}
.data-table .el-table__body-wrapper,
.data-table .el-table__header-wrapper {
  min-width: 0;
}
.data-table .el-table__body-wrapper {
  overflow-x: auto;
}
.data-table .el-table__inner-wrapper::before {
  height: 0;
}
.data-table .el-table__fixed,
.data-table .el-table__fixed-right {
  height: auto !important;
  bottom: 8px !important;
  box-shadow: none;
}
.data-table .el-table__fixed-right::before {
  background: #e8eaf0;
}
.data-table .el-table__fixed-right-patch {
  background: #f5f6f8;
}
.data-table .el-table__fixed-right .el-table__fixed-header-wrapper th,
.data-table .el-table__fixed .el-table__fixed-header-wrapper th {
  background: #f5f6f8 !important;
}
.alert-actions {
  display: inline-flex;
  align-items: center;
  justify-content: flex-start;
  flex-wrap: nowrap;
  gap: 9px;
  min-width: 190px;
  white-space: nowrap;
}
.alert-actions .el-button {
  flex: 0 0 auto;
  min-width: 38px;
  padding: 0 7px;
  white-space: nowrap;
}
.data-table .el-button.is-link {
  height: 30px;
  min-height: 30px;
  line-height: 30px;
}
.plan-cell,
.alert-cell {
  min-width: 0;
}
.plan-cell strong,
.alert-cell strong,
.plan-cell span,
.alert-cell span {
  overflow-wrap: anywhere;
}
@media (max-width: 900px) {
  .table-card {
    border-radius: 13px;
  }
  .data-table .el-table__header-wrapper th.el-table__cell,
  .data-table td.el-table__cell {
    padding-left: 10px;
    padding-right: 10px;
  }
}

</style>
