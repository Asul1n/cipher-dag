<template>
  <div class="industrial-page">
    <!-- 顶部工具栏 -->
    <header class="toolbar">
      <div class="toolbar-left">
        <span class="section-label">自动化扫描</span>
        <span class="separator"></span>
        <span class="breadcrumb">ANALYSIS / AUTO_SCAN</span>
      </div>
      <div class="toolbar-right">
        <div class="status-indicator"></div>
        <span class="status-text">READY</span>
      </div>
    </header>

    <!-- 主内容区 -->
    <div class="main-area">
      <!-- 左侧配置 -->
      <div class="config-column">
        <!-- 基础策略 -->
        <div class="config-section">
          <div class="section-header">
            <span class="section-number">01</span>
            <span class="section-title">基础策略</span>
          </div>

          <div class="config-item">
            <label class="config-label">权重阈值</label>
            <div class="input-line">
              <input
                type="number"
                v-model="store.autoParams.maxWeight"
                class="num-input"
              />
              <span class="input-unit">MAX</span>
            </div>
          </div>

          <div class="config-item">
            <label class="config-label">返回模式</label>
            <div class="radio-group">
              <label class="radio-option" :class="{ active: store.autoParams.searchMode === 'best' }">
                <input type="radio" value="best" v-model="store.autoParams.searchMode" />
                <span class="radio-box"></span>
                <span class="radio-label">最佳路径</span>
              </label>
              <label class="radio-option" :class="{ active: store.autoParams.searchMode === 'all' }">
                <input type="radio" value="all" v-model="store.autoParams.searchMode" />
                <span class="radio-box"></span>
                <span class="radio-label">所有路径</span>
              </label>
            </div>
          </div>
        </div>

        <!-- 求解引擎 -->
        <div class="config-section">
          <div class="section-header">
            <span class="section-number">02</span>
            <span class="section-title">求解引擎</span>
          </div>

          <div class="engine-grid">
            <div
              class="engine-option"
              :class="{ active: store.solverConfig.engine === 'stp' }"
              @click="store.setEngine('stp')"
            >
              <div class="engine-tag">STP</div>
              <div class="engine-info">
                <span class="engine-name">SMT Solver</span>
                <span class="engine-desc">默认求解器</span>
              </div>
            </div>
            <div
              class="engine-option"
              :class="{ active: store.solverConfig.engine === 'milp' }"
              @click="store.setEngine('milp')"
            >
              <div class="engine-tag">MILP</div>
              <div class="engine-info">
                <span class="engine-name">CBC Solver</span>
                <span class="engine-desc">优化求解</span>
              </div>
              <div class="engine-badge">NEW</div>
            </div>
          </div>

          <!-- MILP 配置 -->
          <transition name="expand">
            <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
              <div class="config-item">
                <label class="config-label">优化目标</label>
                <select v-model="store.solverConfig.objective" class="select-input">
                  <option value="max_probability">最大化概率</option>
                  <option value="min_active_sbox">最小化 S-box</option>
                </select>
              </div>

              <div class="config-item">
                <label class="config-label">超时时间</label>
                <div class="input-line">
                  <input
                    type="number"
                    v-model="store.solverConfig.timeout"
                    class="num-input"
                  />
                  <span class="input-unit">SEC</span>
                </div>
              </div>

              <div class="config-item">
                <label class="config-label">最优间隔</label>
                <div class="slider-line">
                  <input
                    type="range"
                    v-model="store.solverConfig.gap"
                    min="0"
                    max="0.1"
                    step="0.01"
                    class="slider"
                  />
                  <span class="slider-value">{{ (store.solverConfig.gap * 100).toFixed(0) }}%</span>
                </div>
              </div>
            </div>
          </transition>
        </div>

        <!-- 启动按钮 -->
        <div class="action-bar">
          <button class="btn-execute" @click="handleStart">
            <span class="btn-icon">▶</span>
            <span>执行扫描</span>
          </button>

          <button class="btn-constraint" @click="onConstraintConfig">
            <span class="btn-icon">⚙</span>
            <span>约束配置</span>
          </button>
        </div>
      </div>

      <!-- 右侧状态栏 -->
      <div class="status-column">
        <!-- 实时状态 -->
        <div class="status-panel">
          <div class="panel-header">状态</div>
          <div class="status-list">
            <div class="status-row">
              <span class="status-key">引擎</span>
              <span class="status-val">{{ store.solverConfig.engine.toUpperCase() }}</span>
            </div>
            <div class="status-row">
              <span class="status-key">模式</span>
              <span class="status-val">{{ store.autoParams.searchMode === 'best' ? 'BEST' : 'ALL' }}</span>
            </div>
            <div class="status-row">
              <span class="status-key">权重</span>
              <span class="status-val">{{ store.autoParams.maxWeight }}</span>
            </div>
            <div class="status-row" v-if="store.solverConfig.engine === 'milp'">
              <span class="status-key">超时</span>
              <span class="status-val">{{ store.solverConfig.timeout }}s</span>
            </div>
          </div>
        </div>

        <!-- 说明 -->
        <div class="info-panel">
          <div class="panel-header">说明</div>
          <div class="info-list">
            <p>▸ 自动机模式遍历算子状态转移图</p>
            <p>▸ 适用于高轮次特征分析</p>
            <p>▸ MILP 支持概率最优化</p>
          </div>
        </div>

        <!-- 数据预览 -->
        <div class="data-panel">
          <div class="panel-header">DATA</div>
          <pre class="data-code">{{ JSON.stringify({...store.autoParams, engine: store.solverConfig.engine}, null, 2) }}</pre>
        </div>
      </div>
    </div>

    <!-- 约束管理面板 -->
    <ConstraintManager />
  </div>
