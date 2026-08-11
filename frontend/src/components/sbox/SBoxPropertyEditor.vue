<template>
  <div class="sbox-property-editor">
    <el-form label-position="top" size="small">
      <!-- 模式选择 -->
      <el-form-item label="S盒类型">
        <el-radio-group v-model="localConfig.sboxType" @change="handleTypeChange">
          <el-radio-button value="preset">预设 S盒</el-radio-button>
          <el-radio-button value="custom">自定义</el-radio-button>
        </el-radio-group>
      </el-form-item>

      <!-- 预设模式 -->
      <template v-if="localConfig.sboxType === 'preset'">
        <el-form-item label="选择预设">
          <el-select
            v-model="localConfig.presetName"
            placeholder="选择标准 S盒"
            @change="handlePresetChange"
            class="full-width"
          >
            <el-option
              v-for="preset in availablePresets"
              :key="preset.name"
              :label="`${preset.name} (${preset.bitwidth}-bit)`"
              :value="preset.name.toLowerCase()"
            >
              <div class="preset-option">
                <span class="preset-name">{{ preset.name }}</span>
                <span class="preset-info">{{ preset.description }}</span>
              </div>
            </el-option>
          </el-select>

          <!-- 预设详情显示 -->
          <div v-if="selectedPresetDetail" class="preset-detail">
            <div class="detail-item">
              <span class="label">非线性度:</span>
              <span class="value">{{ selectedPresetDetail.analysis.nonlinearity }}</span>
            </div>
            <div class="detail-item">
              <span class="label">差分均匀度:</span>
              <span class="value">{{ selectedPresetDetail.analysis.differential_uniformity }}</span>
            </div>
          </div>
        </el-form-item>
      </template>

      <!-- 自定义模式 -->
      <template v-else>
        <el-form-item label="位宽">
          <el-input-number
            v-model="localConfig.bitwidth"
            :min="1"
            :max="16"
            @change="handleBitwidthChange"
            class="full-width"
          />
        </el-form-item>

        <el-form-item label="置换表（CSV格式）">
          <el-input
            v-model="tableInput"
            type="textarea"
            :rows="4"
            :placeholder="tablePlaceholder"
            @change="handleTableInput"
          />
          <div class="input-hint">
            输入 {{ tableSize }} 个整数，用逗号分隔（范围: 0 ~ {{ tableSize - 1 }}）
          </div>
        </el-form-item>

        <el-form-item>
          <el-button
            type="primary"
            size="small"
            @click="validateAndSave"
            :loading="validating"
            :disabled="!tableInput.trim()"
          >
            验证并保存
          </el-button>
        </el-form-item>
      </template>

      <!-- 验证状态 -->
      <div v-if="validationStatus" class="validation-status">
        <div v-if="validationStatus.valid" class="valid-status">
          <el-icon><SuccessFilled /></el-icon>
          <span>配置有效</span>
        </div>
        <div v-else class="invalid-status">
          <el-icon><CircleCloseFilled /></el-icon>
          <ul>
            <li v-for="error in validationStatus.errors" :key="error">{{ error }}</li>
          </ul>
        </div>

        <!-- 警告信息 -->
        <div v-if="validationStatus.warnings && validationStatus.warnings.length > 0" class="warning-status">
          <el-icon><WarningFilled /></el-icon>
          <ul>
            <li v-for="warning in validationStatus.warnings" :key="warning">{{ warning }}</li>
          </ul>
        </div>
      </div>

      <!-- 分析结果展示 -->
      <div v-if="analysisResult" class="analysis-result">
        <div class="result-header">密码学性质分析</div>
        <div class="result-grid">
          <div class="result-item">
            <span class="label">非线性度</span>
            <span class="value">{{ analysisResult.nonlinearity }}</span>
          </div>
          <div class="result-item">
            <span class="label">差分均匀度</span>
            <span class="value">{{ analysisResult.differential_uniformity }}</span>
          </div>
        </div>
      </div>
    </el-form>

    <!-- 查看矩阵按钮 -->
    <div v-if="currentTable.length > 0" style="margin-top: 16px; padding-top: 16px; border-top: 1px solid #e4e7ed;">
      <el-button
        size="small"
        @click="showMatrixDialog = true"
        style="width: 100%"
      >
        <el-icon><View /></el-icon>
        查看 S-box 矩阵内容
      </el-button>
    </div>

    <!-- 矩阵弹窗 -->
    <SBoxMatrixDialog
      v-model="showMatrixDialog"
      :table="currentTable"
      :bitwidth="localConfig.bitwidth"
      :sbox-name="currentSBoxName"
    />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue'
