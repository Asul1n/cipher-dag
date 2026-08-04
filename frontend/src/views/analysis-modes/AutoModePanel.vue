<template>
  <div class="analysis-page-wrapper">
    <!-- 背景装饰 -->
    <div class="bg-pattern"></div>

    <!-- 头部 -->
    <header class="analysis-header">
      <div class="header-content">
        <div class="header-icon">
          <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"></path>
            <polyline points="3.27 6.96 12 12.08 20.73 6.96"></polyline>
            <line x1="12" y1="22.08" x2="12" y2="12"></line>
          </svg>
        </div>
        <div class="header-text">
          <h1 class="header-title">自动化扫描模式</h1>
          <p class="header-subtitle">Automata Full Scan Mode</p>
        </div>
      </div>
      <div class="header-status">
        <div class="status-indicator">
          <span class="pulse-ring"></span>
          <span class="pulse-dot"></span>
        </div>
        <span class="status-label">READY</span>
      </div>
    </header>

    <!-- 主内容 -->
    <div class="analysis-content">
      <!-- 配置区域 -->
      <div class="config-area">
        <div class="config-card">
          <div class="card-header">
            <h3 class="card-title">
              <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <circle cx="12" cy="12" r="3"></circle>
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
              </svg>
              策略配置
            </h3>
            <span class="card-badge">STRATEGY</span>
          </div>

          <el-form label-position="top" class="modern-form">
            <!-- 权重阈值 -->
            <el-form-item>
              <template #label>
                <div class="form-label">
                  <span class="label-text">最大权重阈值</span>
                  <span class="label-badge">MAX_WEIGHT</span>
                </div>
              </template>
              <el-input-number
                v-model="store.autoParams.maxWeight"
                :min="1"
                :max="512"
                controls-position="right"
                class="modern-input-number"
              />
              <p class="field-desc">设置路径搜索的最大累积权重上限</p>
            </el-form-item>

            <!-- 返回模式 -->
            <el-form-item>
              <template #label>
                <div class="form-label">
                  <span class="label-text">结果返回模式</span>
                  <span class="label-badge">RETURN_MODE</span>
                </div>
              </template>
              <el-radio-group v-model="store.autoParams.searchMode" class="modern-radio-group">
                <el-radio-button value="best">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>
                  </svg>
                  最佳路径
                </el-radio-button>
                <el-radio-button value="all">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="8" y1="6" x2="21" y2="6"></line>
                    <line x1="8" y1="12" x2="21" y2="12"></line>
                    <line x1="8" y1="18" x2="21" y2="18"></line>
                    <line x1="3" y1="6" x2="3.01" y2="6"></line>
                    <line x1="3" y1="12" x2="3.01" y2="12"></line>
                    <line x1="3" y1="18" x2="3.01" y2="18"></line>
                  </svg>
                  所有路径
                </el-radio-button>
              </el-radio-group>
            </el-form-item>

            <!-- 分隔线 -->
            <div class="section-divider">
              <span class="divider-line"></span>
              <span class="divider-text">求解引擎</span>
              <span class="divider-line"></span>
            </div>

            <!-- 求解引擎 -->
            <el-form-item>
              <template #label>
                <div class="form-label">
                  <span class="label-text">求解引擎选择</span>
                  <span class="label-badge">ENGINE</span>
                </div>
              </template>
              <div class="engine-selector">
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
                  <div class="engine-badge">DEFAULT</div>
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
            </el-form-item>

            <!-- MILP 专属参数 -->
            <transition name="slide-fade">
              <div v-if="store.solverConfig.engine === 'milp'" class="milp-config">
                <div class="milp-header">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"></circle>
                    <line x1="12" y1="16" x2="12" y2="12"></line>
                    <line x1="12" y1="8" x2="12.01" y2="8"></line>
                  </svg>
                  <span>MILP 高级配置</span>
                </div>

                <el-form-item>
                  <template #label>
                    <div class="form-label">
                      <span class="label-text">优化目标</span>
                      <span class="label-badge">OBJECTIVE</span>
                    </div>
                  </template>
                  <el-select v-model="store.solverConfig.objective" class="modern-select">
                    <el-option label="最大化差分概率" value="max_probability">
                      <div class="select-option">
                        <span class="option-icon">📈</span>
                        <span>最大化差分概率</span>
                      </div>
                    </el-option>
                    <el-option label="最小化活跃 S-box" value="min_active_sbox">
                      <div class="select-option">
                        <span class="option-icon">📦</span>
                        <span>最小化活跃 S-box</span>
                      </div>
                    </el-option>
                  </el-select>
                </el-form-item>

                <el-form-item>
                  <template #label>
                    <div class="form-label">
                      <span class="label-text">求解超时</span>
                      <span class="label-badge">TIMEOUT</span>
                    </div>
                  </template>
                  <div class="timeout-input">
                    <el-input-number
                      v-model="store.solverConfig.timeout"
                      :min="30"
                      :max="3600"
                      :step="30"
                      controls-position="right"
                      class="modern-input-number"
                    />
                    <span class="timeout-unit">秒</span>
                  </div>
                </el-form-item>

                <el-form-item>
                  <template #label>
                    <div class="form-label">
                      <span class="label-text">最优解间隔</span>
                      <span class="label-badge">GAP</span>
                    </div>
                  </template>
                  <div class="gap-slider">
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
              </div>
            </transition>

            <!-- 启动按钮 -->
            <div class="action-section">
              <el-button class="start-button" @click="handleStart">
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polygon points="5 3 19 12 5 21 5 3"></polygon>
                </svg>
                启动扫描任务
              </el-button>
            </div>
          </el-form>
        </div>
      </div>

      <!-- 信息区域 -->
      <div class="info-area">
        <!-- 模式说明 -->
        <div class="info-card">
          <div class="info-card-header">
            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"></circle>
              <line x1="12" y1="16" x2="12" y2="12"></line>
              <line x1="12" y1="8" x2="12.01" y2="8"></line>
            </svg>
            <h4>模式说明</h4>
          </div>
          <ul class="info-list">
            <li>
              <span class="bullet">→</span>
              自动机模式遍历算子状态转移图
            </li>
            <li>
              <span class="bullet">→</span>
              适用于分析高轮次特征分布
            </li>
            <li>
              <span class="bullet">→</span>
              计算复杂度随轮数呈指数级增长
            </li>
            <li>
              <span class="bullet">→</span>
              MILP 引擎支持概率最优化搜索
            </li>
          </ul>
        </div>

        <!-- 实时状态 -->
        <div class="state-card">
          <div class="state-header">
            <div class="state-indicator live">
              <span class="pulse-ring"></span>
              <span class="pulse-dot"></span>
            </div>
            <h4>实时状态</h4>
          </div>
          <div class="state-content">
            <div class="state-item">
              <span class="state-label">引擎</span>
              <span class="state-value">{{ store.solverConfig.engine.toUpperCase() }}</span>
            </div>
            <div class="state-item">
              <span class="state-label">模式</span>
              <span class="state-value">{{ store.autoParams.searchMode === 'best' ? '最佳路径' : '所有路径' }}</span>
            </div>
            <div class="state-item">
              <span class="state-label">权重</span>
              <span class="state-value">{{ store.autoParams.maxWeight }}</span>
            </div>
          </div>
        </div>

        <!-- 数据预览 -->
        <div class="preview-card">
          <div class="preview-header">
            <div class="window-controls">
              <span class="dot red"></span>
              <span class="dot yellow"></span>
              <span class="dot green"></span>
            </div>
            <span class="preview-title">store.json</span>
          </div>
          <pre class="preview-code">{{ JSON.stringify({...store.autoParams, solverConfig: store.solverConfig}, null, 2) }}</pre>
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
    customClass: 'modern-message'
  })
}
</script>

