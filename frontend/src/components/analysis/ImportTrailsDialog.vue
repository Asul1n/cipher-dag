<!-- frontend/src/components/analysis/ImportTrailsDialog.vue
     从「分析结果历史」导入 trail 边界值：
     - 差分结果 → δ（第 cut 轮的输出差分，x/y 两字打包）
     - 线性结果 → μ（进入最后 r2 轮的掩码 = 第 R−r2 轮边界）
     同时回传 trail 的初始端（差分 Δ_in / 线性 λ_out），供流水线自动带参。
-->
<template>
  <el-dialog
    :model-value="modelValue"
    :title="domain === 'differential' ? '从结果历史导入 δ（差分 trail 边界差分）' : '从结果历史导入 μ（线性 trail 边界掩码）'"
    width="720px"
    append-to-body
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="entries.length === 0" class="empty">
      结果历史里没有{{ domain === 'differential' ? '差分' : '线性' }}分析结果——先在「路径搜索」里跑一次。
    </div>
    <template v-else>
      <div class="row">
        <span class="lbl">来源结果</span>
        <el-select v-model="entryId" style="width: 360px" size="small">
          <el-option v-for="e in entries" :key="e.id" :value="e.id"
            :label="`${e.time} · ${e.algorithm} · ${e.rounds}轮 · ${e.trailCount}条轨迹`" />
        </el-select>
        <span class="lbl cut-lbl">{{ domain === 'differential' ? '切点 r₁' : '末段 r₂' }}</span>
        <el-select v-model="cut" style="width: 90px" size="small">
          <el-option v-for="c in cutChoices" :key="c" :value="c" :label="String(c)" />
        </el-select>
      </div>
      <div class="hint">
        默认取整段（{{ domain === 'differential' ? 'r₁=轮数：δ 取 trail 末轮输出差分' : 'r₂=轮数：μ 取 trail 输入掩码' }}）；
        调小切点则在对应轮边界取值。
      </div>

      <el-table :data="trailRows" size="small" max-height="320"
        @selection-change="(rows: typeof trailRows) => (picked = rows)">
        <el-table-column type="selection" width="40" />
        <el-table-column prop="index" label="#" width="46" />
        <el-table-column label="权重" width="80">
          <template #default="{ row }"><span class="mono">{{ row.weight }}</span></template>
        </el-table-column>
        <el-table-column :label="domain === 'differential' ? '边界差分 δ (x/y)' : '边界掩码 μ (x/y)'">
          <template #default="{ row }">
            <span class="mono">{{ row.x }}/{{ row.y }}</span>
          </template>
        </el-table-column>
        <el-table-column label="打包" width="110">
          <template #default="{ row }"><span class="mono">{{ row.packed }}</span></template>
        </el-table-column>
      </el-table>
      <div class="note mono">
        已选 {{ picked.length }} 条 → 去重后 {{ deduped.length }} 个候选；
        {{ domain === 'differential' ? 'Δ_in 将取所选 trail 的初始差分' : 'λ_out 将取所选 trail 的输出掩码' }}
      </div>
    </template>

    <template #footer>
      <el-button size="small" @click="emit('update:modelValue', false)">取消</el-button>
      <el-button size="small" type="primary" :disabled="deduped.length === 0"
        data-testid="import-confirm" @click="confirm">
        导入 {{ deduped.length }} 个候选
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { buildTrails } from '@/utils/trailModel'
import { packHex } from '@/api/analyze/dlResearch'
import { useResultsStore, type ResultsHistory } from '@/stores/useResultsStore'

const props = defineProps<{
  modelValue: boolean
  domain: 'differential' | 'linear'
  /** 打开时的默认切点 */
  defaultCut?: number
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'confirm', payload: {
    values: string[]                       // 去重后的打包候选（hex8）
    weightOf: Record<string, number>       // 候选 → 最小 trail 权重
    meta: { x: string; y: string } | null  // 差分→Δ_in；线性→λ_out（所选 trail 一致时）
    cut: number
  }): void
}>()

const store = useResultsStore()
const entryId = ref<string>('')
const cut = ref(1)
const picked = ref<TrailRow[]>([])

interface EntryMeta { id: string; time: string; algorithm: string; rounds: number; trailCount: number; item: ResultsHistory }
interface TrailRow { index: number; weight: number; x: string; y: string; packed: string }

