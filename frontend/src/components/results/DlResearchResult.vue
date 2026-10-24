<!-- frontend/src/components/results/DlResearchResult.vue -->
<template>
  <div class="dl-research-result">
    <!-- correlate -->
    <template v-if="kind === 'correlate'">
      <el-descriptions :column="3" border size="small">
        <el-descriptions-item label="口径">
          {{ r.mode === 'keyed' ? `keyed（${r.n} key）` : 'keyless' }}
        </el-descriptions-item>
        <el-descriptions-item label="相关度">
          <span class="mono">{{ fmt(mainCorr) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="|·|">
          <span class="mono">{{ power2Str }}</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="r.mode === 'keyed' && r.std !== undefined" label="σ">
          <span class="mono">{{ fmt(r.std) }}</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="r.mode === 'keyed' && r.se !== undefined" label="SE(均值)">
          <span class="mono">{{ fmt(r.se) }}</span>
        </el-descriptions-item>
        <el-descriptions-item v-if="r.theory" label="理论（矩阵法）">
          <span class="mono">{{ fmt(r.theory.correlation) }}</span>
        </el-descriptions-item>
      </el-descriptions>
    </template>

    <!-- three-cut -->
    <template v-else-if="kind === 'three-cut'">
      <el-alert type="info" :closable="false" class="ctotal">
        整段 keyless 真值 C = <span class="mono">{{ fmt(r.c_total_keyless) }}</span>
        <template v-if="r.power2">（{{ r.power2 }}）</template>
        <template v-if="r.keyed">
          ；keyed 均值 <span class="mono">{{ fmt(r.keyed.c_total_mean) }}</span>
          （{{ r.keyed.n }} key，σ {{ fmt(r.keyed.std) }}）
        </template>
      </el-alert>
      <el-table :data="r.rows" size="small" max-height="360">
        <el-table-column prop="delta" label="δ" width="110" class-name="mono" />
        <el-table-column prop="mu" label="μ" width="110" class-name="mono" />
        <el-table-column label="p" width="110">
          <template #default="{ row }"><span class="mono">{{ fmt(row.p) }}</span></template>
        </el-table-column>
        <el-table-column label="b" width="110">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.b < 0 }">{{ fmt(row.b) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="q" width="90">
          <template #default="{ row }"><span class="mono">{{ fmt(row.q) }}</span></template>
        </el-table-column>
        <el-table-column label="c = p·b·q²">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
          </template>
        </el-table-column>
      </el-table>
      <el-table v-if="r.keyed?.top_rows?.length" :data="r.keyed.top_rows" size="small" max-height="240">
        <el-table-column prop="delta" label="δ（keyed top）" width="130" class-name="mono" />
        <el-table-column prop="mu" label="μ" width="130" class-name="mono" />
        <el-table-column label="b 均值">
          <template #default="{ row }">
            <span class="mono">{{ fmt(row.b_mean) }} ±{{ fmt(row.b_std) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="c（keyed）">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.c_keyed < 0 }">{{ fmt(row.c_keyed) }}</span>
          </template>
        </el-table-column>
      </el-table>
    </template>

    <!-- mask-scan -->
    <template v-else>
      <el-tabs>
        <el-tab-pane label="两比特掩码">
          <el-table :data="r.pairs.slice(0, 50)" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }">
                <span class="mono">{{ prettyMask(row.mask) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="|C|">
              <template #default="{ row }"><span class="mono">{{ row.power2 ?? '-' }}</span></template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="单比特掩码">
          <el-table :data="r.singles" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }"><span class="mono">{{ prettyMask(row.mask) }}</span></template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane v-if="r.extras?.length" :label="`额外掩码（${r.extras.length}）`">
          <el-table :data="r.extras" size="small" max-height="360">
            <el-table-column label="掩码 (x/y)">
              <template #default="{ row }"><span class="mono">{{ prettyMask(row.mask) }}</span></template>
            </el-table-column>
            <el-table-column label="C">
              <template #default="{ row }">
                <span class="mono" :class="{ 'neg-corr': row.c < 0 }">{{ fmt(row.c) }}</span>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </template>

    <div class="elapsed">耗时 {{ (r.elapsed_sec ?? 0).toFixed(1) }} s</div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import {
  unpackHex,
  type CorrelateResult,
  type MaskScanResult,
  type ThreeCutResult,
} from '@/api/analyze/dlResearch'

const props = defineProps<{
  result: CorrelateResult | ThreeCutResult | MaskScanResult
  kind: 'correlate' | 'three-cut' | 'mask-scan'
}>()

/* eslint-disable @typescript-eslint/no-explicit-any --
   引擎 result 的字段因 mode 而异，组件内按 any 读取、模板里已按形态分派 */
const r = computed(() => props.result as any)

const mainCorr = computed(() => (r.value.mode === 'keyed' ? r.value.mean : r.value.corr))

const power2Str = computed(() => r.value.power2 ?? '-')

function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined) return '-'
  if (v !== 0 && Math.abs(v) < 1e-4) return v.toExponential(4)
  return Number(v.toFixed(6)).toString()
}

function prettyMask(hex8: string): string {
  const { x, y } = unpackHex(hex8)
  return `${x}/${y}`
}
</script>

<style scoped lang="scss">
.mono {
  font-family: var(--font-mono, monospace);
  font-variant-numeric: tabular-nums;
}

.neg-corr {
  color: #b42318;
  background: rgba(180, 35, 24, 0.06);
  border-radius: 4px;
  padding: 1px 5px;
}

.ctotal {
  margin-bottom: 12px;

  :deep(.el-alert__content) {
    font-variant-numeric: tabular-nums;
  }
}

// 期刊式表格：小号大写表头 + 行悬浮洗色 + 紧凑密度
:deep(.el-table) {
  --el-table-header-bg-color: #f6f5f1;
  --el-table-row-hover-bg-color: rgba(13, 148, 136, 0.05);

  .el-table__header th {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.8px;
    color: #52605d;
    background: #f6f5f1;
  }

  .el-table__row td .cell {
    font-variant-numeric: tabular-nums;
  }
}

.elapsed {
  margin-top: 10px;
  font-size: 12px;
  color: var(--text-muted, #94a3b8);
  font-variant-numeric: tabular-nums;
}
</style>