<style lang="scss" scoped>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

.analysis-page-wrapper {
  min-height: calc(100vh - 60px);
  background: linear-gradient(135deg, #1e1b4b 0%, #312e81 50%, #4c1d95 100%);
  padding: 40px;
  position: relative;
  overflow: hidden;
}

.bg-pattern {
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(circle at 25% 25%, rgba(139, 92, 246, 0.1) 0%, transparent 50%),
    radial-gradient(circle at 75% 75%, rgba(59, 130, 246, 0.1) 0%, transparent 50%);
  pointer-events: none;
}

// 头部样式
.analysis-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 24px 32px;
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  border-radius: 16px;
  margin-bottom: 32px;
  border: 1px solid rgba(255, 255, 255, 0.1);

  .header-content {
    display: flex;
    align-items: center;
    gap: 20px;

    .header-icon {
      width: 56px;
      height: 56px;
      background: linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%);
      border-radius: 14px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      box-shadow: 0 8px 20px rgba(99, 102, 241, 0.4);
    }

    .header-text {
      .header-title {
        font-size: 22px;
        font-weight: 700;
        color: white;
        margin: 0;
        font-family: 'Inter', sans-serif;
      }

      .header-subtitle {
        font-size: 13px;
        color: rgba(255, 255, 255, 0.6);
        margin: 4px 0 0;
        font-family: 'JetBrains Mono', monospace;
      }
    }
  }

  .header-status {
    display: flex;
    align-items: center;
    gap: 12px;

    .status-indicator {
      position: relative;
      width: 24px;
      height: 24px;

      .pulse-ring {
        position: absolute;
        inset: 0;
        border-radius: 50%;
        border: 2px solid #22c55e;
        animation: pulse-ring 2s infinite;
      }

      .pulse-dot {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        width: 12px;
        height: 12px;
        background: #22c55e;
        border-radius: 50%;
        box-shadow: 0 0 12px #22c55e;
      }
    }

    .status-label {
      font-size: 12px;
      font-weight: 700;
      color: #22c55e;
      letter-spacing: 1px;
      font-family: 'JetBrains Mono', monospace;
    }
  }
}

