<!-- frontend/src/components/differential/StatisticsChart.vue -->
<template>
  <div class="statistics-chart">
    <!-- 统计卡片 -->
    <el-row :gutter="16" class="stats-cards">
      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#409EFF"><DataLine /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ totalPaths }}</div>
              <div class="stat-label">路径总数</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#67C23A"><TrendCharts /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ optimalWeight }}</div>
              <div class="stat-label">最优权重</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-content">
            <div class="stat-icon">
              <el-icon :size="32" color="#E6A23C"><Odometer /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">2^-{{ minProbability }}</div>
              <div class="stat-label">最大概率</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 权重分布直方图 -->
    <el-card shadow="never" class="chart-card">
      <template #header>
        <span>权重分布</span>
      </template>
      <div ref="chartContainer" class="chart-container" style="height: 300px;"></div>
    </el-card>

    <!-- 引擎信息 -->
    <div class="engine-info">
      <el-tag type="info" size="small">
        引擎: {{ engine }}
      </el-tag>
      <el-tag type="info" size="small">
        执行时间: {{ executionTime != null ? executionTime.toFixed(2) : '-' }}s
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'
import { DataLine, TrendCharts, Odometer } from '@element-plus/icons-vue'

interface Props {
  solutions: Array<Record<string, string>>
  executionTime: number
  engine: string
}

const props = defineProps<Props>()

// Refs
const chartContainer = ref<HTMLElement>()
let chartInstance: echarts.ECharts | null = null

// Computed
const totalPaths = computed(() => props.solutions.length)

const optimalWeight = computed(() => {
  if (!props.solutions.length) return 0
  const weights = props.solutions
    .map(s => parseInt(s.total_weight || '0', 16))
    .filter(w => w > 0)
  return weights.length ? Math.min(...weights) : 0
})

const minProbability = computed(() => {
  return optimalWeight.value
})

const weightDistribution = computed(() => {
  const distribution: Record<number, number> = {}

  props.solutions.forEach(s => {
    const weight = parseInt(s.total_weight || '0', 16)
    distribution[weight] = (distribution[weight] || 0) + 1
  })

  const weights = Object.keys(distribution).map(Number).sort((a, b) => a - b)
  const counts = weights.map(w => distribution[w])

  return { weights, counts }
})

// Methods
const initChart = () => {
  if (!chartContainer.value) return

  // Dispose existing chart instance if any
  if (chartInstance) {
    chartInstance.dispose()
  }

  chartInstance = echarts.init(chartContainer.value)

  const option = {
    tooltip: {
      trigger: 'axis',
      formatter: '权重: {b}<br/>数量: {c}'
    },
    xAxis: {
      type: 'category',
      name: '权重',
      data: weightDistribution.value.weights.map(String)
    },
    yAxis: {
      type: 'value',
      name: '路径数量'
    },
    series: [{
      type: 'bar',
      data: weightDistribution.value.counts,
      itemStyle: {
        color: '#409EFF'
      }
    }]
  }

  chartInstance.setOption(option)
}

// Lifecycle
onMounted(() => {
  initChart()

  // Add resize listener
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  // Clean up
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  window.removeEventListener('resize', handleResize)
})

watch(() => props.solutions, () => {
  if (chartInstance) {
    initChart()
  }
}, { deep: true })

// Handle window resize
const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}
</script>

<style scoped lang="scss">
.statistics-chart {
  .stats-cards {
    margin-bottom: 16px;
  }

  .stat-card {
    .stat-content {
      display: flex;
      align-items: center;
      padding: 8px;

      .stat-icon {
        margin-right: 12px;
      }

      .stat-info {
        .stat-value {
          font-size: 24px;
          font-weight: 600;
          color: var(--el-text-color-primary);
        }

        .stat-label {
          font-size: 12px;
          color: var(--el-text-color-secondary);
          margin-top: 4px;
        }
      }
    }
  }

  .chart-card {
    margin-bottom: 16px;
  }

  .chart-container {
    width: 100%;
  }

  .engine-info {
    display: flex;
    gap: 8px;
  }
}
</style>