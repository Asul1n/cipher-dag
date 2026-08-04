<template>
  <div class="glass-analysis-wrapper">
    <!-- 动态背景 -->
    <div class="animated-bg">
      <div class="gradient-sphere sphere-1"></div>
      <div class="gradient-sphere sphere-2"></div>
      <div class="gradient-sphere sphere-3"></div>
      <div class="grid-pattern"></div>
    </div>

    <!-- 头部 -->
    <header class="glass-header">
      <div class="header-left">
        <div class="logo-glass">
          <svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="10"></circle>
            <polygon points="10 8 16 12 10 16 10 8"></polygon>
          </svg>
        </div>
        <div class="header-info">
          <h1 class="header-title">自动化扫描模式</h1>
          <span class="header-subtitle">Automata Full Scan Mode</span>
        </div>
      </div>
      <div class="header-right">
        <div class="status-glass">
          <span class="pulse-ring"></span>
          <span class="status-dot"></span>
          <span>READY</span>
        </div>
      </div>
    </header>

    <!-- 主内容 -->
    <div class="glass-content">
      <div class="content-grid">
        <!-- 左侧配置 -->
        <div class="config-area">
          <!-- 基础策略 -->
          <div class="glass-card">
            <div class="card-glow"></div>
            <div class="card-header">
              <div class="card-icon">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="3"></circle>
                  <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
                </svg>
              </div>
              <h3 class="card-title">策略配置</h3>
            </div>
            <div class="card-body">
              <el-form label-position="top">
                <!-- 权重阈值 -->
                <el-form-item>
                  <template #label>
                    <span class="label-text">最大权重阈值</span>
                  </template>
                  <el-input-number
                    v-model="store.autoParams.maxWeight"
                    :min="1"
                    :max="512"
                    controls-position="right"
                    class="glass-number"
                  />
                  <p class="field-hint">设置路径搜索的最大累积权重上限</p>
                </el-form-item>

                <!-- 返回模式 -->
                <el-form-item>
                  <template #label>
                    <span class="label-text">结果返回模式</span>
                  </template>
                  <div class="mode-selector">
                    <div
                      class="mode-card"
                      :class="{ active: store.autoParams.searchMode === 'best' }"
                      @click="store.autoParams.searchMode = 'best'"
                    >
                      <div class="mode-icon">⭐</div>
                      <div class="mode-info">
                        <span class="mode-name">最佳路径</span>
                        <span class="mode-desc">返回单条最优结果</span>
                      </div>
                    </div>
                    <div
                      class="mode-card"
                      :class="{ active: store.autoParams.searchMode === 'all' }"
                      @click="store.autoParams.searchMode = 'all'"
                    >
                      <div class="mode-icon">📋</div>
                      <div class="mode-info">
                        <span class="mode-name">所有路径</span>
                        <span class="mode-desc">枚举全部可行解</span>
                      </div>
                    </div>
                  </div>
                </el-form-item>
              </el-form>
            </div>
          </div>

          <!-- 求解引擎 -->
          <div class="glass-card">
            <div class="card-glow cyan"></div>
            <div class="card-header">
              <div class="card-icon cyan">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="16 18 22 12 16 6"></polyline>
                  <polyline points="8 6 2 12 8 18"></polyline>
                </svg>
              </div>
              <h3 class="card-title">求解引擎</h3>
            </div>
            <div class="card-body">
              <div class="engine-grid">
                <div
                  class="engine-card"
                  :class="{ active: store.solverConfig.engine === 'stp' }"
                  @click="store.setEngine('stp')"
                >
                  <div class="engine-icon stp">
                    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="16 18 22 12 16 6"></polyline>
                      <polyline points="8 6 2 12 8 18"></polyline>
                    </svg>
                  </div>
                  <div class="engine-info">
                    <h4 class="engine-name">STP</h4>
                    <p class="engine-desc">SMT Solver</p>
                  </div>
                  <div class="engine-badge default">DEFAULT</div>
                </div>
                <div
                  class="engine-card"
                  :class="{ active: store.solverConfig.engine === 'milp' }"
                  @click="store.setEngine('milp')"
                >
                  <div class="engine-icon milp">
                    <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path>
                    </svg>
                  </div>
                  <div class="engine-info">
                    <h4 class="engine-name">MILP</h4>
                    <p class="engine-desc">CBC Solver</p>
                  </div>
                  <div class="engine-badge new">NEW</div>
                </div>
              </div>

              <!-- MILP 配置 -->
              <transition name="slide-fade">
                <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
                  <div class="config-header">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <circle cx="12" cy="12" r="10"></circle>
                      <line x1="12" y1="16" x2="12" y2="12"></line>
                      <line x1="12" y1="8" x2="12.01" y2="8"></line>
                    </svg>
                    <span>MILP 高级配置</span>
                  </div>

                  <el-form label-position="top">
                    <el-form-item>
                      <template #label><span class="label-text">优化目标</span></template>
                      <el-select v-model="store.solverConfig.objective" class="glass-select">
                        <el-option label="最大化差分概率" value="max_probability" />
                        <el-option label="最小化活跃 S-box" value="min_active_sbox" />
                      </el-select>
                    </el-form-item>

                    <el-form-item>
                      <template #label><span class="label-text">求解超时</span></template>
                      <div class="timeout-row">
                        <el-input-number
                          v-model="store.solverConfig.timeout"
                          :min="30"
                          :max="3600"
                          :step="30"
                          controls-position="right"
                          class="glass-number"
                        />
                        <span class="timeout-unit">秒</span>
                      </div>
                    </el-form-item>

                    <el-form-item>
                      <template #label><span class="label-text">最优解间隔</span></template>
                      <div class="gap-control">
                        <el-slider
                          v-model="store.solverConfig.gap"
                          :min="0"
                          :max="0.1"
                          :step="0.01"
                          :format-tooltip="(val: number) => `${(val * 100).toFixed(0)}%`"
                        />
                        <div class="gap-labels">
                          <span>精确最优</span>
                          <span>快速求解</span>
                        </div>
                      </div>
                    </el-form-item>
                  </el-form>
                </div>
              </transition>
            </div>
          </div>

          <!-- 启动按钮 -->
          <div class="start-section">
            <button class="glass-start-btn" @click="handleStart">
              <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <polygon points="5 3 19 12 5 21 5 3"></polygon>
              </svg>
              <span>启动扫描任务</span>
            </button>
          </div>
        </div>

        <!-- 右侧信息 -->
        <div class="info-area">
          <!-- 状态面板 -->
          <div class="glass-card status-card">
            <div class="card-glow green"></div>
            <div class="card-header">
              <div class="card-icon green">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="10"></circle>
                  <polyline points="12 6 12 12 16 14"></polyline>
                </svg>
              </div>
              <h3 class="card-title">实时状态</h3>
            </div>
            <div class="card-body">
              <div class="status-grid">
                <div class="status-item">
                  <span class="status-label">引擎</span>
                  <span class="status-value">{{ store.solverConfig.engine.toUpperCase() }}</span>
                </div>
                <div class="status-item">
                  <span class="status-label">模式</span>
                  <span class="status-value">{{ store.autoParams.searchMode === 'best' ? '最佳' : '全部' }}</span>
                </div>
                <div class="status-item">
                  <span class="status-label">权重</span>
                  <span class="status-value">{{ store.autoParams.maxWeight }}</span>
                </div>
                <div class="status-item" v-if="store.solverConfig.engine === 'milp'">
                  <span class="status-label">超时</span>
                  <span class="status-value">{{ store.solverConfig.timeout }}s</span>
                </div>
              </div>
            </div>
          </div>

          <!-- 模式说明 -->
          <div class="glass-card info-card">
            <div class="card-glow purple"></div>
            <div class="card-header">
              <div class="card-icon purple">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="10"></circle>
                  <line x1="12" y1="16" x2="12" y2="12"></line>
                  <line x1="12" y1="8" x2="12.01" y2="8"></line>
                </svg>
              </div>
              <h3 class="card-title">模式说明</h3>
            </div>
            <div class="card-body">
              <ul class="info-list">
                <li><span class="bullet">→</span> 自动机模式遍历算子状态转移图</li>
                <li><span class="bullet">→</span> 适用于高轮次特征分析</li>
                <li><span class="bullet">→</span> 复杂度随轮数指数增长</li>
                <li><span class="bullet">→</span> MILP 支持概率最优化</li>
              </ul>
            </div>
          </div>

          <!-- 数据预览 -->
          <div class="glass-card preview-card">
            <div class="card-glow blue"></div>
            <div class="card-header">
              <div class="card-icon blue">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="16 18 22 12 16 6"></polyline>
                  <polyline points="8 6 2 12 8 18"></polyline>
                </svg>
              </div>
              <h3 class="card-title">配置预览</h3>
            </div>
            <div class="card-body preview-body">
              <pre class="preview-code">{{ JSON.stringify({...store.autoParams, solverConfig: store.solverConfig}, null, 2) }}</pre>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { ElMessage } from 'element-plus'

