<!-- frontend/src/views/analysis-modes/FixedModePanel.vue -->
<template>
  <div class="fixed-mode-wrapper">
    <ConfigPageLayout title="固定路径验证" subtitle="固定输入输出条件，验证特定的差分或线性传播路径。">
      <template #content>
      <ConfigCard title="分析类型" cardId="fixed-analysis-type" :index="1">
        <OptionCards
          v-model="store.fixedParams.analysisType"
          :options="analysisTypeOptions"
        />
        <p class="type-description">{{ analysisTypeDescription }}</p>
      </ConfigCard>

      <ConfigCard title="路径约束" cardId="fixed-path-constraints" :index="2">
        <div class="constraint-group">
          <label class="group-label">{{ inputLabel }}</label>
          <div class="input-combo">
            <el-select v-model="inputFormat" class="format-select">
              <el-option label="HEX" value="hex" />
              <el-option label="BIN" value="bin" />
              <el-option label="DEC" value="dec" />
            </el-select>
            <el-input
              v-model="inputValue"
              :placeholder="inputPlaceholder"
              @input="handleInputChange"
            >
              <template #prefix>
                <span class="format-prefix">{{ formatPrefix }}</span>
              </template>
            </el-input>
          </div>
          <p class="input-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ inputHint }}</span>
          </p>
        </div>

        <div class="constraint-group">
          <label class="group-label">{{ outputLabel }}</label>
          <div class="input-combo">
            <el-select v-model="outputFormat" class="format-select">
              <el-option label="HEX" value="hex" />
              <el-option label="BIN" value="bin" />
              <el-option label="DEC" value="dec" />
            </el-select>
            <el-input
              v-model="outputValue"
              :placeholder="outputPlaceholder"
              @input="handleOutputChange"
            >
              <template #prefix>
                <span class="format-prefix">{{ outputFormatPrefix }}</span>
              </template>
            </el-input>
          </div>
          <p class="input-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>{{ outputHint }}</span>
          </p>
        </div>
      </ConfigCard>

      <ConfigCard title="搜索参数" cardId="fixed-search-params" :index="3" :defaultCollapsed="true">
        <div class="param-grid">
          <ParamCard label="搜索深度" unit="轮" hint="范围 1-32">
            <el-input-number
              v-model="store.fixedParams.searchDepth"
              :min="1"
              :max="32"
              :step="1"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="最大活跃 S-box 数" unit="个" hint="范围 0-100">
            <el-input-number
              v-model="store.fixedParams.maxActiveSBoxes"
              :min="0"
              :max="100"
              :step="1"
              class="full-width"
            />
          </ParamCard>
        </div>

        <div class="threshold-row">
          <label class="group-label">概率阈值</label>
          <el-input v-model="store.fixedParams.threshold" placeholder="例如: 2^-32" />
        </div>
      </ConfigCard>

      <ConfigCard title="方法论说明" cardId="fixed-methodology" :index="4" :defaultCollapsed="true">
        <div class="methodology-content">
          <p v-if="store.fixedParams.analysisType === 'diff'">
            差分分析通过追踪输入输出差分的传播路径，计算差分概率。
          </p>
          <p v-else>
            线性分析通过追踪线性掩码的传播，寻找具有显著偏差的线性特征。
          </p>
          <div class="formula-box">
            <span v-if="store.fixedParams.analysisType === 'diff'">
              $$ Pr[\Delta X \to \Delta Y] = \sum_{path} \prod_{i} p_i $$
            </span>
            <span v-else>
              $$ |Bias(\Gamma X \cdot X \oplus \Gamma Y \cdot Y)| $$
            </span>
          </div>
          <ul class="doc-notes">
            <li>支持 16/32/64/128 位分组算法</li>
            <li>自动识别活跃 S-box</li>
            <li>支持 ARX 和 SPN 结构</li>
          </ul>
        </div>
      </ConfigCard>
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="submitAnalysis">
            <el-icon><VideoPlay /></el-icon>
            <span>执行验证</span>
          </el-button>
          <el-button class="secondary-action" @click="onConstraintConfig">
            <el-icon><Setting /></el-icon>
            <span>高级约束</span>
          </el-button>
        </template>
      </SummaryPanel>
    </template>
    </ConfigPageLayout>

    <ConstraintManager />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { Setting, VideoPlay, InfoFilled } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

const inputValue = ref(store.fixedParams.inputDiff || '0x0001')
const outputValue = ref(store.fixedParams.outputDiff || '0x1000')
const inputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const outputFormat = ref<'hex' | 'bin' | 'dec'>('hex')

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '追踪差分传播路径' },
  { value: 'linear', label: '线性分析', desc: '追踪线性掩码传播' }
]

