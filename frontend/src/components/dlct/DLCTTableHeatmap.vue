<!-- frontend/src/components/dlct/DLCTTableHeatmap.vue -->
<template>
  <div class="dlct-heatmap-wrapper">
    <el-card shadow="never">
      <template #header>
        <div class="header">
          <span class="title">DLCT 表热力图</span>
          <div class="controls">
            <el-switch
              v-model="showAbsoluteValue"
              active-text="绝对值"
              inactive-text="原始值"
              @change="updateChart"
            />
            <div class="scale-control">
              <span class="scale-label">颜色刻度:</span>
              <el-slider
                v-model="colorScale"
                :min="0"
                :max="1"
                :step="0.01"
                style="width: 200px;"
                @change="updateChart"
              />
            </div>
          </div>
        </div>
      </template>

      <div ref="chartRef" class="chart-container"></div>

      <el-divider />

      <el-descriptions :column="4" border size="small">
        <el-descriptions-item label="最大偏差">
          <span class="stat-value">{{ statistics.maxBias.toFixed(4) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="平均偏差">
          <span class="stat-value">{{ statistics.avgBias.toFixed(4) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="非零项数">
          <span class="stat-value">{{ statistics.nonZeroCount }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="高偏差对数">
          <span class="stat-value">{{ statistics.highBiasCount }}</span>
        </el-descriptions-item>
      </el-descriptions>

      <!-- 元数据信息 -->
      <div class="metadata-info">
        <el-tag type="info" size="small">
          算法: {{ metadata.algorithmName }}
        </el-tag>
        <el-tag type="info" size="small">
          输入大小: {{ metadata.inputSize }} bits
        </el-tag>
        <el-tag type="info" size="small">
          输出大小: {{ metadata.outputSize }} bits
        </el-tag>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'

interface Props {
  table: number[][]
  metadata: {
    inputSize: number
    outputSize: number
    algorithmName: string
  }
}

const props = defineProps<Props>()

// Refs
const chartRef = ref<HTMLElement>()
let chartInstance: echarts.ECharts | null = null

// 控制状态
const showAbsoluteValue = ref(true)
const colorScale = ref(0.5)

// 统计信息计算
const statistics = computed(() => {
  const flatData = props.table.flat()
  const absData = flatData.map(Math.abs)

  return {
    maxBias: absData.length > 0 ? Math.max(...absData) : 0,
    avgBias: absData.length > 0
      ? absData.reduce((a, b) => a + b, 0) / absData.length
      : 0,
    nonZeroCount: flatData.filter(x => Math.abs(x) > 0.001).length,
    highBiasCount: absData.filter(x => x > 0.1).length
  }
})

// 计算热力图数据
const heatmapData = computed(() => {
  const data: [number, number, number][] = []
  const maxDelta = props.table.length
  const maxLambda = maxDelta > 0 ? props.table[0]?.length || 0 : 0

  for (let delta = 0; delta < maxDelta; delta++) {
    for (let lambda = 0; lambda < maxLambda; lambda++) {
      const value = props.table[delta]?.[lambda] ?? 0
      const displayValue = showAbsoluteValue.value ? Math.abs(value) : value
      data.push([lambda, delta, displayValue])
    }
  }

  return data
})

// 计算坐标轴数据
const axisData = computed(() => {
  const maxDelta = props.table.length
  const maxLambda = maxDelta > 0 ? props.table[0]?.length || 0 : 0

  const xData = Array.from(
    { length: maxLambda },
    (_, i) => `0x${i.toString(16).toUpperCase()}`
  )
  const yData = Array.from(
    { length: maxDelta },
    (_, i) => `0x${i.toString(16).toUpperCase()}`
  )

  return { xData, yData }
})

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  // 销毁已存在的图表实例
  if (chartInstance) {
    chartInstance.dispose()
  }

  chartInstance = echarts.init(chartRef.value)

  const option: echarts.EChartsOption = {
    tooltip: {
      position: 'top',
      formatter: (params: any) => {
        const [lambda, delta, value] = params.data
        return `
          <div style="padding: 8px;">
            <div style="margin-bottom: 4px;">
              <strong>Δ = 0x${delta.toString(16).toUpperCase()}</strong>
            </div>
            <div style="margin-bottom: 4px;">
              <strong>λ = 0x${lambda.toString(16).toUpperCase()}</strong>
            </div>
            <div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #eee;">
              <strong>DLCT = ${value.toFixed(4)}</strong>
            </div>
          </div>
        `
      }
    },
    grid: {
      top: 50,
      right: 50,
      bottom: 80,
      left: 80,
      containLabel: false
    },
    xAxis: {
      type: 'category',
      name: 'λ (输出掩码)',
      nameLocation: 'middle',
      nameGap: 30,
      data: axisData.value.xData,
      axisLabel: {
        rotate: 45,
        fontSize: 10
      },
      splitArea: {
        show: true
      }
    },
    yAxis: {
      type: 'category',
      name: 'Δ (输入差分)',
      nameLocation: 'middle',
      nameGap: 40,
      data: axisData.value.yData,
      axisLabel: {
        fontSize: 10
      },
      splitArea: {
        show: true
      }
    },
    visualMap: {
      min: showAbsoluteValue.value ? 0 : -colorScale.value,
      max: showAbsoluteValue.value ? colorScale.value : colorScale.value,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 10,
      inRange: {
        color: showAbsoluteValue.value
          ? ['#FFFFFF', '#FFE4B5', '#FFA500', '#FF4500', '#8B0000']
          : ['#0000FF', '#FFFFFF', '#FF0000']
      },
      text: ['高', '低'],
      textStyle: {
        color: '#333'
      }
    },
    series: [
      {
        name: 'DLCT',
        type: 'heatmap',
        data: heatmapData.value,
        label: {
          show: false
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(0, 0, 0, 0.5)'
          }
        }
      }
    ]
  }

  chartInstance.setOption(option)
}

// 更新图表
const updateChart = () => {
  if (!chartInstance) return

  chartInstance.setOption({
    visualMap: {
      min: showAbsoluteValue.value ? 0 : -colorScale.value,
      max: showAbsoluteValue.value ? colorScale.value : colorScale.value,
      inRange: {
        color: showAbsoluteValue.value
          ? ['#FFFFFF', '#FFE4B5', '#FFA500', '#FF4500', '#8B0000']
          : ['#0000FF', '#FFFFFF', '#FF0000']
      }
    },
    series: [
      {
        data: heatmapData.value
      }
    ]
  })
}

// 处理窗口大小变化
const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

// 生命周期
onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  window.removeEventListener('resize', handleResize)
})

// 监听数据变化
watch(
  () => props.table,
  () => {
    initChart()
  },
  { deep: true }
)
</script>

<style scoped lang="scss">
.dlct-heatmap-wrapper {
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;

    .title {
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .controls {
      display: flex;
      align-items: center;
      gap: 20px;
      flex-wrap: wrap;

      .scale-control {
        display: flex;
        align-items: center;
        gap: 12px;

        .scale-label {
          font-size: 14px;
          color: var(--el-text-color-regular);
          white-space: nowrap;
        }
      }
    }
  }

  .chart-container {
    width: 100%;
    height: 600px;
    min-height: 400px;
  }

  .stat-value {
    font-weight: 600;
    color: var(--el-color-primary);
  }

  .metadata-info {
    margin-top: 16px;
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }
}

// 响应式设计
@media (max-width: 1200px) {
  .dlct-heatmap-wrapper {
    .chart-container {
      height: 500px;
    }
  }
}

@media (max-width: 768px) {
  .dlct-heatmap-wrapper {
    .header {
      flex-direction: column;
      align-items: flex-start;

      .controls {
        width: 100%;
        flex-direction: column;
        align-items: stretch;

        .scale-control {
          flex-direction: column;
          align-items: stretch;

          .scale-label {
            margin-bottom: 8px;
          }

          .el-slider {
            width: 100% !important;
          }
        }
      }
    }

    .chart-container {
      height: 400px;
    }
  }
}
</style>