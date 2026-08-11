<!-- frontend/src/views/analysis-modes/DLCTModePanel.vue -->
<template>
  <div class="dlct-mode-wrapper">
    <ConfigPageLayout
      title="DLCT 分析模式"
      subtitle="切换差分线性特征分析，寻找高偏差的差分-线性对。"
    >
      <template #content>
        <ConfigCard title="分析范围" cardId="dlct-analysis-scope" :index="1">
          <OptionCards
            v-model="store.analysisScope"
            :options="scopeOptions"
          />
          <p class="scope-description">{{ scopeDescription }}</p>
        </ConfigCard>

        <ConfigCard title="计算方法" cardId="dlct-computation-method" :index="2">
          <OptionCards
            v-model="store.computationMethod"
            :options="methodOptions"
          />
        </ConfigCard>

        <ConfigCard title="输入方式" cardId="dlct-input-channel" :index="3">
          <OptionCards
            v-model="store.inputChannel"
            :options="inputChannelOptions"
          />

          <!-- 结构化输入 -->
          <div v-if="store.inputChannel === 'structured'" class="structured-input-panel">
            <el-select
              v-model="store.presetName"
              placeholder="选择演示预设"
              class="preset-select"
              @change="handlePresetChange"
            >
              <el-option
                v-for="p in presets"
                :key="p.id"
                :label="`${p.name}（${structureLabel(p.structure)}）`"
                :value="p.id"
              />
            </el-select>

            <el-alert
              v-if="store.presetName"
              type="info"
              :closable="false"
              :title="currentPresetDescription"
              class="preset-desc"
            />

            <div v-if="store.structuredConfig" class="structured-preview">
              <el-divider content-position="left">结构化配置预览</el-divider>
              <el-input
                type="textarea"
                :rows="6"
                :model-value="JSON.stringify(store.structuredConfig, null, 2)"
                readonly
              />
            </div>
          </div>
        </ConfigCard>

        <ConfigCard title="分析参数" cardId="dlct-analysis-params" :index="4">
          <div class="params-grid">
            <ParamCard
              label="偏差阈值"
              unit=""
              hint="仅返回偏差值大于阈值的结果"
            >
              <el-input-number
                v-model="store.biasThreshold"
                :min="0"
                :max="1"
                :step="0.05"
                :precision="2"
                class="full-width"
              />
            </ParamCard>

            <ParamCard
              label="最大结果数"
              unit="条"
              hint="返回的高偏差对数量上限"
            >
              <el-input-number
                v-model="store.maxResults"
                :min="1"
                :max="1000"
                :step="10"
                class="full-width"
              />
            </ParamCard>
          </div>
        </ConfigCard>
      </template>

      <template #summary>
        <SummaryPanel :items="summaryItems">
          <template #actions>
            <el-button
              class="primary-action"
              type="primary"
              :loading="loading"
              @click="handleExecute"
            >
              <el-icon v-if="!loading"><VideoPlay /></el-icon>
              <span>{{ loading ? '分析中...' : '启动 DLCT 分析' }}</span>
            </el-button>
          </template>
        </SummaryPanel>
      </template>
    </ConfigPageLayout>

    <!-- 结果区 -->
    <template v-if="store.result">
      <div class="result-section">
        <ConfigCard title="分析结果" cardId="dlct-result" :index="5">
          <!-- 方法选择理由 -->
          <div v-if="store.methodSelection" class="method-selection-banner">
            <el-tag type="success" effect="dark" size="large">
              方法: {{ methodLabel(store.methodSelection.recommendedMethod) }}
            </el-tag>
            <span class="reasoning">{{ store.methodSelection.reasoning }}</span>
          </div>

          <el-divider />

          <!-- 高偏差对列表 -->
          <DLCTBiasList :data="store.result.highBiasPairs" />

          <!-- DLCT 表热力图（仅当后端返回完整表时） -->
          <div v-if="store.result.dlctTable" class="heatmap-block">
            <DLCTTableHeatmap
              :table="store.result.dlctTable"
              :metadata="{
                inputSize: (store.result.metadata as any)?.inputSize ?? 0,
                outputSize: (store.result.metadata as any)?.outputSize ?? 0,
                algorithmName: (store.result.metadata as any)?.algorithmName ?? store.basicParams.algorithmName ?? ''
              }"
            />
          </div>

          <div class="execution-meta">
            <el-tag type="info" size="small">耗时: {{ store.result.executionTime }}s</el-tag>
            <el-tag type="info" size="small">方法: {{ store.result.computationMethod }}</el-tag>
            <el-tag type="info" size="small">高偏差对数: {{ store.result.highBiasPairs.length }}</el-tag>
          </div>
        </ConfigCard>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPlay } from '@element-plus/icons-vue'
import { useDLCTStore } from '@/stores/useDLCTStore'
import { analyzeDLCT, getDLCTPresets, type DLCTPreset } from '@/api/analyze/dlct'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'
import DLCTBiasList from '@/components/dlct/DLCTBiasList.vue'
import DLCTTableHeatmap from '@/components/dlct/DLCTTableHeatmap.vue'