const store = useAnalysisStore()

async function handleStart() {
  await store.submitTask('auto')
  ElMessage({
    message: '任务已提交',
    type: 'success',
    customClass: 'glass-message'
  })
}
</script>

<style lang="scss" scoped>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

.glass-analysis-wrapper {
  min-height: calc(100vh - 60px);
  background: linear-gradient(135deg, #1e3a5f 0%, #2d5a87 50%, #1e3a5f 100%);
  position: relative;
  overflow: hidden;
}

// 动态背景
.animated-bg {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;

  .gradient-sphere {
    position: absolute;
    border-radius: 50%;
    filter: blur(100px);
    animation: float 25s infinite;

    &.sphere-1 {
      width: 500px;
      height: 500px;
      background: radial-gradient(circle, #06b6d4 0%, transparent 70%);
      top: -5%;
      right: 10%;
    }

    &.sphere-2 {
      width: 400px;
      height: 400px;
      background: radial-gradient(circle, #8b5cf6 0%, transparent 70%);
      bottom: 10%;
      left: -5%;
      animation-delay: -8s;
    }

    &.sphere-3 {
      width: 300px;
      height: 300px;
      background: radial-gradient(circle, #22c55e 0%, transparent 70%);
      top: 50%;
      left: 40%;
      animation-delay: -15s;
    }
  }

  .grid-pattern {
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(rgba(255, 255, 255, 0.03) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255, 255, 255, 0.03) 1px, transparent 1px);
    background-size: 50px 50px;
  }
}

@keyframes float {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(30px, -30px) scale(1.05); }
  66% { transform: translate(-20px, 20px) scale(0.95); }
}

// 头部
.glass-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 30px;
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  margin: 40px 40px 30px;

  .header-left {
    display: flex;
    align-items: center;
    gap: 16px;

    .logo-glass {
      width: 46px;
      height: 46px;
      background: rgba(6, 182, 212, 0.3);
      border-radius: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      border: 1px solid rgba(255, 255, 255, 0.2);
    }

    .header-info {
      .header-title {
        font-size: 20px;
        font-weight: 700;
        color: white;
        margin: 0;
      }
      .header-subtitle {
        font-size: 12px;
        color: rgba(255, 255, 255, 0.6);
        margin: 2px 0 0;
      }
    }
  }

  .header-right {
    .status-glass {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 20px;
      background: rgba(34, 197, 94, 0.2);
      border-radius: 25px;
      border: 1px solid rgba(34, 197, 94, 0.3);
      color: #4ade80;
      font-size: 12px;
      font-weight: 700;
      position: relative;

      .pulse-ring {
        position: absolute;
        left: 18px;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        border: 2px solid #4ade80;
        animation: pulse-ring 2s infinite;
      }

      .status-dot {
        width: 8px;
        height: 8px;
        background: #4ade80;
        border-radius: 50%;
        box-shadow: 0 0 8px #4ade80;
      }
    }
  }
}

@keyframes pulse-ring {
  0% { transform: scale(1); opacity: 1; }
  100% { transform: scale(2); opacity: 0; }
}

// 内容
.glass-content {
  padding: 0 40px 40px;
}

.content-grid {
  display: grid;
  grid-template-columns: 1fr 360px;
  gap: 24px;
}

// 玻璃卡片
.glass-card {
  position: relative;
  background: rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(20px);
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  padding: 24px;
  margin-bottom: 20px;
  overflow: hidden;

  .card-glow {
    position: absolute;
    top: -50%;
    left: -50%;
    width: 200%;
    height: 200%;
    opacity: 0;
    transition: opacity 0.4s;
    pointer-events: none;

    background: radial-gradient(circle, rgba(99, 102, 241, 0.08) 0%, transparent 50%);
    &.cyan { background: radial-gradient(circle, rgba(6, 182, 212, 0.08) 0%, transparent 50%); }
    &.green { background: radial-gradient(circle, rgba(34, 197, 94, 0.08) 0%, transparent 50%); }
    &.purple { background: radial-gradient(circle, rgba(139, 92, 246, 0.08) 0%, transparent 50%); }
    &.blue { background: radial-gradient(circle, rgba(59, 130, 246, 0.08) 0%, transparent 50%); }
  }

  &:hover .card-glow {
    opacity: 1;
  }

  .card-header {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 20px;

    .card-icon {
      width: 36px;
      height: 36px;
      background: rgba(99, 102, 241, 0.3);
      border-radius: 10px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      border: 1px solid rgba(255, 255, 255, 0.2);

      &.cyan { background: rgba(6, 182, 212, 0.3); }
      &.green { background: rgba(34, 197, 94, 0.3); }
      &.purple { background: rgba(139, 92, 246, 0.3); }
      &.blue { background: rgba(59, 130, 246, 0.3); }
    }

    .card-title {
      font-size: 15px;
      font-weight: 600;
      color: white;
      margin: 0;
    }
  }

  .card-body {
    color: rgba(255, 255, 255, 0.9);
  }
}

.label-text {
  color: rgba(255, 255, 255, 0.8);
  font-weight: 600;
  font-size: 13px;
}

.field-hint {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.5);
  margin-top: 8px;
}

