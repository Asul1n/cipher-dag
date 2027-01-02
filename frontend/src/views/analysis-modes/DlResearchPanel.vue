<!-- frontend/src/views/analysis-modes/DlResearchPanel.vue -->
<template>
  <ConfigPageLayout
    title="DL 区分器研究"
    subtitle="差分候选 → 线性候选 → 组合计算 → 评测对比（引擎全枚举，keyed 与文献同口径）"
  >
    <template #content>
      <!-- 后端重启后遗留的未完成作业：手动续跑 / 丢弃 -->
      <ConfigCard
        v-if="interruptedJobs.length"
        title="未完成作业（可继续）"
        card-id="dlr-interrupted" :collapsible="false"
      >
        <div class="interrupted-head">
          <span class="interrupted-note">
            后端重启后遗留的作业；「继续」从 chunk 断点续跑，并发使用下方「运行设置」。
          </span>
          <el-button size="small" :loading="interruptedLoading" @click="refreshInterrupted">
            刷新
          </el-button>
        </div>
        <el-alert v-if="interruptedError" :title="interruptedError" type="error" :closable="false" />
        <el-table :data="interruptedJobs" size="small" max-height="220">
          <el-table-column label="创建时间" width="160">
            <template #default="{ row }">{{ fmtTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="作业" min-width="260" show-overflow-tooltip>
            <template #default="{ row }">
              <el-tag size="small" type="info">{{ row.subcommand }}</el-tag>
              <span class="mono interrupted-summary">{{ row.params_summary }}</span>
            </template>
          </el-table-column>
          <el-table-column label="进度" width="190">
            <template #default="{ row }">
              <el-progress :percentage="Math.round((row.progress ?? 0) * 100)" :stroke-width="8" />
              <span class="interrupted-stage">{{ stageName(row.stage) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="断点" width="80">
            <template #default="{ row }">
              <el-tag size="small" :type="row.checkpoint_exists ? 'success' : 'info'">
                {{ row.checkpoint_exists ? '有' : '无' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150">
            <template #default="{ row }">
              <el-button size="small" type="primary" @click="resumeInterrupted(row)">继续</el-button>
              <el-button size="small" @click="discardInterrupted(row)">丢弃</el-button>
            </template>
          </el-table-column>
        </el-table>
      </ConfigCard>

      <nav class="step-nav">
        <button
          v-for="s in steps"
          :key="s.n"
          type="button"
          class="step-btn"
          :class="{ 'is-active': activeStep === s.n, 'is-done': activeStep > s.n }"
          @click="activeStep = s.n"
        >
          {{ s.label }}
        </button>
      </nav>

      <!-- 运行设置：并发 worker（夜间可调低，降低 CPU 占用/噪声） -->
      <div class="run-settings">
        <span class="run-label">并发 worker</span>
        <el-input-number
          v-model="runtimeJobs" :min="1" :max="runtimeInfo.max_jobs"
          size="small" controls-position="right" data-testid="dlr-jobs"
        />
        <span class="run-hint">
          1–{{ runtimeInfo.max_jobs }}；越大越快，CPU 占用与风扇噪声越大
        </span>
        <el-checkbox v-model="allowLayerEnum" size="small" class="run-check">
          允许现场精确枚举 p/q（仅小轮数）
        </el-checkbox>
        <template v-if="computeMode === 'three-cut'">
          <span class="run-label">真值 C 对数</span>
          <el-input-number
            v-model="maxTotalPairs" :min="0" :max="5000"
            size="small" controls-position="right" data-testid="dlr-max-total-pairs"
          />
          <span class="run-hint">0 = 全部来源对；每对一次全枚举，越大越慢</span>
        </template>
      </div>

      <!-- ① 差分候选 -->
      <ConfigCard v-show="activeStep === 1" title="差分候选 δ" card-id="dlr-delta" :collapsible="false">
        <div class="source-row">
          <span class="source-lbl">候选来源</span>
          <el-radio-group v-model="deltaSource" class="mode-switch">
            <el-radio-button value="custom">自定义输入</el-radio-button>
            <el-radio-button value="import">从结果历史导入</el-radio-button>
          </el-radio-group>
        </div>

        <!-- 来源 A：自定义输入 -->
        <template v-if="deltaSource === 'custom'">
          <div class="custom-form">
            <ParamCard label="输入差分 Δ_in" hint="手填 δ 与抽样枚举的计数基准">
              <div class="xy-row">
                <el-input v-model="form.dx" maxlength="4" placeholder="0211" />
                <span class="xy-sep">/</span>
                <el-input v-model="form.dy" maxlength="4" placeholder="0a04" />
              </div>
            </ParamCard>
            <ParamCard label="切点轮数 r₁" hint="δ 在第 r₁ 轮边界取">
              <el-input-number v-model="form.r1" :min="1" :max="8" />
            </ParamCard>
            <ParamCard label="概率阈值" hint="仅抽样枚举时生效（0..20）">
              <el-input-number v-model="deltaThreshold" :min="0" :max="20" />
            </ParamCard>
          </div>
          <div class="btn-row">
            <el-button :loading="deltaRunning" data-testid="enum-delta" @click="submitDeltaDist">
              {{ explicitDeltas.length ? `精确计数 ${explicitDeltas.length} 个 δ` : '精确枚举 δ' }}
            </el-button>
          </div>
          <ParamCard label="手填 δ 列表" hint="hex8 空格分隔（(y<<16)|x 打包），填了优先于自动候选">
            <el-input v-model="deltaManual" placeholder="81028100 80008000" />
          </ParamCard>
        </template>

        <!-- 来源 B：结果历史导入（自定义输入项隐藏，轮数/切点随导入带参） -->
        <template v-else>
          <div class="btn-row">
            <el-button data-testid="import-delta" @click="diffImportOpen = true">
              {{ deltaImportMeta ? '重新导入' : '从结果历史导入' }}
            </el-button>
            <el-button
              :loading="deltaRunning" data-testid="count-delta"
              :disabled="!explicitDeltas.length" @click="submitDeltaDist"
            >
              精确计数 {{ explicitDeltas.length }} 个 δ
            </el-button>
          </div>
          <div v-if="deltaImportMeta" class="import-context mono">
            来源 {{ deltaImportMeta.rounds }} 轮 · 候选 {{ deltaImportMeta.count }} 个 ·
            权重 2^-{{ deltaImportMeta.weightMin }}…2^-{{ deltaImportMeta.weightMax }}
            · 阈值记忆 2^-{{ deltaThreshold }}
          </div>
          <div class="table-note">各候选按其来源 trail 的 Δ_in 计数，与 STP 权重并排。</div>
        </template>

        <el-alert v-if="deltaError" :title="deltaError" type="error" :closable="false" />
        <div v-if="deltaEnumCaption" class="enum-note mono">{{ deltaEnumCaption }}</div>
        <el-table
          v-if="deltaCandidates.length" :data="deltaCandidates"
          size="small" max-height="300" :span-method="deltaSpanMethod"
        >
          <el-table-column label="Δ_in" width="100">
            <template #default="{ row }">
              <span class="mono">{{ row.src ? `${row.src.x}/${row.src.y}` : '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="δ (x/y)">
            <template #default="{ row }"><span class="mono">{{ pretty(row.delta) }}</span></template>
          </el-table-column>
          <el-table-column label="Pr[δ]（精确/聚类）">
            <template #default="{ row }">
              <span v-if="row.prob !== undefined" class="mono" :title="String(row.prob)">
                {{ pow2signed(row.prob) }}
                <el-tag size="small" effect="plain" class="src-tag">枚举</el-tag>
              </span>
              <span v-else-if="row.p !== undefined" class="mono" :title="String(row.p)">
                {{ pow2signed(row.p) }}
                <el-tag size="small" effect="plain" class="src-tag">STP聚类</el-tag>
              </span>
              <span v-else class="mono src-null">—</span>
            </template>
          </el-table-column>
          <el-table-column label="来源权重（trail）" width="140">
            <template #default="{ row }">
              <span class="mono" :class="{ 'src-null': row.weight === undefined }">{{ weightCell(row) }}</span>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="deltaCandidates.length" class="table-note">
          Δ_in 相同的行合并显示；导入行按（来源端, δ）聚类，Pr = Σ2^-w，权重列为聚类后的 2^-w。精确枚举行标「枚举」。
        </div>
        <div class="selected-note mono" v-if="selectedDeltas.length">
          已选 δ：{{ selectedDeltas.join(' ') }}
        </div>
      </ConfigCard>

      <!-- ② 线性候选 -->
      <ConfigCard v-show="activeStep === 2" title="线性候选 μ" card-id="dlr-mu" :collapsible="false">
        <div class="source-row">
          <span class="source-lbl">候选来源</span>
          <el-radio-group v-model="muSource" class="mode-switch">
            <el-radio-button value="custom">自定义输入</el-radio-button>
            <el-radio-button value="import">从结果历史导入</el-radio-button>
          </el-radio-group>
        </div>

        <!-- 来源 A：自定义输入 -->
        <template v-if="muSource === 'custom'">
          <div class="custom-form two-col">
            <ParamCard label="输出掩码 λ_out" hint="两字十六进制；内部打包 (y<<16)|x">
              <div class="xy-row">
                <el-input v-model="form.lamX" maxlength="4" placeholder="7020" />
                <span class="xy-sep">/</span>
                <el-input v-model="form.lamY" maxlength="4" placeholder="6020" />
              </div>
            </ParamCard>
            <ParamCard label="末段轮数 r₂" hint="q(μ) 在最后 r₂ 轮上取">
              <el-input-number v-model="form.r2" :min="1" :max="6" />
            </ParamCard>
          </div>
          <div class="btn-row">
            <el-button :loading="linRunning" data-testid="enum-mu" @click="submitLinCorr">
              {{ explicitMus.length ? `精确补全 ${explicitMus.length} 个 μ` : '精确补全 q' }}
            </el-button>
          </div>
          <ParamCard label="手填 μ 列表" hint="hex8 空格分隔；按当前 λ/r₂ 算精确相关度">
            <el-input v-model="muManual" placeholder="00020000 60008000" />
          </ParamCard>
        </template>

        <!-- 来源 B：结果历史导入 -->
        <template v-else>
          <div class="btn-row">
            <el-button data-testid="import-mu" @click="linImportOpen = true">
              {{ muImportMeta ? '重新导入' : '从结果历史导入' }}
            </el-button>
            <el-button
              :loading="linRunning" data-testid="count-mu"
              :disabled="!explicitMus.length" @click="submitLinCorr"
            >
              精确补全 {{ explicitMus.length }} 个 μ
            </el-button>
          </div>
          <div v-if="muImportMeta" class="import-context mono">
            来源 {{ muImportMeta.rounds }} 轮 · 候选 {{ muImportMeta.count }} 个 ·
            权重 2^-{{ muImportMeta.weightMin }}…2^-{{ muImportMeta.weightMax }}
          </div>
          <div class="table-note">各候选按其来源 trail 的 λ_out 计算 q，与 STP 权重并排。</div>
        </template>

        <el-alert v-if="linError" :title="linError" type="error" :closable="false" />
        <div v-if="linEnumCaption" class="enum-note mono">{{ linEnumCaption }}</div>
        <el-table
          v-if="muCandidates.length" :data="muCandidates"
          size="small" max-height="300" :span-method="muSpanMethod"
        >
          <el-table-column label="λ_out" width="100">
            <template #default="{ row }">
              <span class="mono">{{ row.src ? `${row.src.x}/${row.src.y}` : '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="μ (x/y)">
            <template #default="{ row }"><span class="mono">{{ pretty(row.mu) }}</span></template>
          </el-table-column>
          <el-table-column label="q（精确/聚类）">
            <template #default="{ row }">
              <span v-if="row.q !== undefined" class="mono" :title="String(row.q)">
                {{ pow2signed(row.q) }}
                <el-tag size="small" effect="plain" class="src-tag">枚举</el-tag>
              </span>
              <span v-else-if="row.qStp !== undefined" class="mono" :title="String(row.qStp)">
                {{ pow2signed(row.qStp) }}
                <el-tag size="small" effect="plain" class="src-tag">STP聚类</el-tag>
                <el-tag v-if="row.signed === false" size="small" type="warning" effect="plain" class="src-tag">无符号</el-tag>
                <span v-if="row.qAbs !== undefined" class="mono pow" :title="`Σ|c| = ${row.qAbs}`">
                  Σ|c| {{ pow2signed(row.qAbs) }}
                </span>
              </span>
              <span v-else class="mono src-null">—</span>
            </template>
          </el-table-column>
          <el-table-column label="来源权重（trail）" width="140">
            <template #default="{ row }">
              <span class="mono" :class="{ 'src-null': row.weight === undefined }">{{ weightCell(row) }}</span>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="muCandidates.length" class="table-note">
          λ_out 相同的行合并显示；导入行按（来源端, μ）聚类：q = Σc（带符号线性 hull），权重列为 Σ|c| 的 2^-w；无 coeff 的 trail 标记「无符号」。
        </div>
      </ConfigCard>

      <!-- ③ 组合计算 -->
      <ConfigCard v-show="activeStep === 3" title="组合计算" card-id="dlr-compute" :collapsible="false">
        <el-radio-group v-model="computeMode" class="mode-switch">
          <el-radio-button value="correlate">直算相关度</el-radio-button>
          <el-radio-button value="three-cut">三切拼接</el-radio-button>
        </el-radio-group>

        <template v-if="computeMode === 'correlate'">
          <ParamCard label="Δ_in 与输出掩码 λ" hint="①② 的值带过来；也可直接改">
            <div class="xy-row">
              <el-input v-model="form.dx" maxlength="4" placeholder="0211" />
              <span class="xy-sep">/</span>
              <el-input v-model="form.dy" maxlength="4" placeholder="0a04" />
              <span class="xy-gap">→</span>
              <el-input v-model="form.mx" maxlength="4" placeholder="7020" />
              <span class="xy-sep">/</span>
              <el-input v-model="form.my" maxlength="4" placeholder="6020" />
            </div>
          </ParamCard>
          <ParamCard label="总轮数">
            <el-input-number v-model="form.rounds" :min="1" :max="12" />
          </ParamCard>
          <ParamCard label="口径" hint="keyed=N 个随机 master key 精确均值（与文献同口径）；keyless 仅参照">
            <el-radio-group v-model="form.mode">
              <el-radio value="keyless">keyless</el-radio>
              <el-radio value="keyed">keyed</el-radio>
            </el-radio-group>
          </ParamCard>
          <ParamCard v-if="form.mode === 'keyed'" label="key 数（默认 100，seed 固定可复现）">
            <el-input-number v-model="form.n" :min="1" :max="1000" />
          </ParamCard>
          <el-button type="primary" :loading="running" data-testid="dlr-correlate" @click="submitCorrelate">
            计算相关度（附理论值）
          </el-button>
        </template>

        <template v-else>
          <ParamCard label="切分 r₁ + r_m + r₂" hint="r₁/r₂ 取①②导入的轮数（无导入时为默认值），只需填中间层 r_m；总和 ≤ 12">
            <div class="xy-row split-row">
              <span class="split-chip mono">{{ form.r1 }}</span>
              <span class="xy-sep">+</span>
              <el-input-number v-model="form.rm" :min="1" :max="10" />
              <span class="xy-sep">+</span>
              <span class="split-chip mono">{{ form.r2 }}</span>
              <span class="xy-sep">=</span>
              <span class="split-chip mono" :class="{ 'sum-over': form.r1 + form.rm + form.r2 > 12 }">
                {{ form.r1 + form.rm + form.r2 }}
              </span>
            </div>
          </ParamCard>
          <ParamCard label="口径">
            <el-radio-group v-model="form.mode">
              <el-radio value="keyless">keyless（快）</el-radio>
              <el-radio value="keyed">keyed（top-K 对补 N-key）</el-radio>
            </el-radio-group>
          </ParamCard>
          <el-alert
            v-for="(wmsg, wi) in cutWarnings" :key="wi"
            type="warning" :closable="false" class="cut-warn"
          >{{ wmsg }}</el-alert>
          <div class="combo-note mono">
            已选 δ {{ parsedDeltas.length }} 个 × μ {{ parsedMus.length }} 个 = {{ comboPreview.length }} 组合
          </div>
          <el-table
            v-if="comboRows.length" :data="comboRows"
            size="small" max-height="260" class="combo-preview" :span-method="comboSpanMethod"
          >
            <el-table-column label="Δ_in" width="100">
              <template #default="{ row }">
                <span class="mono">{{ row.deltaSrc ? `${row.deltaSrc.x}/${row.deltaSrc.y}` : '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="λ_out" width="100">
              <template #default="{ row }">
                <span class="mono">{{ row.muSrc ? `${row.muSrc.x}/${row.muSrc.y}` : '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="δ (x/y)">
              <template #default="{ row }"><span class="mono">{{ pretty(row.delta) }}</span></template>
            </el-table-column>
            <el-table-column label="μ (x/y)">
              <template #default="{ row }"><span class="mono">{{ pretty(row.mu) }}</span></template>
            </el-table-column>
            <el-table-column label="p(δ)" width="170">
              <template #default="{ row }">
                <template v-if="row.p !== undefined">
                  <span class="mono">{{ pow2signed(row.p) }}</span>
                  <el-tag size="small" effect="plain" class="src-tag">
                    {{ layerLabel(row.pSource) }}
                  </el-tag>
                </template>
                <span
                  v-else class="mono src-null"
                  title="未导入 p(δ)。默认不做现场精确枚举；可在运行设置显式允许（仅小轮数）"
                >缺 p(δ)</span>
              </template>
            </el-table-column>
            <el-table-column label="q(μ)" width="170">
              <template #default="{ row }">
                <template v-if="row.q !== undefined">
                  <span class="mono">{{ pow2signed(row.q) }}</span>
                  <el-tag size="small" effect="plain" class="src-tag">
                    {{ layerLabel(row.qSource) }}
                  </el-tag>
                </template>
                <span
                  v-else class="mono src-null"
                  title="未导入 q(μ)。默认不做现场精确枚举；可在运行设置显式允许（仅小轮数）"
                >缺 q(μ)</span>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="comboPreview.length" class="table-note">
            p/q 取值：STP = 导入的 trail 聚类（差分 Σ2^-w，线性带符号 Σc；无 coeff 时幅值回退），
            枚举 = ①②精确值。默认不做现场精确枚举；缺少 p/q 时请在运行设置显式允许（仅小轮数）。
          </div>
          <div v-if="comboPreview.length" class="table-note">
            Δ_in/λ_out 相同的组合聚合显示——它们共享同一来源对，可直接对比 |c|。
          </div>
          <div v-if="comboPreview.length > shown" class="combo-note mono">
            预览前 {{ shown }} 条，共 {{ comboPreview.length }} 组合
          </div>
          <el-button type="primary" :loading="running" data-testid="dlr-threecut" @click="submitThreeCut">
            三切计算 p·b·q²
          </el-button>
        </template>

        <template v-if="running">
          <el-progress :percentage="Math.round(progress * 100)" :stroke-width="14" class="prog" />
          <div class="progress-note">
            <template v-if="stageLabel">「{{ stageLabel }}」<template v-if="currentNote"> · {{ currentNote }}</template> · </template>
            已耗时 {{ elapsed.toFixed(0) }}s
            <template v-if="etaSec !== null">，预计还需 ~{{ etaSec }}s</template>
            <template v-else-if="elapsed > 8">，估算中…</template>
          </div>
        </template>
        <el-alert v-if="jobError" :title="jobError" type="error" :closable="false" />
        <DlResearchResult v-if="result" :result="result" :kind="resultKind" />
        <div v-else-if="!running && !jobError" class="empty-state">
          <div class="empty-glyph mono">C = 2⁻ⁿ</div>
          <p>启动后结果在此展示——相关度、δ×μ 组装表与理论值并排对比。</p>
        </div>
      </ConfigCard>

      <!-- ④ 评测对比 -->
      <ConfigCard v-show="activeStep === 4" title="评测对比（文献基线）" card-id="dlr-baseline" :collapsible="false">
        <el-table :data="baselines" size="small">
          <el-table-column prop="rounds" label="轮数" width="60" />
          <el-table-column label="类别" width="90">
            <template #default="{ row }">
              <el-tag :type="(row.kind === 'ours' ? 'success' : row.kind === 'literature' ? 'info' : 'warning') as any" size="small">
                {{ ({ ours: '我方', literature: '文献', calibration: '校准' } as Record<string, string>)[row.kind] }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="source" label="来源" min-width="160" />
          <el-table-column label="配置 (Δ + λ)">
            <template #default="{ row }">
              <span class="mono">
                {{ row.config.dx ? `${row.config.dx}/${row.config.dy} + ${row.config.mx}/${row.config.my}` : '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="|C|" width="110">
            <template #default="{ row }"><span class="mono">2^{{ row.value_power2 }}</span></template>
          </el-table-column>
          <el-table-column prop="note" label="备注" min-width="200" show-overflow-tooltip />
        </el-table>
      </ConfigCard>

      <!-- 结果历史导入对话框：差分 → δ（默认整段 r₁=R），线性 → μ（默认整段 r₂=R） -->
      <ImportTrailsDialog v-model="diffImportOpen" domain="differential"
        @confirm="applyDiffImport" />
      <ImportTrailsDialog v-model="linImportOpen" domain="linear"
        @confirm="applyLinImport" />
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import DlResearchResult from '@/components/results/DlResearchResult.vue'
import ImportTrailsDialog from '@/components/analysis/ImportTrailsDialog.vue'
import {
  discardJob, getBaselines, getJob, getRuntime, listInterruptedJobs,
  packHex, resumeJob, unpackHex, LAYER_SOURCE_LABELS,
  startCorrelate, startDeltaDist, startLinCorr, startThreeCut,
  type BaselineEntry, type CorrelateResult, type DeltaItem, type DeltaRowFE,
  type DlResearchJobStatus, type InterruptedJob, type LayerSource, type LinRowFE,
  type MaskScanResult, type RuntimeInfo, type ThreeCutResult,
} from '@/api/analyze/dlResearch'
import { useResultsStore } from '@/stores/useResultsStore'

const POLL_MS = 2000
const HEX4 = /^[0-9a-fA-F]{1,4}$/

const steps = [
  { n: 1, label: '① 差分候选' },
  { n: 2, label: '② 线性候选' },
  { n: 3, label: '③ 组合计算' },
  { n: 4, label: '④ 评测对比' },
] as const

// 组合计算是主入口（直算=跳过①②）；①②为三切供料（规格 §3）
const activeStep = ref(3)
const computeMode = ref<'correlate' | 'three-cut'>('correlate')

const form = reactive({
  dx: '0211', dy: '0a04',
  mx: '7020', my: '6020',
  lamX: '7020', lamY: '6020',
  r1: 3, rm: 6, r2: 2,
  rounds: 8,
  mode: 'keyless' as 'keyless' | 'keyed',
  n: 100,
})

/** 候选来源两模式并列：自定义输入（表单基准） / 结果历史导入（来源端随 trail） */
const deltaSource = ref<'custom' | 'import'>('custom')
const muSource = ref<'custom' | 'import'>('custom')

/** 导入上下文（记住来源轮数/切点/权重范围；阈值记忆进 deltaThreshold） */
const deltaImportMeta = ref<null | { rounds: number; count: number; weightMin: number; weightMax: number }>(null)
const muImportMeta = ref<null | { rounds: number; count: number; weightMin: number; weightMax: number }>(null)

const deltaThreshold = ref(10)
const deltaManual = ref('')
const muManual = ref('')
/** 引擎精确枚举行（src = 枚举时的 Δ_in/λ_out 快照，改表单不影响已得结果的溯源） */
const deltaRows = ref<(DeltaRowFE & { src: { x: string; y: string } | null })[]>([])
const linRows = ref<(LinRowFE & { src: { x: string; y: string } | null })[]>([])

/** 引擎 delta-dist 结果行 → 候选表（逐行回显 dx/dy；旧结果回退表单快照）。 */
function applyDeltaRows(rows: DeltaRowFE[]) {
  deltaRows.value = rows.map(({ dx, dy, ...rest }) => ({
    ...rest,
    src: dx !== undefined && dy !== undefined ? { x: dx, y: dy } : { x: form.dx, y: form.dy },
  }))
}

/** 引擎 lin-corr 结果行 → 候选表（逐行回显 lam；旧结果回退表单快照）。 */
function applyLinRows(rows: (LinRowFE & { lam?: string })[]) {
  linRows.value = rows.map(({ lam, ...rest }) => ({
    ...rest,
    src: lam ? unpackHex(lam) : { x: form.lamX, y: form.lamY },
  }))
}
/** 枚举/补全时的配置快照（表格上方展示，回答「这些结果是怎么来的」） */
const deltaEnumCaption = ref('')
const linEnumCaption = ref('')
/** 从结果历史导入的候选（trail 权重 + 来源切点 + 来源 Δ_in/λ_out） */
const importedDeltas = ref<{
  delta: string; weight: number; cut: number; src: { x: string; y: string } | null
  p?: number; count?: number
}[]>([])
const importedMus = ref<{
  mu: string; weight: number; cut: number; src: { x: string; y: string } | null
  qStp?: number; qAbs?: number; count?: number; signed?: boolean
}[]>([])
const diffImportOpen = ref(false)
const linImportOpen = ref(false)
const selectedDeltas = ref<string[]>([])
const selectedMus = ref<string[]>([])
const baselines = ref<BaselineEntry[]>([])

// 并发 worker：1..CPU；初始值取后端 default_jobs，用户改后记忆在 localStorage
const runtimeInfo = ref<RuntimeInfo>({ cpu_count: 0, default_jobs: 4, max_jobs: 32 })
const runtimeJobs = ref(4)
/** 默认不在三切里现场精确枚举 p/q；仅小轮数调试时显式允许 */
const allowLayerEnum = ref(false)
/** 三切整段真值 C：0 = 全部来源对（默认）；>0 = 最多计算的对数 */
const maxTotalPairs = ref(0)
watch(runtimeJobs, (v) => {
  if (v >= 1) localStorage.setItem('dlr_jobs', String(v))
})
watch(maxTotalPairs, (v) => {
  if (Number.isInteger(v) && v >= 0) localStorage.setItem('dlr_max_total_pairs', String(v))
})

// 未完成作业（后端重启后遗留；Phase 2A 只有 correlate 可继续）
const interruptedJobs = ref<InterruptedJob[]>([])
const interruptedLoading = ref(false)
const interruptedError = ref('')

type SrcMeta = { x: string; y: string } | null

const srcKey = (s: SrcMeta) => (s ? `${s.x}/${s.y}` : '—')

/** ① 的合并候选表：引擎精确枚举（Pr）∪ 历史导入（trail 权重）。
 *  行身份 = (来源 Δ_in, δ)：同源同 δ 合并两列取长；不同来源的分组连续排列，
 *  供表格首列按 Δ_in 合并单元格（span-method 要求同组相邻）。 */
const deltaCandidates = computed(() => {
  type Row = { delta: string; src: SrcMeta; prob?: number; weight?: number; p?: number; count?: number }
  const groups = new Map<string, Row[]>()
  const push = (key: string, row: Row) => {
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(row)
  }
  for (const r of deltaRows.value) {
    push(`${srcKey(r.src)}|${r.delta}`, { delta: r.delta, src: r.src, prob: r.prob })
  }
  for (const r of importedDeltas.value) {
    const key = `${srcKey(r.src)}|${r.delta}`
    const g = groups.get(key)
    if (g) {
      g[0]!.weight = r.weight
      g[0]!.p = r.p
      g[0]!.count = r.count
    } else {
      push(key, { delta: r.delta, src: r.src, weight: r.weight, p: r.p, count: r.count })
    }
  }
  return [...groups.values()].flat()
})

const muCandidates = computed(() => {
  type Row = {
    mu: string; src: SrcMeta; q?: number; qStp?: number; qAbs?: number
    weight?: number; count?: number; signed?: boolean
  }
  const groups = new Map<string, Row[]>()
  const push = (key: string, row: Row) => {
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(row)
  }
  for (const r of linRows.value) {
    push(`${srcKey(r.src)}|${r.mu}`, { mu: r.mu, src: r.src, q: r.q })
  }
  for (const r of importedMus.value) {
    const key = `${srcKey(r.src)}|${r.mu}`
    const g = groups.get(key)
    if (g) {
      g[0]!.weight = r.weight
      g[0]!.qStp = r.qStp
      g[0]!.qAbs = r.qAbs
      g[0]!.count = r.count
      g[0]!.signed = r.signed
    } else {
      push(key, { mu: r.mu, src: r.src, weight: r.weight, qStp: r.qStp,
        qAbs: r.qAbs, count: r.count, signed: r.signed })
    }
  }
  return [...groups.values()].flat()
})

/** 首列（Δ_in/λ_out）按来源合并单元格：同组首行 rowspan=组大小，其余 0。
 *  注意：Element Plus 对 spanMethod 返回 {} 会当作隐藏（rowspan undefined），
 *  默认格必须显式返回 {rowspan:1, colspan:1}。 */
const SPAN_DEFAULT = { rowspan: 1, colspan: 1 }

function makeSrcSpan(rowsGetter: () => { src: SrcMeta }[]) {
  return ({ rowIndex, columnIndex }: { rowIndex: number; columnIndex: number }) => {
    if (columnIndex !== 0) return SPAN_DEFAULT
    const rows = rowsGetter()
    const same = (a: { src: SrcMeta }, b: { src: SrcMeta }) => srcKey(a.src) === srcKey(b.src)
    if (rowIndex > 0 && same(rows[rowIndex - 1]!, rows[rowIndex]!)) return { rowspan: 0, colspan: 0 }
    let span = 1
    while (rowIndex + span < rows.length && same(rows[rowIndex + span]!, rows[rowIndex]!)) span++
    return { rowspan: span, colspan: 1 }
  }
}
const deltaSpanMethod = makeSrcSpan(() => deltaCandidates.value)
const muSpanMethod = makeSrcSpan(() => muCandidates.value)

/** 来源权重单元格：导入 trail → 2^-w；引擎枚举 → 「枚举」（无 trail 权重可言）。 */
function weightCell(row: { weight?: number; prob?: number; q?: number; count?: number }): string {
  if (row.weight !== undefined) {
    return `2^-${row.weight}${row.count ? `（${row.count} 条 trail）` : ''}`
  }
  if (row.prob !== undefined || row.q !== undefined) return '枚举'
  return '—'
}

/** Pr/q 的 2 的幂形式（研究惯例，与 trail 权重 2^-w 同一口径）；原始值悬停可见。 */
function pow2signed(v: number): string {
  if (v === 0) return '0'
  const sign = v < 0 ? '-' : ''
  return `${sign}2^${Math.log2(Math.abs(v)).toFixed(2)}`
}

const deltaRunning = ref(false)
const linRunning = ref(false)
const running = ref(false)
const progress = ref(0)
const elapsed = ref(0)
const currentStage = ref<string | null>(null)
const currentNote = ref<string | null>(null)
const deltaError = ref('')
const linError = ref('')
const jobError = ref('')
const result = ref<CorrelateResult | ThreeCutResult | MaskScanResult | null>(null)
const resultKind = ref<'correlate' | 'three-cut' | 'mask-scan'>('correlate')
/** 本次作业的轮数（提交时定格，写进历史；correlate=总轮数，three-cut=r1+rm+r2） */
const jobRounds = ref(0)

/** 引擎 stage 事件 → 中文阶段名（与 backend/engine cmd 注释一致）。 */
const STAGE_LABELS: Record<string, string> = {
  sample: '抽样定候选',
  count: '全量精确计数',
  scan: '全枚举扫描',
  p: '差分层计数',
  q: '线性层相关',
  b: '中段相关度',
  c_total: '整段真值',
  keyed: '密钥批次',
}

const stageLabel = computed(() =>
  currentStage.value ? (STAGE_LABELS[currentStage.value] ?? currentStage.value) : null)

/** 中断作业列表里的原始 stage 名 → 中文（与进度行同口径）。 */
function stageName(s?: string | null): string {
  return s ? (STAGE_LABELS[s] ?? s) : ''
}

/** 进度 >0 后按当前速率外推；尚未有进度事件时返回 null（显示「估算中…」）。 */
const etaSec = computed(() => {
  if (progress.value > 0.02) {
    return Math.max(1, Math.round((elapsed.value * (1 - progress.value)) / progress.value))
  }
  return null
})

let timer: ReturnType<typeof setInterval> | null = null
let startedAt = 0

function stopPolling() {
  if (timer !== null) { clearInterval(timer); timer = null }
}
onBeforeUnmount(stopPolling)

onMounted(async () => {
  try {
    baselines.value = (await getBaselines()).entries
  } catch { /* 基线加载失败不阻塞页面 */ }
  try {
    const info = await getRuntime()
    runtimeInfo.value = info
    const saved = Number(localStorage.getItem('dlr_jobs') || '')
    runtimeJobs.value = Number.isFinite(saved) && saved >= 1
      ? Math.min(saved, info.max_jobs)
      : info.default_jobs
    const savedPairs = localStorage.getItem('dlr_max_total_pairs')
    if (savedPairs !== null) {
      const n = Number(savedPairs)
      if (Number.isInteger(n) && n >= 0) maxTotalPairs.value = n
    }
  } catch {
    /* 运行设置加载失败时保留保守回退值 */
  }
  await refreshInterrupted()
})

function fmtTime(iso?: string): string {
  if (!iso) return '-'
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString('zh-CN', { hour12: false })
}

async function refreshInterrupted() {
  interruptedLoading.value = true
  try {
    interruptedJobs.value = await listInterruptedJobs()
  } catch (e) {
    interruptedError.value = e instanceof Error ? e.message : '加载未完成作业失败'
  } finally {
    interruptedLoading.value = false
  }
}

async function resumeInterrupted(job: InterruptedJob) {
  interruptedError.value = ''
  const panelKind = job.subcommand === 'correlate' || job.subcommand === 'three-cut'
    || job.subcommand === 'mask-scan'
  const candidateKind = job.subcommand === 'delta-dist' || job.subcommand === 'lin-corr'
  if (!panelKind && !candidateKind) {
    interruptedError.value = `${job.subcommand} 尚未支持断点续跑`
    return
  }
  try {
    const id = await resumeJob(job.job_id, runtimeJobs.value)
    interruptedJobs.value = interruptedJobs.value.filter(j => j.job_id !== id)

    if (panelKind) {
      // ③ 直算 / 三切 / 掩码扫描：结果进主面板与历史
      const kind = job.subcommand as 'correlate' | 'three-cut' | 'mask-scan'
      resultKind.value = kind
      jobRounds.value = job.rounds ?? 0
      running.value = true
      startPolling(id, kind)
      return
    }

    // ①② 候选作业：等完成后回填 δ/μ 候选表
    const isDelta = job.subcommand === 'delta-dist'
    if (isDelta) deltaRunning.value = true
    else linRunning.value = true
    try {
      const done = await waitFor(id)
      const rows = (done.result as { rows?: any[] } | null)?.rows ?? []
      if (isDelta) applyDeltaRows(rows as DeltaRowFE[])
      else applyLinRows(rows as (LinRowFE & { lam?: string })[])
    } catch (e) {
      const msg = e instanceof Error ? e.message : '续跑失败'
      if (isDelta) deltaError.value = msg
      else linError.value = msg
    } finally {
      deltaRunning.value = false
      linRunning.value = false
    }
  } catch (e) {
    interruptedError.value = e instanceof Error ? e.message : '续跑失败'
  }
}

async function discardInterrupted(job: InterruptedJob) {
  interruptedError.value = ''
  try {
    await discardJob(job.job_id)
    interruptedJobs.value = interruptedJobs.value.filter(j => j.job_id !== job.job_id)
  } catch (e) {
    interruptedError.value = e instanceof Error ? e.message : '丢弃失败'
  }
}

function pretty(hex8: string): string {
  const { x, y } = unpackHex(hex8)
  return `${x}/${y}`
}

const parsedDeltas = computed(() =>
  deltaManual.value.trim() ? deltaManual.value.trim().split(/\s+/) : selectedDeltas.value)
const parsedMus = computed(() =>
  muManual.value.trim() ? muManual.value.trim().split(/\s+/) : selectedMus.value)

/** 三切组合预览：候选项（逐来源）×候选项 的笛卡尔积，按 (Δ_in, λ_out) 聚合排列，只展示前 50 条。 */
const shown = 50
interface ComboRow {
  delta: string; mu: string
  deltaWeight?: number; muWeight?: number
  deltaProb?: number; muQ?: number
  /** 预览时 p/q 的取值与来源（精确值优先，其次导入聚类；都无则留空，默认不现场枚举） */
  p?: number; pSource?: 'stp' | 'exact'
  q?: number; qSource?: 'stp' | 'exact'
  deltaSrc: SrcMeta; muSrc: SrcMeta
}

/** 来源标签：模板里的 el-table row 是 any，收口成一次安全索引。 */
function layerLabel(src: unknown): string {
  return LAYER_SOURCE_LABELS[src as LayerSource] ?? '现场'
}

/** p/q 取值：①②精确值优先，其次导入的 trail 聚类；都无则留空（默认不现场枚举）。 */
function pOf(d: { prob?: number; p?: number; weight?: number }): { p?: number; pSource?: 'stp' | 'exact' } {
  if (typeof d.prob === 'number') return { p: d.prob, pSource: 'exact' }
  if (typeof d.p === 'number') return { p: d.p, pSource: 'stp' } // 多 trail 聚类
  if (typeof d.weight === 'number') return { p: 2 ** -d.weight, pSource: 'stp' }
  return {}
}
function qOf(m: { q?: number; qStp?: number; weight?: number }): { q?: number; qSource?: 'stp' | 'exact' } {
  if (typeof m.q === 'number') return { q: m.q, qSource: 'exact' }
  if (typeof m.qStp === 'number') return { q: m.qStp, qSource: 'stp' } // 带符号聚类
  if (typeof m.weight === 'number') return { q: 2 ** -m.weight, qSource: 'stp' }
  return {}
}

/** 选中值 → 候选项（逐来源）：δ 用 deltaCandidates、μ 用 muCandidates，无候选行的手填值回退表单基准 */
function expandDeltaItems(values: string[]): {
  delta: string; src: SrcMeta; weight?: number; prob?: number; p?: number
}[] {
  const wanted = new Set(values)
  const out: { delta: string; src: SrcMeta; weight?: number; prob?: number; p?: number }[] = []
  for (const r of deltaCandidates.value) {
    if (!wanted.has(r.delta)) continue
    out.push({ delta: r.delta, src: r.src, weight: r.weight, prob: r.prob, p: r.p })
  }
  for (const v of values) {
    if (!out.some((o) => o.delta === v)) {
      out.push({ delta: v, src: { x: form.dx, y: form.dy } })
    }
  }
  return out
}
function expandMuItems(values: string[]): {
  mu: string; src: SrcMeta; weight?: number; q?: number; qStp?: number
}[] {
  const wanted = new Set(values)
  const out: { mu: string; src: SrcMeta; weight?: number; q?: number; qStp?: number }[] = []
  for (const r of muCandidates.value) {
    if (!wanted.has(r.mu)) continue
    out.push({ mu: r.mu, src: r.src, weight: r.weight, q: r.q, qStp: r.qStp })
  }
  for (const v of values) {
    if (!out.some((o) => o.mu === v)) {
      out.push({ mu: v, src: { x: form.lamX, y: form.lamY } })
    }
  }
  return out
}

const comboPreview = computed<ComboRow[]>(() => {
  const dItems = expandDeltaItems(parsedDeltas.value)
  const mItems = expandMuItems(parsedMus.value)
  const rows: ComboRow[] = []
  for (const d of dItems) {
    for (const m of mItems) {
      rows.push({
        delta: d.delta, mu: m.mu,
        deltaWeight: d.weight, muWeight: m.weight,
        deltaProb: d.prob, muQ: m.q,
        ...pOf(d), ...qOf(m),
        deltaSrc: d.src, muSrc: m.src,
      })
    }
  }
  // 按 (Δ_in, λ_out) 聚合排列：同来源对的组合相邻，δ/μ 顺序保持
  const key = (r: ComboRow) => `${srcKey(r.deltaSrc)}|${srcKey(r.muSrc)}`
  const order = new Map<string, number>()
  for (const r of rows) {
    if (!order.has(key(r))) order.set(key(r), order.size)
  }
  return rows.sort((a, b) => order.get(key(a))! - order.get(key(b))!)
})

/** 预览表只渲染前 shown 条；span 合并也基于同一份切片，避免末行 rowspan 越界。 */
const comboRows = computed(() => comboPreview.value.slice(0, shown))

/** 组合表两级聚合：Δ_in 列按同来源合并；λ_out 列按同 (Δ_in, λ_out) 对合并。 */
const comboSpanMethod = ({ rowIndex, columnIndex }: { rowIndex: number; columnIndex: number }) => {
  if (columnIndex !== 0 && columnIndex !== 1) return SPAN_DEFAULT
  const rows = comboRows.value
  const sameD = (a: ComboRow, b: ComboRow) => srcKey(a.deltaSrc) === srcKey(b.deltaSrc)
  const samePair = (a: ComboRow, b: ComboRow) =>
    srcKey(a.deltaSrc) === srcKey(b.deltaSrc) && srcKey(a.muSrc) === srcKey(b.muSrc)
  if (rowIndex > 0) {
    const prev = rows[rowIndex - 1]!, cur = rows[rowIndex]!
    if (columnIndex === 0 && sameD(prev, cur)) return { rowspan: 0, colspan: 0 }
    if (samePair(prev, cur)) return { rowspan: 0, colspan: 0 }
  }
  const same = columnIndex === 0 ? sameD : samePair
  let span = 1
  while (rowIndex + span < rows.length && same(rows[rowIndex]!, rows[rowIndex + span]!)) span++
  return { rowspan: span, colspan: 1 }
}

/** 导入候选的来源轮数与当前切分不一致 → p/q 大概率全 0（δ 是特定轮边界上的值）。
 *  导入时会自动对齐 r₁/r₂，这里只拦「对齐之后又被手改」的情况。 */
const cutWarnings = computed(() => {
  const out: string[] = []
  const sortedCuts = (cuts: Set<number>) => [...cuts].sort((a, b) => a - b).join('/')
  const dCut = new Set(importedDeltas.value.map((d) => d.cut))
  // 多来源并存时，只要「有任一来源轮数 ≠ r₁」就必须告警；只判断「有没有一个相等」
  // 会漏掉混合导入（5 轮 + 4 轮、r₁=4）时 5 轮来源静默算出 p=0 的情况。
  if (dCut.size && (dCut.size > 1 || !dCut.has(form.r1))) {
    out.push(`导入的 δ 来自 ${sortedCuts(dCut)} 轮的 trail，当前 r₁=${form.r1}——轮数不一致的来源在该边界计数为 0（p 全 0）`)
  }
  const mCut = new Set(importedMus.value.map((m) => m.cut))
  if (mCut.size && (mCut.size > 1 || !mCut.has(form.r2))) {
    out.push(`导入的 μ 来自 ${sortedCuts(mCut)} 轮的 trail，当前 r₂=${form.r2}——轮数不一致的来源相关度多为 0（q 全 0）`)
  }
  return out
})

async function poll(jobId: string, kind: 'correlate' | 'three-cut' | 'mask-scan') {
  const st: DlResearchJobStatus = await getJob(jobId)
  progress.value = st.progress
  elapsed.value = (Date.now() - startedAt) / 1000
  currentStage.value = st.stage ?? null
  currentNote.value = st.note ?? null
  if (st.status === 'done') {
    stopPolling()
    running.value = false
    resultKind.value = kind
    result.value = st.result as unknown as CorrelateResult
    useResultsStore().addDlResearch({
      kind, rounds: jobRounds.value,
      result: st.result as unknown as CorrelateResult,
    })
  } else if (st.status === 'error') {
    stopPolling()
    running.value = false
    jobError.value = st.error || '作业失败'
  }
}

function startPolling(jobId: string, kind: 'correlate' | 'three-cut' | 'mask-scan') {
  stopPolling()
  startedAt = Date.now()
  elapsed.value = 0
  progress.value = 0
  currentStage.value = null
  currentNote.value = null
  timer = setInterval(() => void poll(jobId, kind).catch((e) => {
    stopPolling(); running.value = false
    jobError.value = e instanceof Error ? e.message : '查询作业失败'
  }), POLL_MS)
  void poll(jobId, kind)
}

function apiError(e: unknown): string {
  return (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    || (e instanceof Error ? e.message : '启动作业失败')
}

async function submitCorrelate() {
  jobError.value = ''
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy) || !HEX4.test(form.mx) || !HEX4.test(form.my)) {
    jobError.value = '差分/掩码必须是 1-4 位十六进制'
    return
  }
  running.value = true
  progress.value = 0
  result.value = null
  jobRounds.value = form.rounds
  try {
    const jobId = await startCorrelate({
      inputDiff: { x: form.dx, y: form.dy },
      mask: { x: form.mx, y: form.my },
      rounds: form.rounds, mode: form.mode,
      n: form.mode === 'keyed' ? form.n : undefined,
      includeTheory: true,
      jobs: runtimeJobs.value,
    })
    startPolling(jobId, 'correlate')
  } catch (e) {
    running.value = false
    jobError.value = apiError(e)
  }
}

async function submitThreeCut() {
  jobError.value = ''
  const deltas = parsedDeltas.value
  const mus = parsedMus.value
  if (!deltas.length) { jobError.value = 'δ 列表为空（先在①填或选）'; return }
  if (!mus.length) { jobError.value = 'μ 列表为空（先在②填或选）'; return }
  if (form.r1 + form.rm + form.r2 > 12) { jobError.value = 'r1+rm+r2 超过 12'; return }
  running.value = true
  progress.value = 0
  result.value = null
  jobRounds.value = form.r1 + form.rm + form.r2
  try {
    // 逐候选项携带来源端：δ 按其来源 Δ_in 计 p，μ 按其来源 λ_out 计 q；
    // 无候选行的手填值回退表单基准
    // p/q 优先用①②的精确值，其次导入的 trail 聚类；都没有则留空（默认不现场枚举）
    const deltaItems = expandDeltaItems(deltas)
      .map(d => ({
        dx: d.src?.x ?? form.dx, dy: d.src?.y ?? form.dy, delta: d.delta,
        ...pOf(d),
      }))
    const muItems = expandMuItems(mus)
      .map(m => ({
        lam: m.src ? packHex(m.src.x, m.src.y) : packHex(form.lamX, form.lamY), mu: m.mu,
        ...qOf(m),
      }))
    if (!allowLayerEnum.value) {
      const missingP = deltaItems.some(it => it.p === undefined)
      const missingQ = muItems.some(it => it.q === undefined)
      if (missingP || missingQ) {
        jobError.value = '有候选缺少 p/q（STP 聚类或精确值）；三层方法默认不做现场精确枚举。请从结果历史导入，或在运行设置里显式允许小轮数现场枚举。'
        running.value = false
        return
      }
    }
    const jobId = await startThreeCut({
      r1: form.r1, rm: form.rm, r2: form.r2,
      deltaItems, muItems,
      mode: form.mode,
      maxTotalPairs: maxTotalPairs.value,
      n: form.mode === 'keyed' ? form.n : undefined,
      jobs: runtimeJobs.value,
    })
    startPolling(jobId, 'three-cut')
  } catch (e) {
    running.value = false
    jobError.value = apiError(e)
  }
}

/** 手填 δ（优先）或自动候选/导入的 δ；空列表 = 无显式候选 */
const explicitDeltas = computed(() => {
  const manual = deltaManual.value.trim()
  if (manual) return manual.split(/\s+/)
  return selectedDeltas.value
})

async function submitDeltaDist() {
  deltaError.value = ''
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy)) { deltaError.value = 'Δ_in 非法'; return }
  deltaRunning.value = true
  deltaRows.value = []
  try {
    // 候选两来源并列，各按各的基准计数：
    // - 导入/自动候选 → 逐条按其来源 trail 的 Δ_in（items 模式）
    // - 手填 δ / 抽样枚举 → 表单的 Δ_in
    const deltas = explicitDeltas.value
    let jobId: string
    if (deltas.length) {
      const wanted = new Set(deltas)
      const byDelta = new Map<string, { src: SrcMeta }[]>()
      for (const r of deltaCandidates.value) {
        if (!wanted.has(r.delta)) continue
        const list = byDelta.get(r.delta) ?? []
        list.push(r)
        byDelta.set(r.delta, list)
      }
      const items: DeltaItem[] = []
      for (const d of deltas) {
        const rows = byDelta.get(d)
        if (!rows?.length) {
          items.push({ dx: form.dx, dy: form.dy, delta: d })
          continue
        }
        for (const r of rows) {
          items.push({ dx: r.src?.x ?? form.dx, dy: r.src?.y ?? form.dy, delta: d })
        }
      }
      jobId = await startDeltaDist(
        { x: form.dx, y: form.dy }, form.r1, 64, deltaThreshold.value,
        { items, jobs: runtimeJobs.value })
      const ownSrc = items.every(it => it.dx === form.dx && it.dy === form.dy)
      deltaEnumCaption.value = ownSrc
        ? `精确计数：Δ_in ${form.dx}/${form.dy} · r₁=${form.r1} · 指定 δ ${items.length} 个（与 STP 权重并排）`
        : `精确计数：r₁=${form.r1} · ${items.length} 个 δ 各按其来源 Δ_in 计数（与 STP 权重并排）`
    } else {
      jobId = await startDeltaDist(
        { x: form.dx, y: form.dy }, form.r1, 64, deltaThreshold.value,
        { jobs: runtimeJobs.value })
      deltaEnumCaption.value = `枚举配置：Δ_in ${form.dx}/${form.dy} · r₁=${form.r1} · Pr ≥ 2^-${deltaThreshold.value}`
    }
    const done = await waitFor(jobId)
    applyDeltaRows((done.result as { rows?: DeltaRowFE[] })?.rows ?? [])
    if (!deltas.length) {
      // 抽样枚举模式：默认选中引擎候选前 8；显式计数模式保持用户选择不动（幂等重算）
      selectedDeltas.value = deltaRows.value.slice(0, 8).map((r) => r.delta)
    }
  } catch (e) {
    deltaError.value = e instanceof Error ? e.message : 'δ 枚举失败'
  } finally {
    deltaRunning.value = false
  }
}

/** 手填 μ（优先）或自动候选/导入的 μ；空列表 = 无显式候选 */
const explicitMus = computed(() => {
  const manual = muManual.value.trim()
  if (manual) return manual.split(/\s+/)
  return selectedMus.value
})

async function submitLinCorr() {
  linError.value = ''
  if (!HEX4.test(form.lamX) || !HEX4.test(form.lamY)) { linError.value = 'λ_out 非法'; return }
  const mus = explicitMus.value
  if (!mus.length) { linError.value = 'μ 列表为空（手填或从结果历史导入）'; return }
  linRunning.value = true
  linRows.value = []
  try {
    // 逐候选取其来源 λ_out（导入行自带；手填 μ 用表单 λ）
    const wanted = new Set(mus)
    const byMu = new Map<string, { src: SrcMeta }[]>()
    for (const r of muCandidates.value) {
      if (!wanted.has(r.mu)) continue
      const list = byMu.get(r.mu) ?? []
      list.push(r)
      byMu.set(r.mu, list)
    }
    const items: { lam: string; mu: string }[] = []
    for (const m of mus) {
      const rows = byMu.get(m)
      if (!rows?.length) {
        items.push({ lam: packHex(form.lamX, form.lamY), mu: m })
        continue
      }
      for (const r of rows) {
        items.push({ lam: r.src ? packHex(r.src.x, r.src.y) : packHex(form.lamX, form.lamY), mu: m })
      }
    }
    const jobId = await startLinCorr(
      mus, packHex(form.lamX, form.lamY), form.r2,
      { items, jobs: runtimeJobs.value })
    const ownSrc = items.every(it => it.lam === packHex(form.lamX, form.lamY))
    linEnumCaption.value = ownSrc
      ? `精确补全：λ_out ${form.lamX}/${form.lamY} · r₂=${form.r2} · 指定 μ ${items.length} 个（与 STP 权重并排）`
      : `精确补全：r₂=${form.r2} · ${items.length} 个 μ 各按其来源 λ_out 计算（与 STP 权重并排）`
    const done = await waitFor(jobId)
    applyLinRows((done.result as { rows?: (LinRowFE & { lam?: string })[] })?.rows ?? [])
  } catch (e) {
    linError.value = e instanceof Error ? e.message : 'q 补全失败'
  } finally {
    linRunning.value = false
  }
}

/** ①②的小作业同步等待（分钟级，与③共用同一个作业槽）。 */
function waitFor(jobId: string): Promise<DlResearchJobStatus> {
  return new Promise((resolve, reject) => {
    let t: ReturnType<typeof setInterval> | null = null
    const stop = () => { if (t !== null) { clearInterval(t); t = null } }
    const check = async () => {
      try {
        const st = await getJob(jobId)
        if (st.status === 'done') { stop(); resolve(st) }
        else if (st.status === 'error') { stop(); reject(new Error(st.error || '作业失败')) }
      } catch (e) { stop(); reject(e as Error) }
    }
    t = setInterval(() => void check(), POLL_MS)
    void check()  // 立即查一次，续跑/短作业不必等 2s
  })
}

/** 差分结果导入：切到导入模式，δ 边界 = 来源轮数（无切点概念），r₁ 对齐来源轮数，
 *  阈值记忆 = 最小 trail 权重；初始端一致时自动带 Δ_in */
function applyDiffImport(payload: {
  values: string[]
  candidates: {
    packed: string; weight: number; src: { x: string; y: string } | null
    p?: number; count?: number
  }[]
  meta: { x: string; y: string } | null
  rounds: number
}) {
  deltaManual.value = '' // 导入优先于手填
  const incoming = payload.candidates
    .map(c => ({ delta: c.packed, weight: c.weight, p: c.p, count: c.count,
      cut: payload.rounds, src: c.src }))
  // 同来源端（同 Δ_in）重导替换、异来源端追加——支持多个差分结果并排比较
  const ks = new Set(incoming.map(r => srcKey(r.src)))
  importedDeltas.value = [...importedDeltas.value.filter((r) => !ks.has(srcKey(r.src))), ...incoming]
  selectedDeltas.value = payload.values
  deltaSource.value = 'import'
  form.r1 = payload.rounds
  const ws = incoming.map(r => r.weight)
  deltaImportMeta.value = {
    rounds: payload.rounds,
    count: incoming.length,
    weightMin: Math.min(...ws),
    weightMax: Math.max(...ws),
  }
  deltaThreshold.value = Math.min(20, Math.max(0, Math.min(...ws)))
  if (payload.meta) {
    form.dx = payload.meta.x
    form.dy = payload.meta.y
  }
}

/** 线性结果导入：μ 边界 = trail 输入掩码，r₂ 对齐来源轮数；一致时自动带 λ_out */
function applyLinImport(payload: {
  values: string[]
  candidates: {
    packed: string; weight: number; src: { x: string; y: string } | null
    q?: number; qAbs?: number; count?: number; signed?: boolean
  }[]
  meta: { x: string; y: string } | null
  rounds: number
}) {
  muManual.value = ''
  const incoming = payload.candidates
    .map(c => ({ mu: c.packed, weight: c.weight, qStp: c.q, qAbs: c.qAbs,
      count: c.count, signed: c.signed, cut: payload.rounds, src: c.src }))
  const ks = new Set(incoming.map(r => srcKey(r.src)))
  importedMus.value = [...importedMus.value.filter((r) => !ks.has(srcKey(r.src))), ...incoming]
  selectedMus.value = payload.values
  muSource.value = 'import'
  form.r2 = payload.rounds
  const ws = incoming.map(r => r.weight)
  muImportMeta.value = {
    rounds: payload.rounds,
    count: incoming.length,
    weightMin: Math.min(...ws),
    weightMax: Math.max(...ws),
  }
  if (payload.meta) {
    form.lamX = payload.meta.x
    form.lamY = payload.meta.y
  }
}

defineExpose({
  activeStep, form, selectedDeltas, selectedMus,
  submitCorrelate, submitThreeCut,
  applyDiffImport, applyLinImport,
})
</script>

<style scoped lang="scss">
.interrupted-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}

.interrupted-note {
  font-size: 11.5px;
  color: var(--text-muted, #94a3b8);
}

.interrupted-summary {
  margin-left: 6px;
}

.interrupted-stage {
  font-size: 11px;
  color: var(--text-muted, #94a3b8);
}

.run-settings {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: -2px 0 10px;
  font-size: 12px;
  color: var(--text-secondary, #475569);

  .run-label {
    font-weight: 600;
    color: var(--text-primary, #1f2937);
    white-space: nowrap;
  }

  .run-hint {
    color: var(--text-muted, #94a3b8);
  }

  .run-check {
    margin-left: 4px;
    font-size: 12px;
  }

  :deep(.el-input-number) {
    width: 92px;
  }
}

.step-nav {
  display: inline-flex;
  gap: 2px;
  padding: 2px;
  margin-bottom: 10px;
  background: #edece7;
  border: 1px solid rgba(20, 31, 29, 0.1);
  border-radius: 8px;
  box-shadow: inset 0 1px 2px rgba(20, 31, 29, 0.05);

  .step-btn {
    display: inline-flex;
    align-items: center;
    padding: 5px 12px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--text-secondary);
    font-size: 12.5px;
    cursor: pointer;
    transition:
      color 150ms ease,
      background-color 150ms ease,
      box-shadow 150ms ease;

    &.is-active {
      color: #0f3d37;
      background: #fff;
      font-weight: 600;
      box-shadow:
        0 1px 2px rgba(17, 60, 54, 0.1),
        0 0 0 1px rgba(13, 148, 136, 0.22);
    }

    &.is-done {
      color: #0d9488;
    }

    &.is-done.is-active {
      color: #0f3d37;
    }
  }
}

// ①② 自定义输入：短参数两列紧凑排列，避免一个一个竖着堆
.custom-form {
  display: grid;
  grid-template-columns: 240px 140px 140px;
  column-gap: 24px;
  row-gap: 10px;
  justify-content: start;
  align-items: start;
  margin-bottom: 4px;

  :deep(.param-card) {
    margin-bottom: 0;
  }

  &.two-col {
    grid-template-columns: 240px 140px;
  }

  @media (max-width: 720px) {
    grid-template-columns: 1fr;

    &.two-col {
      grid-template-columns: 1fr;
    }
  }
}

.xy-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.btn-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 10px 0 12px;

  :deep(.el-button) {
    height: 32px;
    padding: 0 14px;
    font-size: 12.5px;
    border-radius: 7px;
  }

  // 枚举/导入这类次级动作：软青色描边，与主提交按钮区分
  :deep(.el-button:not(.el-button--primary)) {
    color: #0f766e;
    border-color: rgba(13, 148, 136, 0.35);
    background: #f0fdfa;

    &:hover {
      color: #115e59;
      border-color: #0d9488;
      background: #ccfbf1;
    }
  }
}

.xy-sep {
  color: var(--text-secondary);
}

.xy-gap {
  margin: 0 8px;
  color: var(--text-secondary);
}

.mode-switch {
  margin-bottom: 16px;

  // 分段控件统一成青绿色，替换 Element 默认的亮蓝
  :deep(.el-radio-button__inner) {
    padding: 6px 12px;
    font-size: 12.5px;
    color: #475569;
    background: #fff;
    border-color: #d6d3d1;
    box-shadow: none;
  }

  :deep(.el-radio-button.is-active .el-radio-button__inner) {
    color: #0f3d37;
    background: #ccfbf1;
    border-color: #0d9488;
    font-weight: 600;
    box-shadow: none;
  }
}

.mono {
  font-family: var(--font-mono, monospace);
  font-variant-numeric: tabular-nums;
}

// 数字输入与 hex 输入定宽：紧凑工业式；步进按钮隐藏（直接键入）
:deep(.el-input-number) {
  width: 120px;
  flex: none;

  .el-input-number__decrease,
  .el-input-number__increase {
    display: none;
  }

  .el-input__inner {
    text-align: left;
    font-variant-numeric: tabular-nums;
  }
}

.xy-row :deep(.el-input) {
  width: 86px;
  flex: none;
}

.combo-note {
  margin: 8px 0;
  font-size: 12px;
  color: var(--text-secondary);
}

.selected-note {
  margin: 8px 0;
  font-size: 12px;
  color: var(--text-secondary);
  word-break: break-all;
}

// ①② 候选来源模式行：并列选择（自定义输入 / 结果历史导入）
.source-row {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;

  .source-lbl {
    font-size: 12.5px;
    font-weight: 600;
    color: #52605d;
    white-space: nowrap;
  }
}

// 导入上下文行：状态条（明显区别于注释的弱化灰）
.import-context {
  display: inline-block;
  padding: 5px 10px;
  margin: 2px 0 8px;
  background: #eef4f2;
  border: 1px solid rgba(13, 148, 136, 0.28);
  border-radius: 6px;
  font-size: 12px;
  color: #0f3d37;
}

// ①② 候选表：枚举配置快照 + 图例说明 + 无来源占位
// 层级：状态行(enum-note) 深于 说明(table-note/selected-note) 弱灰
.enum-note,
.table-note {
  margin: 6px 0;
  font-size: 12px;
  color: var(--text-secondary);
}

.enum-note {
  color: #3d4a47;
  font-weight: 500;
}

.table-note {
  font-size: 11.5px;
  color: var(--text-muted, #94a3b8);
}

.src-null {
  color: var(--text-muted, #94a3b8);
}

.src-tag {
  margin-left: 4px;
}

// ③ 切分行：r₁/r₂ 只读派生值（芯片），只有 r_m 可编辑
// 芯片与输入框同高（32px）同视觉重量，值居中深色
.split-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 32px;
  min-width: 48px;
  padding: 0 10px;
  background: #f6f5f1;
  border: 1px solid rgba(20, 31, 29, 0.14);
  border-radius: 6px;
  font-size: 13px;
  color: #14201d;

  &.sum-over {
    color: #b42318;
    border-color: rgba(180, 35, 24, 0.4);
    background: rgba(180, 35, 24, 0.05);
  }
}

.split-row {
  gap: 8px;

  :deep(.el-input-number) {
    width: 72px;
    flex: none;
  }

  // 覆盖 .xy-row 的 86px 定宽（该宽度会与 EP 步进按钮预留的 42px×2
  // wrapper 内边距叠加，把原生输入区挤到 2px——字完全看不见）
  :deep(.el-input) {
    width: 100%;
  }

  :deep(.el-input__wrapper) {
    padding: 0 8px; // 步进按钮已隐藏，EP 预留的 42px 边距收回
  }

  :deep(.el-input__inner) {
    color: #14201d;
    font-weight: 600;
    text-align: center;
  }
}

.prog {
  margin-top: 16px;
}

.progress-note {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-secondary);
  font-variant-numeric: tabular-nums;
}

.empty-state {
  margin-top: 18px;
  padding: 28px 24px;
  border: 1px dashed var(--border-strong, #d6d3d1);
  border-radius: 12px;
  text-align: center;
  color: var(--text-muted);
  background: rgba(245, 245, 244, 0.5);

  .empty-glyph {
    font-size: 22px;
    color: rgba(13, 148, 136, 0.55);
    letter-spacing: 2px;
    margin-bottom: 8px;
  }

  p {
    margin: 0;
    font-size: 12.5px;
  }
}
</style>
