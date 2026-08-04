<!-- frontend/src/components/differential/StatisticsChart.vue -->
<!-- Placeholder component - to be implemented in Task 5 -->
<template>
  <div class="statistics-chart-placeholder">
    <el-card shadow="never">
      <div style="padding: 20px; text-align: center; color: var(--el-text-color-secondary);">
        <el-icon :size="32" style="margin-bottom: 8px;">
          <TrendCharts />
        </el-icon>
        <div>StatisticsChart 组件</div>
        <div style="font-size: 12px; margin-top: 8px;">
          待实现：展示统计图表和权重分布
        </div>
        <div style="margin-top: 12px; font-size: 13px;">
          <el-tag size="small" type="info" style="margin-right: 8px;">
            引擎: {{ engine }}
          </el-tag>
          <el-tag size="small" type="info">
            耗时: {{ executionTime?.toFixed(2) }}s
          </el-tag>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { TrendCharts } from '@element-plus/icons-vue'

interface Props {
  solutions: Array<Record<string, string>>
  executionTime: number
  engine: string
}

defineProps<Props>()
</script>

<style scoped lang="scss">
.statistics-chart-placeholder {
  margin: 16px 0;
}
</style>