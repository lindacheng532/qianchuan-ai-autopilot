<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { runMonitoringOnce } from '../../services/api/monitoring'
import type { Account, Alert, Plan, Rule } from '../../types/domain'

const props = defineProps<{
  accounts: Account[]
  plans: Plan[]
  alerts: Alert[]
  rules: Rule[]
  active: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

const monitorLoading = ref(false)
const runningPlans = computed(() => props.plans.filter(plan => plan.status === 'RUNNING').length)
const openAlerts = computed(() => props.alerts.filter(alert => alert.status === 'OPEN').length)

async function runMonitor() {
  monitorLoading.value = true
  try {
    const result = await runMonitoringOnce()
    ElMessage.success(`本轮检查完成：检查 ${result.plans_checked} 项，新增 ${result.alerts_created} 条告警`)
    emit('refresh')
  } catch {
    ElMessage.error('执行监控检查失败')
  } finally {
    monitorLoading.value = false
  }
}
</script>

<template>
  <section v-if="props.active" id="overview" class="hero-section">
    <div class="eyebrow">QIANCHUAN · PERSONAL CONSOLE</div>
    <div class="hero-heading">
      <div>
        <h1>让每一笔投放，<br>都清晰可控。</h1>
        <p class="hero-copy">多账户统一监控，及时发现异常，把决策权留在自己手中。</p>
      </div>
      <div class="hero-actions">
        <el-button type="primary" size="large" :loading="monitorLoading" @click="runMonitor">立即检查 <span class="button-arrow">↗</span></el-button>
        <span class="safe-note"><i></i>安全模式 · 仅告警，不自动操作</span>
      </div>
    </div>
    <div class="hero-panel">
      <div class="hero-panel-top">
        <div><span class="panel-kicker">TODAY OVERVIEW</span><h2>今日投放概况</h2></div>
        <span class="date-pill">当天累计 · Mock 数据</span>
      </div>
      <div class="metric-grid">
        <div class="metric-item"><span>广告账户</span><strong>{{ props.accounts.length }}</strong><small>已接入账户</small></div>
        <div class="metric-item"><span>投放中计划</span><strong>{{ runningPlans }}</strong><small>当前运行中</small></div>
        <div class="metric-item"><span>启用规则</span><strong>{{ props.rules.filter(rule => rule.enabled).length }}</strong><small>自动轮巡监控</small></div>
        <div class="metric-item metric-alert"><span>待处理告警</span><strong>{{ openAlerts }}</strong><small>需要你关注</small></div>
      </div>
    </div>
  </section>
  <footer v-if="props.active" class="footer"><span>千川 AutoPilot</span><span>安全优先 · 当前仅使用本地 Mock 数据</span></footer>
</template>
