<!-- frontend/src/views/analysis-modes/FixedModePanel.vue -->
<template>
  <div class="fixed-mode-wrapper">
    <ConfigPageLayout title="固定路径验证" subtitle="固定输入输出差分，验证差分传播路径。">
      <template #content>
        <ConfigCard title="分析类型" cardId="fixed-analysis-type" :index="1">
          <OptionCards
            v-model="store.fixedParams.analysisType"
            :options="analysisTypeOptions"
          />
        </ConfigCard>

        <ConfigCard title="路径约束" cardId="fixed-path-constraints" :index="2">
          <div class="input-mode-selection">
            <label class="group-label">输入模式</label>
            <el-radio-group v-model="inputMode" class="mode-radio-group">
              <el-radio-button value="branch">按分支输入</el-radio-button>
              <el-radio-button value="state">整轮 State 输入</el-radio-button>
            </el-radio-group>
          </div>

          <div class="fixed-side-selection">
            <label class="group-label">固定哪端</label>
            <el-radio-group v-model="store.fixedParams.fixedSide" class="mode-radio-group">
              <el-radio-button value="input">只固定输入</el-radio-button>
              <el-radio-button value="output">只固定输出</el-radio-button>
              <el-radio-button value="both">两端都固定</el-radio-button>
            </el-radio-group>
            <span class="toggle-hint">{{ fixedSideHint }}</span>
          </div>

          <!-- Branch Input Mode -->
          <div v-if="inputMode === 'branch'" class="branch-input-section">
            <div class="constraint-group">
              <label class="group-label">{{ inputLabel }}</label>
              <div class="branch-grid">
                <div v-for="(branch, index) in inputBranches" :key="`input-${index}`" class="branch-item">
                  <label class="branch-label">分支 {{ index }}</label>
                  <div class="input-combo">
                    <el-select v-model="branch.format" class="format-select" :disabled="!fixInput" @change="updateBranchValue('input', index)">
                      <el-option label="HEX" value="hex" />
                      <el-option label="BIN" value="bin" />
                      <el-option label="DEC" value="dec" />
                    </el-select>
                    <el-input
                      v-model="branch.value"
                      :placeholder="getPlaceholder(branch.format)"
                      :disabled="!fixInput"
                      @input="updateBranchValue('input', index)"
                    >
                      <template #prefix>
                        <span class="format-prefix">{{ getFormatPrefix(branch.format) }}</span>
                      </template>
                    </el-input>
                  </div>
                </div>
              </div>
            </div>

            <div class="constraint-group">
              <label class="group-label">{{ outputLabel }}</label>
              <div class="branch-grid">
                <div v-for="(branch, index) in outputBranches" :key="`output-${index}`" class="branch-item">
                  <label class="branch-label">分支 {{ index }}</label>
                  <div class="input-combo">
                    <el-select
                      v-model="branch.format"
                      class="format-select"
                      :disabled="!fixOutput"
                      @change="updateBranchValue('output', index)"
                    >
                      <el-option label="HEX" value="hex" />
                      <el-option label="BIN" value="bin" />
                      <el-option label="DEC" value="dec" />
                    </el-select>
                    <el-input
                      v-model="branch.value"
                      :placeholder="getPlaceholder(branch.format)"
                      :disabled="!fixOutput"
                      @input="updateBranchValue('output', index)"
                    >
                      <template #prefix>
                        <span class="format-prefix">{{ getFormatPrefix(branch.format) }}</span>
                      </template>
                    </el-input>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- State Input Mode -->
          <div v-else class="state-input-section">
            <div class="constraint-group">
              <label class="group-label">{{ inputLabel }}</label>
              <div class="input-combo">
                <el-select v-model="inputFormat" class="format-select" :disabled="!fixInput">
                  <el-option label="HEX" value="hex" />
                  <el-option label="BIN" value="bin" />
                  <el-option label="DEC" value="dec" />
                </el-select>
                <el-input
                  v-model="inputState"
                  :placeholder="inputPlaceholder"
                  :disabled="!fixInput"
                  @input="handleInputChange"
                >
                  <template #prefix>
                    <span class="format-prefix">{{ formatPrefix }}</span>
                  </template>
                </el-input>
              </div>
            </div>

            <div class="constraint-group">
              <label class="group-label">{{ outputLabel }}</label>
              <div class="input-combo">
                <el-select v-model="outputFormat" class="format-select" :disabled="!fixOutput">
                  <el-option label="HEX" value="hex" />
                  <el-option label="BIN" value="bin" />
                  <el-option label="DEC" value="dec" />
                </el-select>
                <el-input
                  v-model="outputState"
                  :placeholder="outputPlaceholder"
                  :disabled="!fixOutput"
                  @input="handleOutputChange"
                >
                  <template #prefix>
                    <span class="format-prefix">{{ outputFormatPrefix }}</span>
                  </template>
                </el-input>
              </div>
            </div>
          </div>
        </ConfigCard>

        <ConfigCard title="搜索参数" cardId="fixed-search-params" :index="3" :defaultCollapsed="true">
          <div class="param-grid">
            <ParamCard label="搜索深度" unit="轮" hint="范围 1-32">
              <el-input-number
                v-model="store.fixedParams.searchDepth"
                :min="1" :max="32" :step="1"
                class="full-width"
              />
            </ParamCard>
            <ParamCard label="最大活跃 S-box 数" unit="个" hint="范围 0-100">
              <el-input-number
                v-model="store.fixedParams.maxActiveSBoxes"
                :min="0" :max="100" :step="1"
                class="full-width"
              />
            </ParamCard>
          </div>
          <div class="threshold-row">
            <label class="group-label">概率阈值</label>
            <el-input v-model="store.fixedParams.threshold" placeholder="例如: 2^-32" />
          </div>

          <div class="strategy-row">
            <div class="strategy-col">
              <label class="group-label">搜索策略</label>
              <el-radio-group v-model="store.fixedParams.fixedStrategy" class="strategy-group">
                <el-radio value="enumerate" class="strategy-radio">
                  <span class="strategy-label">枚举所有轨迹</span>
                  <span class="strategy-hint">枚举从该输入出发的轨迹（不按权重排序）</span>
                </el-radio>
                <el-radio value="optimal" class="strategy-radio">
                  <span class="strategy-label">只求最优</span>
                  <span class="strategy-hint">直接给该输入下的最小权重（推荐，更快）</span>
                </el-radio>
              </el-radio-group>
            </div>

            <ParamCard
              label="权重阈值"
              hint="只列 weight ≤ 该值的路径；0 = 不限（只给最好的 N 条）。仅“输出自由 + 枚举”时生效"
            >
              <el-input-number
                v-model="store.fixedParams.weightThreshold"
                :min="0" :max="64" :step="1"
                class="full-width"
              />
            </ParamCard>
          </div>
        </ConfigCard>

        <ConfigCard title="高级约束" cardId="fixed-advanced-constraints" :index="4" :defaultCollapsed="true">
          <div class="inline-constraints">
            <div class="constraint-toolbar">
              <el-button type="primary" size="small" @click="onAddConstraint">
                <el-icon><Plus /></el-icon>添加约束
              </el-button>
              <el-button size="small" @click="onImport">导入</el-button>
              <el-button size="small" @click="onExport">导出</el-button>
              <el-button size="small" @click="showTemplates = true">模板</el-button>
            </div>

            <ConstraintList
              v-if="constraintStore.constraintCount > 0"
              @edit="onEditConstraint"
            />
            <el-empty v-else description="暂无约束" :image-size="80" />

            <ConstraintEditor
              v-if="showEditor"
              :mode="editorMode"
              :constraint="editingConstraint"
              @save="onSaveConstraint"
              @cancel="onCancelEdit"
            />

            <ConstraintTemplates
              v-if="showTemplates"
              @apply="onApplyTemplate"
              @close="showTemplates = false"
            />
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
          </template>
        </SummaryPanel>
      </template>
    </ConfigPageLayout>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { VideoPlay, Plus } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useProjectStore } from '@/stores/useProjectStore'