import { SuccessFilled, CircleCloseFilled, WarningFilled, View } from '@element-plus/icons-vue'
import type { SBoxConfig, ValidationStatus, PresetInfo, PresetDetail, SBoxAnalysisResult } from '@/types/sbox'
import { validateSBoxTable, parseTableFromCSV } from '@/types/sbox'
import { useSBoxApi } from '@/api/sbox'
import SBoxMatrixDialog from './SBoxMatrixDialog.vue'

const props = defineProps<{
  nodeData: any
}>()

const emit = defineEmits<{
  update: [config: SBoxConfig]
}>()

const { getPresets, getPresetDetail, analyzeSBox } = useSBoxApi()

// 本地配置状态
const localConfig = ref<SBoxConfig>({
  sboxType: 'preset',
  bitwidth: 8,
  presetName: 'aes',
  customTable: [],
  validationStatus: null
})

// 可用预设列表
const availablePresets = ref<PresetInfo[]>([])

// 选中的预设详情
const selectedPresetDetail = ref<PresetDetail | null>(null)

// 置换表输入
const tableInput = ref('')

// 验证状态
const validating = ref(false)
const validationStatus = ref<ValidationStatus | null>(null)

// 分析结果
const analysisResult = ref<SBoxAnalysisResult | null>(null)

// 矩阵弹窗显示状态
const showMatrixDialog = ref(false)

// 当前显示的S-box表格数据
const currentTable = computed(() => {
  if (localConfig.value.sboxType === 'preset' && selectedPresetDetail.value) {
    return selectedPresetDetail.value.table
  } else if (localConfig.value.sboxType === 'custom' && localConfig.value.customTable) {
    return localConfig.value.customTable
  }
  return []
})

// S-box 名称
const currentSBoxName = computed(() => {
  if (localConfig.value.sboxType === 'preset' && localConfig.value.presetName) {
    return localConfig.value.presetName.toUpperCase()
  }
  return `自定义 ${localConfig.value.bitwidth}-bit`
})

// 计算属性
const tableSize = computed(() => Math.pow(2, localConfig.value.bitwidth))
const tablePlaceholder = computed(() => {
  const sample = Array.from({ length: Math.min(8, tableSize.value) }, (_, i) => i).join(', ')
  return `例如: ${sample}${tableSize.value > 8 ? ', ...' : ''}`
})

// 初始化：从 props 同步数据
watch(() => props.nodeData, (newData) => {
  if (newData) {
    localConfig.value = {
      sboxType: newData.sboxType || 'preset',
      bitwidth: newData.bitwidth || 8,
      presetName: newData.presetName || 'aes',
      customTable: newData.customTable || [],
      validationStatus: newData.validationStatus || null
    }

    // 如果有分析结果，显示它
    if (newData.analysisResult) {
      analysisResult.value = newData.analysisResult
    }
  }
}, { immediate: true, deep: true })

// 加载预设列表
async function loadPresets() {
  try {
    const response = await getPresets()
    availablePresets.value = Object.values(response.presets)
  } catch (error) {
    console.error('加载预设失败:', error)
  }
}

// 处理类型切换
function handleTypeChange() {
  validationStatus.value = null
  analysisResult.value = null

  if (localConfig.value.sboxType === 'preset') {
    localConfig.value.presetName = 'aes'
    localConfig.value.customTable = []
    tableInput.value = ''
    handlePresetChange()
  } else {
    localConfig.value.presetName = undefined
    selectedPresetDetail.value = null
  }
}