const entries = computed<EntryMeta[]>(() =>
  store.historyResults
    .filter(r => r.data?.domain === props.domain && (r.data?.data?.solutions?.length ?? 0) > 0)
    .map(r => ({
      id: r.id,
      time: new Date(r.timestamp).toLocaleString('zh-CN', { hour12: false }),
      algorithm: r.algorithm,
      rounds: r.rounds,
      trailCount: r.data?.data?.solutions?.length ?? 0,
      item: r,
    })))

const entry = computed(() => entries.value.find(e => e.id === entryId.value) ?? null)

/** trail 列表（buildTrails 的分支序列 → cut 边界的 x/y 字） */
const trails = computed(() => {
  const sols = entry.value?.item.data?.data?.solutions
  if (!sols?.length) return []
  return buildTrails(sols)
})

const R = computed(() => (trails.value[0]?.branchValues[0]?.length ?? 1) - 1)

const cutChoices = computed(() => {
  // 差分：r₁ ∈ 1..R；线性：r₂ ∈ 1..R（R−r₂=0 即 trail 输入掩码）
  return Array.from({ length: R.value }, (_, i) => i + 1)
})

const trailRows = computed<TrailRow[]>(() => {
  const t = trails.value
  if (!t.length) return []
  const r = props.domain === 'differential' ? cut.value : R.value - cut.value
  return t.map(tr => {
    const x = word(tr.branchValues[0]?.[r])
    const y = word(tr.branchValues[1]?.[r])
    return { index: tr.index, weight: tr.weight, x, y, packed: packHex(x, y) }
  })
})

const deduped = computed(() => {
  const best = new Map<string, number>()
  for (const row of picked.value) {
    best.set(row.packed, Math.min(best.get(row.packed) ?? Infinity, row.weight))
  }
  return [...best.entries()].map(([packed, weight]) => ({ packed, weight }))
})

function word(v: string | undefined): string {
  const n = v && v !== 'N/A' ? parseInt(v, 16) : NaN
  return Number.isNaN(n) ? '0000' : n.toString(16).padStart(4, '0')
}

/** 所选 trail 的初始端（差分 input_r1 / 线性 output_rR）——不一致时返回 null 由调用方保留现值 */
const meta = computed<{ x: string; y: string } | null>(() => {
  if (!picked.value.length || !trails.value.length) return null
  const idx = new Set(picked.value.map(p => p.index))
  const chosen = trails.value.filter(t => idx.has(t.index))
  if (!chosen.length) return null
  const r = props.domain === 'differential' ? 0 : R.value
  const first = `${word(chosen[0]?.branchValues[0]?.[r])}/${word(chosen[0]?.branchValues[1]?.[r])}`
  const same = chosen.every(t =>
    `${word(t.branchValues[0]?.[r])}/${word(t.branchValues[1]?.[r])}` === first)
  if (!same) return null
  const [x = '0000', y = '0000'] = first.split('/')
  return { x, y }
})

watch(() => props.modelValue, open => {
  if (!open) return
  if (!entryId.value && entries.value.length) entryId.value = entries.value[0]!.id
  // 默认切点 = 整段（差分 r₁=R：δ 取 trail 末轮输出；线性 r₂=R：μ 取 trail 输入掩码）。
  // 显式传入且在范围内的 defaultCut 才生效。
  const want = (props.defaultCut && props.defaultCut >= 1 && props.defaultCut <= R.value)
    ? props.defaultCut
    : R.value
  cut.value = want
  picked.value = trailRows.value.slice(0, 64) // 默认勾选前 64 条（引擎候选同上限量级）
}, { immediate: true })

watch(trailRows, rows => { picked.value = rows.slice(0, 64) })

function confirm() {
  const weightOf: Record<string, number> = {}
  for (const { packed, weight } of deduped.value) weightOf[packed] = weight
  emit('confirm', {
    values: deduped.value.map(d => d.packed),
    weightOf,
    meta: meta.value,
    cut: cut.value,
  })
  emit('update:modelValue', false)
}
</script>

<style scoped lang="scss">
.row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;

  .lbl {
    font-size: 12.5px;
    color: var(--text-secondary);
    white-space: nowrap;
  }

  .cut-lbl {
    margin-left: auto;
  }
}

.mono {
  font-family: var(--font-mono, monospace);
  font-variant-numeric: tabular-nums;
}

.note {
  margin-top: 8px;
  font-size: 11.5px;
  color: var(--text-muted);
}

.hint {
  margin: -4px 0 8px;
  font-size: 11.5px;
  color: var(--text-muted);
}

.empty {
  padding: 24px 0;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
}
</style>
