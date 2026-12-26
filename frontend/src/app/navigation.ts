export interface NavigationItem {
  id: string
  label: string
}

export const navigationItems: NavigationItem[] = [
  { id: 'overview', label: '总览' },
  { id: 'products', label: '商品管理' },
  { id: 'analytics', label: '经营分析' },
  { id: 'plans', label: '广告计划' },
  { id: 'delivery', label: 'AI 投放' },
  { id: 'rules', label: '监控规则' },
  { id: 'alerts', label: '异常告警' },
  { id: 'logs', label: '操作日志' },
]
