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
    width="900px"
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
      </div>
      <div class="hint">
        {{ domain === 'differential'
          ? 'δ 取每条 trail 的末轮输出差分，轮数即来源结果的轮数（无切点概念）'
          : 'μ 取每条 trail 的输入掩码，末段 r₂ 即来源结果的轮数' }}
      </div>

      <el-table :data="trailRows" size="small" max-height="320"
        @selection-change="(rows: typeof trailRows) => (picked = rows)">
        <el-table-column type="selection" width="40" />
        <el-table-column prop="index" label="#" width="46" />
        <el-table-column label="权重" width="80">
          <template #default="{ row }"><span class="mono">{{ row.weight }}</span></template>
        </el-table-column>
        <el-table-column :label="domain === 'differential' ? '初始差分 Δ_in (x/y)' : '输出掩码 λ_out (x/y)'">
          <template #default="{ row }">
            <span class="mono" :class="{ 'na': !row.src }">{{ row.src ? `${row.src.x}/${row.src.y}` : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column :label="domain === 'differential' ? '边界差分 δ (x/y)' : '边界掩码 μ (x/y)'">
          <template #default="{ row }">
            <span class="mono">{{ row.x }}/{{ row.y }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="domain === 'linear'" label="带符号 c" width="120">
          <template #default="{ row }">
            <span v-if="row.corr !== null" class="mono" :class="{ 'neg-corr': row.corr < 0 }">
              {{ fmtNum(row.corr) }}
            </span>
            <span v-else class="mono na">无 coeff</span>
          </template>
        </el-table-column>
        <el-table-column label="打包" width="110">
          <template #default="{ row }"><span class="mono">{{ row.packed }}</span></template>
        </el-table-column>
      </el-table>

      <div class="note mono">
        已选 {{ picked.length }} 条 trail；按（来源端 | 边界）聚类为 {{ deduped.length }} 个候选。
        {{ domain === 'differential'
          ? '差分 p = Σ2^-w（概率相加）'
          : '线性 q = Σc（带符号线性 hull）；无 coeff 的 trail 用 2^-w 幅值回退并标记无符号' }}
      </div>
      <el-table :data="deduped" size="small" max-height="220" class="cluster-table">
        <el-table-column label="来源端" width="110">
          <template #default="{ row }">
            <span class="mono">{{ row.src ? `${row.src.x}/${row.src.y}` : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="边界" width="110">
          <template #default="{ row }"><span class="mono">{{ row.x }}/{{ row.y }}</span></template>
        </el-table-column>
        <el-table-column label="trail 数" width="70">
          <template #default="{ row }"><span class="mono">{{ row.count }}</span></template>
        </el-table-column>
        <el-table-column label="聚合值">
          <template #default="{ row }">
            <template v-if="domain === 'differential'">
              <span class="mono">{{ pow2signed(row.p) }}</span>
            </template>
            <template v-else>
              <span class="mono" :class="{ 'neg-corr': row.q < 0 }">{{ pow2signed(row.q) }}</span>
              <span class="mono pow">Σ|q| {{ pow2signed(row.qAbs) }}</span>
              <el-tag v-if="!row.signed" size="small" type="warning" effect="plain">无符号</el-tag>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="权重" width="100">
          <template #default="{ row }"><span class="mono">2^-{{ row.weight.toFixed(2) }}</span></template>
        </el-table-column>
      </el-table>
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
import { trailSignedCorrelation } from '@/utils/linearCorrelation'
import { packHex } from '@/api/analyze/dlResearch'
import { useResultsStore, type ResultsHistory } from '@/stores/useResultsStore'

const props = defineProps<{
  modelValue: boolean
  domain: 'differential' | 'linear'
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'confirm', payload: {
    values: string[]                       // 去重后的打包候选唯一列表（hex8）
    candidates: {                          // 按（来源端 | 边界）聚类后的候选
      packed: string
      weight: number                       // -log2(聚类后的 p 或 Σ|c|)
      src: { x: string; y: string } | null // 差分→来源 Δ_in；线性→来源 λ_out
      count: number                        // 合并的 trail 数
      p?: number                           // 差分：Σ2^-w
      q?: number                           // 线性：Σc（带符号）
      qAbs?: number                        // 线性：Σ|c|
      signed?: boolean                     // 线性：所有 trail 是否都有 coeff 符号信息
    }[]
    meta: { x: string; y: string } | null  // 所选 trail 初始端一致时的公共值（供表单自动带参）
    rounds: number                         // 来源结果的整段轮数 R（δ/μ 的边界由它唯一决定，无切点概念）
  }): void
}>()

const store = useResultsStore()
const entryId = ref<string>('')
const picked = ref<TrailRow[]>([])

interface EntryMeta { id: string; time: string; algorithm: string; rounds: number; trailCount: number; item: ResultsHistory }
interface TrailRow {
  index: number; weight: number; x: string; y: string; packed: string
  src: { x: string; y: string } | null
  corr: number | null   // 线性 trail 的带符号相关度；差分不用
}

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

/** trail 列表（buildTrails 的分支序列 → 边界的 x/y 字） */
const trails = computed(() => {
  const sols = entry.value?.item.data?.data?.solutions
  if (!sols?.length) return []
  return buildTrails(sols)
})

const R = computed(() => (trails.value[0]?.branchValues[0]?.length ?? 1) - 1)

const trailRows = computed<TrailRow[]>(() => {
  const t = trails.value
  if (!t.length) return []
  const sols = (entry.value?.item.data?.data?.solutions ?? []) as Array<Record<string, string>>
  // 边界由轮数唯一决定：差分 δ = trail 末轮输出（第 R 列），线性 μ = trail 输入掩码（第 0 列）；
  // 溯源端：差分 = 初始差分（第 0 列），线性 = 输出掩码（第 R 列）——逐 trail 各自携带
  const r = props.domain === 'differential' ? R.value : 0
  const sr = props.domain === 'differential' ? 0 : R.value
  return t.map(tr => {
    const x = word(tr.branchValues[0]?.[r])
    const y = word(tr.branchValues[1]?.[r])
    const rawX = tr.branchValues[0]?.[sr]
    const rawY = tr.branchValues[1]?.[sr]
    const src = rawX && rawY && rawX !== 'N/A' && rawY !== 'N/A'
      ? { x: word(rawX), y: word(rawY) }
      : null
    const corr = props.domain === 'linear'
      ? trailSignedCorrelation(sols[tr.index - 1] ?? {})
      : null
    return { index: tr.index, weight: tr.weight, x, y, packed: packHex(x, y), src, corr }
  })
})

const srcK = (s: { x: string; y: string } | null) => (s ? `${s.x}/${s.y}` : '—')

interface ClusterCandidate {
  packed: string; x: string; y: string
  src: { x: string; y: string } | null
  weight: number; count: number
  p?: number; q?: number; qAbs?: number; signed?: boolean
}

/** 按（来源端 | 边界值）聚类：
 *  差分 p = Σ2^-w（概率相加）；线性 q = Σc（带符号，线性 hull），并记录 Σ|c|。
 *  没有 coeff 三元组的线性 trail 用 2^-w 幅值回退，整组标记 signed=false。 */
const deduped = computed<ClusterCandidate[]>(() => {
  type Acc = {
    packed: string; x: string; y: string
    src: { x: string; y: string } | null
    count: number; prob: number; q: number; qAbs: number
    anyUnsigned: boolean
  }
  const groups = new Map<string, Acc>()
  for (const row of picked.value) {
    const k = `${srcK(row.src)}|${row.packed}`
    let a = groups.get(k)
    if (!a) {
      a = { packed: row.packed, x: row.x, y: row.y, src: row.src,
            count: 0, prob: 0, q: 0, qAbs: 0, anyUnsigned: false }
      groups.set(k, a)
    }
    a.count++
    if (props.domain === 'differential') {
      a.prob += 2 ** -row.weight
    } else if (row.corr !== null) {
      a.q += row.corr
      a.qAbs += Math.abs(row.corr)
    } else {
      a.q += 2 ** -row.weight
      a.qAbs += 2 ** -row.weight
      a.anyUnsigned = true
    }
  }
  return [...groups.values()].map(a => {
    if (props.domain === 'differential') {
      const p = a.prob
      return {
        packed: a.packed, x: a.x, y: a.y, src: a.src, count: a.count,
        p, weight: p > 0 ? -Math.log2(p) : 99,
      }
    }
    const q = a.q, qAbs = a.qAbs
    const aq = Math.abs(q)
    return {
      packed: a.packed, x: a.x, y: a.y, src: a.src, count: a.count,
      q, qAbs, signed: !a.anyUnsigned,
      weight: aq > 0 ? -Math.log2(aq) : 99,
    }
  })
})

function fmtNum(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  if (v !== 0 && Math.abs(v) < 1e-4) return v.toExponential(4)
  return Number(v.toFixed(6)).toString()
}

function pow2signed(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  if (v === 0) return '0'
  return `${v < 0 ? '-' : ''}2^${Math.log2(Math.abs(v)).toFixed(2)}`
}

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
  picked.value = trailRows.value.slice(0, 64) // 默认勾选前 64 条（引擎候选同上限量级）
}, { immediate: true })

watch(trailRows, rows => { picked.value = rows.slice(0, 64) })

function confirm() {
  emit('confirm', {
    values: [...new Set(deduped.value.map(d => d.packed))],
    candidates: deduped.value,
    meta: meta.value,
    rounds: R.value,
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

.na {
  color: var(--text-muted);
}

.neg-corr {
  color: #b42318;
}

.pow {
  margin-left: 6px;
  font-size: 11px;
  color: var(--text-muted, #94a3b8);
}

.cluster-table {
  margin-top: 8px;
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
