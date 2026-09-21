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
        <h3 class="section-title">
          差分概率摘要
          <el-tag
            v-if="isOptimal"
            class="strategy-tag"
            type="success"
            size="small"
            effect="plain"
          >
            最优
          </el-tag>
        </h3>
        <el-alert
          v-if="data.data.is_impossible"
          title="该差分为不可能差分"
          description="固定输入输出差分下无任何传播轨迹。"
          type="warning"
          :closable="false"
          show-icon
          class="impossible-banner"
        />
        <el-alert
          v-if="outputNotFixed"
          class="output-free-alert"
          title="未固定输出差分"
          description="输出未固定，下面的概率只是「已枚举轨迹的概率和」，不是真实的 Pr[ΔX→ΔY]。"
          type="info"
          :closable="false"
          show-icon
        />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">{{ probabilityLabel }}</span>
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
              <span v-if="isOptimal" class="approx">（最小权重）</span>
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

      <!-- 路径列表：分支数 ≤ 8 用状态块，超过回退表格 -->
      <section class="paths-table">
        <template v-if="data.data?.solutions">
          <TrailSummary
            v-if="branchCount <= 8"
            :trails="trails"
            mode="diff"
            :execution-time="data.execution_time"
            :engine="data.data?.engine"
            :truncated="data.data?.truncated"
            :weights-ordered="weightsOrdered"
          />
          <el-alert
            v-if="data.data?.truncated"
            class="truncated-alert"
            title="已达返回上限"
            type="warning"
            :closable="false"
            show-icon
          >
            已返回 {{ data.data?.returned }} 条路径，可能还有更多。回到「自动分析」提高「返回上限」后重新搜索即可枚举更多。
          </el-alert>
          <TrailList
            v-if="branchCount <= 8"
            :solutions="data.data.solutions"
            mode="diff"
            @compare="onCompare"
          />
          <ResultsTable v-else :solutions="data.data.solutions" :compact="compact" />
        </template>
        <el-empty v-else description="未找到差分路径" :image-size="60" />
      </section>

      <!-- 对比对话框 -->
      <el-dialog v-model="showCompare" title="路径对比" width="80%" append-to-body>
        <TrailCompare :trails="compareTrails" mode="diff" />
      </el-dialog>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import type { AnalysisResult } from '@/stores/useResultsStore'
import { usePathVizStore } from '@/stores/usePathVizStore'
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
import ResultsTable from './ResultsTable.vue'
import TrailList from '@/components/results/TrailList.vue'
import TrailSummary from '@/components/results/TrailSummary.vue'
import TrailCompare from '@/components/results/TrailCompare.vue'
import { buildTrails, type Trail } from '@/utils/trailModel'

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

const trails = computed(() => buildTrails(props.data?.data?.solutions ?? []))
/** 分支数从 solution 自身推断，不依赖 store */
const branchCount = computed(() => trails.value[0]?.branchValues.length ?? 0)

const showCompare = ref(false)
const compareTrails = ref<Trail[]>([])

/** 后端未固定输出差分时的标记（旧结果没有该字段 → 视为已固定，保持原样） */
const outputNotFixed = computed(() => props.data?.data?.output_fixed === false)
/** 'optimal' 策略：该值是该输入下的最小权重，而非枚举出的轨迹集合 */
const isOptimal = computed(() => props.data?.data?.strategy === 'optimal')
const probabilityLabel = computed(() =>
  outputNotFixed.value ? '已枚举轨迹的概率和:' : '总概率 Pr[ΔX→ΔY]:'
)
/**
 * 轨迹是否按权重有序 —— 决定「最优权重」那张卡是否可信。
 * - optimal：单条即最优 → 可信
 * - 固定路径枚举（strategy='enumerate'）：STP 返回任意满足解，不排序 → 不可信
 * - 自动搜索的 all_sat：按权重升序枚举 → 可信
 */
const weightsOrdered = computed(() => {
  const d = props.data?.data
  if (!d) return true
  if (d.strategy === 'optimal') return true
  if (d.strategy === 'enumerate') return false
  if (d.search_mode === 'all_sat') return true
  return true
})

function onCompare(selected: Trail[]) {
  compareTrails.value = selected
  showCompare.value = true
}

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

  .truncated-alert {
    margin-bottom: 12px;
  }

  .fixed-path-summary {
    margin-bottom: 20px;
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;

    .impossible-banner {
      margin-bottom: 12px;
    }

    .output-free-alert {
      margin-bottom: 12px;
    }

    .strategy-tag {
      margin-left: 8px;
      vertical-align: middle;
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
}
</style>