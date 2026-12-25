<script setup lang="ts">
import { onMounted, ref } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'

type Account = { id: number; account_id: string; account_name: string; status: string; is_mock: boolean }
type Plan = { id: number; account_id: number; plan_id: string; plan_name: string; product_name: string; status: string; spend: string; revenue: string; roi: string; stat_window: string; data_updated_at: string }
type Alert = { id: number; plan_id: string; level: string; title: string; message: string; status: string; created_at: string }
type Rule = { id: number; name: string; interval_minutes: number; stat_window: string; min_spend: string; roi_operator: string; roi_threshold: string; action_type: string; enabled: boolean; auto_execute: boolean; data_max_age_minutes: number; cooldown_minutes: number; priority: number; version: number }

const apiStatus = ref('检测中')
const loading = ref(false)
const monitorLoading = ref(false)
const savingRule = ref(false)
const accounts = ref<Account[]>([])
const plans = ref<Plan[]>([])
const alerts = ref<Alert[]>([])
const rules = ref<Rule[]>([])
const dialogVisible = ref(false)
const editingRuleId = ref<number | null>(null)
const ruleForm = ref({
  name: 'ROI 止损规则',
  interval_minutes: 10,
  stat_window: 'TODAY',
  min_spend: 100,
  roi_operator: 'LT',
  roi_threshold: 1.5,
  action_type: 'PAUSE',
  enabled: true,
  auto_execute: false,
  data_max_age_minutes: 30,
  cooldown_minutes: 60,
  priority: 100,
})

const runningPlans = () => plans.value.filter(p => p.status === 'RUNNING').length
const openAlerts = () => alerts.value.filter(a => a.status === 'OPEN').length
const money = (value: string) => Number(value).toFixed(2)
const roiText = (value: string) => Number(value).toFixed(2)
const operatorLabels: Record<string, string> = { LT: '<', LTE: '≤', GT: '>', GTE: '≥' }
const operatorText = (value: string) => operatorLabels[value] || value

