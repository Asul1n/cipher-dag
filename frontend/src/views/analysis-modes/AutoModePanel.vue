frontend/src/views/analysis-modes/AutoModePanel.vue
<template>
  <div class="auto-mode-wrapper">
    <ConfigPageLayout title="自动搜索模式" subtitle="全局扫描候选路线，自动发现最优差分或线性特征。">
      <template #content>
        <ConfigCard title="分析类型" cardId="auto-analysis-type" :index="1">
          <OptionCards
            v-model="store.autoParams.analysisType"
            :options="analysisTypeOptions"
          />
          <p class="type-description">{{ analysisTypeDescription }}</p>
        </ConfigCard>

        <ConfigCard title="搜索策略" cardId="auto-search-strategy" :index="2">
          <div class="strategy-grid">
            <ParamCard label="权重阈值" unit="max" hint="较小的值会找到更优的路径">
              <el-input-number
                v-model="store.autoParams.maxWeight"
                :min="1"
                :max="512"
                :step="1"
                class="full-width"
              />
            </ParamCard>

            <ParamCard
              v-if="store.autoParams.searchMode === 'all'"
              label="返回上限"
              unit="条"
              hint="最多返回的路径条数，达到上限后可能仍有更多路径"
            >
              <el-input-number
                v-model="store.autoParams.limit"
                :min="1"
                :max="1000"
                :step="10"
                class="full-width"
              />
            </ParamCard>

            <div class="strategy-option">
              <label class="strategy-label">返回模式</label>
              <OptionCards
                v-model="store.autoParams.searchMode"
                :options="searchModeOptions"
                direction="vertical"
              />
            </div>

            <div class="strategy-option">
              <label class="strategy-label">权重搜索方式</label>
              <OptionCards
                v-model="store.autoParams.strategy"
                :options="strategyOptions"
                direction="vertical"
              />
            </div>
          </div>
        </ConfigCard>

        <ConfigCard title="求解引擎" cardId="auto-solver-engine" :index="3">
          <OptionCards
            v-model="store.solverConfig.engine"
            :options="engineOptions"
          />

          <!-- 等待超时：两种引擎通用，用户可承受的求解等待时间 -->
          <div class="param-row timeout-row">
            <ParamCard label="等待超时" unit="秒" hint="求解可等待的最长时间，范围 30-3600">
              <el-input-number
                v-model="store.solverConfig.timeout"
                :min="30"
                :max="3600"
                :step="30"
                class="full-width"
              />
            </ParamCard>
          </div>

          <transition name="expand">
            <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
              <el-form label-position="top" class="config-form">
                <el-form-item label="优化目标">
                  <el-select v-model="store.solverConfig.objective" class="full-width">
                    <el-option label="最大化概率" value="max_probability" />
                    <el-option label="最小化 S-box 数量" value="min_active_sbox" />
                  </el-select>
                </el-form-item>

                <el-form-item label="最优解间隔">
                  <el-slider
                    v-model="store.solverConfig.gap"
                    :min="0"
                    :max="0.1"
                    :step="0.01"
                    :format-tooltip="formatGap"
                  />
                </el-form-item>
              </el-form>
            </div>
          </transition>
        </ConfigCard>

        <ConfigCard title="方法论说明" cardId="auto-methodology" :index="4" :defaultCollapsed="true">
          <div class="methodology-content">
            <p v-if="store.autoParams.analysisType === 'diff'">
              自动差分分析通过搜索所有可能的输入差分，找到概率最高的差分路径。
            </p>
            <p v-else>
              自动线性分析通过搜索所有可能的线性掩码，找到偏差最显著的线性特征。
            </p>
            <div class="formula-box">
              <span v-if="store.autoParams.analysisType === 'diff'">
                $$ \max_{\Delta X, \Delta Y} Pr[\Delta X \to \Delta Y] $$
              </span>
              <span v-else>
                $$ \max_{\Gamma X, \Gamma Y} |Bias(\Gamma X \cdot X \oplus \Gamma Y \cdot Y)| $$
              </span>
            </div>
            <ul class="doc-notes">
              <li>自动探索最佳传播路径</li>
              <li>支持 ARX 和 SPN 类算法</li>
              <li>可结合用户约束进行定向搜索</li>
            </ul>
          </div>
        </ConfigCard>
      </template>

      <template #summary>
        <SummaryPanel :items="summaryItems">
          <template #actions>
            <el-button class="primary-action" type="primary" @click="submitAnalysis">
              <el-icon><VideoPlay /></el-icon>
              <span>启动自动搜索</span>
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
import { computed } from 'vue'
import { Setting, VideoPlay } from '@element-plus/icons-vue'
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

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