// 处理预设选择变化
async function handlePresetChange() {
  if (!localConfig.value.presetName) return

  try {
    // 获取预设详情
    const detail = await getPresetDetail(localConfig.value.presetName)
    selectedPresetDetail.value = detail

    // 更新位宽
    localConfig.value.bitwidth = detail.bitwidth

    // 预设模式默认有效
    validationStatus.value = { valid: true, errors: [] }
    localConfig.value.validationStatus = validationStatus.value

    // 显示分析结果
    analysisResult.value = detail.analysis

    // 通知父组件
    emit('update', localConfig.value)
  } catch (error) {
    console.error('获取预设详情失败:', error)
    validationStatus.value = {
      valid: false,
      errors: ['无法加载预设详情，请检查网络连接']
    }
  }
}

// 处理位宽变化
function handleBitwidthChange() {
  tableInput.value = ''
  validationStatus.value = null
  analysisResult.value = null
  localConfig.value.customTable = []
}

// 处理置换表输入
function handleTableInput() {
  const values = parseTableFromCSV(tableInput.value)
  localConfig.value.customTable = values
}

// 验证并保存
async function validateAndSave() {
  validating.value = true
  validationStatus.value = null
  analysisResult.value = null

  try {
    // 解析输入
    const values = parseTableFromCSV(tableInput.value)
    localConfig.value.customTable = values

    // 本地验证
    const result = validateSBoxTable(
      localConfig.value.customTable,
      localConfig.value.bitwidth
    )
    validationStatus.value = result

    if (result.valid) {
      // 调用后端 API 进行分析
      try {
        const analysis = await analyzeSBox(
          localConfig.value.customTable,
          localConfig.value.bitwidth
        )
        analysisResult.value = analysis

        // 更新配置
        localConfig.value.validationStatus = validationStatus.value
        emit('update', localConfig.value)
      } catch (error) {
        // API 调用失败，但本地验证通过
        console.warn('后端分析失败，但本地验证通过:', error)
        localConfig.value.validationStatus = validationStatus.value
        emit('update', localConfig.value)
      }
    }
  } finally {
    validating.value = false
  }
}

// 初始化加载预设
onMounted(() => {
  loadPresets()
})
</script>

<style scoped>
.sbox-property-editor {
  padding: 0;
}

.full-width {
  width: 100%;
}

.preset-option {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.preset-name {
  font-weight: 600;
  color: #1e293b;
}

.preset-info {
  font-size: 11px;
  color: #64748b;
}

.preset-detail {
  margin-top: 8px;
  padding: 8px;
  background: #f8fafc;
  border-radius: 4px;
  border: 1px solid #e2e8f0;
}

.detail-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
}

.detail-item .label {
  color: #64748b;
}

.detail-item .value {
  font-weight: 600;
  color: #0ea5e9;
}

.input-hint {
  margin-top: 4px;
  font-size: 11px;
  color: #64748b;
}

.validation-status {
  margin-top: 12px;
  padding: 8px;
  border-radius: 4px;
}

.valid-status {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #10b981;
  font-weight: 500;
  font-size: 13px;
}

.invalid-status {
  color: #ef4444;
}

.invalid-status ul {
  margin: 4px 0 0 16px;
  font-size: 12px;
}

.warning-status {
  color: #f59e0b;
  margin-top: 8px;
}

.warning-status ul {
  margin: 4px 0 0 16px;
  font-size: 12px;
}

.analysis-result {
  margin-top: 16px;
  padding: 12px;
  background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
  border-radius: 6px;
  border: 1px solid #bae6fd;
}

.result-header {
  font-size: 13px;
  font-weight: 600;
  color: #0369a1;
  margin-bottom: 8px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.result-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.result-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.result-item .label {
  font-size: 11px;
  color: #0c4a6e;
  text-transform: uppercase;
}

.result-item .value {
  font-size: 18px;
  font-weight: 700;
  color: #0284c7;
}
</style>