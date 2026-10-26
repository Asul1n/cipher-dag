<!-- frontend/src/components/linear/LinearResultPanel.vue -->
<template>
  <div class="linear-results-panel" :class="{ compact }">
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

      <!-- 固定路径线性特征摘要 -->
      <section
        v-if="data.data?.total_correlation !== undefined"
        class="fixed-path-summary"
      >
        <h3 class="section-title">
          线性特征摘要
          <el-tag size="small" type="warning" effect="plain" class="kind-tag">聚合</el-tag>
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
          title="该掩码组合下无线性特征"
          description="固定输入输出掩码下无任何传播轨迹。"
          type="warning"
          :closable="false"
          show-icon
          class="impossible-banner"
        />
        <el-alert
          v-if="sideNotFullyFixed"
          class="output-free-alert"
          :title="`未固定${freeSidesText}掩码`"
          :description="`${freeSidesText}未固定，下面的相关只是「已枚举轨迹的相关和」，不是真实的相关值。`"
          type="info"
          :closable="false"
          show-icon
        />
        <el-alert
          v-if="showsCancellation"
          class="cancellation-alert"
          type="info"
          :closable="false"
          show-icon
          title="多条轨迹正负相消，相关度必须带符号相加"
          :description="cancellationText"
        />
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="info-item">
              <span class="label">{{ correlationLabel }}</span>
              <span class="value">{{ data.data.correlation_power2 || data.data.total_correlation }}</span>
            </div>
          </el-col>
          <el-col v-if="absCorrelation" :span="8">
            <div class="info-item">
              <span class="label">相关度上界 Σ|c|:</span>
              <span class="value muted">{{ absCorrelation }}</span>
              <span class="approx">（旧口径，会高估）</span>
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
      </section>

      <!-- 线性特征信息 -->
      <section v-if="data.data?.solve_status === 'sat'" class="linear-info">
        <!-- 输入/输出掩码 -->
        <div class="masks-section">
          <el-row :gutter="16">
            <el-col :span="12">
              <div class="mask-card">
                <div class="mask-header">输入掩码</div>
                <div class="mask-content">
                  <div
                    v-for="(mask, idx) in inputMasks"
                    :key="`input-${idx}`"
                    class="mask-item"
                  >
                    <span class="mask-label">分支 {{ idx + 1 }}:</span>
                    <span class="mask-value">{{ formatHex(mask) }}</span>
                  </div>
                </div>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="mask-card">
                <div class="mask-header">输出掩码</div>
                <div class="mask-content">
                  <div
                    v-for="(mask, idx) in outputMasks"
                    :key="`output-${idx}`"
                    class="mask-item"
                  >
                    <span class="mask-label">分支 {{ idx + 1 }}:</span>
                    <span class="mask-value">{{ formatHex(mask) }}</span>
                  </div>
                </div>
              </div>
            </el-col>
          </el-row>
        </div>

        <!-- 总偏差 -->
        <div v-if="totalBias" class="bias-section">
          <div class="bias-card">
            <span class="bias-label">总偏差:</span>
            <span class="bias-value">{{ totalBias }}</span>
          </div>
        </div>

        <!-- 线性路径列表：与差分共用状态块渲染 -->
        <div class="solutions-section">
          <TrailSummary
            v-if="branchCount <= 8"
            :trails="trails"
            mode="linear"
            :execution-time="data.execution_time"
            :engine="data.data?.engine"
            :truncated="data.data?.truncated"
            :weights-ordered="weightsOrdered"
            :weight-threshold="data.data?.weight_threshold"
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
            :solutions="solutions"
            mode="linear"
            empty-text="未找到满足条件的线性路径"
            @compare="onCompare"
          />
          <el-table
            v-else
            :data="tableRows"
            size="small"
            :max-height="compact ? 300 : 500"
            border
          >
            <el-table-column prop="pathIndex" label="路径" width="70" />
            <el-table-column prop="round" label="轮数" width="70">
              <template #default="{ row }">
                R{{ row.round }}
              </template>
            </el-table-column>
            <el-table-column prop="branch" label="分支" width="70">
              <template #default="{ row }">
                B{{ row.branch }}
              </template>
            </el-table-column>
            <el-table-column prop="input" label="输入掩码" min-width="130">
              <template #default="{ row }">
                <code class="hex-value">{{ formatHex(row.input) }}</code>
              </template>
            </el-table-column>
            <el-table-column prop="output" label="输出掩码" min-width="130">
              <template #default="{ row }">
                <code class="hex-value">{{ formatHex(row.output) }}</code>
              </template>
            </el-table-column>
            <!-- 回退表（分支数 > 8）保留权重列，与差分回退表 ResultsTable 对齐 -->
            <el-table-column prop="weight" label="权重" width="90">
              <template #default="{ row }">
                <el-tag size="small" type="info">
                  {{ parseInt(row.weight, 16) }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </section>

      <!-- 未找到路径提示 -->
      <el-empty
        v-else
        description="未找到满足条件的线性路径"
        :image-size="60"
      />
    </template>

    <!-- 对比对话框 -->
    <el-dialog v-model="showCompare" title="路径对比" width="80%" append-to-body>
      <TrailCompare :trails="compareTrails" mode="linear" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AnalysisResult } from '@/stores/useResultsStore'
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'
import TrailList from '@/components/results/TrailList.vue'
import TrailSummary from '@/components/results/TrailSummary.vue'
import TrailCompare from '@/components/results/TrailCompare.vue'
import { buildTrails, type Trail } from '@/utils/trailModel'
import { extractVariables, flattenSolutions, formatHex } from '@/utils/diffResults'