import { useDiffAnalysisService, type FixedPathParams } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import type { Constraint } from '@/types/constraint'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import ConstraintList from '@/components/constraints/ConstraintList.vue'
import ConstraintEditor from '@/components/constraints/ConstraintEditor.vue'
import ConstraintTemplates from '@/components/constraints/ConstraintTemplates.vue'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const projectStore = useProjectStore()
const diffService = useDiffAnalysisService()

const inputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const outputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const inputMode = ref<'branch' | 'state'>('state')
const inputState = ref(store.fixedParams.inputDiff || '0x0001')
const outputState = ref(store.fixedParams.outputDiff || '0x1000')

// 高级约束内联状态
const showEditor = ref(false)
const editorMode = ref<'create' | 'edit'>('create')
const editingConstraint = ref<Constraint | undefined>()
const showTemplates = ref(false)

// 分支数来自基本参数配置
const branchNum = computed(() => projectStore.config.branchNum)

function makeBranches(): Array<{ value: string; format: 'hex' | 'bin' | 'dec' }> {
  return Array.from({ length: branchNum.value }, () => ({ value: '', format: 'hex' }))
}

const inputBranches = ref(makeBranches())
const outputBranches = ref(makeBranches())

// 分支数变化时重建分支输入框
watch(branchNum, (n) => {
  inputBranches.value = Array.from({ length: n }, () => ({ value: '', format: 'hex' }))
  outputBranches.value = Array.from({ length: n }, () => ({ value: '', format: 'hex' }))
})

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '固定输入输出差分，验证传播路径' },
  { value: 'linear', label: '线性分析', desc: '固定输入输出掩码，枚举线性传播轨迹' },
  { value: 'impossible', label: '不可能差分', desc: '验证不可能差分路径（后续版本）', disabled: true },
  { value: 'zero-correlation', label: '零相关线性', desc: '验证零相关特征（后续版本）', disabled: true }
]