@keyframes pulse-ring {
  0% { transform: scale(1); opacity: 1; }
  100% { transform: scale(1.5); opacity: 0; }
}

// 内容布局
.analysis-content {
  display: grid;
  grid-template-columns: 1fr 380px;
  gap: 24px;
}

.config-area {
  .config-card {
    background: rgba(255, 255, 255, 0.95);
    backdrop-filter: blur(20px);
    border-radius: 20px;
    overflow: hidden;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);

    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 20px 28px;
      background: linear-gradient(90deg, #6366f1 0%, #8b5cf6 100%);
      color: white;

      .card-title {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 16px;
        font-weight: 600;
        margin: 0;
        font-family: 'Inter', sans-serif;
      }

      .card-badge {
        font-size: 10px;
        padding: 4px 12px;
        background: rgba(255, 255, 255, 0.2);
        border-radius: 20px;
        font-family: 'JetBrains Mono', monospace;
      }
    }

    .modern-form {
      padding: 28px;
    }
  }
}

.form-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;

  .label-text {
    font-size: 13px;
    font-weight: 600;
    color: #334155;
  }

  .label-badge {
    font-size: 10px;
    color: #94a3b8;
    font-family: 'JetBrains Mono', monospace;
  }
}

.field-desc {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 8px;
}

.section-divider {
  display: flex;
  align-items: center;
  gap: 16px;
  margin: 24px 0;

  .divider-line {
    flex: 1;
    height: 1px;
    background: #e2e8f0;
  }

  .divider-text {
    font-size: 12px;
    color: #94a3b8;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
  }
}

// 引擎选择器
.engine-selector {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;

  .engine-card {
    padding: 20px;
    border: 2px solid #e2e8f0;
    border-radius: 14px;
    cursor: pointer;
    transition: all 0.3s ease;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
    position: relative;

    &:hover {
      border-color: #c7d2fe;
      background: #f8fafc;
    }

    &.active {
      border-color: #6366f1;
      background: linear-gradient(135deg, #f0f9ff 0%, #e0f2fe 100%);
      box-shadow: 0 4px 12px rgba(99, 102, 241, 0.2);
    }

    .engine-icon {
      width: 48px;
      height: 48px;
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;

      &.stp {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%);
      }

      &.milp {
        background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      }
    }

    .engine-info {
      text-align: center;

      .engine-name {
        font-size: 16px;
        font-weight: 700;
        color: #1e293b;
        margin: 0;
        font-family: 'Inter', sans-serif;
      }

      .engine-desc {
        font-size: 12px;
        color: #64748b;
        margin: 4px 0 0;
        font-family: 'JetBrains Mono', monospace;
      }
    }

    .engine-badge {
      position: absolute;
      top: 10px;
      right: 10px;
      font-size: 9px;
      padding: 3px 8px;
      border-radius: 10px;
      font-family: 'JetBrains Mono', monospace;

      &.new {
        background: linear-gradient(135deg, #f59e0b 0%, #f97316 100%);
        color: white;
      }
    }
  }
}

// MILP 配置
.milp-config {
  background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
  border-radius: 14px;
  padding: 20px;
  margin: 20px 0;
  border: 1px solid #e2e8f0;

  .milp-header {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 20px;
    padding-bottom: 12px;
    border-bottom: 1px solid #e2e8f0;
    color: #6366f1;
    font-weight: 600;
    font-size: 13px;
  }
}

.timeout-input {
  display: flex;
  align-items: center;
  gap: 12px;

  .timeout-unit {
    font-size: 13px;
    color: #64748b;
  }
}

.gap-slider {
  .gap-labels {
    display: flex;
    justify-content: space-between;
    margin-top: 8px;
    font-size: 11px;
    color: #94a3b8;
  }
}

// 启动按钮
.action-section {
  margin-top: 32px;

  .start-button {
    width: 100%;
    height: 54px;
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
    border: none;
    border-radius: 14px;
    color: white;
    font-size: 16px;
    font-weight: 700;
    font-family: 'Inter', sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    cursor: pointer;
    transition: all 0.3s ease;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 12px 30px rgba(99, 102, 241, 0.5);
    }

    &:active {
      transform: translateY(0);
    }
  }
}