async function loadDashboard() {
  loading.value = true
  try {
    const [health, accountRes, planRes, alertRes, ruleRes] = await Promise.all([
      axios.get('/api/v1/health'),
      axios.get('/api/v1/accounts'),
      axios.get('/api/v1/plans'),
      axios.get('/api/v1/alerts'),
      axios.get('/api/v1/rules'),
    ])
    apiStatus.value = health.data.status === 'ok' ? '运行正常' : '异常'
    accounts.value = accountRes.data
    plans.value = planRes.data
    alerts.value = alertRes.data
    rules.value = ruleRes.data
  } catch {
    apiStatus.value = '暂不可用'
    ElMessage.error('读取后台数据失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

async function updateAlert(alert: Alert, action: 'acknowledge' | 'resolve') {
  try {
    await axios.post(`/api/v1/alerts/${alert.id}/${action}`)
    ElMessage.success(action === 'acknowledge' ? '告警已确认' : '告警已关闭')
    await loadDashboard()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '更新告警状态失败')
  }
}

function alertStatusLabel(status: string) {
  return status === 'OPEN' ? '待处理' : status === 'ACKNOWLEDGED' ? '已确认' : status === 'RESOLVED' ? '已关闭' : status
}

async function runMonitor() {
  monitorLoading.value = true
  try {
    const result = await axios.post('/api/v1/monitor/run-once')
    ElMessage.success(`检查完成：检查 ${result.data.plans_checked} 项，新增 ${result.data.alerts_created} 条告警`)
    await loadDashboard()
  } catch {
    ElMessage.error('执行监控检查失败')
  } finally {
    monitorLoading.value = false
  }
}

function openRuleDialog(rule?: Rule) {
  editingRuleId.value = rule?.id ?? null
  ruleForm.value = rule ? {
    name: rule.name,
    interval_minutes: rule.interval_minutes,
    stat_window: rule.stat_window,
    min_spend: Number(rule.min_spend),
    roi_operator: rule.roi_operator,
    roi_threshold: Number(rule.roi_threshold),
    action_type: rule.action_type,
    enabled: rule.enabled,
    auto_execute: false,
    data_max_age_minutes: rule.data_max_age_minutes,
    cooldown_minutes: rule.cooldown_minutes,
    priority: rule.priority,
  } : {
    name: 'ROI 止损规则',
    interval_minutes: 10,
    stat_window: 'TODAY',
    min_spend: 100,
    roi_operator: 'LT',
    roi_threshold: 1.5,
    action_type: 'PAUSE',
    enabled: true,
    auto_execute: false,
    data_max_age_minutes: 30,
    cooldown_minutes: 60,
    priority: 100,
  }
  dialogVisible.value = true
}

async function saveRule() {
  savingRule.value = true
  try {
    // UI deliberately forces auto_execute off until approval and execution safeguards are implemented.
    const payload = { ...ruleForm.value, auto_execute: false }
    if (editingRuleId.value) {
      await axios.put(`/api/v1/rules/${editingRuleId.value}`, payload)
      ElMessage.success('规则已更新')
    } else {
      await axios.post('/api/v1/rules', payload)
      ElMessage.success('规则已创建')
    }
    dialogVisible.value = false
    await loadDashboard()
  } catch (error: any) {
    ElMessage.error(error?.response?.data?.detail || '保存规则失败')
  } finally {
    savingRule.value = false
  }
}

onMounted(loadDashboard)
</script>

<template>
  <el-container class="layout">
    <el-aside width="220px" class="sidebar">
      <div class="brand">千川 AI AutoPilot</div>
      <div class="mode-label">个人投放监控系统</div>
      <el-menu default-active="1" class="menu">
        <el-menu-item index="1">投放驾驶舱</el-menu-item>
        <el-menu-item index="2" disabled>广告账户</el-menu-item>
        <el-menu-item index="3" disabled>广告计划</el-menu-item>
        <el-menu-item index="4" disabled>规则管理（下方）</el-menu-item>
        <el-menu-item index="5" disabled>异常告警（下方）</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <div>
          <strong>投放监控中心</strong>
          <span class="header-subtitle">Mock 数据环境</span>
        </div>
        <div class="header-actions">
          <el-tag type="warning">不连接真实千川账户</el-tag>
          <el-button type="primary" :loading="monitorLoading" @click="runMonitor">立即执行一轮检查</el-button>
          <el-button :loading="loading" @click="loadDashboard">刷新</el-button>
        </div>
      </el-header>
      <el-main v-loading="loading">
        <div class="page-heading">
          <div>
            <h2>投放驾驶舱</h2>
            <p>当前统计周期：当天累计 · 数据来源：本地 Mock 演示数据</p>
          </div>
        </div>

        <el-row :gutter="16" class="metrics">
          <el-col :xs="12" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">广告账户</div><div class="metric">{{ accounts.length }}</div></el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">投放中计划</div><div class="metric">{{ runningPlans() }}</div></el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">启用规则</div><div class="metric">{{ rules.filter(r => r.enabled).length }}</div></el-card>
          </el-col>
          <el-col :xs="12" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">待处理告警</div><div class="metric">{{ openAlerts() }}</div></el-card>
          </el-col>
        </el-row>

        <el-card class="section-card" shadow="never">
          <template #header><div class="section-title">广告账户</div></template>
          <el-table :data="accounts" stripe>
            <el-table-column prop="account_id" label="账户 ID" min-width="150" />
            <el-table-column prop="account_name" label="账户名称" min-width="160" />
            <el-table-column label="数据来源" width="110"><template #default><el-tag type="info">Mock</el-tag></template></el-table-column>
            <el-table-column label="状态" width="100"><template #default="scope"><el-tag :type="scope.row.status === 'OPEN' ? 'danger' : scope.row.status === 'ACKNOWLEDGED' ? 'warning' : 'success'">{{ alertStatusLabel(scope.row.status) }}</el-tag></template></el-table-column>
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="scope">
                <el-button v-if="scope.row.status === 'OPEN'" link type="primary" @click="updateAlert(scope.row, 'acknowledge')">确认</el-button>
                <el-button v-if="scope.row.status !== 'RESOLVED'" link type="success" @click="updateAlert(scope.row, 'resolve')">关闭</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>

        <el-card class="section-card" shadow="never">
          <template #header><div class="section-title">广告计划</div></template>
          <el-table :data="plans" stripe>
            <el-table-column prop="plan_id" label="计划 ID" min-width="120" />
            <el-table-column prop="plan_name" label="计划名称" min-width="190" />
            <el-table-column prop="product_name" label="商品" min-width="130" />
            <el-table-column label="状态" width="100">
              <template #default="scope"><el-tag :type="scope.row.status === 'RUNNING' ? 'success' : 'info'">{{ scope.row.status === 'RUNNING' ? '投放中' : '已暂停' }}</el-tag></template>
            </el-table-column>
            <el-table-column label="当天消耗" width="120" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
            <el-table-column label="成交金额" width="120" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
            <el-table-column label="ROI" width="100" align="right"><template #default="scope"><strong :class="{ danger: Number(scope.row.roi) < 1.5 && Number(scope.row.spend) >= 100 }">{{ roiText(scope.row.roi) }}</strong></template></el-table-column>
            <el-table-column prop="stat_window" label="统计周期" width="110" />
          </el-table>
        </el-card>

        <el-card class="section-card" shadow="never">
          <template #header>
            <div class="section-header">
              <div class="section-title">规则管理中心</div>
              <el-button type="primary" @click="openRuleDialog()">新建规则</el-button>
            </div>
          </template>
          <el-table :data="rules" stripe>
            <el-table-column prop="name" label="规则名称" min-width="160" />
            <el-table-column label="轮巡间隔" width="100"><template #default="scope">{{ scope.row.interval_minutes }} 分钟</template></el-table-column>
            <el-table-column label="统计周期" width="110"><template #default="scope">{{ scope.row.stat_window === 'TODAY' ? '当天累计' : scope.row.stat_window }}</template></el-table-column>
            <el-table-column label="最低消耗" width="110"><template #default="scope">¥{{ money(scope.row.min_spend) }}</template></el-table-column>
            <el-table-column label="ROI 条件" width="120"><template #default="scope">{{ operatorText(scope.row.roi_operator) }} {{ roiText(scope.row.roi_threshold) }}</template></el-table-column>
            <el-table-column label="状态" width="100"><template #default="scope"><el-tag :type="scope.row.enabled ? 'success' : 'info'">{{ scope.row.enabled ? '启用' : '停用' }}</el-tag></template></el-table-column>
            <el-table-column label="自动执行" width="110"><template #default><el-tag type="warning">关闭</el-tag></template></el-table-column>
            <el-table-column label="版本" width="75"><template #default="scope">v{{ scope.row.version }}</template></el-table-column>
            <el-table-column label="操作" width="90" fixed="right"><template #default="scope"><el-button link type="primary" @click="openRuleDialog(scope.row)">编辑</el-button></template></el-table-column>
          </el-table>
          <p class="table-tip">当前所有规则只生成告警。自动执行开关被强制关闭，规则编辑不会触发真实广告操作。</p>
        </el-card>

        <el-card class="section-card" shadow="never">
          <template #header>
            <div class="section-header">
              <div class="section-title">异常告警</div>
              <el-tag type="danger">待处理 {{ openAlerts() }}</el-tag>
            </div>
          </template>
          <el-empty v-if="alerts.length === 0" description="暂无告警，点击“立即执行一轮检查”进行规则检查" />
          <el-table v-else :data="alerts" stripe>
            <el-table-column prop="title" label="告警标题" min-width="210" />
            <el-table-column prop="plan_id" label="计划 ID" width="130" />
            <el-table-column prop="message" label="触发详情" min-width="360" />
            <el-table-column prop="status" label="状态" width="100" />
          </el-table>
        </el-card>
        <div class="footnote">安全模式：当前仅生成告警，不会暂停、修改或恢复任何真实广告计划。</div>
      </el-main>
    </el-container>
  </el-container>

  <el-dialog v-model="dialogVisible" :title="editingRuleId ? '编辑监控规则' : '新建监控规则'" width="620px">
    <el-form :model="ruleForm" label-width="125px">
      <el-form-item label="规则名称"><el-input v-model="ruleForm.name" maxlength="128" /></el-form-item>
      <el-form-item label="轮巡间隔"><el-input-number v-model="ruleForm.interval_minutes" :min="1" :max="1440" /><span class="unit">分钟</span></el-form-item>
      <el-form-item label="统计周期"><el-select v-model="ruleForm.stat_window"><el-option label="当天累计" value="TODAY" /></el-select></el-form-item>
      <el-form-item label="最低消耗"><el-input-number v-model="ruleForm.min_spend" :min="0" :precision="2" :step="10" /><span class="unit">元</span></el-form-item>
      <el-form-item label="ROI 判断条件">
        <el-select v-model="ruleForm.roi_operator" class="operator-select">
          <el-option label="小于（<）" value="LT" />
          <el-option label="小于等于（≤）" value="LTE" />
          <el-option label="大于（>）" value="GT" />
          <el-option label="大于等于（≥）" value="GTE" />
        </el-select>
        <el-input-number v-model="ruleForm.roi_threshold" :min="0" :precision="2" :step="0.1" />
      </el-form-item>
      <el-form-item label="触发动作"><el-tag type="warning">暂停计划（当前仅告警）</el-tag></el-form-item>
      <el-form-item label="数据最大时效"><el-input-number v-model="ruleForm.data_max_age_minutes" :min="1" :max="1440" /><span class="unit">分钟，超时只告警</span></el-form-item>
      <el-form-item label="冷却时间"><el-input-number v-model="ruleForm.cooldown_minutes" :min="0" :max="10080" /><span class="unit">分钟</span></el-form-item>
      <el-form-item label="优先级"><el-input-number v-model="ruleForm.priority" :min="1" :max="10000" /></el-form-item>
      <el-form-item label="启用规则"><el-switch v-model="ruleForm.enabled" /></el-form-item>
      <el-form-item label="自动执行"><el-switch :model-value="false" disabled /><span class="unit">开发阶段强制关闭</span></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="savingRule" @click="saveRule">保存规则</el-button>
    </template>
  </el-dialog>
</template>

<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: Inter, "Microsoft YaHei", sans-serif; color: #202938; background: #f4f6fa; }
.layout { min-height: 100vh; }
.sidebar { background: #172235; color: white; }
.brand { padding: 24px 18px 8px; font-size: 17px; font-weight: 700; }
.mode-label { padding: 0 18px 20px; font-size: 12px; color: #92a1b7; }
.menu { border-right: 0; background: transparent; }
.menu .el-menu-item { color: #c6d0df; }
.menu .el-menu-item.is-active { color: #fff; background: #2b3d59; }
.header { display: flex; align-items: center; justify-content: space-between; gap: 16px; background: #fff; border-bottom: 1px solid #e8edf4; }
.header-subtitle { margin-left: 12px; color: #8a95a6; font-size: 13px; }
.header-actions { display: flex; align-items: center; gap: 10px; }
.page-heading { display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px; }
.page-heading h2 { margin: 4px 0 8px; }
.page-heading p { color: #8490a2; font-size: 13px; margin: 0; }
.metrics { margin-bottom: 18px; }
.metric-label { color: #778397; font-size: 13px; }
.metric { margin-top: 12px; font-size: 25px; font-weight: 700; }
.section-card { margin-bottom: 18px; }
.section-title { font-weight: 650; }
.section-header { display: flex; align-items: center; justify-content: space-between; }
.table-tip { color: #8b96a7; font-size: 12px; margin: 12px 0 0; }
.unit { color: #8b96a7; margin-left: 10px; font-size: 12px; }
.operator-select { width: 165px; margin-right: 10px; }
.danger { color: #e45656; }
.footnote { color: #8b96a7; font-size: 12px; padding: 4px 2px 20px; }
@media (max-width: 900px) {
  .sidebar { width: 160px !important; }
  .header { height: auto; min-height: 60px; padding: 12px; flex-wrap: wrap; }
  .header-actions { flex-wrap: wrap; }
}
</style>
