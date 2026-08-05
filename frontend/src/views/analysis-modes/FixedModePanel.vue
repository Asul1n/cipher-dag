<template>
  <div class="fixed-mode-content">
    <!-- 配置内容 -->
    <div class="config-section">
      <!-- 分析类型选择 -->
      <ConfigCard title="分析类型" cardId="fixed-analysis-type">
        <div class="analysis-type-selector">
          <el-radio-group v-model="store.fixedParams.analysisType" size="large">
            <el-radio-button label="diff">
              <div class="type-option">
                <el-icon><TrendCharts /></el-icon>
                <span>差分分析</span>
              </div>
            </el-radio-button>
            <el-radio-button label="linear">
              <div class="type-option">
                <el-icon><DataLine /></el-icon>
                <span>线性分析</span>
              </div>
            </el-radio-button>
          </el-radio-group>
          <div class="type-description">
            {{ analysisTypeDescription }}
          </div>
        </div>
      </ConfigCard>

      <!-- 输入输出配置 -->
      <ConfigCard title="路径约束" cardId="fixed-path-constraints">
        <div class="path-constraints">
          <!-- 输入值配置 -->
          <div class="constraint-item">
            <div class="constraint-header">
              <label class="constraint-label">{{ inputLabel }}</label>
              <el-tag :type="store.fixedParams.analysisType === 'diff' ? 'danger' : 'success'" size="small">
                {{ store.fixedParams.analysisType === 'diff' ? '差分值' : '掩码值' }}
              </el-tag>
            </div>
            <div class="input-group">
              <el-select v-model="inputFormat" class="format-select" placeholder="格式">
                <el-option label="HEX" value="hex" />
                <el-option label="BIN" value="bin" />
                <el-option label="DEC" value="dec" />
              </el-select>
              <el-input
                v-model="inputValue"
                :placeholder="inputPlaceholder"
                class="value-input"
                @input="handleInputChange"
              >
                <template #prefix>
                  <span class="format-prefix">{{ formatPrefix }}</span>
                </template>
              </el-input>
            </div>
            <div class="input-hint">
              <el-icon><InfoFilled /></el-icon>
              <span>{{ inputHint }}</span>
            </div>
          </div>

          <!-- 输出值配置 -->
          <div class="constraint-item">
            <div class="constraint-header">
              <label class="constraint-label">{{ outputLabel }}</label>
              <el-tag :type="store.fixedParams.analysisType === 'diff' ? 'danger' : 'success'" size="small">
                {{ store.fixedParams.analysisType === 'diff' ? '差分值' : '掩码值' }}
              </el-tag>
            </div>
            <div class="input-group">
              <el-select v-model="outputFormat" class="format-select" placeholder="格式">
                <el-option label="HEX" value="hex" />
                <el-option label="BIN" value="bin" />
                <el-option label="DEC" value="dec" />
              </el-select>
              <el-input
                v-model="outputValue"
                :placeholder="outputPlaceholder"
                class="value-input"
                @input="handleOutputChange"
              >
                <template #prefix>
                  <span class="format-prefix">{{ outputFormatPrefix }}</span>
                </template>
              </el-input>
            </div>
            <div class="input-hint">
              <el-icon><InfoFilled /></el-icon>
              <span>{{ outputHint }}</span>
            </div>
          </div>
        </div>
      </ConfigCard>

      <!-- 搜索参数配置 -->
      <ConfigCard title="搜索参数" cardId="fixed-search-params" :defaultCollapsed="true">
        <el-form label-position="top" class="params-form">
          <el-form-item label="搜索深度">
            <el-input-number
              v-model="store.fixedParams.searchDepth"
              :min="1"
              :max="32"
              :step="1"
            />
            <span class="param-unit">轮</span>
          </el-form-item>

          <el-form-item label="概率阈值">
            <el-input
              v-model="store.fixedParams.threshold"
              placeholder="例如: 2^-32"
            />
          </el-form-item>

          <el-form-item label="最大活跃 S-box 数">
            <el-input-number
              v-model="store.fixedParams.maxActiveSBoxes"
              :min="0"
              :max="100"
              :step="1"
            />
          </el-form-item>
        </el-form>
      </ConfigCard>

      <!-- 方法论说明 -->
      <ConfigCard title="方法论说明" cardId="fixed-methodology" :defaultCollapsed="true">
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
    </div>

    <!-- 底部操作按钮 -->
    <div class="action-footer">
      <el-button class="run-btn" type="primary" @click="submitAnalysis">
        <el-icon><VideoPlay /></el-icon>
        <span>执行验证</span>
      </el-button>
      <el-button class="constraint-btn" @click="onConstraintConfig">
        <el-icon><Setting /></el-icon>
        <span>高级约束</span>
      </el-button>
    </div>

    <!-- 约束管理面板 -->
    <ConstraintManager />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Setting,
  VideoPlay,
  TrendCharts,
  DataLine,
  InfoFilled
} from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

// 输入输出值和格式
const inputValue = ref(store.fixedParams.inputDiff || '0x0001')
const outputValue = ref(store.fixedParams.outputDiff || '0x1000')
const inputFormat = ref<'hex' | 'bin' | 'dec'>('hex')
const outputFormat = ref<'hex' | 'bin' | 'dec'>('hex')

