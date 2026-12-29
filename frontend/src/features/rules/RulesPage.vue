<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { createRule, updateRule } from '../../services/api/rules'
import { money, operatorText, planScopeText, roiText } from '../../utils/formatters'
import { getErrorMessage } from '../../utils/errors'
import type { Account, Plan, Rule, RulePayload } from '../../types/domain'

const props = defineProps<{
  rules: Rule[]
  accounts: Account[]
  plans: Plan[]
  active: boolean
}>()

const emit = defineEmits<{
  refresh: []
}>()

const dialogVisible = ref(false)
const savingRule = ref(false)
const editingRuleId = ref<number | null>(null)
const ruleForm = ref({
  name: 'ROI 止损规则',
  is_mock: true,
  interval_minutes: 10,
  stat_window: 'TODAY',
  min_spend: 100,
  roi_operator: 'LT',
  roi_threshold: 1.5,
  action_type: 'PAUSE',
  budget_decrease_percent: 20,
  min_daily_budget: 10,
  enabled: true,
  auto_execute: false,
  data_max_age_minutes: 30,
  cooldown_minutes: 60,
  priority: 100,
  account_ids: [] as number[],
  ad_plan_ids: [] as number[],
})

const availableRulePlans = computed(() => props.plans.filter(plan =>
  plan.is_mock === ruleForm.value.is_mock &&
  (ruleForm.value.account_ids.length === 0 || ruleForm.value.account_ids.includes(plan.account_id))
))

const availableRuleAccounts = computed(() => props.accounts.filter(account => account.is_mock === ruleForm.value.is_mock))

function openRuleDialog(rule?: Rule) {
  editingRuleId.value = rule?.id ?? null
  ruleForm.value = rule ? {
    name: rule.name,
    is_mock: rule.is_mock,
    interval_minutes: rule.interval_minutes,
    stat_window: rule.stat_window,
    min_spend: Number(rule.min_spend),
    roi_operator: rule.roi_operator,
    roi_threshold: Number(rule.roi_threshold),
    action_type: rule.action_type,
    budget_decrease_percent: Number(rule.budget_decrease_percent),
    min_daily_budget: Number(rule.min_daily_budget),
    enabled: rule.enabled,
    auto_execute: rule.auto_execute,
    data_max_age_minutes: rule.data_max_age_minutes,
    cooldown_minutes: rule.cooldown_minutes,
    priority: rule.priority,
    account_ids: [...(rule.account_ids || [])],
    ad_plan_ids: [...(rule.ad_plan_ids || [])],
  } : {
    name: 'ROI 止损规则',
    is_mock: true,
    interval_minutes: 10,
    stat_window: 'TODAY',
    min_spend: 100,
    roi_operator: 'LT',
    roi_threshold: 1.5,
    action_type: 'PAUSE',
    budget_decrease_percent: 20,
    min_daily_budget: 10,
    enabled: true,
    auto_execute: false,
    data_max_age_minutes: 30,
    cooldown_minutes: 60,
    priority: 100,
    account_ids: [],
    ad_plan_ids: [],
  }
  dialogVisible.value = true
}

function onRuleSourceChange(isMock: boolean) {
  ruleForm.value.is_mock = isMock
  if (!isMock) ruleForm.value.auto_execute = false
  ruleForm.value.account_ids = []
  ruleForm.value.ad_plan_ids = []
}

function onRuleAccountsChange(ids: number[]) {
  ruleForm.value.account_ids = ids
  if (!ids.length) {
    ruleForm.value.ad_plan_ids = []
    return
  }
  const allowed = new Set(props.plans.filter(plan => ids.includes(plan.account_id)).map(plan => plan.id))
  ruleForm.value.ad_plan_ids = ruleForm.value.ad_plan_ids.filter(id => allowed.has(id))
}

