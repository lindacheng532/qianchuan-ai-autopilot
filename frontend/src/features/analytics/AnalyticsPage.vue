<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'
import { getPlanAnalytics, getMetricSnapshots, getProductAnalytics } from '../../services/api/analytics'
import { linkPlanProduct } from '../../services/api/plans'
import { formatTime, money, roiText, utcTimestamp } from '../../utils/formatters'
import type { Account, AnalyticsData, AnalyticsPlan, MetricSnapshotData, ProductAnalyticsData } from '../../types/domain'
import { getErrorMessage } from '../../utils/errors'

const props = defineProps<{
  accounts: Account[]
  active: boolean
}>()

const analyticsLoading = ref(false)
const analyticsData = ref<AnalyticsData | null>(null)
const productAnalyticsData = ref<ProductAnalyticsData | null>(null)
const planProductSelection = ref<Record<number, number | null>>({})
const analyticsAccountFilter = ref<number | null>(null)
const analyticsStatusFilter = ref('ALL')
const analyticsIsMock = ref(true)
const snapshotLoading = ref(false)
const snapshotData = ref<MetricSnapshotData | null>(null)
const snapshotPlanFilter = ref<number | null>(null)
const snapshotRange = ref('7d')
const snapshotChartRef = ref<HTMLDivElement | null>(null)
const snapshotTrafficChartRef = ref<HTMLDivElement | null>(null)
let snapshotChart: echarts.ECharts | null = null
let snapshotTrafficChart: echarts.ECharts | null = null

type SnapshotTooltipParam = {
  axisValue?: string | number
  marker?: string
  seriesName?: string
  value?: number | string | Array<number | string>
}

async function loadAnalytics() {
  analyticsLoading.value = true
  try {
    const filters = { account_id: analyticsAccountFilter.value ?? undefined, is_mock: analyticsIsMock.value }
    const [planData, productData] = await Promise.all([
      getPlanAnalytics({ ...filters, status: analyticsStatusFilter.value === 'ALL' ? undefined : analyticsStatusFilter.value }),
      getProductAnalytics({ ...filters, status: analyticsStatusFilter.value === 'ALL' ? undefined : analyticsStatusFilter.value }),
    ])
    analyticsData.value = planData
    productAnalyticsData.value = productData
    planProductSelection.value = Object.fromEntries(planData.plans.map(plan => [plan.id, plan.product_id ?? null]))
    const availablePlans = analyticsData.value?.plans || []
    if (!availablePlans.some(plan => plan.id === snapshotPlanFilter.value)) {
      snapshotPlanFilter.value = availablePlans[0]?.id ?? null
    }
    await loadSnapshotTrend()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取经营分析失败'))
  } finally {
    analyticsLoading.value = false
  }
}


async function savePlanProductAssociation(plan: AnalyticsPlan) {
  const productId = planProductSelection.value[plan.id] ?? null
  try {
    await linkPlanProduct(plan.id, productId)
    ElMessage.success('商品关联已更新')
    await loadAnalytics()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '更新商品关联失败'))
  }
}

function rateText(value: string | null | undefined) {
  return value == null ? '—' : `${(Number(value) * 100).toFixed(2)}%`
}

function unitMoney(value: string | null | undefined) {
  return value == null ? '—' : `¥${money(value)}`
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
      formatter: (params: unknown) => {
        const rows = (Array.isArray(params) ? params : [params]) as SnapshotTooltipParam[]
        const timestamp = Number(rows[0]?.axisValue)
        const matched = items.find(item => utcTimestamp(item.captured_at) === timestamp)
        const heading = new Date(timestamp).toLocaleString('zh-CN', { hour12: false })
        const values = rows.map(row => {
          const pointValue = Array.isArray(row.value) ? row.value[1] : row.value
          return `${row.marker}${row.seriesName}：${Number(pointValue).toFixed(2)}`
        }).join('<br/>')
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
      { name: 'ROI', type: 'line', smooth: 0.2, showSymbol: true, symbolSize: 5, yAxisIndex: 1, data: items.map(item => [utcTimestamp(item.captured_at), item.roi == null ? null : Number(item.roi)]) },
    ],
  }, true)
}