// 计算属性：动态标签
const inputLabel = computed(() =>
  store.fixedParams.analysisType === 'diff' ? '输入差分' : '输入掩码'
)

const outputLabel = computed(() =>
  store.fixedParams.analysisType === 'diff' ? '输出差分' : '输出掩码'
)

const analysisTypeDescription = computed(() =>
  store.fixedParams.analysisType === 'diff'
    ? '追踪差分传播路径，计算差分概率'
    : '追踪线性掩码传播，寻找线性特征'
)

// 输入占位符和提示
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

// 格式前缀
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

// 处理输入变化
function handleInputChange() {
  let value = inputValue.value.trim()

  // 验证格式
  if (inputFormat.value === 'hex' && !/^[0-9A-Fa-f]+$/.test(value)) {
    ElMessage.warning('请输入有效的十六进制数')
    return
  }
  if (inputFormat.value === 'bin' && !/^[01]+$/.test(value)) {
    ElMessage.warning('请输入有效的二进制数')
    return
  }
  if (inputFormat.value === 'dec' && !/^\d+$/.test(value)) {
    ElMessage.warning('请输入有效的十进制数')
    return
  }

  // 转换为十六进制存储
  const hexValue = convertToHex(value, inputFormat.value)
  store.fixedParams.inputDiff = `0x${hexValue}`
}

function handleOutputChange() {
  let value = outputValue.value.trim()

  // 验证格式
  if (outputFormat.value === 'hex' && !/^[0-9A-Fa-f]+$/.test(value)) {
    ElMessage.warning('请输入有效的十六进制数')
    return
  }
  if (outputFormat.value === 'bin' && !/^[01]+$/.test(value)) {
    ElMessage.warning('请输入有效的二进制数')
    return
  }
  if (outputFormat.value === 'dec' && !/^\d+$/.test(value)) {
    ElMessage.warning('请输入有效的十进制数')
    return
  }

  // 转换为十六进制存储
  const hexValue = convertToHex(value, outputFormat.value)
  store.fixedParams.outputDiff = `0x${hexValue}`
}

// 转换为十六进制
function convertToHex(value: string, format: 'hex' | 'bin' | 'dec'): string {
  switch (format) {
    case 'hex':
      return value.toUpperCase()
    case 'bin':
      return parseInt(value, 2).toString(16).toUpperCase()
    case 'dec':
      return parseInt(value, 10).toString(16).toUpperCase()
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
.fixed-mode-content {
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 24px;
  background: #f8fafc;
}

.config-section {
  flex: 1;
  overflow-y: auto;
}

// 分析类型选择器
.analysis-type-selector {
  display: flex;
  flex-direction: column;
  gap: 16px;

  .type-option {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .type-description {
    font-size: 13px;
    color: #64748b;
    padding-left: 12px;
    border-left: 3px solid #e2e8f0;
  }
}

// 路径约束
.path-constraints {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.constraint-item {
  .constraint-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }

  .constraint-label {
    font-size: 14px;
    font-weight: 600;
    color: #1e293b;
  }
}

.input-group {
  display: flex;
  gap: 12px;

  .format-select {
    width: 100px;
  }

  .value-input {
    flex: 1;
  }

  .format-prefix {
    color: #64748b;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
  }
}

.input-hint {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 12px;
  color: #64748b;
}

// 搜索参数
.params-form {
  :deep(.el-form-item) {
    margin-bottom: 16px;
  }

  :deep(.el-form-item__label) {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
  }

  .param-unit {
    margin-left: 8px;
    font-size: 12px;
    color: #64748b;
  }
}

// 方法论内容
.methodology-content {
  font-size: 13px;
  color: #475569;
  line-height: 1.6;

  p {
    margin-bottom: 12px;
  }
}

.formula-box {
  background: #fff;
  padding: 16px;
  margin: 12px 0;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
  text-align: center;
  font-family: 'JetBrains Mono', monospace;
}

.doc-notes {
  padding-left: 20px;
  margin-top: 12px;

  li {
    margin-bottom: 8px;
  }
}

// 操作按钮
.action-footer {
  display: flex;
  gap: 12px;
  padding-top: 24px;
  border-top: 1px solid #e2e8f0;
  margin-top: 24px;
}

.run-btn {
  flex: 1;
  height: 48px;
  font-weight: 700;
  font-size: 14px;
  border-radius: 6px;
}

.constraint-btn {
  height: 48px;
  background: #fff;
  color: #1a1a1a;
  border: 1px solid #e2e8f0;
  font-weight: 600;
  font-size: 14px;
  border-radius: 6px;
  padding: 0 24px;
  display: flex;
  align-items: center;
  gap: 8px;

  &:hover {
    background: #f8fafc;
    border-color: #2563eb;
    color: #2563eb;
  }
}

// 响应式
@media (max-width: 768px) {
  .input-group {
    flex-direction: column;

    .format-select {
      width: 100%;
    }
  }

  .action-footer {
    flex-direction: column;
  }
}
</style>