const inputLabel = computed(() => store.fixedParams.analysisType === 'linear' ? '输入掩码' : '输入差分')
const outputLabel = computed(() => store.fixedParams.analysisType === 'linear' ? '输出掩码' : '输出差分')
/** 该端是否本次被固定（另一侧整块灰显） */
const fixInput = computed(() => store.fixedParams.fixedSide !== 'output')
const fixOutput = computed(() => store.fixedParams.fixedSide !== 'input')

const fixedSideHint = computed(() => {
  switch (store.fixedParams.fixedSide) {
    case 'input':
      return '输出自由：枚举从该输入出发的轨迹，统计值仅为已枚举轨迹之和'
    case 'output':
      return '输入自由：枚举能到达该输出的轨迹，每个输入（差分/掩码）出一条代表'
    default:
      return '两端固定：只枚举该输入→输出之间的轨迹，统计值为真实值'
  }
})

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
  { label: store.fixedParams.analysisType === 'linear' ? '输入掩码' : '输入差分', value: currentInputDisplay() },
  { label: store.fixedParams.analysisType === 'linear' ? '输出掩码' : '输出差分', value: currentOutputDisplay() },
  { label: '搜索策略', value: store.fixedParams.fixedStrategy === 'optimal' ? '只求最优' : '枚举所有轨迹' },
  { label: '权重阈值', value: weightThresholdDisplay() },
  { label: '轮数', value: `${projectStore.config.roundNum} 轮` }
])

function weightThresholdDisplay(): string {
  const t = store.fixedParams.weightThreshold
  return t > 0 ? String(t) : '不限'
}

