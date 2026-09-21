<!-- frontend/src/components/results/DlDecompResult.vue -->
<!--
  差分线性分解结果的纯展示组件。
  被两处共用：分析模式页（DlDecompositionPanel）与结果历史的详情弹窗。
  无 props 之外的依赖（不碰 store、不发请求），便于在历史里复用与单测。
-->
<template>
  <div class="dl-decomp-result">
    <el-row :gutter="16" class="compare-row">
      <el-col :span="12">
        <div class="metric-card">
          <div class="metric-label">理论 C（论文矩阵法）</div>
          <div class="metric-value">{{ result.theory.correlation.toFixed(10) }}</div>
          <div class="metric-power">{{ result.theory.power2 || '—' }}</div>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="metric-card">
          <div class="metric-label">真值 C（穷举 2³²）</div>
          <div class="metric-value">{{ result.truth.correlation.toFixed(10) }}</div>
          <div class="metric-power">{{ result.truth.power2 || '—' }}</div>
        </div>
      </el-col>
    </el-row>

    <div class="gap-line">
      <template v-if="result.gap_power2 !== null">
        真值 / 理论 = <strong>2^{{ result.gap_power2.toFixed(4) }}</strong>
        （理论{{ result.gap_power2 > 0 ? '低估' : '高估' }}）
      </template>
      <template v-else>无法比较（有一侧相关度为 0）</template>
    </div>

    <h4 class="subsection-title">δ 族分解（切点 k={{ result.split_round }}）</h4>
    <!-- el-table 的列在挂载时注册、行会晚一拍渲染；测试在断言前 await nextTick() -->
    <el-table :data="familyRows" size="small" border>
      <el-table-column label="δ (x / y)" min-width="130">
        <template #default="{ row }">{{ row.delta.x }} / {{ row.delta.y }}</template>
      </el-table-column>
      <el-table-column label="Pr[δ]" min-width="120">
        <template #default="{ row }">{{ row.pr.toExponential(3) }}</template>
      </el-table-column>
      <el-table-column label="C_δ" min-width="120">
        <template #default="{ row }">
          {{ row.c_delta === null ? '—' : row.c_delta.toFixed(6) }}
        </template>
      </el-table-column>
      <el-table-column label="对总相关的贡献" min-width="150">
        <template #default="{ row }">
          <span :class="{ negative: row.contribution < 0 }">
            {{ row.contribution.toExponential(3) }}
          </span>
        </template>
      </el-table-column>
    </el-table>
    <div class="tail-note">
      长尾（未单独列出的 δ 合计）：{{ result.families.tail.contribution.toExponential(3) }}
      ｜ 共 {{ result.families.tail.cnt.toLocaleString() }} 个状态
      <br />
      候选 δ 来源：{{ result.families.candidate_source }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { DlDecompResult } from '@/api/analyze/dlDecomp'

const props = defineProps<{ result: DlDecompResult }>()

const familyRows = computed(() => props.result.families.rows)
</script>

<style scoped lang="scss">
.compare-row {
  margin-bottom: 12px;
}

.metric-card {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 12px;
  text-align: center;

  .metric-label {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }

  .metric-value {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    font-size: 18px;
    font-weight: 600;
    margin: 6px 0;
  }

  .metric-power {
    font-size: 12px;
    color: var(--el-color-warning-dark-2);
    font-weight: 600;
  }
}

.gap-line {
  margin-bottom: 14px;
  font-size: 13px;
}

.subsection-title {
  font-size: 14px;
  font-weight: 600;
  margin: 12px 0 8px;
}

.tail-note {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--el-text-color-secondary);
}

.negative {
  color: var(--el-color-danger);
}
</style>