// 模式选择器
.mode-selector {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;

  .mode-card {
    padding: 16px;
    background: rgba(255, 255, 255, 0.05);
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    cursor: pointer;
    transition: all 0.3s;
    display: flex;
    align-items: center;
    gap: 12px;

    &:hover {
      background: rgba(255, 255, 255, 0.08);
      border-color: rgba(255, 255, 255, 0.2);
    }

    &.active {
      background: rgba(6, 182, 212, 0.2);
      border-color: rgba(6, 182, 212, 0.4);
    }

    .mode-icon {
      font-size: 24px;
    }

    .mode-info {
      .mode-name {
        display: block;
        font-weight: 600;
        color: white;
        font-size: 14px;
      }
      .mode-desc {
        font-size: 11px;
        color: rgba(255, 255, 255, 0.5);
      }
    }
  }
}

// 引擎选择
.engine-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;

  .engine-card {
    padding: 20px;
    background: rgba(255, 255, 255, 0.05);
    border-radius: 16px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    cursor: pointer;
    transition: all 0.3s;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    position: relative;

    &:hover {
      background: rgba(255, 255, 255, 0.08);
      border-color: rgba(255, 255, 255, 0.2);
    }

    &.active {
      background: rgba(6, 182, 212, 0.15);
      border-color: rgba(6, 182, 212, 0.4);
    }

    .engine-icon {
      width: 52px;
      height: 52px;
      border-radius: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;

      &.stp { background: rgba(34, 197, 94, 0.3); }
      &.milp { background: rgba(139, 92, 246, 0.3); }
    }

    .engine-info {
      text-align: center;

      .engine-name {
        font-size: 16px;
        font-weight: 700;
        color: white;
        margin: 0;
      }
      .engine-desc {
        font-size: 12px;
        color: rgba(255, 255, 255, 0.5);
        margin: 4px 0 0;
      }
    }

    .engine-badge {
      position: absolute;
      top: 10px;
      right: 10px;
      font-size: 9px;
      padding: 3px 8px;
      border-radius: 10px;

      &.default {
        background: rgba(255, 255, 255, 0.1);
        color: rgba(255, 255, 255, 0.6);
      }

      &.new {
        background: linear-gradient(135deg, #f59e0b 0%, #f97316 100%);
        color: white;
      }
    }
  }
}

