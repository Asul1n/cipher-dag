<template>
  <div class="analysis-sub-page">
    <header class="sub-header">
      <div class="title-group">
        <h3 class="main-title">AUTOMATA_FULL_SCAN_MODE</h3>
        <p class="sub-desc">利用启发式搜索算法进行全域路径挖掘与权重评估</p>
      </div>
      <div class="status-tag">STATUS: READY</div>
    </header>

    <div class="sub-content-grid">
      <div class="config-section">
        <h4 class="group-label">STRATEGY_CONFIGURATION</h4>
        <el-form label-position="top" class="academic-form">
          <el-form-item label="MAX_WEIGHT_THRESHOLD">
            <el-input-number 
              v-model="store.autoParams.maxWeight" 
              :min="1" :max="512" 
              controls-position="right"
              class="full-width"
            />
            <span class="item-hint">设置路径搜索的最大累积权重上限。</span>
          </el-form-item>

          <el-form-item label="RETURN_RESULT_MODE">
            <el-radio-group v-model="store.autoParams.searchMode" class="academic-radio">
              <el-radio-button value="best">BEST_ROUTE_ONLY</el-radio-button>
              <el-radio-button value="all">ALL_VALID_PATHS</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <!-- 新增：求解引擎选择 -->
          <el-form-item label="SOLVER_ENGINE">
            <el-radio-group v-model="store.solverConfig.engine" class="academic-radio">
              <el-radio-button value="stp">STP (SMT)</el-radio-button>
              <el-radio-button value="milp">MILP (CBC)</el-radio-button>
            </el-radio-group>
          </el-form-item>

          <!-- 新增：MILP 专属参数 -->
          <transition name="slide-fade">
            <div v-if="store.solverConfig.engine === 'milp'" class="milp-options">
              <el-form-item label="OPTIMIZATION_OBJECTIVE">
                <el-select v-model="store.solverConfig.objective" class="full-width">
                  <el-option label="最大化差分概率" value="max_probability" />
                  <el-option label="最小化活跃 S-box" value="min_active_sbox" />
                </el-select>
              </el-form-item>

              <el-form-item label="SOLVER_TIMEOUT">
                <el-input-number
                  v-model="store.solverConfig.timeout"
                  :min="30" :max="3600" :step="30"
                  controls-position="right"
                  class="full-width"
                />
                <span class="item-hint">求解超时时间（秒）。</span>
              </el-form-item>

              <el-form-item label="OPTIMALITY_GAP">
                <el-slider
                  v-model="store.solverConfig.gap"
                  :min="0" :max="0.1" :step="0.01"
                  :format-tooltip="(val: number) => `${(val * 100).toFixed(0)}%`"
                />
                <span class="item-hint">允许的最优解间隔（0% = 精确最优）。</span>
              </el-form-item>
            </div>
          </transition>

          <div class="action-area">
            <el-button class="execute-btn" @click="handleStart">
              START_SCAN_TASK
            </el-button>
          </div>
        </el-form>
      </div>

      <div class="info-section">
        <div class="info-card">
          <h5 class="card-title">MODE_EXPLANATION</h5>
          <ul class="info-list">
            <li>自动机模式会遍历算子状态转移图。</li>
            <li>适用于分析高轮次特征分布。</li>
            <li>计算复杂度随轮数呈指数级增长。</li>
          </ul>
        </div>
        <div class="terminal-preview">
          <div class="term-head">LIVE_STORE_STATE</div>
          <pre>{{ JSON.stringify(store.autoParams, null, 2) }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()
const activeTab = ref('config')

async function handleStart() {
  await store.submitTask('auto')
  ElMessage.success('任务已从 Store 提交')
}
</script>

<style lang="scss" scoped>
.analysis-sub-page {
  padding: 40px;
  height: 100%;
}

.sub-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 40px;
  .main-title { font-size: 20px; font-family: 'JetBrains Mono'; font-weight: 800; margin: 0; }
  .sub-desc { font-size: 12px; color: #64748b; margin: 5px 0 0; }
  .status-tag { 
    font-size: 10px; background: #f1f5f9; padding: 4px 10px; 
    border: 1px solid #cbd5e1; font-weight: bold; 
  }
}

.sub-content-grid {
  display: grid;
  grid-template-columns: 1fr 340px;
  gap: 50px;
}

// 学术表单统一样式
.academic-form {
  :deep(.el-form-item__label) {
    font-size: 11px; font-weight: 800; color: #1e293b;
    text-transform: uppercase; margin-bottom: 8px !important;
  }
  
  .full-width { width: 100%; }
  .item-hint { font-size: 11px; color: #94a3b8; font-style: italic; margin-top: 5px; display: block; }
}

.execute-btn {
  width: 100%; height: 50px; background: #1a1a1a; color: #fff;
  border: none; border-radius: 0; font-weight: 800; margin-top: 20px;
  &:hover { background: #2563eb; }
}

.info-section {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.info-card {
  border: 1px solid #e2e8f0; padding: 20px;
  .card-title { font-size: 12px; font-weight: 800; margin-bottom: 12px; border-left: 3px solid #2563eb; padding-left: 10px; }
  .info-list {
    margin: 0; padding-left: 18px; font-size: 11px; color: #64748b;
    li { margin-bottom: 8px; }
  }
}

.milp-options {
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  padding: 15px;
  margin: 10px 0;
  border-radius: 4px;
}

.slide-fade-enter-active,
.slide-fade-leave-active {
  transition: all 0.3s ease;
}

.slide-fade-enter-from,
.slide-fade-leave-to {
  opacity: 0;
  transform: translateY(-10px);
}

.terminal-preview {
  background: #0f172a; border-radius: 4px; padding: 15px;
  .term-head { color: #475569; font-size: 9px; margin-bottom: 10px; font-weight: 800; }
  pre { margin: 0; color: #38bdf8; font-size: 11px; font-family: 'JetBrains Mono'; }
}
</style>