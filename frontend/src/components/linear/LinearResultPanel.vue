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
              <span class="value">{{ data.execution_time.toFixed(2) }}s</span>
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
                    v-for="(mask, idx) in data.data.input_masks"
                    :key="`input-${idx}`"
                    class="mask-item"
                  >
                    <span class="mask-label">分支 {{ idx }}:</span>
                    <span class="mask-value">{{ mask }}</span>
                  </div>
                </div>
              </div>
            </el-col>
            <el-col :span="12">
              <div class="mask-card">
                <div class="mask-header">输出掩码</div>
                <div class="mask-content">
                  <div
                    v-for="(mask, idx) in data.data.output_masks"
                    :key="`output-${idx}`"
                    class="mask-item"
                  >
                    <span class="mask-label">分支 {{ idx }}:</span>
                    <span class="mask-value">{{ mask }}</span>
                  </div>
                </div>
              </div>
            </el-col>
          </el-row>
        </div>

        <!-- 总偏差 -->
        <div v-if="data.data.total_bias" class="bias-section">
          <div class="bias-card">
            <span class="bias-label">总偏差:</span>
            <span class="bias-value">{{ data.data.total_bias }}</span>
          </div>
        </div>

        <!-- 轮次掩码传播 -->
        <div v-if="data.data.round_masks && data.data.round_masks.length > 0" class="round-masks-section">
          <h4 class="subsection-title">轮次掩码传播</h4>
          <div class="round-masks-container">
            <div
              v-for="(roundMask, roundIdx) in data.data.round_masks"
              :key="`round-${roundIdx}`"
              class="round-mask-card"
            >
              <div class="round-header">第 {{ roundIdx + 1 }} 轮</div>
              <div class="round-content">
                <div
                  v-for="(value, key) in roundMask"
                  :key="key"
                  class="round-mask-item"
                >
                  <span class="round-mask-label">{{ key }}:</span>
                  <span class="round-mask-value">{{ value }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 解决方案详情 -->
        <div v-if="data.data.solutions && data.data.solutions.length > 0" class="solutions-section">
          <h4 class="subsection-title">找到的线性路径 ({{ data.data.solutions.length }} 条)</h4>
          <el-collapse accordion>
            <el-collapse-item
              v-for="(solution, idx) in data.data.solutions"
              :key="idx"
              :title="`路径 ${idx + 1}`"
              :name="idx"
            >
              <div class="solution-content">
                <pre>{{ JSON.stringify(solution, null, 2) }}</pre>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>
      </section>

      <!-- 未找到路径提示 -->
      <el-empty
        v-else
        description="未找到满足条件的线性路径"
        :image-size="60"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AnalysisResult } from '@/stores/useResultsStore'
import RoundFunctionBadge from '@/components/roundfunc/RoundFunctionBadge.vue'

interface Props {
  data: AnalysisResult | null
  compact?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  compact: false
})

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

  .round-masks-section {
    margin-bottom: 20px;

    .round-masks-container {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
      gap: 12px;

      .round-mask-card {
        background: var(--el-fill-color-light);
        border-radius: 4px;
        padding: 12px;
        border: 1px solid var(--el-border-color-lighter);

        .round-header {
          font-weight: 600;
          font-size: 13px;
          margin-bottom: 8px;
          color: var(--el-text-color-primary);
          padding-bottom: 8px;
          border-bottom: 1px solid var(--el-border-color-lighter);
        }

        .round-content {
          .round-mask-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 4px 0;
            font-size: 12px;

            .round-mask-label {
              color: var(--el-text-color-secondary);
            }

            .round-mask-value {
              font-family: 'JetBrains Mono', monospace;
              font-weight: 500;
            }
          }
        }
      }
    }
  }

  .solutions-section {
    margin-top: 20px;

    .solution-content {
      background: var(--el-fill-color-dark);
      padding: 12px;
      border-radius: 4px;
      overflow-x: auto;

      pre {
        margin: 0;
        font-size: 12px;
        font-family: 'JetBrains Mono', monospace;
        color: var(--el-text-color-primary);
      }
    }
  }
}
</style>