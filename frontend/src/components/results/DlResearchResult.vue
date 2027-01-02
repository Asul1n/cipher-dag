<!-- frontend/src/components/results/DlResearchResult.vue -->
<template>
  <div class="dl-research-result">
    <!-- correlate -->
    <template v-if="kind === 'correlate'">
      <el-descriptions v-if="r.params" :column="4" border size="small" class="meta">
        <el-descriptions-item label="Δ_in">
          <span class="mono">{{ r.params.dx }}/{{ r.params.dy }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="λ_out">
          <span class="mono">{{ r.params.mx }}/{{ r.params.my }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="轮数">{{ r.params.rounds }}</el-descriptions-item>
      </el-descriptions>
      <el-descriptions :column="4" border size="small" class="meta" :class="{ 'mt-8': !!r.params }">
        <el-descriptions-item label="口径">
          {{ r.mode === 'keyed' ? `keyed（${r.n} key）` : 'keyless' }}
        </el-descriptions-item>
        <el-descriptions-item label="相关度">
          <span class="mono">{{ fmt(mainCorr) }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="|·|">
          <span class="mono">{{ r.power2 ?? '-' }}</span>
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

      <!-- 逐密钥分布：keyed 结果里 keys[] 是每个密钥各自的 C_k -->
      <template v-if="r.mode === 'keyed' && keyRows.length">
        <div class="sec-title">逐密钥相关度（{{ keyRows.length }} key）</div>
        <div class="key-stats">
          <span>最大 <span class="mono">{{ fmt(maxAbsKey) }}</span>
            <span class="mono pow">{{ pow2(maxAbsKey) }}</span></span>
          <span>过 2^-16 的密钥 <b class="mono">{{ keysOverValid }}</b>/{{ keyRows.length }}</span>
          <span>最小 <span class="mono">{{ fmt(minAbsKey) }}</span>
            <span class="mono pow">{{ pow2(minAbsKey) }}</span></span>
        </div>
        <template v-if="keyHist.length">
          <div class="hist">
            <div
              v-for="b in keyHist" :key="b.label"
              class="hist-col" :class="{ 'valid-line': b.hasValid }"
              :title="`${b.label}：${b.n} 个密钥`"
            >
              <div class="hist-bar" :style="{ height: `${(b.n / histMax) * 100}%` }" />
              <div v-if="b.n" class="hist-n mono">{{ b.n }}</div>
            </div>
          </div>
          <div class="hist-axis mono">
            <span>{{ keyHist[0]?.label }}</span>
            <span class="valid-key">▮ = 含 2^-16 有效线的区间</span>
            <span>{{ keyHist[keyHist.length - 1]?.label }}</span>
          </div>
        </template>
        <el-table :data="keyRows" size="small" max-height="300" class="journal">
          <el-table-column label="key #" width="90">
            <template #default="{ row }"><span class="mono">{{ row.i }}</span></template>
          </el-table-column>
          <el-table-column label="C_k">
            <template #default="{ row }">
              <span class="mono" :class="{ 'neg-corr': row.corr < 0 }">{{ fmt(row.corr) }}</span>
              <span v-if="row.corr !== 0" class="mono pow" :class="{ 'neg-corr': row.corr < 0 }">
                {{ pow2(row.corr) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="过 2^-16" width="120">
            <template #default="{ row }">
              <span class="mono" :class="{ 'pass-tag': Math.abs(row.corr) >= VALID_LINE }">
                {{ Math.abs(row.corr) >= VALID_LINE ? '是' : '—' }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </template>

    <!-- three-cut -->
    <template v-else-if="kind === 'three-cut'">
      <el-alert
        v-for="(wmsg, wi) in r.warnings ?? []" :key="wi"
        type="warning" :closable="false" class="warn"
      >{{ wmsg }}</el-alert>

      <el-descriptions v-if="r.params" :column="r.params.dx ? 4 : 2" border size="small" class="meta">
        <template v-if="r.params.dx">
          <el-descriptions-item label="Δ_in">
            <span class="mono">{{ r.params.dx }}/{{ r.params.dy }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="λ_out">
            <span class="mono">{{ prettyMask(r.params.lam) }}</span>
          </el-descriptions-item>
        </template>
        <el-descriptions-item label="切分">
          <span class="mono">{{ r.params.r1 }}+{{ r.params.rm }}+{{ r.params.r2 }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="口径">{{ r.params.mode }}</el-descriptions-item>
        <el-descriptions-item v-if="r.params.totalPairs !== undefined" label="真值 C 对数">
          <span class="mono">{{ r.totals?.length ?? 0 }}/{{ r.params.totalPairs }}</span>
        </el-descriptions-item>
      </el-descriptions>

      <div v-if="r.keyed?.c_total_mean !== undefined" class="stat-line">
        <span class="stat-label">keyed 均值</span>
        <span class="mono stat-value">{{ fmt(r.keyed.c_total_mean) }}</span>
        <span class="mono stat-pow">{{ r.keyed.power2 }}</span>
        <span class="stat-note">（{{ r.keyed.n }} key，σ {{ fmt(r.keyed.std) }}）</span>
      </div>

      <div class="tbl-legend">
        <span><i class="dot neg"></i>红字 = 负相关（符号有意义，幅值看 2^·）</span>
        <span><i class="dot pos"></i>黑字 = 正相关</span>
        <span><i class="dot zero"></i>黄标 = 0（p/q 为 0 多为来源轮数与切分不一致）</span>
      </div>
      <el-table :data="groupedRows.rows" size="small" max-height="380" class="journal" :span-method="rowSpanMethod">
        <el-table-column label="Δ_in" width="90">
          <template #default="{ row }">
            <span class="mono">{{ row.dx && row.dy ? `${row.dx}/${row.dy}` : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="λ_out" width="90">
          <template #default="{ row }">
            <span class="mono">{{ row.lam ? prettyMask(row.lam) : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="δ (x/y)" width="100">
          <template #default="{ row }"><span class="mono">{{ prettyMask(row.delta) }}</span></template>
        </el-table-column>
        <el-table-column label="μ (x/y)" width="100">
          <template #default="{ row }"><span class="mono">{{ prettyMask(row.mu) }}</span></template>
        </el-table-column>
        <el-table-column label="p(δ)" width="180">
          <template #default="{ row }">
            <span class="mono" :class="{ 'zero-val': row.p === 0 }">{{ fmt(row.p) }}</span>
            <span v-if="row.p !== 0 && row.p !== 1" class="mono pow">{{ pow2(row.p) }}</span>
            <el-tag size="small" effect="plain" class="src-tag">{{ sourceLabel(row.p_source) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Σp(δ)" width="150" class-name="agg-col" header-class-name="agg-head">
          <template #default="{ row }">
            <template v-if="row._agg">
              <span class="mono agg-mark">Σ</span>
              <span class="mono">{{ fmt(row._agg.pSum) }}</span>
              <span v-if="row._agg.pSum !== 0 && row._agg.pSum !== 1" class="mono pow">
                {{ pow2(row._agg.pSum) }}
              </span>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="b" width="220">
          <template #default="{ row }">
            <span
              class="mono" :class="{ 'neg-corr': row.b < 0 }"
              :title="row.b < 0 ? '负相关（b < 0）' : '正相关（b ≥ 0）'"
            >{{ fmt(row.b) }}</span>
            <span v-if="row.b !== 0 && Math.abs(row.b) !== 1" class="mono pow">{{ pow2(row.b) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="q(μ)" width="180">
          <template #default="{ row }">
            <span
              class="mono" :class="{ 'zero-val': row.q === 0, 'neg-corr': row.q < 0 }"
              :title="row.q < 0 ? '负相关（q < 0）' : '正相关（q ≥ 0）'"
            >{{ fmt(row.q) }}</span>
            <span v-if="row.q !== 0 && Math.abs(row.q) !== 1" class="mono pow">{{ pow2(row.q) }}</span>
            <el-tag size="small" effect="plain" class="src-tag">{{ sourceLabel(row.q_source) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Σq(μ) / Σ|q|" width="190" class-name="agg-col" header-class-name="agg-head">
          <template #default="{ row }">
            <template v-if="row._agg">
              <div>
                <span class="mono agg-mark">Σ</span>
                <span class="mono" :class="{ 'neg-corr': row._agg.qSum < 0 }">{{ fmt(row._agg.qSum) }}</span>
                <span
                  v-if="row._agg.qSum !== 0" class="mono pow"
                  :class="{ 'neg-corr': row._agg.qSum < 0 }"
                >{{ pow2(row._agg.qSum) }}</span>
                <el-tag
                  v-if="row._agg.hasStpQ" size="small" effect="plain" class="src-tag"
                  title="含 STP 来源：幅值按正号相加"
                >STP</el-tag>
              </div>
              <div class="agg-sub mono">
                Σ|q| {{ fmt(row._agg.qAbsSum) }}
                <span v-if="row._agg.qAbsSum !== 0" class="pow">{{ pow2(row._agg.qAbsSum) }}</span>
              </div>
            </template>
          </template>
        </el-table-column>
        <el-table-column label="c = p·b·q²" width="190">
          <template #default="{ row }">
            <span
              class="mono" :class="{ 'neg-corr': row.c < 0 }"
              :title="row.c < 0 ? '负相关（p、q² ≥ 0，符号来自 b）' : '正相关'"
            >{{ fmt(row.c) }}</span>
            <span v-if="row.c !== 0" class="mono pow" :class="{ 'neg-corr': row.c < 0 }">{{ pow2(row.c) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="Σc / 真值 C" width="230" class-name="agg-col" header-class-name="agg-head">
          <template #default="{ row }">
            <template v-if="row._agg">
              <div>
                <span class="mono agg-mark">Σ</span>
                <span class="mono" :class="{ 'neg-corr': row._agg.cSum < 0 }">{{ fmt(row._agg.cSum) }}</span>
                <span
                  v-if="row._agg.cSum !== 0" class="mono pow"
                  :class="{ 'neg-corr': row._agg.cSum < 0 }"
                >{{ pow2(row._agg.cSum) }}</span>
              </div>
              <div class="agg-sub mono">
                真值 C
                <template v-if="row._agg.totalC !== undefined">
                  <span :class="{ 'neg-corr': row._agg.totalC < 0 }">{{ fmt(row._agg.totalC) }}</span>
                  <span class="pow">{{ row._agg.totalPower2 ?? pow2(row._agg.totalC) }}</span>
                </template>
                <span v-else class="src-null">{{ missingTotalLabel }}</span>
              </div>
            </template>
          </template>
        </el-table-column>
        <!-- 吸收对话框多余宽度，避免某个数据列被拉得过宽 -->
        <el-table-column label="" min-width="20" />
      </el-table>
      <div class="table-note">{{ tableNote }}</div>
      <div class="table-note">
        三层逼近：C ≈ Σ_δ Σ_μ p(δ)·b(δ,μ)·q(μ)²，即明细行的 Σc。
        Σp(δ)、Σq(μ)/Σ|q| 只是差分层/线性层的边缘汇总，不能单独相乘得到 DL 估计；
        b 把 δ、μ 耦合起来。Σc 是阈值筛选后的三层逼近；整段真值 C 为引擎全枚举对照值，
        Σc 与 C 的差/比值即逼近效果。
      </div>
      <div class="table-note">
        当前导入口径：同一 δ/μ 的多条 trail 聚类求和（差分按概率 Σ2^-w，线性按带符号相关度 Σc）；
        无 coeff 三元组时用 2^-w 幅值回退并标记无符号。全枚举真值 C 是逼近效果的
        对照基准（三层方法本身输出 Σc）。
      </div>
      <div v-if="hasMissingTotalC" class="table-note">
        部分来源对没有真值 C（旧结果，或受「真值 C 对数」上限限制）；该对无法评估逼近效果。
        当前引擎按运行设置中的「真值 C 对数」计算，0 表示全部来源对。
      </div>
      <div v-if="r.params?.pairs_truncated" class="table-note">
        来源对超过「真值 C 对数」上限：本次共 {{ r.params.totalPairs ?? '—' }} 个来源对，
        已计算 {{ r.totals?.length ?? 0 }} 对。可在运行设置中调大上限或设为 0（全部）后重跑。
      </div>

      <template v-if="r.keyed?.top_rows?.length">
        <div class="sec-title">keyed top（按 |c| 预选 {{ r.keyed.top_rows.length }} 对，{{ r.keyed.n }} key 均值）</div>
        <el-table :data="[...r.keyed.top_rows].sort((a: any, b: any) => Math.abs(b.c_keyed) - Math.abs(a.c_keyed))" size="small" max-height="240" class="journal">
          <el-table-column label="Δ_in" width="100">
            <template #default="{ row }">
              <span class="mono">{{ row.dx && row.dy ? `${row.dx}/${row.dy}` : '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="λ_out" width="100">
            <template #default="{ row }">
              <span class="mono">{{ row.lam ? prettyMask(row.lam) : '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="δ (x/y)" width="110">
            <template #default="{ row }"><span class="mono">{{ prettyMask(row.delta) }}</span></template>
          </el-table-column>
          <el-table-column label="μ (x/y)" width="110">
            <template #default="{ row }"><span class="mono">{{ prettyMask(row.mu) }}</span></template>
          </el-table-column>
          <el-table-column label="b 均值 ± σ">
            <template #default="{ row }">
              <span
                class="mono" :class="{ 'neg-corr': row.b_mean < 0 }"
                :title="row.b_mean < 0 ? '负相关（keyed b 均值 < 0）' : '正相关（keyed b 均值 ≥ 0）'"
              >{{ fmt(row.b_mean) }}</span>
              <span class="mono"> ± {{ fmt(row.b_std) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="c（keyed）" min-width="150">
            <template #default="{ row }">
              <span
                class="mono" :class="{ 'neg-corr': row.c_keyed < 0 }"
                :title="row.c_keyed < 0 ? '负相关（keyed 均值 < 0）' : '正相关'"
              >{{ fmt(row.c_keyed) }}</span>
              <span v-if="row.c_keyed !== 0" class="mono pow" :class="{ 'neg-corr': row.c_keyed < 0 }">{{ pow2(row.c_keyed) }}</span>
            </template>
          </el-table-column>
        </el-table>
      </template>
    </template>

    <!-- delta-dist：Δ_in 的 r 轮输出差分分布 -->
    <template v-else-if="kind === 'delta-dist'">
      <el-descriptions :column="4" border size="small" class="meta">
        <el-descriptions-item label="Δ_in">
          <span class="mono">{{ r.params?.dx ?? r.rows?.[0]?.dx ?? '—' }}/{{ r.params?.dy ?? r.rows?.[0]?.dy ?? '—' }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="轮数">{{ r.params?.rounds ?? '—' }}</el-descriptions-item>
        <el-descriptions-item label="口径">
          {{ r.params?.deltas?.length ? `精确（指定 ${r.params.deltas.length} 个 δ）` : (r.mode ?? '—') }}
        </el-descriptions-item>
        <el-descriptions-item label="行数">{{ (r.rows ?? []).length }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="(r.rows ?? []).slice(0, 200)" size="small" max-height="420" class="journal">
        <el-table-column label="Δ_in" width="120">
          <template #default="{ row }">
            <span class="mono">{{ row.dx ? `${row.dx}/${row.dy}` : '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="输出差分 δ" width="130">
          <template #default="{ row }"><span class="mono">{{ prettyMask(row.delta) }}</span></template>
        </el-table-column>
        <el-table-column label="count" width="140">
          <template #default="{ row }"><span class="mono">{{ row.count }}</span></template>
        </el-table-column>
        <el-table-column label="概率 p">
          <template #default="{ row }">
            <span class="mono">{{ fmt(row.prob) }}</span>
            <span v-if="row.prob !== 0" class="mono pow">{{ pow2(row.prob) }}</span>
          </template>
        </el-table-column>
      </el-table>
    </template>

    <!-- lin-corr：λ_out 的 r 轮输入掩码相关度 -->
    <template v-else-if="kind === 'lin-corr'">
      <el-descriptions :column="4" border size="small" class="meta">
        <el-descriptions-item label="λ_out">
          <span class="mono">{{ prettyMask(r.params?.lam ?? r.rows?.[0]?.lam ?? '') }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="轮数">{{ r.params?.rounds ?? '—' }}</el-descriptions-item>
        <el-descriptions-item label="候选 μ 数">{{ r.params?.mus?.length ?? (r.rows ?? []).length }}</el-descriptions-item>
        <el-descriptions-item label="行数">{{ (r.rows ?? []).length }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="(r.rows ?? []).slice(0, 600)" size="small" max-height="420" class="journal">
        <el-table-column label="μ (x/y)" width="130">
          <template #default="{ row }"><span class="mono">{{ prettyMask(row.mu) }}</span></template>
        </el-table-column>
        <el-table-column label="q(μ)">
          <template #default="{ row }">
            <span class="mono" :class="{ 'neg-corr': row.q < 0, 'zero-val': row.q === 0 }">{{ fmt(row.q) }}</span>
            <span v-if="row.q !== 0" class="mono pow" :class="{ 'neg-corr': row.q < 0 }">{{ pow2(row.q) }}</span>
          </template>
        </el-table-column>
      </el-table>
    </template>

    <!-- mask-scan -->
    <template v-else-if="kind === 'mask-scan'">
      <el-descriptions v-if="r.params" :column="4" border size="small" class="meta">
        <el-descriptions-item label="Δ_in">
          <span class="mono">{{ r.params.dx }}/{{ r.params.dy }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="轮数">{{ r.params.rounds }}</el-descriptions-item>
        <el-descriptions-item label="额外掩码">{{ r.params.extra_count }}</el-descriptions-item>
        <el-descriptions-item label="扫描范围">全枚举 1/2 比特掩码</el-descriptions-item>
      </el-descriptions>
      <el-tabs>
        <el-tab-pane :label="`两比特掩码（${r.pairs.length}）`">
          <el-table :data="r.pairs.slice(0, 50)" size="small" max-height="360" class="journal">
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
        <el-tab-pane :label="`单比特掩码（${r.singles.length}）`">
          <el-table :data="r.singles" size="small" max-height="360" class="journal">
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
          </el-table>
        </el-tab-pane>
        <el-tab-pane v-if="r.extras?.length" :label="`额外掩码（${r.extras.length}）`">
          <el-table :data="r.extras" size="small" max-height="360" class="journal">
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
  unpackHex, LAYER_SOURCE_LABELS,
  type CorrelateResult, type LayerSource,
  type MaskScanResult, type ThreeCutResult,
} from '@/api/analyze/dlResearch'

const props = defineProps<{
  result: CorrelateResult | ThreeCutResult | MaskScanResult
  kind: 'correlate' | 'three-cut' | 'mask-scan' | 'delta-dist' | 'lin-corr'
}>()

/** 11 轮有效线：N·C² ≥ 1 ⇔ |C| ≥ 2^-16（2^32 码本） */
const VALID_LINE = 2 ** -16

/* eslint-disable @typescript-eslint/no-explicit-any --
   引擎 result 的字段因 mode 而异，组件内按 any 读取、模板里已按形态分派 */
const r = computed(() => props.result as any)

const mainCorr = computed(() => (r.value.mode === 'keyed' ? r.value.mean : r.value.corr))

function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined) return '-'
  if (v !== 0 && Math.abs(v) < 1e-4) return v.toExponential(4)
  return Number(v.toFixed(6)).toString()
}

/** 2 的幂形式（|v| 的 log2，ASCII 便于复制）；0/无效不显示。 */
function pow2(v: number | null | undefined): string {
  if (v === null || v === undefined || v === 0) return ''
  const e = Math.log2(Math.abs(v))
  if (!Number.isFinite(e)) return ''
  return `2^${e.toFixed(2)}`
}

function prettyMask(hex8: string): string {
  const { x, y } = unpackHex(hex8)
  return `${x}/${y}`
}

/** p/q 取值来源标签；旧结果没有来源字段，按「现场」（引擎补算）显示。 */
function sourceLabel(s?: string): string {
  return s === 'stp' || s === 'exact' || s === 'engine'
    ? LAYER_SOURCE_LABELS[s as LayerSource]
    : '现场'
}

/* ---- keyed 结果的逐密钥分布 ---- */
const keyRows = computed(() => {
  const ks = (r.value.keys ?? []) as { i: number; corr: number }[]
  return [...ks].sort((a, b) => Math.abs(b.corr) - Math.abs(a.corr))
})
const maxAbsKey = computed(() => keyRows.value.reduce((m, k) => Math.max(m, Math.abs(k.corr)), 0))
const minAbsKey = computed(() =>
  keyRows.value.reduce((m, k) => Math.min(m, Math.abs(k.corr)), Infinity))
const keysOverValid = computed(
  () => keyRows.value.filter(k => Math.abs(k.corr) >= VALID_LINE).length)

/** |C_k| 的 log2 直方图（0.5 bit 一格）；标出含 2^-16 的那格。 */
const keyHist = computed(() => {
  const vals = keyRows.value.map(k => Math.abs(k.corr)).filter(v => v > 0)
  if (!vals.length) return [] as { label: string; n: number; hasValid: boolean }[]
  const lo = Math.floor(Math.log2(Math.min(...vals)) * 2) / 2
  const hiRaw = Math.ceil(Math.log2(Math.max(...vals)) * 2) / 2
  const hi = hiRaw > lo ? hiRaw : lo + 0.5
  const bins: { label: string; lo: number; n: number; hasValid: boolean }[] = []
  for (let e = lo; e < hi; e += 0.5) {
    bins.push({ label: `2^${e.toFixed(1)}`, lo: e, n: 0, hasValid: e <= -16 && -16 < e + 0.5 })
  }
  for (const v of vals) {
    const idx = Math.min(bins.length - 1, Math.max(0, Math.floor((Math.log2(v) - lo) / 0.5)))
    bins[idx]!.n++
  }
  return bins
})
const histMax = computed(() => Math.max(1, ...keyHist.value.map(b => b.n)))

interface PairAgg {
  key: string
  dx: string; dy: string; lam: string
  nDelta: number; nMu: number; nCombos: number
  pSum: number; qSum: number; qAbsSum: number; cSum: number
  totalC?: number; totalPower2?: string | null
  hasStpP: boolean; hasStpQ: boolean
}

/** 同一 (Δ_in, λ_out) 下 δ/μ 组合的聚合。
 *  δ/μ 先按值去重再求和——否则 p/q 会被笛卡尔积的组合数重复计数。 */
const pairAggregates = computed<PairAgg[]>(() => {
  type Acc = {
    dx: string; dy: string; lam: string
    deltas: Map<string, number>; mus: Map<string, number>
    cSum: number; nCombos: number
    totalC?: number; totalPower2?: string | null
    hasStpP: boolean; hasStpQ: boolean
  }
  const keyOf = (dx: string, dy: string, lam: string) => `${dx}/${dy}|${lam}`
  const map = new Map<string, Acc>()
  for (const row of (r.value.rows ?? [])) {
    const dx = row.dx ?? '', dy = row.dy ?? '', lam = row.lam ?? ''
    const key = keyOf(dx, dy, lam)
    let a = map.get(key)
    if (!a) {
      a = {
        dx, dy, lam, deltas: new Map(), mus: new Map(), cSum: 0, nCombos: 0,
        hasStpP: false, hasStpQ: false,
      }
      map.set(key, a)
    }
    if (!a.deltas.has(row.delta)) a.deltas.set(row.delta, row.p)
    if (!a.mus.has(row.mu)) a.mus.set(row.mu, row.q)
    a.cSum += row.c
    a.nCombos++
    if (row.p_source === 'stp') a.hasStpP = true
    if (row.q_source === 'stp') a.hasStpQ = true
  }
  for (const t of (r.value.totals ?? [])) {
    const key = keyOf(t.dx, t.dy, t.lam)
    const a = map.get(key)
    if (a) {
      a.totalC = t.c
      a.totalPower2 = t.power2 ?? null
    } else {
      map.set(key, {
        dx: t.dx, dy: t.dy, lam: t.lam, deltas: new Map(), mus: new Map(),
        cSum: 0, nCombos: 0, totalC: t.c, totalPower2: t.power2 ?? null,
        hasStpP: false, hasStpQ: false,
      })
    }
  }
  // 旧版单来源对三切没有 totals，整段真值在 c_total_keyless
  if (map.size === 1 && r.value.c_total_keyless !== undefined) {
    const a = [...map.values()][0]!
    if (a.totalC === undefined) {
      a.totalC = r.value.c_total_keyless
      a.totalPower2 = r.value.power2 ?? null
    }
  }
  const out = [...map.entries()].map(([key, a]) => ({
    key,
    dx: a.dx, dy: a.dy, lam: a.lam,
    nDelta: a.deltas.size, nMu: a.mus.size, nCombos: a.nCombos,
    pSum: [...a.deltas.values()].reduce((s, v) => s + v, 0),
    qSum: [...a.mus.values()].reduce((s, v) => s + v, 0),
    qAbsSum: [...a.mus.values()].reduce((s, v) => s + Math.abs(v), 0),
    cSum: a.cSum,
    totalC: a.totalC,
    totalPower2: a.totalPower2,
    hasStpP: a.hasStpP,
    hasStpQ: a.hasStpQ,
  }))
  out.sort((a, b) => Math.abs(b.totalC ?? b.cSum) - Math.abs(a.totalC ?? a.cSum))
  return out
})

/** 三切行：按 (Δ_in, λ_out) 来源对聚合排列（同组内 |c| 降序）；
 *  keyed top 按 |c_keyed| 降序。 */
const groupedRows = computed(() => {
  const key = (row: any) => `${row.dx ?? ''}/${row.dy ?? ''}|${row.lam ?? ''}`
  const aggMap = new Map(pairAggregates.value.map(a => [a.key, a]))
  const rows = (r.value.rows ?? []).map((row: any) => ({ ...row, _agg: aggMap.get(key(row)) }))
  const order = new Map<string, number>()
  for (const row of rows) {
    if (!order.has(key(row))) order.set(key(row), order.size)
  }
  rows.sort((a: any, b: any) =>
    (order.get(key(a))! - order.get(key(b))!) || (Math.abs(b.c) - Math.abs(a.c)))
  return { rows, order }
})

// 聚合列在每个 (Δ_in, λ_out) 组的第一行合并显示；Δ_in 列按来源合并。
const AGG_SPAN_COLS = new Set([0, 1, 5, 8, 10])

const rowSpanMethod = ({ rowIndex, columnIndex }: any) => {
  if (!AGG_SPAN_COLS.has(columnIndex)) return SPAN_DEFAULT
  const { rows } = groupedRows.value
  const srcKey = (row: any) => `${row.dx ?? ''}/${row.dy ?? ''}`
  const pairKey = (row: any) => `${srcKey(row)}|${row.lam ?? ''}`
  const keyFor = columnIndex === 0 ? srcKey : pairKey
  const cur = rows[rowIndex]
  if (!cur) return SPAN_DEFAULT
  if (rowIndex > 0 && keyFor(rows[rowIndex - 1]) === keyFor(cur)) {
    return { rowspan: 0, colspan: 0 }
  }
  let span = 1
  while (rowIndex + span < rows.length && keyFor(rows[rowIndex + span]) === keyFor(cur)) span++
  return { rowspan: span, colspan: 1 }
}

const SPAN_DEFAULT = { rowspan: 1, colspan: 1 }

/** 表格图例：按当前数据动态拼接（黄标/红字只在出现时说明，不空挂）。 */
const hasMissingTotalC = computed(() =>
  pairAggregates.value.some(a => a.totalC === undefined))

/** 缺真值 C 时的提示：截断（受对数上限）与旧结果（重跑可得）区分开。 */
const missingTotalLabel = computed(() =>
  r.value.params?.pairs_truncated
    ? '—（未计算，受对数上限限制）'
    : '—（未计算，重跑可得）')

const tableNote = computed(() => {
  const rows: any[] = r.value.rows ?? []
  const parts = [rows.some((row) => row.dx !== undefined) ? '按来源对聚合，组内按 |c| 降序' : '按 |c| 降序']
  parts.push('p/q 来源：STP=trail 聚类（差分 Σ2^-w，线性 Σc 带符号；无 coeff 时幅值回退），枚举=①②精确值，现场=三切内补算')
  return parts.join('；') + '。'
})
</script>

<style scoped lang="scss">
.mono {
  font-family: var(--font-mono, monospace);
  font-variant-numeric: tabular-nums;
  // 掩码/hex 组合不断行（δ、μ、λ 等列在窄视口下最先折行）
  white-space: nowrap;
}

.neg-corr {
  color: #b42318;
}

// p/q 取值来源标签：STP / 枚举 / 现场
.src-tag {
  margin-left: 4px;
}

// 组级聚合列：浅黄底，和明细列区分；单元格由 rowSpan 覆盖整组
:deep(.el-table__cell.agg-col) {
  background: #fef9c3;
}

:deep(.el-table__header .agg-head) {
  background: #fef3c7;
}

.agg-mark {
  color: #b45309;
  font-weight: 700;
  margin-right: 2px;
}

.agg-sub {
  margin-top: 2px;
  font-size: 11px;
  color: #8a8580;
}

// 表格配色图例：红=负相关，黑=正相关，黄=0
.tbl-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 14px;
  margin: 6px 0 4px;
  font-size: 11.5px;
  color: var(--text-muted, #94a3b8);

  .dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-right: 4px;
    vertical-align: 1px;
  }
  .dot.neg { background: #b42318; }
  .dot.pos { background: var(--text-primary, #1f2937); }
  .dot.zero { background: #b45309; }
}

// p/q 为 0：切点失配的典型症状，黄标而非隐藏
.zero-val {
  color: #b45309;
  font-weight: 600;
}

// 行内的 2^· 形式：次级信息，弱化；不换行，避免列内折行截断
.pow {
  margin-left: 6px;
  font-size: 11px;
  color: var(--text-muted, #94a3b8);
  white-space: nowrap;
}

.warn {
  margin-bottom: 8px;
}

.mt-8 {
  margin-top: 8px;
}

.meta {
  margin-bottom: 8px;
}

.stat-line {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px;
  padding: 8px 12px;
  margin-bottom: 10px;
  background: #f6f5f1;
  border: 1px solid rgba(20, 31, 29, 0.08);
  border-radius: 6px;
  font-size: 13px;
  font-variant-numeric: tabular-nums;

  .stat-label {
    color: #52605d;
  }

  .stat-value {
    font-size: 15px;
    font-weight: 600;
  }

  .stat-pow {
    color: #52605d;
  }

  .stat-sep {
    color: rgba(20, 31, 29, 0.25);
  }

  .stat-note {
    font-size: 12px;
    color: var(--text-muted, #94a3b8);
  }
}

.sec-title {
  margin: 12px 0 6px;
  font-size: 12px;
  font-weight: 600;
  color: #52605d;
}

// keyed 逐密钥分布：统计行 + log2 直方图
.key-stats {
  display: flex;
  flex-wrap: wrap;
  gap: 18px;
  margin-bottom: 8px;
  font-size: 12px;
  color: #52605d;
  font-variant-numeric: tabular-nums;
}

.hist {
  display: flex;
  align-items: flex-end;
  gap: 2px;
  height: 110px;
  padding: 6px 8px 0;
  background: #f6f5f1;
  border: 1px solid rgba(20, 31, 29, 0.08);
  border-radius: 6px;
}

.hist-col {
  position: relative;
  flex: 1 1 0;
  height: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;

  // 含 2^-16 有效线的区间：整柱描边提示
  &.valid-line .hist-bar {
    background: #b45309;
  }
}

.hist-bar {
  width: 100%;
  min-height: 1px;
  background: #0d9488;
  border-radius: 2px 2px 0 0;
}

.hist-n {
  position: absolute;
  top: -2px;
  font-size: 10px;
  color: #52605d;
}

.hist-axis {
  display: flex;
  justify-content: space-between;
  margin: 4px 0 10px;
  font-size: 11px;
  color: var(--text-muted, #94a3b8);

  .valid-key {
    color: #b45309;
  }
}

.pass-tag {
  color: #b45309;
  font-weight: 600;
}

.table-note {
  margin-top: 6px;
  font-size: 12px;
  color: var(--text-muted, #94a3b8);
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
