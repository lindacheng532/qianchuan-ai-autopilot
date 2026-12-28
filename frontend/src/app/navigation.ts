export interface NavigationItem {
  id: string
  label: string
}

export const navigationItems: NavigationItem[] = [
  { id: 'overview', label: '总览' },
  { id: 'accounts', label: '账号管理' },
  { id: 'stores', label: '店铺管理' },
  { id: 'delivery', label: 'AI 投放' },
  { id: 'plans', label: '广告计划' },
  { id: 'products', label: '商品管理' },
  { id: 'analytics', label: '经营分析' },
  { id: 'rules', label: '监控规则' },
]
