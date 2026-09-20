<!-- frontend/src/components/differential/ResultsPanel.vue -->
<template>
  <div class="results-panel" :class="{ compact }">
    <el-empty
      v-if="!data"
      description="暂无分析结果"
      :image-size="compact ? 60 : 100"
    />

    <template v-else>
      <!-- 基础信息区 -->
      <section class="basic-info">
        <h3 class="section-title">分析基础信息</h3>
        <RoundFunctionBadge
          v-if="data.roundFunction"
          :context="data.roundFunction"
          class="rf-badge"
        />
        <el-row :gutter="16">
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">算法:</span>
              <span class="value">{{ algorithmName }}</span>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">状态:</span>
              <el-tag :type="statusType" size="small">
                {{ statusText }}
              </el-tag>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">耗时:</span>
              <span class="value">{{ data.execution_time != null ? data.execution_time.toFixed(2) : '-' }}s</span>
            </div>
          </el-col>
          <el-col :span="compact ? 12 : 6">
            <div class="info-item">
              <span class="label">引擎:</span>
              <el-tag type="info" size="small">
                {{ data.data?.engine || 'stp' }}
              </el-tag>
            </div>
          </el-col>
        </el-row>
      </section>

      <!-- 固定路径差分概率摘要 -->
      <section
        v-if="data.data?.total_probability !== undefined"
        class="fixed-path-summary"
      >
        <h3 class="section-title">差分概率摘要</h3>
        <el-alert
          v-if="data.data.is_impossible"
          title="该差分为不可能差分"
          description="固定输入输出差分下无任何传播轨迹。"
          type="warning"
          :closable="false"
          show-icon
          class="impossible-banner"
        />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">总概率 Pr[ΔX→ΔY]:</span>
              <span class="value">{{ data.data.total_probability }}</span>
              <span v-if="data.data.probability_power2" class="approx">
                ≈ {{ data.data.probability_power2 }}
              </span>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="info-item">
              <span class="label">轨迹数:</span>
              <span class="value">{{ data.data.trail_count }}</span>
            </div>
          </el-col>
        </el-row>
        <div class="viz-actions">
          <el-button
            type="primary"
            size="small"
            data-testid="mark-on-graph"
            :disabled="!hasVisualizableTrails"
            @click="onMarkOnGraph"
          >
            🧭 在图上标记
          </el-button>
        </div>
      </section>

      <!-- 差分路径表格 -->
      <section class="paths-table">
        <ResultsTable
          v-if="data.data?.solutions"
          :solutions="data.data.solutions"
          :compact="compact"
        />
        <el-empty v-else description="未找到差分路径" :image-size="60" />
      </section>

      <!-- 统计信息 -->
      <section v-if="!compact" class="statistics">
        <StatisticsChart
          v-if="data.data?.solutions"
          :solutions="data.data.solutions"
          :execution-time="data.execution_time"
          :engine="data.data?.engine"
        />
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import type { AnalysisResult } from '@/stores/useResultsStore'
import { usePathVizStore } from '@/stores/usePathVizStore'
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
import ResultsTable from './ResultsTable.vue'
import StatisticsChart from './StatisticsChart.vue'

interface Props {
  data: AnalysisResult | null
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  compact: false
})

const pathVizStore = usePathVizStore()
const router = useRouter()

// Computed
const algorithmName = computed(() => {
  return props.data?.data?.algorithm || 'Unknown'
})

const hasVisualizableTrails = computed(() =>
  Boolean(
    props.data?.data?.solutions?.length
    && props.data?.data?.io_map
    && props.data?.data?.round_num,
  )
)

function onMarkOnGraph() {
  const d = props.data?.data
  if (!d?.solutions || !d.io_map) return
  pathVizStore.open({
    solutions: d.solutions,
    io_map: d.io_map,
    round_num: d.round_num,
    total_probability: d.total_probability,
    probability_power2: d.probability_power2,
    trail_count: d.trail_count,
    is_impossible: d.is_impossible,
  })
  // 切到流程编辑器让用户看到图上的标记
  router.push('/editor')
}

const statusType = computed(() => {
  const status = props.data?.data?.solve_status
  if (status === 'sat') return 'success'
  if (status === 'unsat') return 'warning'
  if (status === 'timeout') return 'danger'
  return 'info'
})

const statusText = computed(() => {
  const status = props.data?.data?.solve_status
  if (status === 'sat') return 'SAT'
  if (status === 'unsat') return 'UNSAT'
  if (status === 'timeout') return 'TIMEOUT'
  return 'UNKNOWN'
})
</script>

<style scoped lang="scss">
.rf-badge { margin-bottom: 12px; }

.results-panel {
  padding: 16px;

  &.compact {
    padding: 12px;

    .section-title {
      font-size: 14px;
      margin-bottom: 8px;
    }

    .basic-info {
      margin-bottom: 12px;
    }

    .info-item {
      font-size: 13px;
    }
  }

  .section-title {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 12px;
    color: var(--el-text-color-primary);
  }

  .basic-info {
    margin-bottom: 20px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;

    .info-item {
      display: flex;
      align-items: center;
      gap: 8px;

      .label {
        color: var(--el-text-color-secondary);
        font-size: 13px;
      }

      .value {
        font-weight: 500;
      }
    }
  }

  .paths-table {
    margin-bottom: 20px;
  }

  .fixed-path-summary {
    margin-bottom: 20px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;

    .impossible-banner {
      margin-bottom: 12px;
    }

    .info-item {
      display: flex;
      align-items: center;
      gap: 8px;

      .label {
        color: var(--el-text-color-secondary);
        font-size: 13px;
      }

      .value {
        font-weight: 500;
      }

      .approx {
        color: var(--el-text-color-secondary);
        font-size: 12px;
      }
    }

    .viz-actions {
      margin-top: 12px;
    }
  }

  .statistics {
    margin-top: 20px;
  }
}
</style>