function renderSnapshotTrafficChart() {
  if (!snapshotTrafficChartRef.value) return
  const items = snapshotData.value?.items || []
  if (!items.length) { snapshotTrafficChart?.clear(); return }
  if (!snapshotTrafficChart) snapshotTrafficChart = echarts.init(snapshotTrafficChartRef.value)

  const deltas = items.map((item, index) => {
    if (index === 0) return { at: utcTimestamp(item.captured_at), impressions: null, clicks: null, orders: null }
    const previous = items[index - 1]
    const valid = item.quality_status === 'OK'
      && previous.quality_status === 'OK'
      && item.stat_window === previous.stat_window
      && utcTimestamp(item.captured_at) - utcTimestamp(previous.captured_at) <= 45 * 60 * 1000
      && item.impressions >= previous.impressions
      && item.clicks >= previous.clicks
      && item.conversion_orders >= previous.conversion_orders
    if (!valid) return { at: utcTimestamp(item.captured_at), impressions: null, clicks: null, orders: null }
    return {
      at: utcTimestamp(item.captured_at),
      impressions: item.impressions - previous.impressions,
      clicks: item.clicks - previous.clicks,
      orders: item.conversion_orders - previous.conversion_orders,
    }
  })

  snapshotTrafficChart.setOption({
    animation: false,
    color: ['#3478f6', '#20a477', '#e39a36'],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: unknown) => {
        const rows = (Array.isArray(params) ? params : [params]) as SnapshotTooltipParam[]
        const timestamp = Number(rows[0]?.axisValue)
        const heading = new Date(timestamp).toLocaleString('zh-CN', { hour12: false })
        const values = rows.map(row => {
          const pointValue = Array.isArray(row.value) ? row.value[1] : row.value
          return `${row.marker}${row.seriesName}：${pointValue == null ? '—' : Number(pointValue).toLocaleString('zh-CN')}`
        }).join('<br/>')
        return `${heading}<br/>${values}`
      },
    },
    legend: { top: 8, right: 12, textStyle: { color: '#737780', fontSize: 11 } },
    grid: { left: 62, right: 24, top: 48, bottom: 42 },
    xAxis: { type: 'time', axisLabel: { color: '#858b96' }, axisLine: { lineStyle: { color: '#e6e9ef' } } },
    yAxis: { type: 'value', name: '每 30 分钟新增', min: 0, axisLabel: { color: '#858b96' }, splitLine: { lineStyle: { color: '#edf0f4' } } },
    series: [
      { name: '新增展现', type: 'line', connectNulls: false, smooth: 0.2, showSymbol: true, symbolSize: 5, data: deltas.map(item => [item.at, item.impressions]) },
      { name: '新增点击', type: 'line', connectNulls: false, smooth: 0.2, showSymbol: true, symbolSize: 5, data: deltas.map(item => [item.at, item.clicks]) },
      { name: '新增转化订单', type: 'line', connectNulls: false, smooth: 0.2, showSymbol: true, symbolSize: 5, data: deltas.map(item => [item.at, item.orders]) },
    ],
  }, true)
}

async function loadSnapshotTrend() {
  if (!snapshotPlanFilter.value) {
    snapshotData.value = null
    await nextTick()
    renderSnapshotChart()
    renderSnapshotTrafficChart()
    return
  }
  snapshotLoading.value = true
  try {
    const endAt = new Date()
    const days = snapshotRange.value === '24h' ? 1 : snapshotRange.value === '30d' ? 30 : 7
    const startAt = new Date(endAt.getTime() - days * 24 * 60 * 60 * 1000)
    snapshotData.value = await getMetricSnapshots({
      account_id: analyticsAccountFilter.value ?? undefined,
      ad_plan_id: snapshotPlanFilter.value,
      start_at: startAt.toISOString(),
      end_at: endAt.toISOString(),
      limit: 2000,
      is_mock: analyticsIsMock.value,
    })
    await nextTick()
    renderSnapshotChart()
    renderSnapshotTrafficChart()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '读取历史趋势失败'))
  } finally {
    snapshotLoading.value = false
  }
}

function disposeChart() {
  snapshotChart?.dispose()
  snapshotChart = null
  snapshotTrafficChart?.dispose()
  snapshotTrafficChart = null
}

function resizeChart() {
  snapshotChart?.resize()
  snapshotTrafficChart?.resize()
}

watch(() => props.active, (active) => {
  if (active) void loadAnalytics()
  else disposeChart()
}, { immediate: true })

onMounted(() => window.addEventListener('resize', resizeChart))
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  disposeChart()
})
</script>

