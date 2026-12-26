<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getAlertDiagnosis } from '../../services/api/diagnostics'
import { batchTransitionAlerts, transitionAlert } from '../../services/api/alerts'
import { alertStatusLabel, formatTime } from '../../utils/formatters'
import type { Account, Alert, Diagnosis } from '../../types/domain'\nimport { getErrorMessage } from '../../utils/errors'

const props = defineProps<{
  alerts: Alert[]
  accounts: Account[]
  active: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

const alertStatusFilter = ref('OPEN')
const alertCurrentPage = ref(1)
const alertPageSize = ref(10)
const alertKeyword = ref('')
const alertLevelFilter = ref('ALL')
const selectedAlertIds = ref<number[]>([])
const selectedAlert = ref<Alert | null>(null)
const alertTableRef = ref<{ clearSelection: () => void } | null>(null)
const alertDetailVisible = ref(false)
const diagnosisLoading = ref(false)
const diagnosisResult = ref<Diagnosis | null>(null)
const batchLoading = ref(false)

const openAlerts = computed(() => props.alerts.filter(alert => alert.status === 'OPEN').length)
const filteredAlerts = computed(() => props.alerts.filter(alert =>
  (alertStatusFilter.value === 'ALL' || alert.status === alertStatusFilter.value) &&
  (alertLevelFilter.value === 'ALL' || alert.level === alertLevelFilter.value) &&
  (!alertKeyword.value.trim() || `${alert.title} ${alert.message} ${alert.plan_id}`.toLowerCase().includes(alertKeyword.value.trim().toLowerCase()))
))
const pagedAlerts = computed(() => {
  const start = (alertCurrentPage.value - 1) * alertPageSize.value
  return filteredAlerts.value.slice(start, start + alertPageSize.value)
})
const accountName = (accountId: number) =>
  props.accounts.find(account => account.id === accountId)?.account_name || '未知账户'

watch([alertStatusFilter, alertLevelFilter, alertKeyword, () => props.alerts], () => {
  alertCurrentPage.value = 1
  selectedAlertIds.value = []
  alertTableRef.value?.clearSelection()
})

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
    diagnosisResult.value = await getAlertDiagnosis(selectedAlert.value.id)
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
    !props.alerts.some(alert => alert.id === id && alert.status === 'OPEN')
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
    const result = await batchTransitionAlerts(selectedAlertIds.value, action)
    selectedAlertIds.value = []
    alertTableRef.value?.clearSelection()
    ElMessage.success(`批量处理完成：更新 ${result.updated} 条，未变化 ${result.unchanged} 条`)
    emit('refresh')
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
    const updatedAlert = await transitionAlert(alert.id, action)
    if (selectedAlert.value?.id === alert.id) selectedAlert.value = updatedAlert
    ElMessage.success(action === 'acknowledge' ? '已确认，告警仍保留在记录中' : '告警已关闭')
    emit('refresh')
  } catch (error: any) {
    if (error !== 'cancel' && error !== 'close') ElMessage.error(error?.response?.data?.detail || '更新告警状态失败')
  }
}
</script>

<template>
  <section v-if="props.active" id="alerts" class="content-section alerts-section">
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
        <el-button size="small" :disabled="!selectedAlertIds.length || selectedAlertIds.some(id => !props.alerts.some(alert => alert.id === id && alert.status === 'OPEN')) || batchLoading" :loading="batchLoading" @click="batchUpdateAlerts('acknowledge')">批量确认</el-button>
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
        <el-pagination v-model:current-page="alertCurrentPage" :page-size="alertPageSize" :total="filteredAlerts.length" :pager-count="5" layout="prev, pager, next" hide-on-single-page />
        <el-select v-model="alertPageSize" class="pagination-size" size="small" aria-label="每页条数">
          <el-option :value="10" label="10 条/页" /><el-option :value="20" label="20 条/页" /><el-option :value="50" label="50 条/页" />
        </el-select>
      </div>
    </div>
  </section>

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
</template>