const analysisTypeOptions = [
  { value: 'diff', label: '差分分析', desc: '搜索最优差分路径' },
  { value: 'linear', label: '线性分析', desc: '搜索最优线性特征' }
]

const searchModeOptions = [
  { value: 'best', label: '最佳路径', desc: '仅返回概率最高的一条' },
  { value: 'all', label: '所有路径', desc: '返回所有满足阈值的路线' }
]

const strategyOptions = [
  { value: 'linear', label: '线性扫描', desc: '从 0 逐个权重试，最保守但可能较慢' },
  { value: 'binary', label: '二分搜索', desc: '折半逼近最小权重，大幅减少 STP 调用' }
]

const engineOptions = [
  { value: 'stp', label: 'STP', desc: '基于位向量的 SMT 求解器' },
  { value: 'milp', label: 'MILP', desc: '混合整数线性规划' }
]

const analysisTypeDescription = computed(() =>
  store.autoParams.analysisType === 'diff'
    ? '自动搜索最优差分路径，计算差分概率。'
    : '自动搜索最优线性特征，计算线性偏差。'
)

const formatGap = (val: number) => `${(val * 100).toFixed(0)}%`

// 返回上限仅对「所有路径」有意义，其他模式不展示，避免摘要里出现无效配置
const summaryItems = computed(() => [
  { label: '分析类型', value: store.autoParams.analysisType === 'diff' ? '差分分析' : '线性分析' },
  { label: '返回模式', value: store.autoParams.searchMode === 'best' ? '最佳路径' : '所有路径' },
  { label: '求解引擎', value: store.solverConfig.engine.toUpperCase() },
  { label: '权重阈值', value: store.autoParams.maxWeight },
  ...(store.autoParams.searchMode === 'all'
    ? [{ label: '返回上限', value: store.autoParams.limit }]
    : [])
])

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  // 根据用户选择的 searchMode 映射到正确的 mode 参数
  // 'best' -> 'optimal' (最佳路径)
  // 'all'  -> 'all_sat'  (所有路径)
  const mode = store.autoParams.searchMode === 'best' ? 'optimal' : 'all_sat'

  if (store.autoParams.analysisType === 'linear') {
    await linearService.startLinearAnalysis(mode)
  } else {
    await diffService.startDifferentialAnalysis(mode)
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

.strategy-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: $spacing-lg;
}

.strategy-option {
  .strategy-label {
    display: block;
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    margin-bottom: $spacing-md;
  }
}

.milp-config {
  margin-top: $spacing-lg;
  padding-top: $spacing-lg;
  border-top: 1px solid var(--border);
}

.config-form {
  :deep(.el-form-item) {
    margin-bottom: $spacing-lg;
  }

  :deep(.el-form-item__label) {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    padding-bottom: $spacing-xs;
  }

  :deep(.el-input__wrapper),
  :deep(.el-select .el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-row {
  margin-bottom: $spacing-lg;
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

.expand-enter-active,
.expand-leave-active {
  transition: opacity $transition-base, transform $transition-base;
}

.expand-enter-from,
.expand-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}

@media (max-width: 1023px) {
  .strategy-grid {
    grid-template-columns: 1fr;
  }
}
</style>

