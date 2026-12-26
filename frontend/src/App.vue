<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import type { Account, Plan, Alert, Rule } from './types/domain'
import { getHealth } from './services/api/system'
import { getAccounts } from './services/api/accounts'
import { getPlans } from './services/api/plans'
import { getAlerts } from './services/api/alerts'
import { getRules } from './services/api/rules'
import { runMonitoringOnce } from './services/api/monitoring'
import { navigationItems } from './app/navigation'
import OperationLogsPage from './features/operation-logs/OperationLogsPage.vue'
import AnalyticsPage from './features/analytics/AnalyticsPage.vue'
import AlertCenterPage from './features/alerts/AlertCenterPage.vue'
import RulesPage from './features/rules/RulesPage.vue'
import PlansPage from './features/plans/PlansPage.vue'
const apiStatus = ref('检测中')
const loading = ref(false)
const monitorLoading = ref(false)
const accounts = ref<Account[]>([])
const plans = ref<Plan[]>([])
const alerts = ref<Alert[]>([])
const rules = ref<Rule[]>([])
const activeSection = ref('overview')

const runningPlans = computed(() => plans.value.filter(p => p.status === 'RUNNING').length)
const openAlerts = computed(() => alerts.value.filter(a => a.status === 'OPEN').length)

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

function goTo(section: string) {
  activeSection.value = section
  window.scrollTo({ top: 0, behavior: 'smooth' })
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


      <PlansPage :accounts="accounts" :plans="plans" :active="activeSection === 'plans'" @refresh="loadDashboard(true)" />



      <RulesPage :rules="rules" :accounts="accounts" :plans="plans" :active="activeSection === 'rules'" @refresh="loadDashboard(true)" />



      <AlertCenterPage :alerts="alerts" :accounts="accounts" :active="activeSection === 'alerts'" @refresh="loadDashboard(true)" />

      <OperationLogsPage :accounts="accounts" :active="activeSection === 'logs'" />
     <footer v-if="activeSection === 'overview'" class="footer"><span>千川 AutoPilot</span><span>安全优先 · 当前仅使用本地 Mock 数据</span></footer>
    </main>



  </div>


</template>