<template>
  <section v-if="props.active" id="analytics" class="content-section analytics-section">
    <div class="section-heading"><div><div class="eyebrow">BUSINESS PERFORMANCE</div><h2>计划经营分析</h2><p>按当前统计窗口汇总账户与计划表现，并查看历史指标快照趋势；仅分析，不修改投放数据。</p></div><el-button :loading="analyticsLoading" @click="loadAnalytics">刷新分析</el-button></div>
    <div class="filter-bar">
      <el-segmented v-model="analyticsIsMock" :options="[{ label: 'Mock 沙箱', value: true }, { label: '真实平台', value: false }]" />
      <el-select v-model="analyticsAccountFilter" clearable placeholder="全部账户" class="filter-select">
        <el-option v-for="account in props.accounts.filter(item => item.is_mock === analyticsIsMock)" :key="account.id" :label="account.account_name" :value="account.id" />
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
          <article><span>展现量</span><strong>{{ analyticsData.summary.impressions.toLocaleString() }}</strong></article>
          <article><span>点击量</span><strong>{{ analyticsData.summary.clicks.toLocaleString() }}</strong></article>
          <article><span>点击率 CTR</span><strong>{{ rateText(analyticsData.summary.ctr) }}</strong></article>
          <article><span>千次展现成本 CPM</span><strong>{{ unitMoney(analyticsData.summary.cpm) }}</strong></article>
          <article><span>转化订单</span><strong>{{ analyticsData.summary.conversion_orders.toLocaleString() }}</strong></article>
          <article><span>转化率 CVR</span><strong>{{ rateText(analyticsData.summary.conversion_rate) }}</strong></article>
          <article><span>平均点击成本 CPC</span><strong>{{ unitMoney(analyticsData.summary.cpc) }}</strong></article>
          <article><span>单次转化成本 CPA</span><strong>{{ unitMoney(analyticsData.summary.cpa) }}</strong></article>
          <article><span>客单价 AOV</span><strong>{{ unitMoney(analyticsData.summary.average_order_value) }}</strong></article>
        </div>
        <div class="analytics-note">数据来源：{{ analyticsIsMock ? 'Mock 沙箱' : '真实平台' }} · 统计口径：当前存储统计窗口 · 数据新鲜度标记阈值 {{ analyticsData.freshness_threshold_minutes }} 分钟 · 整体 ROI = 总成交金额 ÷ 总消耗。过期数据会单独标记。</div>
        <div class="analytics-subheading"><h3>账户汇总</h3><span>{{ analyticsData.accounts.length }} 个账户</span></div>
        <div class="analytics-account-grid">
          <article v-for="account in analyticsData.accounts" :key="account.account_id" class="analytics-account-card">
            <div><strong>{{ account.account_name }}</strong><span>{{ account.plan_count }} 个计划 · {{ account.running_plan_count }} 个投放中</span></div>
            <div class="analytics-account-metrics"><span>消耗 <b>¥{{ money(account.total_spend) }}</b></span><span>成交 <b>¥{{ money(account.total_revenue) }}</b></span><span>展现 <b>{{ account.impressions.toLocaleString() }}</b></span><span>点击 <b>{{ account.clicks.toLocaleString() }}</b></span><span>千展 <b>{{ unitMoney(account.cpm) }}</b></span><span>ROI <b>{{ account.overall_roi == null ? '—' : roiText(account.overall_roi) }}</b></span></div>
          </article>
          <div v-if="!analyticsData.accounts.length" class="empty-panel">当前筛选下没有经营数据。</div>
        </div>
        <div class="analytics-subheading"><h3>计划明细</h3><span>{{ analyticsData.plans.length }} 条</span></div>
        <div class="table-card">
          <el-table class="data-table" :fit="true" height="520" :data="analyticsData.plans" stripe empty-text="暂无计划数据">
            <el-table-column label="计划" min-width="210"><template #default="scope"><div class="plan-cell"><strong>{{ scope.row.plan_name }}</strong><span>{{ scope.row.plan_id }} · {{ scope.row.product_name }}</span></div></template></el-table-column>
            <el-table-column prop="account_name" label="账户" min-width="125" />

            <el-table-column label="关联商品" min-width="220">
              <template #default="scope">
                <div style="display: flex; gap: 8px; align-items: center">
                  <el-select v-model="planProductSelection[scope.row.id]" clearable placeholder="选择商品" size="small" style="width: 160px">
                    <el-option v-for="product in productAnalyticsData?.items || []" :key="product.product_id" :label="product.product_name" :value="product.product_id" />
                  </el-select>
                  <el-button size="small" :disabled="(planProductSelection[scope.row.id] ?? null) === (scope.row.product_id ?? null)" @click="savePlanProductAssociation(scope.row)">保存</el-button>
                </div>
              </template>
            </el-table-column>

            <el-table-column label="状态" width="95"><template #default="scope"><span class="status-dot" :class="scope.row.status === 'RUNNING' ? 'is-running' : 'is-paused'">{{ scope.row.status === 'RUNNING' ? '投放中' : '已暂停' }}</span></template></el-table-column>
            <el-table-column label="展现量" width="105" align="right"><template #default="scope">{{ scope.row.impressions.toLocaleString() }}</template></el-table-column>
            <el-table-column label="点击量" width="95" align="right"><template #default="scope">{{ scope.row.clicks.toLocaleString() }}</template></el-table-column>
            <el-table-column label="点击率" width="90" align="right"><template #default="scope">{{ rateText(scope.row.ctr) }}</template></el-table-column>
            <el-table-column label="千展 CPM" width="105" align="right"><template #default="scope">{{ unitMoney(scope.row.cpm) }}</template></el-table-column>
            <el-table-column label="转化订单" width="100" align="right"><template #default="scope">{{ scope.row.conversion_orders.toLocaleString() }}</template></el-table-column>
            <el-table-column label="转化率" width="90" align="right"><template #default="scope">{{ rateText(scope.row.conversion_rate) }}</template></el-table-column>
            <el-table-column label="CPC" width="90" align="right"><template #default="scope">{{ unitMoney(scope.row.cpc) }}</template></el-table-column>
            <el-table-column label="CPA" width="90" align="right"><template #default="scope">{{ unitMoney(scope.row.cpa) }}</template></el-table-column>
            <el-table-column label="客单价" width="100" align="right"><template #default="scope">{{ unitMoney(scope.row.average_order_value) }}</template></el-table-column>
            <el-table-column label="消耗" width="110" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
            <el-table-column label="成交金额" width="115" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
            <el-table-column label="ROI" width="85" align="right"><template #default="scope">{{ scope.row.roi == null ? '—' : roiText(scope.row.roi) }}</template></el-table-column>
            <el-table-column label="数据时效" width="115"><template #default="scope"><el-tag :type="scope.row.data_freshness === 'FRESH' ? 'success' : 'warning'" effect="light" round>{{ scope.row.data_freshness === 'FRESH' ? '新鲜' : '已过期' }} · {{ scope.row.data_age_minutes }} 分钟</el-tag></template></el-table-column>
            <el-table-column label="更新时间" min-width="155"><template #default="scope">{{ formatTime(scope.row.data_updated_at) }}</template></el-table-column>
          </el-table>
        </div>

        <div class="analytics-subheading"><h3>商品经营分析</h3><span>{{ productAnalyticsData?.items.length ?? 0 }} 个商品</span></div>
        <div v-if="productAnalyticsData" class="analytics-overview">
          <div class="analytics-kpis">
            <article><span>关联商品数</span><strong>{{ productAnalyticsData.summary.product_count }}</strong></article>
            <article><span>已维护成本</span><strong>{{ productAnalyticsData.summary.products_with_cost }}</strong></article>
            <article><span>商品关联计划消耗</span><strong>¥{{ money(productAnalyticsData.summary.total_spend) }}</strong></article>
            <article><span>商品关联计划成交</span><strong>¥{{ money(productAnalyticsData.summary.total_revenue) }}</strong></article>
            <article><span>商品整体 ROI</span><strong>{{ productAnalyticsData.summary.overall_roi == null ? '—' : roiText(productAnalyticsData.summary.overall_roi) }}</strong></article>
          </div>
          <div class="analytics-note">广告指标仅汇总已关联商品的广告计划；成本为当前时点有效的单位直接成本（采购、包装、物流及其他成本），平台佣金率单独展示。当前没有可靠的商品订单和退款数据，因此不计算商品利润。Mock 数据会明确标记。</div>
          <div class="table-card">
            <el-table class="data-table" :fit="true" height="520" :data="productAnalyticsData.items" stripe empty-text="暂无已关联店铺的商品">
              <el-table-column label="商品" min-width="210">
                <template #default="scope">
                  <div class="plan-cell"><strong>{{ scope.row.product_name }}</strong><span>{{ scope.row.external_product_id }} · {{ scope.row.category || '未分类' }}</span></div>
                </template>
              </el-table-column>
              <el-table-column label="所属店铺" min-width="170">
                <template #default="scope">
                  <div class="plan-cell"><span v-for="store in scope.row.stores" :key="store.store_id">{{ store.store_name }}（{{ store.listing_status === 'ACTIVE' ? '在售' : '已下架' }}）</span></div>
                </template>
              </el-table-column>
              <el-table-column label="广告计划" width="95" align="right"><template #default="scope">{{ scope.row.plan_count }}</template></el-table-column>
              <el-table-column label="展现量" width="105" align="right"><template #default="scope">{{ scope.row.impressions.toLocaleString() }}</template></el-table-column>
              <el-table-column label="点击量" width="95" align="right"><template #default="scope">{{ scope.row.clicks.toLocaleString() }}</template></el-table-column>
              <el-table-column label="点击率" width="90" align="right"><template #default="scope">{{ rateText(scope.row.ctr) }}</template></el-table-column>
              <el-table-column label="千展 CPM" width="105" align="right"><template #default="scope">{{ unitMoney(scope.row.cpm) }}</template></el-table-column>
              <el-table-column label="转化订单" width="100" align="right"><template #default="scope">{{ scope.row.conversion_orders.toLocaleString() }}</template></el-table-column>
              <el-table-column label="转化率" width="90" align="right"><template #default="scope">{{ rateText(scope.row.conversion_rate) }}</template></el-table-column>
              <el-table-column label="CPC" width="90" align="right"><template #default="scope">{{ unitMoney(scope.row.cpc) }}</template></el-table-column>
              <el-table-column label="CPA" width="90" align="right"><template #default="scope">{{ unitMoney(scope.row.cpa) }}</template></el-table-column>
              <el-table-column label="客单价" width="100" align="right"><template #default="scope">{{ unitMoney(scope.row.average_order_value) }}</template></el-table-column>
              <el-table-column label="广告消耗" width="115" align="right"><template #default="scope">¥{{ money(scope.row.spend) }}</template></el-table-column>
              <el-table-column label="广告成交" width="115" align="right"><template #default="scope">¥{{ money(scope.row.revenue) }}</template></el-table-column>
              <el-table-column label="ROI" width="85" align="right"><template #default="scope">{{ scope.row.roi == null ? '—' : roiText(scope.row.roi) }}</template></el-table-column>
              <el-table-column label="单位直接成本" width="130" align="right">
                <template #default="scope">{{ scope.row.direct_unit_cost == null ? '未维护' : '¥' + money(scope.row.direct_unit_cost) }}</template>
              </el-table-column>
              <el-table-column label="平台佣金率" width="110" align="right">
                <template #default="scope">{{ scope.row.platform_commission_rate == null ? '—' : (Number(scope.row.platform_commission_rate) * 100).toFixed(2) + '%' }}</template>
              </el-table-column>
              <el-table-column label="数据来源" width="100">
                <template #default="scope"><el-tag :type="scope.row.is_mock || scope.row.has_mock_data ? 'warning' : 'success'" effect="light">{{ scope.row.is_mock ? 'Mock商品' : scope.row.has_mock_data ? '含Mock' : '平台商品' }}</el-tag></template>
              </el-table-column>
            </el-table>
          </div>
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
        <div class="snapshot-chart-card">
          <div class="analytics-subheading"><h3>分时流量变化</h3><span>相邻有效快照差值 · 每 30 分钟新增</span></div>
          <div ref="snapshotTrafficChartRef" class="snapshot-chart" v-show="!!snapshotData?.items.length"></div>
          <div v-if="!snapshotData?.items.length" class="empty-panel">暂无可用的分时流量数据。</div>
        </div>
        <div class="analytics-note">数据来源：{{ analyticsIsMock ? 'Mock 沙箱' : '真实平台' }}。消耗、成交金额、ROI、展现、点击和转化订单的原始快照均为统计窗口累计值；分时流量图通过相邻有效快照相减得到每 30 分钟新增量。统计窗口变化、累计值回落或质量异常的区间不计算差值。CTR = 点击 ÷ 展现；CPM（千展）= 消耗 ÷ 展现 × 1000；CPC = 消耗 ÷ 点击；CVR = 转化订单 ÷ 点击；CPA = 消耗 ÷ 转化订单；客单价 = 成交金额 ÷ 转化订单。分母为 0 时显示 —。</div>
      </template>
      <div v-else class="empty-panel">点击“刷新分析”读取当前经营数据。</div>
    </div>
  </section>
</template>
