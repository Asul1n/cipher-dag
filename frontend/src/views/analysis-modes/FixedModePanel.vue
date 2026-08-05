<template>
  <div class="fixed-mode-content">
    <!-- 配置内容 -->
    <div class="config-section">
      <ConfigCard title="基础配置" cardId="fixed-basic-config">
        <el-form label-position="top" class="config-form">
          <el-form-item label="分析类型">
            <el-select v-model="store.fixedParams.analysisType" class="full-width">
              <el-option label="差分分析" value="diff" />
              <el-option label="线性分析" value="linear" />
            </el-select>
          </el-form-item>

          <div class="form-row">
            <el-form-item label="输入差分 (HEX)">
              <el-input v-model="store.fixedParams.inputDiff" placeholder="0x0001" />
            </el-form-item>
            <el-form-item label="输出差分 (HEX)">
              <el-input v-model="store.fixedParams.outputDiff" placeholder="0x1000" />
            </el-form-item>
          </div>
        </el-form>
      </ConfigCard>

      <ConfigCard title="方法论说明" cardId="fixed-methodology" :defaultCollapsed="true">
        <div class="methodology-content">
          <p>固定场景挖掘用于验证特定输入输出路径的传播概率。</p>
          <div class="formula-box">
            $$ Pr[\Delta IN \to \Delta OUT] = \sum_{path} \prod p_i $$
          </div>
          <ul class="doc-notes">
            <li>支持 16/32/64/128 位分组算法。</li>
            <li>计算引擎会自动识别活跃 S 盒。</li>
          </ul>
        </div>
      </ConfigCard>

      <ConfigCard title="实时参数预览" cardId="fixed-params-preview" :defaultCollapsed="true">
        <div class="terminal-box">
          <pre>{{ JSON.stringify(store.fixedParams, null, 2) }}</pre>
        </div>
      </ConfigCard>
    </div>

    <!-- 底部操作按钮 -->
    <div class="action-footer">
      <el-button class="run-btn" @click="submitAnalysis">
        执行搜索任务
      </el-button>
      <el-button class="constraint-btn" @click="onConstraintConfig">
        <el-icon><Setting /></el-icon>
        高级约束配置
      </el-button>
    </div>

    <!-- 约束管理面板 -->
    <ConstraintManager />
  </div>
</template>

<script setup lang="ts">
import { Setting } from '@element-plus/icons-vue'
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

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}

async function submitAnalysis() {
  if (store.fixedParams.analysisType === 'linear') {
    await linearService.startLinearAnalysis('fixed')
  } else {
    await diffService.startDifferentialAnalysis('fixed')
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

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.methodology-content {
  font-size: 13px;
  color: #475569;
  line-height: 1.6;

  p {
    margin-bottom: 12px;
  }
}

.formula-box {
  background: #f8fafc;
  padding: 16px;
  margin: 12px 0;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
  text-align: center;
}

.doc-notes {
  padding-left: 20px;
  margin-top: 12px;

  li {
    margin-bottom: 8px;
  }
}

.terminal-box {
  background: #0f172a;
  padding: 16px;
  border-radius: 4px;

  pre {
    margin: 0;
    color: #38bdf8;
    font-size: 12px;
    font-family: 'JetBrains Mono', 'Courier New', monospace;
  }
}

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
  background: #1a1a1a;
  color: #fff;
  border: none;
  font-weight: 700;
  font-size: 14px;
  border-radius: 6px;
  transition: all 0.2s ease;

  &:hover {
    background: #2563eb;
    transform: translateY(-1px);
  }

  &:active {
    transform: translateY(0);
  }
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
  transition: all 0.2s ease;

  &:hover {
    background: #f8fafc;
    border-color: #2563eb;
    color: #2563eb;
  }
}

// 响应式
@media (max-width: 768px) {
  .form-row {
    grid-template-columns: 1fr;
  }

  .action-footer {
    flex-direction: column;
  }
}
</style>