<script setup lang="ts">
import { watch } from 'vue'
import { formatTime, operationLabel, logDetailText } from '../../utils/formatters'
import type { Account } from '../../types/domain'
import { useOperationLogs } from './useOperationLogs'

const props = defineProps<{
  accounts: Account[]
  active: boolean
}>()

const {
  operationLogs,
  operationLogsTotal,
  operationLogsLoading,
  logAccountFilter,
  logPlanFilter,
  logOperationFilter,
  logResultFilter,
  logPage,
  logPageSize,
  loadOperationLogs,
  applyLogFilters,
  resetLogFilters,
} = useOperationLogs()

watch(() => props.active, (active) => {
  if (active) void loadOperationLogs()
}, { immediate: true })
</script>

<template>
  <section v-if="props.active" id="logs" class="content-section logs-section">
    <div class="section-heading"><div><div class="eyebrow">AUDIT TRAIL</div><h2>操作日志</h2><p>记录告警确认与关闭等人工操作；此页面只读，不会触发广告平台操作。</p></div><span class="section-count">共 {{ operationLogsTotal }} 条记录</span></div>
    <div class="filter-bar log-filter-bar">
      <el-select v-model="logAccountFilter" clearable placeholder="全部账户" class="filter-select">
        <el-option v-for="account in props.accounts" :key="account.id" :label="account.account_name" :value="account.id" />
      </el-select>
      <el-input v-model="logPlanFilter" clearable placeholder="计划 ID" class="log-plan-filter" @keyup.enter="applyLogFilters" />
      <el-select v-model="logOperationFilter" class="log-operation-filter">
        <el-option label="全部操作" value="ALL" /><el-option label="确认告警" value="ACKNOWLEDGE_ALERT" /><el-option label="关闭告警" value="RESOLVE_ALERT" />
      </el-select>
      <el-select v-model="logResultFilter" class="log-result-filter">
        <el-option label="全部结果" value="ALL" /><el-option label="成功" value="SUCCESS" />
      </el-select>
      <el-button type="primary" @click="applyLogFilters">筛选</el-button>
      <el-button @click="resetLogFilters">重置</el-button>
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
</template>
