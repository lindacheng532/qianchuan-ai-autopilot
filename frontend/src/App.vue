<script setup lang="ts">
import { onMounted, ref } from 'vue'
import axios from 'axios'

const apiStatus = ref('检测中')
const now = new Date().toLocaleString('zh-CN')

onMounted(async () => {
  try {
    const response = await axios.get('/api/v1/health')
    apiStatus.value = response.data.status === 'ok' ? '运行正常' : '异常'
  } catch {
    apiStatus.value = '暂不可用'
  }
})
</script>

<template>
  <el-container class="layout">
    <el-aside width="220px" class="sidebar">
      <div class="brand">千川 AI AutoPilot</div>
      <el-menu default-active="1" class="menu">
        <el-menu-item index="1">投放驾驶舱</el-menu-item>
        <el-menu-item index="2" disabled>广告账户</el-menu-item>
        <el-menu-item index="3" disabled>广告计划</el-menu-item>
        <el-menu-item index="4" disabled>规则管理</el-menu-item>
        <el-menu-item index="5" disabled>异常告警</el-menu-item>
        <el-menu-item index="6" disabled>审批与操作日志</el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span>投放监控中心</span>
        <el-tag type="warning">Mock 开发模式</el-tag>
      </el-header>
      <el-main>
        <h2>投放驾驶舱</h2>
        <p class="muted">当前为工程初始化页面，后续逐步接入模拟账户、计划数据和规则执行记录。</p>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">API 服务</div><div class="metric">{{ apiStatus }}</div></el-card>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">监控账户</div><div class="metric">待接入</div></el-card>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">监控计划</div><div class="metric">待接入</div></el-card>
          </el-col>
          <el-col :xs="24" :sm="12" :md="6">
            <el-card shadow="hover"><div class="metric-label">待处理告警</div><div class="metric">0</div></el-card>
          </el-col>
        </el-row>
        <el-card class="notice" shadow="never">
          <template #header>系统状态</template>
          <p>前端工程已启动。API：{{ apiStatus }}。</p>
          <p>页面生成时间：{{ now }}</p>
          <p>当前版本不会连接真实千川账户，也不会执行真实广告操作。</p>
        </el-card>
      </el-main>
    </el-container>
  </el-container>
</template>

<style>
* { box-sizing: border-box; }
body { margin: 0; font-family: Inter, "Microsoft YaHei", sans-serif; color: #202938; background: #f5f7fb; }
.layout { min-height: 100vh; }
.sidebar { background: #172235; color: white; }
.brand { padding: 24px 18px; font-size: 17px; font-weight: 700; }
.menu { border-right: 0; background: transparent; }
.menu .el-menu-item { color: #c6d0df; }
.menu .el-menu-item.is-active { color: #fff; background: #2b3d59; }
.header { display: flex; align-items: center; justify-content: space-between; background: #fff; border-bottom: 1px solid #e8edf4; }
.metric-label { color: #778397; font-size: 13px; }
.metric { margin-top: 12px; font-size: 22px; font-weight: 700; }
.muted { color: #7a8699; margin-bottom: 22px; }
.notice { margin-top: 20px; }
.notice p { color: #68758a; }
</style>
