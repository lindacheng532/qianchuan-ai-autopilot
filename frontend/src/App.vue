<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import type { Account, Plan, Alert, Rule } from './types/domain'
import { getHealth } from './services/api/system'
import { getAccounts } from './services/api/accounts'
import { getPlans } from './services/api/plans'
import { getAlerts } from './services/api/alerts'
import { getRules } from './services/api/rules'
import { navigationItems } from './app/navigation'
import OperationLogsPage from './features/operation-logs/OperationLogsPage.vue'
import AnalyticsPage from './features/analytics/AnalyticsPage.vue'
import AlertCenterPage from './features/alerts/AlertCenterPage.vue'
import RulesPage from './features/rules/RulesPage.vue'
import PlansPage from './features/plans/PlansPage.vue'
import OverviewPage from './features/overview/OverviewPage.vue'
import ProductCenterPage from './features/products/ProductCenterPage.vue'
import DeliveryCenterPage from './features/delivery/DeliveryCenterPage.vue'
const apiStatus = ref('检测中')
const loading = ref(false)
const accounts = ref<Account[]>([])
const plans = ref<Plan[]>([])
const alerts = ref<Alert[]>([])
const rules = ref<Rule[]>([])
const activeSection = ref('overview')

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
      <OverviewPage :accounts="accounts" :plans="plans" :alerts="alerts" :rules="rules" :active="activeSection === 'overview'" @refresh="loadDashboard(true)" />
      <ProductCenterPage :accounts="accounts" :active="activeSection === 'products'" />

      <DeliveryCenterPage :accounts="accounts" :active="activeSection === 'delivery'" />
      <AnalyticsPage :accounts="accounts" :active="activeSection === 'analytics'" />

      <PlansPage :accounts="accounts" :plans="plans" :active="activeSection === 'plans'" @refresh="loadDashboard(true)" />

      <RulesPage :rules="rules" :accounts="accounts" :plans="plans" :active="activeSection === 'rules'" @refresh="loadDashboard(true)" />

      <AlertCenterPage :alerts="alerts" :accounts="accounts" :active="activeSection === 'alerts'" @refresh="loadDashboard(true)" />

      <OperationLogsPage :accounts="accounts" :active="activeSection === 'logs'" />
    </main>

  </div>

</template>