// MILP 配置
.milp-config {
  margin-top: 20px;
  padding: 20px;
  background: rgba(139, 92, 246, 0.1);
  border-radius: 14px;
  border: 1px solid rgba(139, 92, 246, 0.2);

  .config-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
    color: rgba(167, 139, 250, 1);
    font-weight: 600;
    font-size: 13px;
  }
}

.timeout-row {
  display: flex;
  align-items: center;
  gap: 12px;

  .timeout-unit {
    color: rgba(255, 255, 255, 0.6);
    font-size: 13px;
  }
}

.gap-control {
  .gap-labels {
    display: flex;
    justify-content: space-between;
    margin-top: 8px;
    font-size: 11px;
    color: rgba(255, 255, 255, 0.5);
  }
}

// 启动按钮
.start-section {
  margin-top: 24px;

  .glass-start-btn {
    width: 100%;
    height: 56px;
    background: linear-gradient(135deg, #06b6d4 0%, #0284c7 100%);
    border: none;
    border-radius: 16px;
    color: white;
    font-size: 16px;
    font-weight: 700;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    cursor: pointer;
    transition: all 0.3s;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 15px 40px rgba(6, 182, 212, 0.4);
    }

    &:active {
      transform: translateY(0);
    }
  }
}

// 状态面板
.status-card {
  .status-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;

    .status-item {
      .status-label {
        font-size: 11px;
        color: rgba(255, 255, 255, 0.5);
        display: block;
        margin-bottom: 4px;
      }
      .status-value {
        font-size: 15px;
        font-weight: 700;
        color: white;
      }
    }
  }
}