interface Props {
  data: AnalysisResult | null
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  compact: false
})

/**
 * 是否"只有一端被固定"——此时统计值只是已枚举轨迹之和，不是真实相关。
 * 旧结果没有 input_fixed 字段 → 视为已固定，保持原样（不误报）。
 */
const sideNotFullyFixed = computed(() => {
  const d = props.data?.data
  if (!d) return false
  return d.input_fixed === false || d.output_fixed === false
})
/** 自由的是哪一端，用于提示文案 */
const freeSidesText = computed(() => {
  const d = props.data?.data
  if (!d) return ''
  const free: string[] = []
  if (d.input_fixed === false) free.push('输入')
  if (d.output_fixed === false) free.push('输出')
  return free.join('与')
})
/** 'optimal' 策略：该值是该输入下的最小权重，而非枚举出的轨迹集合 */
const isOptimal = computed(() => props.data?.data?.strategy === 'optimal')
/**
 * 轨迹是否按权重有序 —— 决定「最优权重」那张卡是否可信。
 * 以后端字段 weights_sorted 为准：固定输出（阻塞枚举）为 false，
 * 按权重升序的枚举与 optimal 策略为 true；旧结果没有该字段 → 视为有序，保持原样。
 */
const weightsOrdered = computed(() => props.data?.data?.weights_sorted !== false)
const correlationLabel = computed(() =>
  sideNotFullyFixed.value ? '已枚举轨迹的相关和:' : '总相关:'
)

/** Σ|c_trail|（旧口径，仅作上界）。旧结果没有该字段 → 不展示，保持原样 */
const absCorrelation = computed<string | null>(() => {
  const d = props.data?.data
  if (!d) return null
  if (d.abs_correlation_power2) return d.abs_correlation_power2
  if (d.abs_total_correlation != null) return String(d.abs_total_correlation)
  return null
})

/** |Σ|c|| / |Σc|：带符号和与绝对值和的差距（≥1）。无法比较时为 null */
const cancellationRatio = computed<number | null>(() => {
  const d = props.data?.data
  if (!d?.total_correlation) return null
  const ratio = Math.abs((d.abs_total_correlation ?? 0) / d.total_correlation)
  return Number.isFinite(ratio) && ratio > 1 ? ratio : null
})

/** 差距 ≥1.5 倍才提示——舍入级别的差不必打扰用户 */
const showsCancellation = computed(() => (cancellationRatio.value ?? 1) >= 1.5)

const cancellationText = computed(() => {
  const d = props.data?.data
  const ratio = cancellationRatio.value
  if (!d || ratio === null) return ''
  return (
    `按绝对值相加 Σ|c| = ${absCorrelation.value ?? '-'}，是带符号和`
    + `（${d.correlation_power2 || d.total_correlation}）的 ${ratio.toFixed(1)} 倍。`
    + '线性相关度有正有负，多条轨迹会相消，Σ|c| 只是上界，会高估真实相关度。'
  )
})

// 原始 solutions 与首条解（STP 反例赋值字典）
const solutions = computed<Array<Record<string, string>>>(() => props.data?.data?.solutions || [])
const firstSol = computed<Record<string, string> | null>(() => solutions.value[0] || null)

// 解析权重值（兼容 0x / 0hex / 0bin）
function parseWeightInt(value: string): number | null {
  if (value.startsWith('0hex')) return parseInt(value.slice(4), 16)
  if (value.startsWith('0bin')) return parseInt(value.slice(4), 2)
  if (value.startsWith('0x')) return parseInt(value, 16)
  const n = parseInt(value, 16)
  return Number.isNaN(n) ? null : n
}

