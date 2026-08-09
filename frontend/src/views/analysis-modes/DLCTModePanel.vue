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

        <ConfigCard title="分析参数" cardId="dlct-analysis-params" :index="3">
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
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { VideoPlay } from '@element-plus/icons-vue'
import { useDLCTStore } from '@/stores/useDLCTStore'
import { analyzeDLCT } from '@/api/analyze/dlct'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import OptionCards from '@/components/analysis/OptionCards.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'

const store = useDLCTStore()
const loading = ref(false)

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
      solverConfig: store.solverConfig
    }

    const result = await analyzeDLCT(request)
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
</style>