const inputLabel = computed(() => store.fixedParams.analysisType === 'diff' ? '输入差分' : '输入掩码')
const outputLabel = computed(() => store.fixedParams.analysisType === 'diff' ? '输出差分' : '输出掩码')
const analysisTypeDescription = computed(() =>
  store.fixedParams.analysisType === 'diff'
    ? '追踪差分传播路径，计算差分概率。'
    : '追踪线性掩码传播，寻找线性特征。'
)

const inputPlaceholder = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '例如: 80000000'
    case 'bin': return '例如: 1000...'
    case 'dec': return '例如: 2147483648'
  }
})

const outputPlaceholder = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '例如: 00000001'
    case 'bin': return '例如: 0001...'
    case 'dec': return '例如: 1'
  }
})

const inputHint = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '十六进制格式，输入 0-9 和 A-F'
    case 'bin': return '二进制格式，输入 0 和 1'
    case 'dec': return '十进制格式，输入纯数字'
  }
})

const outputHint = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '十六进制格式，输入 0-9 和 A-F'
    case 'bin': return '二进制格式，输入 0 和 1'
    case 'dec': return '十进制格式，输入纯数字'
  }
})

const formatPrefix = computed(() => {
  switch (inputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const outputFormatPrefix = computed(() => {
  switch (outputFormat.value) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
})

const summaryItems = computed(() => [
  { label: '分析类型', value: store.fixedParams.analysisType === 'diff' ? '差分分析' : '线性分析' },
  { label: inputLabel.value, value: store.fixedParams.inputDiff || '-' },
  { label: outputLabel.value, value: store.fixedParams.outputDiff || '-' },
  { label: '搜索深度', value: `${store.fixedParams.searchDepth || 0} 轮` }
])

function handleInputChange() {
  const value = inputValue.value.trim()
  if (!validate(value, inputFormat.value)) return
  store.fixedParams.inputDiff = `0x${convertToHex(value, inputFormat.value)}`
}

function handleOutputChange() {
  const value = outputValue.value.trim()
  if (!validate(value, outputFormat.value)) return
  store.fixedParams.outputDiff = `0x${convertToHex(value, outputFormat.value)}`
}

function validate(value: string, format: 'hex' | 'bin' | 'dec'): boolean {
  if (format === 'hex' && !/^[0-9A-Fa-f]+$/.test(value)) {
    ElMessage.warning('请输入有效的十六进制数')
    return false
  }
  if (format === 'bin' && !/^[01]+$/.test(value)) {
    ElMessage.warning('请输入有效的二进制数')
    return false
  }
  if (format === 'dec' && !/^\d+$/.test(value)) {
    ElMessage.warning('请输入有效的十进制数')
    return false
  }
  return true
}

function convertToHex(value: string, format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return value.toUpperCase()
    case 'bin': return parseInt(value, 2).toString(16).toUpperCase()
    case 'dec': return parseInt(value, 10).toString(16).toUpperCase()
  }
}

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  try {
    if (store.fixedParams.analysisType === 'linear') {
      await linearService.startLinearAnalysis('fixed')
    } else {
      await diffService.startDifferentialAnalysis('fixed')
    }
  } catch (error) {
    console.error('分析执行失败:', error)
  }
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.type-description {
  margin: $spacing-md 0 0;
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  padding-left: $spacing-md;
  border-left: 3px solid $color-primary;
}

.constraint-group {
  & + .constraint-group {
    margin-top: $spacing-xl;
    padding-top: $spacing-xl;
    border-top: 1px solid var(--border);
  }
}

.group-label {
  display: block;
  font-size: $font-size-sm;
  font-weight: $font-weight-semibold;
  color: $color-text-secondary-dark;
  margin-bottom: $spacing-md;
}

.input-combo {
  display: flex;
  gap: $spacing-sm;

  .format-select {
    width: 100px;
    flex-shrink: 0;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }

  .format-prefix {
    color: $color-text-muted;
    font-weight: $font-weight-semibold;
    font-family: $font-family-mono;
  }
}

.input-hint {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin: $spacing-sm 0 0;
  font-size: $font-size-xs;
  color: $color-text-muted;
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $spacing-lg;
  margin-bottom: $spacing-lg;
}

.threshold-row {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.methodology-content {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  line-height: $line-height-base;

  p {
    margin-bottom: $spacing-md;
  }
}

.formula-box {
  background: var(--bg-subtle);
  padding: $spacing-lg;
  margin: $spacing-md 0;
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  text-align: center;
  font-family: $font-family-mono;
}

.doc-notes {
  padding-left: $spacing-lg;
  margin: $spacing-md 0 0;

  li {
    margin-bottom: $spacing-sm;
  }
}

.primary-action,
.secondary-action {
  width: 100%;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.primary-action {
  height: 44px;
}

.secondary-action {
  height: 40px;
}

.full-width {
  width: 100%;
}

@media (max-width: 767px) {
  .param-grid {
    grid-template-columns: 1fr;
  }

  .input-combo {
    flex-direction: column;

    .format-select {
      width: 100%;
    }
  }
}
</style>