function currentInputDisplay(): string {
  if (!fixInput.value) return '输入自由（未固定）'
  if (inputMode.value === 'branch') {
    const filled = inputBranches.value.filter(b => b.value.trim()).map(b => b.value)
    return filled.length ? filled.join(', ') : '-'
  }
  return inputState.value || '-'
}

function currentOutputDisplay(): string {
  if (!fixOutput.value) return '输出自由（未固定）'
  if (inputMode.value === 'branch') {
    const filled = outputBranches.value.filter(b => b.value.trim()).map(b => b.value)
    return filled.length ? filled.join(', ') : '-'
  }
  return outputState.value || '-'
}

function getPlaceholder(format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return '例如: 80000000'
    case 'bin': return '例如: 1000...'
    case 'dec': return '例如: 2147483648'
  }
}

function getFormatPrefix(format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex': return '0x'
    case 'bin': return '0b'
    case 'dec': return ''
  }
}

function updateBranchValue(type: 'input' | 'output', index: number) {
  const branches = type === 'input' ? inputBranches.value : outputBranches.value
  const branch = branches[index]
  if (!branch) return

  const value = branch.value.trim()
  if (!value) return
  if (!validate(value, branch.format)) return

  const hexValue = convertToHex(value, branch.format)
  branch.value = hexValue
}

function handleInputChange() {
  const value = inputState.value.trim()
  if (!validate(value, inputFormat.value)) return
  store.fixedParams.inputDiff = `0x${convertToHex(value, inputFormat.value)}`
}

function handleOutputChange() {
  const value = outputState.value.trim()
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

// ---- 高级约束（内联） ----
function onAddConstraint() {
  editorMode.value = 'create'
  editingConstraint.value = undefined
  showEditor.value = true
}

function onEditConstraint(constraint: Constraint) {
  editorMode.value = 'edit'
  editingConstraint.value = constraint
  showEditor.value = true
}

function onSaveConstraint(constraintData: Omit<Constraint, 'id' | 'createdAt' | 'updatedAt'>) {
  if (editorMode.value === 'create') {
    constraintStore.addConstraint(constraintData)
    ElMessage.success('约束已添加')
  } else if (editingConstraint.value) {
    constraintStore.updateConstraint(editingConstraint.value.id, constraintData)
    ElMessage.success('约束已更新')
  }
  showEditor.value = false
}

function onCancelEdit() {
  showEditor.value = false
}

function onImport() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = '.json'
  input.onchange = (e) => {
    const file = (e.target as HTMLInputElement).files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      try {
        const data = JSON.parse(ev.target?.result as string)
        if (Array.isArray(data)) {
          constraintStore.importConstraints(data)
          ElMessage.success(`成功导入 ${data.length} 条约束`)
        } else {
          ElMessage.error('无效的约束文件格式')
        }
      } catch {
        ElMessage.error('文件解析失败')
      }
    }
    reader.readAsText(file)
  }
  input.click()
}