// 输入掩码：后端字段优先，缺失则从 solution 第 1 轮推导
const inputMasks = computed<string[]>(() => {
  const fromBackend = props.data?.data?.input_masks
  if (fromBackend && fromBackend.length) return fromBackend
  const sol = firstSol.value
  if (!sol) return []
  const rounds = extractVariables(sol)
  const r1 = rounds[1]
  if (!r1) return []
  return Object.entries(r1.branches)
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .map(([, b]) => b.input)
    .filter(Boolean)
})

// 输出掩码：后端字段优先，缺失则从 solution 最后一轮推导
const outputMasks = computed<string[]>(() => {
  const fromBackend = props.data?.data?.output_masks
  if (fromBackend && fromBackend.length) return fromBackend
  const sol = firstSol.value
  if (!sol) return []
  const rounds = extractVariables(sol)
  const roundKeys = Object.keys(rounds).map(Number)
  if (!roundKeys.length) return []
  const last = Math.max(...roundKeys)
  if (!rounds[last]) return []
  return Object.entries(rounds[last].branches)
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .map(([, b]) => b.output)
    .filter(Boolean)
})

// 总偏差：后端字段优先，缺失则从 total_weight 推导 2^-w
const totalBias = computed<string | null>(() => {
  const fromBackend = props.data?.data?.total_bias
  if (fromBackend) return fromBackend
  const tw = firstSol.value?.total_weight
  if (!tw) return null
  const w = parseWeightInt(tw)
  return w === null ? null : `2^-${w}`
})

// 表格行：linear solution 变量命名与 diff 一致，直接复用 flattenSolutions
const tableRows = computed(() => flattenSolutions(solutions.value))

// 状态块渲染所需的 trail 视图模型（与差分共用）
const trails = computed(() => buildTrails(solutions.value))
/** 分支数从 solution 自身推断，不依赖 store */
const branchCount = computed(() => trails.value[0]?.branchValues.length ?? 0)

const showCompare = ref(false)
const compareTrails = ref<Trail[]>([])

function onCompare(selected: Trail[]) {
  compareTrails.value = selected
  showCompare.value = true
}

// Computed
const algorithmName = computed(() => {
  return props.data?.data?.algorithm || 'Unknown'
})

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
.kind-tag {
  margin-left: 6px;
  transform: scale(0.85);
}

.rf-badge { margin-bottom: 12px; }

.linear-results-panel {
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

  .subsection-title {
    font-size: 14px;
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

    .cancellation-alert {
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

        &.muted {
          color: var(--el-text-color-secondary);
          font-weight: 400;
        }
      }

      .approx {
        color: var(--el-text-color-secondary);
        font-size: 12px;
      }
    }
  }

  .linear-info {
    margin-top: 20px;
  }

  .masks-section {
    margin-bottom: 20px;

    .mask-card {
      background: var(--el-fill-color-light);
      border-radius: 4px;
      padding: 12px;
      height: 100%;

      .mask-header {
        font-weight: 600;
        font-size: 14px;
        margin-bottom: 12px;
        color: var(--el-color-primary);
      }

      .mask-content {
        .mask-item {
          display: flex;
          justify-content: space-between;
          align-items: center;
          padding: 8px 0;
          border-bottom: 1px solid var(--el-border-color-lighter);

          &:last-child {
            border-bottom: none;
          }

          .mask-label {
            color: var(--el-text-color-secondary);
            font-size: 13px;
          }

          .mask-value {
            font-family: 'JetBrains Mono', monospace;
            font-weight: 500;
            color: var(--el-color-primary);
          }
        }
      }
    }
  }

  .bias-section {
    margin-bottom: 20px;

    .bias-card {
      background: linear-gradient(135deg, var(--el-color-primary-light-9) 0%, var(--el-color-primary-light-8) 100%);
      border-radius: 4px;
      padding: 16px;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 12px;

      .bias-label {
        font-size: 16px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .bias-value {
        font-size: 20px;
        font-weight: 700;
        font-family: 'JetBrains Mono', monospace;
        color: var(--el-color-primary);
      }
    }
  }

  .solutions-section {
    margin-top: 20px;

    .truncated-alert {
      margin-bottom: 12px;
    }

    .hex-value {
      font-family: 'Courier New', monospace;
      background: var(--el-fill-color);
      padding: 2px 6px;
      border-radius: 3px;
      font-size: 13px;
    }
  }
}
</style>
