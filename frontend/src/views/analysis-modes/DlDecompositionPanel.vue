<!-- frontend/src/views/analysis-modes/DlDecompositionPanel.vue -->
<template>
  <ConfigPageLayout
    title="差分线性分解"
    subtitle="用穷举真值与论文矩阵法分别计算 DL 中间层的相关度并对比"
  >
    <template #content>
      <ConfigCard title="DL 分解参数" card-id="dl-decomp-params" :index="1">
        <ParamCard label="输入差分 Δ" hint="DL 中间层的输入差分，两个 16 位字（十六进制）">
          <div class="xy-row">
            <el-input v-model="form.dx" data-testid="dl-input-x" maxlength="4" placeholder="8100" />
            <span class="xy-sep">/</span>
            <el-input v-model="form.dy" data-testid="dl-input-y" maxlength="4" placeholder="8102" />
          </div>
        </ParamCard>

        <ParamCard label="DL 段轮数 r" hint="1..12；穷举耗时随轮数线性增长">
          <el-input-number v-model="form.rounds" :min="1" :max="12" />
        </ParamCard>

        <ParamCard label="输出掩码 λ" hint="论文口径的输出线性掩码（不是差分）">
          <div class="xy-row">
            <el-input v-model="form.mx" data-testid="dl-mask-x" maxlength="4" placeholder="0008" />
            <span class="xy-sep">/</span>
            <el-input v-model="form.my" data-testid="dl-mask-y" maxlength="4" placeholder="0008" />
          </div>
        </ParamCard>

        <ParamCard
          label="δ 族切点 k"
          hint="留空取 1（早切，δ 族完整可读）；k 越大中间差分空间越大，族表会退化为截断样本、长尾占比升高"
        >
          <el-input-number v-model="form.splitRound" :min="1" :max="form.rounds" />
        </ParamCard>

        <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon />
      </ConfigCard>

      <ConfigCard
        v-if="running || result || jobError"
        title="分析结果"
        card-id="dl-decomp-result"
        :index="2"
      >
        <template v-if="running">
          <el-progress :percentage="Math.round(progress * 100)" :stroke-width="14" />
          <div class="progress-note">
            已耗时 {{ elapsed.toFixed(0) }}s
            <template v-if="progress > 0">，预计还需 {{ eta.toFixed(0) }}s</template>
          </div>
        </template>

        <el-alert v-if="jobError" :title="jobError" type="error" :closable="false" show-icon />

        <template v-if="result">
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
        </template>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button
            type="primary"
            data-testid="dl-start"
            :loading="running"
            :disabled="Boolean(formError)"
            @click="onStart"
          >
            {{ running ? '计算中…' : '开始计算' }}
          </el-button>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import {
  getDlDecomposition,
  startDlDecomposition,
  type DlDecompResult,
} from '@/api/analyze/dlDecomp'

const HEX4 = /^[0-9a-fA-F]{1,4}$/
const POLL_MS = 2000
/** 实测（4 线程、完整 2^32）：每轮约 1.6 分钟（4 轮 ≈ 6.4 分钟） */
const MIN_PER_ROUND = 1.6

const form = reactive({
  dx: '8100',
  dy: '8102',
  rounds: 4,
  mx: '0008',
  my: '0008',
  splitRound: undefined as number | undefined,
})

const running = ref(false)
const progress = ref(0)
const result = ref<DlDecompResult | null>(null)
const jobError = ref<string | null>(null)
const startedAt = ref(0)
const elapsed = ref(0)

let timer: ReturnType<typeof setInterval> | null = null

const formError = computed(() => {
  if (!HEX4.test(form.dx) || !HEX4.test(form.dy)) return '输入差分必须是 1-4 位十六进制'
  if (!HEX4.test(form.mx) || !HEX4.test(form.my)) return '输出掩码必须是 1-4 位十六进制'
  if (!Number.isInteger(form.rounds) || form.rounds < 1 || form.rounds > 12) {
    return '轮数必须是 1..12 的整数'
  }
  return ''
})

const eta = computed(() =>
  progress.value > 0 ? (elapsed.value * (1 - progress.value)) / progress.value : 0,
)

const familyRows = computed(() => result.value?.families.rows ?? [])

const summaryItems = computed(() => [
  { label: '算法', value: 'Speck-32' },
  { label: '轮数', value: form.rounds },
  { label: '预估耗时', value: `约 ${(form.rounds * MIN_PER_ROUND).toFixed(1)} 分钟` },
])

function stopPolling() {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

async function poll(jobId: string) {
  try {
    const st = await getDlDecomposition(jobId)
    progress.value = st.progress
    elapsed.value = (Date.now() - startedAt.value) / 1000
    if (st.status === 'done') {
      stopPolling()
      running.value = false
      result.value = st.result
    } else if (st.status === 'error') {
      stopPolling()
      running.value = false
      jobError.value = st.error || '作业失败'
    }
  } catch (e) {
    stopPolling()
    running.value = false
    jobError.value = e instanceof Error ? e.message : '查询作业失败'
  }
}

async function onStart() {
  if (formError.value) return
  jobError.value = null
  result.value = null
  progress.value = 0
  running.value = true
  startedAt.value = Date.now()
  elapsed.value = 0
  try {
    const jobId = await startDlDecomposition({
      inputDiff: { x: form.dx, y: form.dy },
      rounds: form.rounds,
      mask: { x: form.mx, y: form.my },
      ...(form.splitRound ? { splitRound: form.splitRound } : {}),
    })
    stopPolling()
    timer = setInterval(() => void poll(jobId), POLL_MS)
    void poll(jobId)
  } catch (e) {
    running.value = false
    const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
    jobError.value = detail || (e instanceof Error ? e.message : '启动作业失败')
  }
}

onBeforeUnmount(stopPolling)
</script>

<style scoped lang="scss">
.xy-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.xy-sep {
  color: var(--el-text-color-secondary);
}

.progress-note {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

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

.family-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;

  th,
  td {
    border: 1px solid var(--el-border-color-lighter);
    padding: 6px 10px;
    text-align: left;
  }

  th {
    background: var(--el-fill-color-light);
    font-weight: 600;
    color: var(--el-text-color-regular);
  }

  td {
    font-family: 'JetBrains Mono', 'Courier New', monospace;
  }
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