async function saveRule() {
  if (!ruleForm.value.name.trim()) {
    ElMessage.warning('请填写规则名称')
    return
  }
  savingRule.value = true
  try {
    const payload: RulePayload = { ...ruleForm.value }
    if (editingRuleId.value) {
      await updateRule(editingRuleId.value, payload)
      ElMessage.success('规则已更新')
    } else {
      await createRule(payload)
      ElMessage.success('规则已创建')
    }
    dialogVisible.value = false
    emit('refresh')
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '保存规则失败'))
  } finally {
    savingRule.value = false
  }
}
</script>

<template>
  <section v-if="props.active" id="rules" class="content-section">
    <div class="section-heading">
      <div>
        <div class="eyebrow">AUTOMATION RULES</div>
        <h2>监控规则</h2>
        <p>按账户或计划指定监控范围，每条规则独立配置阈值和频率。</p>
      </div>
      <el-button type="primary" size="large" @click="openRuleDialog()">＋ 新建规则</el-button>
    </div>
    <div class="rule-grid">
      <article v-for="rule in props.rules" :key="rule.id" class="rule-card">
        <div class="rule-card-top">
          <span class="rule-icon">⌁</span>
          <el-tag :type="rule.enabled ? 'success' : 'info'" effect="light" round>{{ rule.enabled ? '运行中' : '已停用' }}</el-tag>
        </div>
        <h3>{{ rule.name }}</h3>
        <p class="rule-scope">{{ rule.is_mock ? 'Mock 沙箱' : '真实平台' }} · {{ planScopeText(rule) }}</p>
        <div class="rule-condition">
          <span>消耗 ≥ ¥{{ money(rule.min_spend) }}</span><b>·</b>
          <span>ROI {{ operatorText(rule.roi_operator) }} {{ roiText(rule.roi_threshold) }}</span>
        </div>
        <div class="rule-meta"><span>每 {{ rule.interval_minutes }} 分钟检查</span><span>版本 v{{ rule.version }}</span></div>
        <div class="rule-card-bottom">
          <span class="safe-label">{{ rule.auto_execute ? (rule.action_type === 'PAUSE' ? 'Mock 自动暂停已开启' : 'Mock 自动降预算已开启') : '仅告警 · 自动执行关闭' }}</span>
          <el-button text type="primary" @click="openRuleDialog(rule)">编辑规则 →</el-button>
        </div>
      </article>
      <div v-if="props.rules.length === 0" class="empty-panel">还没有监控规则，创建第一条规则开始盯盘。</div>
    </div>
  </section>

  <el-dialog v-model="dialogVisible" :title="editingRuleId ? '编辑监控规则' : '创建监控规则'" width="680px" class="rule-dialog" destroy-on-close>
    <div class="dialog-intro">定义这条规则需要关注的投放范围和触发条件。</div>
    <el-form :model="ruleForm" label-position="top" class="rule-form">
      <el-form-item label="规则名称">
        <el-input v-model="ruleForm.name" maxlength="128" placeholder="例如：主账户 ROI 止损" />
      </el-form-item>
      <el-form-item label="监控数据来源">
        <el-segmented :model-value="ruleForm.is_mock" :options="[{ label: 'Mock 沙箱', value: true }, { label: '真实平台', value: false }]" @update:model-value="onRuleSourceChange" />
        <small>一条规则只监控一种数据来源，避免 Mock 与真实计划混合判断。</small>
      </el-form-item>
      <div class="form-two-col">
        <el-form-item label="监控账户">
          <el-select :model-value="ruleForm.account_ids" multiple clearable collapse-tags collapse-tags-tooltip placeholder="全部账户" @update:model-value="onRuleAccountsChange">
            <el-option v-for="account in availableRuleAccounts" :key="account.id" :label="account.account_name" :value="account.id" />
          </el-select>
          <small v-if="ruleForm.account_ids.length">已选择 {{ ruleForm.account_ids.length }} 个账户；点击输入框中的 × 清空，将切换为全部账户。</small>
          <small v-else class="scope-all-hint">当前范围：全部账户。选择账户可缩小监控范围。</small>
        </el-form-item>
        <el-form-item label="指定计划">
          <el-select v-model="ruleForm.ad_plan_ids" multiple clearable collapse-tags collapse-tags-tooltip placeholder="不选则监控所选账户全部计划">
            <el-option v-for="plan in availableRulePlans" :key="plan.id" :label="`${plan.plan_name}（${plan.plan_id}）`" :value="plan.id" />
          </el-select>
          <small>可选；留空表示所选账户下全部计划。</small>
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="轮巡间隔">
          <el-input-number v-model="ruleForm.interval_minutes" :min="1" :max="1440" />
          <small>每隔多少分钟检查一次。</small>
        </el-form-item>
        <el-form-item label="统计周期">
          <el-select v-model="ruleForm.stat_window"><el-option label="当天累计" value="TODAY" /></el-select>
          <small>与平台报表统计口径保持一致。</small>
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="最低消耗（元）"><el-input-number v-model="ruleForm.min_spend" :min="0" :precision="2" :step="10" /></el-form-item>
        <el-form-item label="ROI 判断条件">
          <div class="inline-number">
            <el-select v-model="ruleForm.roi_operator">
              <el-option label="小于" value="LT" /><el-option label="小于等于" value="LTE" /><el-option label="大于" value="GT" /><el-option label="大于等于" value="GTE" />
            </el-select>
            <el-input-number v-model="ruleForm.roi_threshold" :min="0" :precision="2" :step="0.1" />
          </div>
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="数据最大时效（分钟）">
          <el-input-number v-model="ruleForm.data_max_age_minutes" :min="1" :max="1440" />
          <small>超过时效只生成数据异常告警。</small>
        </el-form-item>
        <el-form-item label="告警冷却（分钟）">
          <el-input-number v-model="ruleForm.cooldown_minutes" :min="0" :max="10080" />
          <small>用于后续告警频率控制。</small>
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="优先级">
          <el-input-number v-model="ruleForm.priority" :min="1" :max="10000" />
          <small>数值越小，优先级越高。</small>
        </el-form-item>
        <el-form-item label="规则状态">
          <el-switch v-model="ruleForm.enabled" inline-prompt active-text="启用" inactive-text="停用" />
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="触发后的动作">
          <el-select v-model="ruleForm.action_type">
            <el-option label="暂停计划（止损）" value="PAUSE" />
            <el-option label="降低每日预算" value="REDUCE_BUDGET" />
          </el-select>
          <small>降预算仅修改 Mock 计划的每日预算，不会暂停计划。</small>
        </el-form-item>
        <el-form-item v-if="ruleForm.action_type === 'REDUCE_BUDGET'" label="每次降低比例（%）">
          <el-input-number v-model="ruleForm.budget_decrease_percent" :min="1" :max="90" :precision="0" />
          <small>每次触发按当前每日预算降低。</small>
        </el-form-item>
      </div>
      <div v-if="ruleForm.action_type === 'REDUCE_BUDGET'" class="form-two-col">
        <el-form-item label="每日预算最低值（元）">
          <el-input-number v-model="ruleForm.min_daily_budget" :min="0" :precision="2" :step="10" />
          <small>预算不会被降低到该值以下。</small>
        </el-form-item>
      </div>
      <div class="form-two-col">
        <el-form-item label="自动执行（仅 Mock）">
          <el-switch v-model="ruleForm.auto_execute" :disabled="!ruleForm.is_mock" inline-prompt active-text="开启" inactive-text="关闭" />
          <small>开启后，满足 ROI 条件且数据未过期时，按所选动作暂停计划或降低每日预算。</small>
        </el-form-item>
      </div>
      <div class="safety-callout">
        <span class="safety-icon">✓</span>
        <div><strong>安全保护</strong><p>自动执行仅允许 Mock 规则、Mock 计划及 Mock 账户。真实平台规则无法开启自动执行；此功能不会调用千川 API。</p></div>
      </div>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="savingRule" @click="saveRule">保存规则</el-button>
    </template>
  </el-dialog>
</template>