const store = useDLCTStore()
const loading = ref(false)

const presets = ref<DLCTPreset[]>([])
const currentPresetDescription = ref('')

const inputChannelOptions = [
  {
    value: 'graph',
    label: '图形输入',
    desc: '使用画布上的轮函数图结构'
  },
  {
    value: 'structured',
    label: '结构化参数',
    desc: '直接填写 S盒表、线性层、ARX 操作，或选择演示预设'
  }
]

function structureLabel(structure: string): string {
  const labels: Record<string, string> = {
    sbox: 'S盒',
    spn: 'SPN',
    arx: 'ARX',
    feistel: 'Feistel'
  }
  return labels[structure] || structure
}

async function loadPresets() {
  try {
    presets.value = await getDLCTPresets()
  } catch (e) {
    console.warn('加载 DLCT 预设失败', e)
  }
}

function handlePresetChange(presetId: string) {
  const preset = presets.value.find(p => p.id === presetId)
  if (!preset) return
  store.applyPreset(preset as any)
  currentPresetDescription.value = preset.description
}

onMounted(loadPresets)

const scopeOptions = [
  {
    value: 'round',
    label: '单轮函数',
    desc: '分析完整轮函数的切换特性'
  },
  {
    value: 'sbox',
    label: '单个 S 盒',
    desc: '计算单个 S 盒的完整 DLCT 表'
  },
  {
    value: 'multi_round',
    label: '多轮中间层',
    desc: '分析多轮复合函数的切换特性'
  }
]

const methodOptions = [
  {
    value: 'auto',
    label: '自动选择',
    desc: '根据问题特征自动选择最优方法'
  },
  {
    value: 'walsh',
    label: 'Walsh 变换法',
    desc: '高效精确，适合中小规模'
  },
  {
    value: 'structural',
    label: '结构分解法',
    desc: '利用 SPN/Feistel 结构特性'
  },
  {
    value: 'milp',
    label: 'MILP 自动搜索',
    desc: '适合大规模和多轮分析'
  }
]

const scopeDescription = computed(() => {
  const option = scopeOptions.find(o => o.value === store.analysisScope)
  return option?.desc || ''
})

const summaryItems = computed(() => [
  {
    label: '分析范围',
    value: scopeOptions.find(o => o.value === store.analysisScope)?.label || ''
  },
  {
    label: '计算方法',
    value: methodOptions.find(o => o.value === store.computationMethod)?.label || ''
  },
  {
    label: '偏差阈值',
    value: store.biasThreshold.toFixed(2)
  },
  {
    label: '最大结果数',
    value: `${store.maxResults} 条`
  }
])

function methodLabel(method: string): string {
  const labels: Record<string, string> = {
    auto: '自动选择',
    walsh: 'Walsh 变换',
    structural: '结构分解',
    milp: 'MILP 搜索',
    arx: 'ARX 实验估计'
  }
  return labels[method] || method
}

async function handleExecute() {
  loading.value = true
  try {
    const request = {
      basicParams: store.basicParams,
      roundFunction: store.roundFunction,
      analysisScope: store.analysisScope,
      computationMethod: store.computationMethod,
      biasThreshold: store.biasThreshold,
      maxResults: store.maxResults,
      solverConfig: store.solverConfig,
      structuredConfig: store.inputChannel === 'structured' ? store.structuredConfig ?? undefined : undefined
    }

    const result = await analyzeDLCT(request as any)
    store.setResult(result)
    ElMessage.success(`分析完成：找到 ${result.highBiasPairs.length} 个高偏差对`)
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '分析失败')
  } finally {
    loading.value = false
  }
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.scope-description {
  margin: $spacing-md 0 0;
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  padding-left: $spacing-md;
  border-left: 3px solid $color-primary;
}

.params-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: $spacing-lg;

  @media (max-width: 1023px) {
    grid-template-columns: 1fr;
  }
}

.primary-action {
  width: 100%;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
  height: 44px;
}

.full-width {
  width: 100%;
}

.result-section {
  margin-top: $spacing-lg;
}

.method-selection-banner {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md;
  background: var(--el-color-success-light-9);
  border-radius: var(--radius-md);
  margin-bottom: $spacing-md;

  .reasoning {
    font-size: $font-size-base;
    color: $color-text-secondary-dark;
  }
}

.heatmap-block {
  margin-top: $spacing-lg;
}

.execution-meta {
  margin-top: $spacing-md;
  display: flex;
  gap: $spacing-sm;
  flex-wrap: wrap;
}

.structured-input-panel {
  margin-top: $spacing-md;

  .preset-select {
    width: 100%;
  }

  .preset-desc {
    margin-top: $spacing-sm;
  }

  .structured-preview {
    margin-top: $spacing-md;
  }
}
</style>