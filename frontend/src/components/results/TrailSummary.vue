<!-- frontend/src/components/results/TrailSummary.vue -->
<template>
  <div class="trail-summary">
    <el-row :gutter="16" class="stats-cards">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ trails.length }}</div>
          <div class="stat-label">路径总数</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ optimalWeight }}</div>
          <div class="stat-label">
            {{ weightLabel }}
            <el-tag size="small" type="info" effect="plain" class="kind-tag">单条</el-tag>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ thirdValue }}</div>
          <div class="stat-label">
            {{ thirdLabel }}
            <el-tag size="small" type="info" effect="plain" class="kind-tag">单条</el-tag>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-value">{{ aggregateValue }}</div>
          <div class="stat-label">
            {{ aggregateLabel }}
            <el-tag size="small" type="warning" effect="plain" class="kind-tag">聚合</el-tag>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 「单条」与「聚合」是两个不同的量，这里写明后者的口径 -->
    <div class="aggregate-note">
      <strong>聚合</strong> = 当前返回的 {{ trails.length }} 条 trail 的概率之和
      <template v-if="truncated || !weightsOrdered">
        —— <em>有截断/阈值，故它只是本结果集的部分和，不是完整的 Pr[ΔX→ΔY]</em>
      </template>
      <template v-else-if="weightThreshold > 0">
        —— <em>已按概率阈值 2^-{{ weightThreshold }} 剪枝，聚合值只是阈值内轨迹之和</em>
      </template>
    </div>

    <div v-if="weightsNotOrdered" class="sample-warning">
      返回的轨迹<strong>未按权重排序</strong>（枚举返回的是任意满足解），
      上面的「样本最小权重」只是这 {{ trails.length }} 条里最小的，
      <strong>不是这条路径的最优权重</strong>。想求最优请把「搜索策略」设为「只求最优」。
    </div>

    <el-card shadow="never" class="chart-card">
      <template #header>
        <span>权重分布</span>
        <span class="sample-note">（基于已返回的 {{ trails.length }} 条）</span>
      </template>
      <div ref="chartContainer" class="chart-container" style="height: 260px"></div>
      <!-- 截断时分布只是样本：不标注会让人误以为"高权重档更少" -->
      <div v-if="truncated" class="sample-warning">
        已达返回上限，以上分布仅为<strong>已返回路径的样本</strong>，不代表阈值内的真实分布。
        提高「返回上限」后可看到更完整的分布。
      </div>
    </el-card>

    <div class="engine-info">
      <el-tag type="info" size="small">引擎: {{ engine || 'stp' }}</el-tag>
      <el-tag type="info" size="small">
        执行时间: {{ executionTime != null ? executionTime.toFixed(2) : '-' }}s
      </el-tag>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import type { Trail } from '@/utils/trailModel'

const props = withDefaults(
  defineProps<{
    trails: Trail[]
    mode?: 'diff' | 'linear'
    executionTime?: number
    engine?: string
    /** 后端标记：枚举因撞上返回上限而提前停止 → 分布只是样本 */
    truncated?: boolean
    /** 概率阈值 2^-N；>0 时聚合值只是阈值内轨迹之和 */
    weightThreshold?: number
    /**
     * 返回的轨迹是否按权重有序。为 false 时「最优权重」只是**样本里最小的那条**，
     * 不能称作最优（固定路径的枚举不排序：STP 返回任意满足解）。
     * 默认 true（所有路径按权重升序枚举、或 optimal 单条即最优）。
     */
    weightsOrdered?: boolean
  }>(),
  { mode: 'diff', executionTime: undefined, engine: 'stp', truncated: false, weightsOrdered: true, weightThreshold: 0 },
)

const optimalWeight = computed(() =>
  props.trails.length ? Math.min(...props.trails.map(t => t.weight)) : 0,
)

/** 差分看概率 2^-w；线性看相关 2^-w（同一数值，语义不同） */
const thirdLabel = computed(() => {
  if (!props.weightsOrdered) return '样本最大概率'
  return props.mode === 'linear' ? '总相关' : '最大概率'
})
/** 轨迹未按权重排序时，min(weight) 只是样本里最小的，不能叫「最优」 */
const weightLabel = computed(() =>
  props.weightsOrdered ? '最优单条权重' : '样本最小单条权重')
const weightsNotOrdered = computed(() => !props.weightsOrdered)

/**
 * 聚合量 = 当前返回轨迹的概率（相关）之和，即 Σ 2^-w。
 * 与上面两张「单条」卡不同口径：单条是一个特性的概率，聚合是多条之和。
 * 注意：被阈值/条数上限截断时它只是部分和，不能当作完整的 Pr[ΔX→ΔY]。
 */
const aggregateValue = computed(() => {
  const total = props.trails.reduce((acc, t) => acc + 2 ** -t.weight, 0)
  if (total <= 0) return '0'
  return `2^-${(-Math.log2(total)).toFixed(2)}`
})
const aggregateLabel = computed(() =>
  props.mode === 'linear' ? '本结果集聚合相关' : '本结果集聚合概率')
const thirdValue = computed(() =>
  props.trails.length ? `2^-${optimalWeight.value}` : '-',
)

const chartContainer = ref<HTMLElement>()
let chart: echarts.ECharts | null = null

const weightDistribution = computed(() => {
  const dist: Record<number, number> = {}
  for (const t of props.trails) dist[t.weight] = (dist[t.weight] || 0) + 1
  const weights = Object.keys(dist).map(Number).sort((a, b) => a - b)
  return { weights, counts: weights.map(w => dist[w]) }
})

function initChart() {
  if (!chartContainer.value) return
  chart?.dispose()
  chart = echarts.init(chartContainer.value)
  chart.setOption({
    tooltip: { trigger: 'axis', formatter: '权重: {b}<br/>数量: {c}' },
    xAxis: { type: 'category', name: '权重', data: weightDistribution.value.weights.map(String) },
    yAxis: { type: 'value', name: '路径数量' },
    series: [{ type: 'bar', data: weightDistribution.value.counts, itemStyle: { color: '#409EFF' } }],
  })
}

const handleResize = () => chart?.resize()

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})
onBeforeUnmount(() => {
  chart?.dispose()
  chart = null
  window.removeEventListener('resize', handleResize)
})
watch(weightDistribution, () => initChart(), { deep: true })
</script>

<style scoped lang="scss">
.trail-summary {
  .stats-cards {
    margin-bottom: 12px;
  }

  .stat-card {
    text-align: center;

    .stat-value {
      font-size: 22px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    .stat-label {
      font-size: 12px;
      color: var(--el-text-color-secondary);
      margin-top: 4px;
    }
  }

  .chart-card {
    margin-bottom: 12px;
  }

  .kind-tag {
    margin-left: 4px;
    transform: scale(0.85);
  }

  .aggregate-note {
    margin: -4px 0 12px;
    font-size: 12px;
    line-height: 1.7;
    color: var(--el-text-color-secondary);

    em {
      font-style: normal;
      color: var(--el-color-warning-dark-2);
    }
  }

  .sample-note {
    font-size: 12px;
    font-weight: 400;
    color: var(--el-text-color-secondary);
    margin-left: 6px;
  }

  .sample-warning {
    margin-top: 8px;
    padding: 6px 10px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--el-color-warning-dark-2);
    background: var(--el-color-warning-light-9);
    border: 1px solid var(--el-color-warning-light-5);
    border-radius: 4px;
  }

  .engine-info {
    display: flex;
    gap: 8px;
  }
}
</style>
