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
import AccountManagementPage from './features/accounts/AccountManagementPage.vue'
import StoreManagementPage from './features/stores/StoreManagementPage.vue'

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

function handleQuickAction(command: string) {
  if (command === 'logs' || command === 'alerts') goTo(command)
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
        <div class="top-actions">
          <span class="system-state"><i></i>{{ apiStatus }}</span>
          <el-button class="quick-action-button" text circle aria-label="异常告警" title="异常告警" @click="goTo('alerts')">
            <span class="quick-action-glyph">!</span>
          </el-button>
          <el-dropdown trigger="click" @command="handleQuickAction">
            <button class="profile-trigger" type="button" aria-label="个人中心快捷入口">
              <span class="profile-glyph">◉</span>
              <span>个人中心</span>
              <span class="profile-chevron">⌄</span>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="logs">
                  操作日志
                </el-dropdown-item>
                <el-dropdown-item command="alerts">
                  异常告警
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button class="refresh-button" text :loading="loading" @click="loadDashboard()">刷新</el-button>
        </div>
      </div>
    </header>

    <main v-loading="loading" class="main-content">
      <AccountManagementPage :active="activeSection === 'accounts'" />
      <StoreManagementPage :active="activeSection === 'stores'" />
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