// 信息区域
.info-area {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.info-card, .state-card, .preview-card {
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(20px);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
}

.info-card {
  .info-card-header {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 16px 20px;
    background: linear-gradient(90deg, #10b981 0%, #059669 100%);
    color: white;
    font-size: 14px;
    font-weight: 600;

    h4 {
      margin: 0;
    }
  }

  .info-list {
    padding: 20px;
    margin: 0;
    list-style: none;

    li {
      display: flex;
      align-items: flex-start;
      gap: 10px;
      padding: 8px 0;
      font-size: 13px;
      color: #475569;

      .bullet {
        color: #10b981;
        font-weight: bold;
      }
    }
  }
}

.state-card {
  .state-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px 20px;
    background: #f8fafc;
    border-bottom: 1px solid #e2e8f0;

    .state-indicator.live {
      position: relative;
      width: 20px;
      height: 20px;

      .pulse-ring {
        position: absolute;
        inset: 0;
        border-radius: 50%;
        border: 2px solid #22c55e;
        animation: pulse-ring 2s infinite;
      }

      .pulse-dot {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        width: 10px;
        height: 10px;
        background: #22c55e;
        border-radius: 50%;
      }
    }

    h4 {
      margin: 0;
      font-size: 14px;
      font-weight: 600;
      color: #1e293b;
    }
  }

  .state-content {
    padding: 16px 20px;

    .state-item {
      display: flex;
      justify-content: space-between;
      padding: 8px 0;
      border-bottom: 1px solid #f1f5f9;

      &:last-child {
        border-bottom: none;
      }

      .state-label {
        font-size: 12px;
        color: #94a3b8;
      }

      .state-value {
        font-size: 13px;
        font-weight: 600;
        color: #1e293b;
        font-family: 'JetBrains Mono', monospace;
      }
    }
  }
}

.preview-card {
  .preview-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 12px 16px;
    background: #1e293b;

    .window-controls {
      display: flex;
      gap: 6px;

      .dot {
        width: 12px;
        height: 12px;
        border-radius: 50%;

        &.red { background: #ef4444; }
        &.yellow { background: #f59e0b; }
        &.green { background: #22c55e; }
      }
    }

    .preview-title {
      margin-left: auto;
      font-size: 11px;
      color: #64748b;
      font-family: 'JetBrains Mono', monospace;
    }
  }

  .preview-code {
    margin: 0;
    padding: 16px;
    font-size: 11px;
    color: #a5f3fc;
    font-family: 'JetBrains Mono', monospace;
    overflow-x: auto;
    max-height: 180px;
  }
}

// 深度覆盖 Element Plus
:deep(.el-input-number),
:deep(.el-select) {
  width: 100%;
}

:deep(.el-input__wrapper),
:deep(.el-input-number__wrapper) {
  border-radius: 10px !important;
  border: 2px solid #e2e8f0 !important;
  box-shadow: none !important;

  &:hover {
    border-color: #c7d2fe !important;
  }

  &.is-focus {
    border-color: #6366f1 !important;
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
  }
}

:deep(.modern-radio-group) {
  .el-radio-button {
    .el-radio-button__inner {
      border-radius: 10px !important;
      border: 2px solid #e2e8f0 !important;
      padding: 10px 20px;
      display: flex;
      align-items: center;
      gap: 8px;

      &:hover {
        border-color: #c7d2fe !important;
      }
    }

    &.is-active .el-radio-button__inner {
      border-color: #6366f1 !important;
      background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      color: white;
      box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
    }
  }
}

:deep(.el-slider__runway) {
  height: 8px;
  border-radius: 4px;
}

:deep(.el-slider__bar) {
  background: linear-gradient(90deg, #6366f1 0%, #8b5cf6 100%);
  border-radius: 4px;
}

:deep(.el-slider__button) {
  width: 20px;
  height: 20px;
  border: 3px solid #6366f1;
  background: white;
}

// 响应式
@media (max-width: 1024px) {
  .analysis-content {
    grid-template-columns: 1fr;
  }
}
</style>