// 信息卡片
.info-card {
  .info-list {
    list-style: none;
    padding: 0;
    margin: 0;

    li {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 8px 0;
      font-size: 13px;
      color: rgba(255, 255, 255, 0.8);

      .bullet {
        color: #a78bfa;
      }
    }
  }
}

// 预览卡片
.preview-card {
  .preview-body {
    background: rgba(0, 0, 0, 0.2);
    border-radius: 12px;
    padding: 16px;
    margin: 0;

    .preview-code {
      margin: 0;
      font-size: 11px;
      color: #67e8f9;
      font-family: 'JetBrains Mono', monospace;
      overflow-x: auto;
      max-height: 160px;
    }
  }
}

// Element Plus 覆盖
:deep(.glass-number),
:deep(.glass-select) {
  width: 100%;

  .el-input__wrapper,
  .el-input-number__wrapper {
    background: rgba(255, 255, 255, 0.1) !important;
    border: 1px solid rgba(255, 255, 255, 0.2) !important;
    border-radius: 10px !important;
    box-shadow: none !important;
    color: white !important;

    &:hover { border-color: rgba(255, 255, 255, 0.3) !important; }
    &.is-focus { border-color: rgba(6, 182, 212, 0.5) !important; }
  }

  .el-input-number__decrease,
  .el-input-number__increase {
    background: transparent !important;
    border-color: rgba(255, 255, 255, 0.2) !important;
    color: white !important;
  }
}

:deep(.el-slider__runway) {
  height: 6px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 3px;
}

:deep(.el-slider__bar) {
  background: linear-gradient(90deg, #06b6d4 0%, #8b5cf6 100%);
  border-radius: 3px;
}

:deep(.el-slider__button) {
  width: 18px;
  height: 18px;
  border: 2px solid #06b6d4;
  background: white;
}

// 响应式
@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: 1fr;
  }

  .glass-header {
    margin: 20px;
  }

  .glass-content {
    padding: 0 20px 20px;
  }
}
</style>