</template>

<script setup lang="ts">
import { Setting } from '@element-plus/icons-vue'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useConstraintStore } from '@/stores/useConstraintStore'
import ConstraintManager from '@/components/constraints/ConstraintManager.vue'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()
const constraintStore = useConstraintStore()

async function handleStart() {
  await store.submitTask('auto')
  ElMessage({ message: '已提交', type: 'success' })
}

function onConstraintConfig() {
  constraintStore.isManagerVisible = true
}
</script>

<style lang="scss" scoped>
$gray-900: #0a0a0a;
$gray-800: #171717;
$gray-700: #262626;
$gray-600: #404040;
$gray-500: #525252;
$gray-400: #737373;
$gray-300: #a3a3a3;
$gray-200: #d4d4d4;
$gray-100: #e5e5e5;
$gray-50: #fafafa;

$accent: #3b82f6;
$success: #22c55e;

.industrial-page {
  height: calc(100vh - 60px);
  background: $gray-900;
  color: $gray-100;
  font-family: 'JetBrains Mono', 'SF Mono', monospace;
  display: flex;
  flex-direction: column;
}

// 顶部工具栏
.toolbar {
  height: 40px;
  background: $gray-800;
  border-bottom: 1px solid $gray-700;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 24px;

  .toolbar-left {
    display: flex;
    align-items: center;
    gap: 12px;

    .section-label {
      font-size: 13px;
      font-weight: 600;
      color: $gray-50;
    }

    .separator {
      width: 1px;
      height: 14px;
      background: $gray-600;
    }

    .breadcrumb {
      font-size: 11px;
      color: $gray-500;
      letter-spacing: 1px;
    }
  }

  .toolbar-right {
    display: flex;
    align-items: center;
    gap: 8px;

    .status-indicator {
      width: 6px;
      height: 6px;
      background: $success;
      border-radius: 50%;
    }

    .status-text {
      font-size: 10px;
      color: $success;
      letter-spacing: 1px;
    }
  }
}

// 主区域
.main-area {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 260px;
  gap: 1px;
  background: $gray-700;
  overflow: hidden;
}

// 左侧配置
.config-column {
  background: $gray-900;
  padding: 32px 40px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 32px;
}

.config-section {
  .section-header {
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 20px;
    padding-bottom: 12px;
    border-bottom: 1px solid $gray-700;

    .section-number {
      font-size: 10px;
      color: $gray-500;
      letter-spacing: 1px;
    }

    .section-title {
      font-size: 12px;
      font-weight: 600;
      color: $gray-300;
      letter-spacing: 0.5px;
    }
  }
}

.config-item {
  margin-bottom: 20px;

  .config-label {
    display: block;
    font-size: 11px;
    color: $gray-500;
    letter-spacing: 0.5px;
    margin-bottom: 8px;
  }
}

.input-line {
  display: flex;
  align-items: center;
  gap: 12px;
  border: 1px solid $gray-700;
  background: $gray-800;

  .num-input {
    flex: 1;
    background: transparent;
    border: none;
    padding: 12px 16px;
    font-size: 14px;
    color: $gray-50;
    font-family: inherit;
    outline: none;

    &::-webkit-inner-spin-button {
      -webkit-appearance: none;
    }
  }

  .input-unit {
    font-size: 10px;
    color: $gray-500;
    padding-right: 16px;
    letter-spacing: 1px;
  }
}

.radio-group {
  display: flex;
  gap: 1px;
  background: $gray-700;
}