function onExport() {
  const constraints = constraintStore.exportConstraints()
  const json = JSON.stringify(constraints, null, 2)
  const blob = new Blob([json], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `constraints_${new Date().toISOString().slice(0, 10)}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('约束已导出')
}

function onApplyTemplate(templateId: string) {
  constraintStore.applyTemplate(templateId)
  showTemplates.value = false
  ElMessage.success('模板已应用')
}

// ---- 提交 ----
function buildFixedPath(): FixedPathParams {
  const includeInput = fixInput.value
  const includeOutput = fixOutput.value
  if (inputMode.value === 'branch') {
    const toHex = (b: { value: string; format: 'hex' | 'bin' | 'dec' }) => {
      if (!b.value.trim()) return '0x0'
      return b.format === 'hex'
        ? (b.value.startsWith('0x') ? b.value : `0x${b.value}`)
        : `0x${convertToHex(b.value.trim(), b.format)}`
    }
    const params: FixedPathParams = {
      domain: store.fixedParams.analysisType === 'linear' ? 'linear' : 'differential',
      inputMode: 'branch',
      searchDepth: store.fixedParams.searchDepth,
      maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
      threshold: store.fixedParams.threshold,
      fixedStrategy: store.fixedParams.fixedStrategy,
      weightThreshold: store.fixedParams.weightThreshold,
    }
    // 只把被固定的一端放进 payload：后端按"哪端有值"决定固定哪端
    if (includeInput) params.inputDiff = inputBranches.value.map(toHex)
    if (includeOutput) params.outputDiff = outputBranches.value.map(toHex)
    return params
  }
  const params: FixedPathParams = {
    domain: store.fixedParams.analysisType === 'linear' ? 'linear' : 'differential',
    inputMode: 'state',
    searchDepth: store.fixedParams.searchDepth,
    maxActiveSBoxes: store.fixedParams.maxActiveSBoxes,
    threshold: store.fixedParams.threshold,
    fixedStrategy: store.fixedParams.fixedStrategy,
    weightThreshold: store.fixedParams.weightThreshold,
  }
  if (includeInput) params.inputDiff = inputState.value || '0x0001'
  if (includeOutput) params.outputDiff = outputState.value || '0x1000'
  return params
}

async function submitAnalysis() {
  try {
    const fp = buildFixedPath()
    const type = store.fixedParams.analysisType
    if (type === 'linear') {
      await useLinearAnalysisService().startLinearAnalysis('fixed', fp)
    } else {
      await diffService.startDifferentialAnalysis('fixed', fp)
    }
  } catch (error) {
    console.error('分析执行失败:', error)
  }
}
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.input-mode-selection {
  margin-bottom: $spacing-xl;
  padding-bottom: $spacing-lg;
  border-bottom: 1px solid var(--border);
}

.mode-radio-group {
  display: flex;
  width: 100%;

  :deep(.el-radio-button__inner) {
    width: 100%;
  }
}

.fixed-side-selection {
  margin-bottom: $spacing-xl;
  padding-bottom: $spacing-lg;
  border-bottom: 1px solid var(--border);

  .group-label {
    margin-bottom: 0;
  }

  .mode-radio-group {
    margin-top: $spacing-sm;
  }

  .toggle-hint {
    display: block;
    margin-top: $spacing-sm;
    font-size: $font-size-xs;
    color: $color-text-muted;
  }
}

.branch-input-section {
  margin-top: $spacing-md;
}

.branch-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: $spacing-lg;
  margin-top: $spacing-md;
}

.branch-item {
  .branch-label {
    display: block;
    font-size: $font-size-xs;
    color: $color-text-muted;
    margin-bottom: $spacing-sm;
    font-weight: $font-weight-medium;
  }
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

.inline-constraints {
  .constraint-toolbar {
    display: flex;
    gap: $spacing-sm;
    margin-bottom: $spacing-lg;
  }
}

.strategy-row {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: $spacing-lg;
  align-items: start;
}

.strategy-group {
  display: flex;
  flex-direction: column;
  gap: $spacing-sm;
  align-items: flex-start;
}

.strategy-radio {
  height: auto;
  margin-right: 0;
  align-items: flex-start;
  white-space: normal;

  :deep(.el-radio__label) {
    display: flex;
    flex-direction: column;
    line-height: 1.4;
  }

  .strategy-label {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
  }

  .strategy-hint {
    font-size: $font-size-xs;
    color: $color-text-muted;
    font-weight: $font-weight-normal;
  }
}

.full-width {
  width: 100%;
}

@media (max-width: 767px) {
  .param-grid,
  .branch-grid,
  .strategy-row {
    grid-template-columns: 1fr;
  }

  .input-combo {
    flex-direction: column;

    .format-select {
      width: 100%;
    }
  }

  .mode-radio-group {
    flex-direction: column;

    :deep(.el-radio-button) {
      margin: 0;
    }
  }
}
</style>
