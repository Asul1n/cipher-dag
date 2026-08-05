<template>
  <div class="auto-mode-content">
    <!-- 配置内容 -->
    <div class="config-section">
      <!-- 分析类型选择 -->
      <ConfigCard title="分析类型" cardId="auto-analysis-type">
        <div class="analysis-type-selector">
          <el-radio-group v-model="store.autoParams.analysisType" size="large">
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

      <!-- 搜索策略 -->
      <ConfigCard title="搜索策略" cardId="auto-search-strategy">
        <el-form label-position="top" class="config-form">
          <el-form-item label="权重阈值">
            <el-input-number
              v-model="store.autoParams.maxWeight"
              :min="1"
              :max="512"
              :step="1"
              class="full-width"
            />
            <div class="param-hint">
              搜索的最大权重限制，较小的值会找到更优的路径
            </div>
          </el-form-item>

          <el-form-item label="返回模式">
            <el-radio-group v-model="store.autoParams.searchMode">
              <el-radio-button label="best">
                <div class="mode-option">
                  <el-icon><Star /></el-icon>
                  <span>最佳路径</span>
                </div>
              </el-radio-button>
              <el-radio-button label="all">
                <div class="mode-option">
                  <el-icon><List /></el-icon>
                  <span>所有路径</span>
                </div>
              </el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-form>
      </ConfigCard>

      <!-- 求解引擎 -->
      <ConfigCard title="求解引擎" cardId="auto-solver-engine">
        <div class="engine-grid">
          <div
            class="engine-card"
            :class="{ active: store.solverConfig.engine === 'stp' }"
            @click="store.setEngine('stp')"
          >
            <div class="engine-header">
              <div class="engine-logo">STP</div>
              <el-tag v-if="store.solverConfig.engine === 'stp'" type="success" size="small">
                当前
              </el-tag>
            </div>
            <div class="engine-info">
              <div class="engine-name">SMT Solver</div>
              <div class="engine-desc">基于位向量的约束求解器，适合复杂的密码分析</div>
            </div>
          </div>

          <div
            class="engine-card"
            :class="{ active: store.solverConfig.engine === 'milp' }"
            @click="store.setEngine('milp')"
          >
            <div class="engine-header">
              <div class="engine-logo">MILP</div>
              <el-tag v-if="store.solverConfig.engine === 'milp'" type="success" size="small">
                当前
              </el-tag>
              <el-tag type="warning" size="small">NEW</el-tag>
            </div>
            <div class="engine-info">
              <div class="engine-name">Mixed Integer LP</div>
              <div class="engine-desc">混合整数线性规划，支持最优解搜索</div>
            </div>
          </div>
        </div>

        <!-- MILP 专属配置 -->
        <transition name="slide-fade">
          <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
            <el-form label-position="top" class="config-form">
              <el-form-item label="优化目标">
                <el-select v-model="store.solverConfig.objective" class="full-width">
                  <el-option label="最大化概率" value="max_probability" />
                  <el-option label="最小化 S-box 数量" value="min_active_sbox" />
                </el-select>
              </el-form-item>

              <el-form-item label="求解超时">
                <el-input-number
                  v-model="store.solverConfig.timeout"
                  :min="30"
                  :max="3600"
                  :step="30"
                  class="full-width"
                />
                <span class="param-unit">秒</span>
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

      <!-- 方法论说明 -->
      <ConfigCard title="方法论说明" cardId="auto-methodology" :defaultCollapsed="true">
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
    </div>

    <!-- 底部操作按钮 -->
    <div class="action-footer">
      <el-button class="run-btn" type="primary" @click="submitAnalysis">
        <el-icon><VideoPlay /></el-icon>
        <span>启动自动搜索</span>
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
import { computed } from 'vue'
import {
  Setting,
  VideoPlay,
  TrendCharts,
  DataLine,
  Star,
  List
} from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { useLinearAnalysisService } from '@/api/analyze/linear'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()
const diffService = useDiffAnalysisService()
const linearService = useLinearAnalysisService()

// 动态描述
const analysisTypeDescription = computed(() =>
  store.autoParams.analysisType === 'diff'
    ? '自动搜索最优差分路径，计算差分概率'
    : '自动搜索最优线性特征，计算线性偏差'
)

// 格式化间隔
const formatGap = (val: number) => `${(val * 100).toFixed(0)}%`

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  if (store.autoParams.analysisType === 'linear') {
    await linearService.startLinearAnalysis('auto')
  } else {
    await diffService.startDifferentialAnalysis('auto')
  }
}
</script>

<style lang="scss" scoped>
.auto-mode-content {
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

.config-form {
  :deep(.el-form-item) {
    margin-bottom: 18px;
  }

  :deep(.el-form-item__label) {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
  }
}

.full-width {
  width: 100%;
}

.param-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #94a3b8;
}

.param-unit {
  margin-left: 8px;
  font-size: 12px;
  color: #64748b;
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

// 模式选择
.mode-option {
  display: flex;
  align-items: center;
  gap: 8px;
}

// 引擎选择
.engine-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}

.engine-card {
  padding: 20px;
  background: #fff;
  border: 2px solid #e2e8f0;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    border-color: #3b82f6;
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(59, 130, 246, 0.15);
  }

  &.active {
    border-color: #3b82f6;
    background: #eff6ff;
  }

  .engine-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }

  .engine-logo {
    font-size: 20px;
    font-weight: 700;
    color: #1e293b;
    font-family: 'JetBrains Mono', monospace;
  }

  .engine-name {
    font-size: 14px;
    font-weight: 600;
    color: #334155;
    margin-bottom: 4px;
  }

  .engine-desc {
    font-size: 12px;
    color: #64748b;
  }
}

// MILP 配置
.milp-config {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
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
  .engine-grid {
    grid-template-columns: 1fr;
  }

  .action-footer {
    flex-direction: column;
  }
}
</style>