.radio-option {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
  background: $gray-800;
  cursor: pointer;
  transition: background 0.15s;

  input {
    display: none;
  }

  .radio-box {
    width: 12px;
    height: 12px;
    border: 1px solid $gray-500;
    position: relative;

    &::after {
      content: '';
      position: absolute;
      inset: 2px;
      background: $accent;
      opacity: 0;
      transition: opacity 0.15s;
    }
  }

  .radio-label {
    font-size: 12px;
    color: $gray-400;
  }

  &.active {
    background: $gray-700;

    .radio-box::after {
      opacity: 1;
    }

    .radio-label {
      color: $gray-100;
    }
  }

  &:hover {
    background: $gray-700;
  }
}

// 引擎选择
.engine-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1px;
  background: $gray-700;
}

.engine-option {
  padding: 20px;
  background: $gray-800;
  cursor: pointer;
  transition: background 0.15s;
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 12px;

  .engine-tag {
    font-size: 16px;
    font-weight: 700;
    color: $gray-300;
    letter-spacing: 2px;
  }

  .engine-info {
    display: flex;
    flex-direction: column;
    gap: 4px;

    .engine-name {
      font-size: 11px;
      color: $gray-400;
    }

    .engine-desc {
      font-size: 10px;
      color: $gray-500;
    }
  }

  .engine-badge {
    position: absolute;
    top: 12px;
    right: 12px;
    font-size: 9px;
    padding: 2px 6px;
    background: $accent;
    color: white;
    letter-spacing: 0.5px;
  }

  &.active {
    background: $gray-700;

    .engine-tag {
      color: $accent;
    }
  }

  &:hover {
    background: $gray-700;
  }
}

// MILP 配置
.milp-config {
  margin-top: 16px;
  padding: 16px;
  background: $gray-800;
  border-left: 2px solid $accent;

  .select-input {
    width: 100%;
    background: $gray-900;
    border: 1px solid $gray-700;
    padding: 10px 12px;
    font-size: 12px;
    color: $gray-100;
    font-family: inherit;
    outline: none;

    &:focus {
      border-color: $accent;
    }

    option {
      background: $gray-800;
      color: $gray-100;
    }
  }

  .slider-line {
    display: flex;
    align-items: center;
    gap: 12px;

    .slider {
      flex: 1;
      -webkit-appearance: none;
      height: 2px;
      background: $gray-600;
      outline: none;

      &::-webkit-slider-thumb {
        -webkit-appearance: none;
        width: 12px;
        height: 12px;
        background: $accent;
        cursor: pointer;
      }
    }

    .slider-value {
      font-size: 12px;
      color: $accent;
      min-width: 32px;
    }
  }
}

.expand-enter-active,
.expand-leave-active {
  transition: all 0.2s;
  max-height: 300px;
  overflow: hidden;
}

.expand-enter-from,
.expand-leave-to {
  max-height: 0;
  opacity: 0;
}

// 启动按钮
.action-bar {
  margin-top: auto;
  padding-top: 32px;
  display: flex;
  gap: 12px;

  .btn-execute {
    flex: 1;
    height: 52px;
    background: $accent;
    border: none;
    color: white;
    font-size: 13px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    transition: background 0.15s;

    &:hover {
      background: #2563eb;
    }

    .btn-icon {
      font-size: 10px;
    }
  }

  .btn-constraint {
    height: 52px;
    background: $gray-700;
    border: 1px solid $gray-600;
    color: $gray-200;
    font-size: 13px;
    font-weight: 600;
    font-family: inherit;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    transition: all 0.15s;
    padding: 0 24px;

    &:hover {
      background: $gray-600;
      border-color: $gray-500;
    }

    .btn-icon {
      font-size: 14px;
    }
  }
}

// 右侧状态栏
.status-column {
  background: $gray-800;
  border-left: 1px solid $gray-700;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.status-panel,
.info-panel,
.data-panel {
  border-bottom: 1px solid $gray-700;

  .panel-header {
    padding: 12px 16px;
    font-size: 10px;
    color: $gray-500;
    letter-spacing: 1px;
    background: $gray-900;
  }
}

.status-list {
  padding: 12px 16px;

  .status-row {
    display: flex;
    justify-content: space-between;
    padding: 8px 0;

    .status-key {
      font-size: 11px;
      color: $gray-500;
    }

    .status-val {
      font-size: 11px;
      color: $gray-200;
      font-weight: 500;
    }
  }
}

.info-list {
  padding: 12px 16px;

  p {
    margin: 0;
    padding: 6px 0;
    font-size: 11px;
    color: $gray-400;
  }
}

.data-panel {
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;

  .data-code {
    margin: 0;
    padding: 12px;
    font-size: 10px;
    color: $gray-500;
    overflow: auto;
    flex: 1;
  }
}

// 响应式
@media (max-width: 768px) {
  .main-area {
    grid-template-columns: 1fr;
  }

  .status-column {
    border-left: none;
    border-top: 1px solid $gray-700;
  }

  .engine-grid {
    grid-template-columns: 1fr;
  }
}
</style>