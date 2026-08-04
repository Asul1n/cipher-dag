<template>
  <div class="glass-page-wrapper">
    <!-- 动态背景 -->
    <div class="animated-bg">
      <div class="gradient-sphere sphere-1"></div>
      <div class="gradient-sphere sphere-2"></div>
      <div class="gradient-sphere sphere-3"></div>
      <div class="noise-overlay"></div>
    </div>

    <div class="glass-container">
      <!-- 顶部导航 -->
      <header class="glass-header">
        <div class="header-left">
          <div class="logo-glass">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M12 2L2 7l10 5 10-5-10-5z"></path>
              <path d="M2 17l10 5 10-5"></path>
              <path d="M2 12l10 5 10-5"></path>
            </svg>
          </div>
          <div class="header-info">
            <h1 class="header-title">算法参数配置</h1>
            <span class="header-subtitle">Algorithm Configuration</span>
          </div>
        </div>
        <div class="header-right">
          <div class="status-glass">
            <span class="status-dot"></span>
            <span>SYSTEM ACTIVE</span>
          </div>
        </div>
      </header>

      <!-- 主体内容 -->
      <div class="glass-content">
        <el-form ref="formRef" :model="local" :rules="rules" label-position="top">
          <div class="content-grid">
            <!-- 左侧表单 -->
            <div class="form-area">
              <!-- 算法标识 -->
              <div class="glass-card">
                <div class="card-glow"></div>
                <div class="card-header">
                  <div class="card-icon">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M12 2L2 7l10 5 10-5-10-5z"></path>
                      <path d="M2 17l10 5 10-5"></path>
                    </svg>
                  </div>
                  <h3 class="card-title">算法标识</h3>
                </div>
                <div class="card-body">
                  <el-form-item label="算法名称" prop="algorithmName">
                    <el-input
                      v-model="local.algorithmName"
                      placeholder="例如: AES, LEA, Speck..."
                      @input="syncToStore"
                      class="glass-input"
                    />
                    <p class="field-hint">算法唯一标识符，用于后续分析报告</p>
                  </el-form-item>
                </div>
              </div>

              <!-- 几何参数 -->
              <div class="glass-card">
                <div class="card-glow green"></div>
                <div class="card-header">
                  <div class="card-icon green">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                      <line x1="3" y1="9" x2="21" y2="9"></line>
                      <line x1="9" y1="21" x2="9" y2="9"></line>
                    </svg>
                  </div>
                  <h3 class="card-title">几何参数</h3>
                </div>
                <div class="card-body">
                  <div class="params-row">
                    <el-form-item label="分组长度">
                      <el-input-number
                        v-model="local.blockSize"
                        :min="1"
                        controls-position="right"
                        @change="syncToStore"
                        class="glass-number"
                      />
                    </el-form-item>
                    <el-form-item label="分支数">
                      <el-input-number
                        v-model="local.branchNum"
                        :min="1"
                        controls-position="right"
                        @change="syncToStore"
                        class="glass-number"
                      />
                    </el-form-item>
                    <el-form-item label="轮数">
                      <el-input-number
                        v-model="local.roundNum"
                        :min="0"
                        controls-position="right"
                        @change="syncToStore"
                        class="glass-number"
                      />
                    </el-form-item>
                  </div>
                  <div class="computed-badge" v-if="local.blockSize && local.branchNum">
                    <span class="badge-icon">📐</span>
                    每分支 {{ Math.floor(local.blockSize / local.branchNum) }} bits
                  </div>
                </div>
              </div>

              <!-- 备注说明 -->
              <div class="glass-card">
                <div class="card-glow orange"></div>
                <div class="card-header">
                  <div class="card-icon orange">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
                      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
                    </svg>
                  </div>
                  <h3 class="card-title">备注说明</h3>
                </div>
                <div class="card-body">
                  <el-input
                    v-model="local.note"
                    type="textarea"
                    :rows="3"
                    placeholder="记录配置的特殊性或实验目的..."
                    @input="syncToStore"
                    class="glass-textarea"
                  />
                </div>
              </div>
            </div>

            <!-- 右侧操作栏 -->
            <div class="action-area">
              <!-- 操作按钮 -->
              <div class="glass-card action-card">
                <div class="card-glow"></div>
                <div class="action-buttons">
                  <el-button type="primary" class="glass-btn primary" @click="handleSave" :loading="saving">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
                    </svg>
                    保存配置
                  </el-button>
                  <el-button class="glass-btn" @click="onReset">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="1 4 1 10 7 10"></polyline>
                      <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
                    </svg>
                    重置默认
                  </el-button>
                  <el-button class="glass-btn link" @click="fillExample">
                    加载模板
                  </el-button>
                </div>
              </div>

              <!-- 配置预览 -->
              <div class="glass-card preview-card">
                <div class="card-glow purple"></div>
                <div class="card-header">
                  <div class="card-icon purple">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <polyline points="16 18 22 12 16 6"></polyline>
                      <polyline points="8 6 2 12 8 18"></polyline>
                    </svg>
                  </div>
                  <h3 class="card-title">配置预览</h3>
                </div>
                <div class="card-body preview-body">
                  <pre class="preview-code">{{ prettyParams }}</pre>
                </div>
              </div>

              <!-- 快捷提示 -->
              <div class="tips-card">
                <div class="tip-item">
                  <span class="tip-icon">💡</span>
                  <span>分组长度建议使用标准值：64, 128, 256</span>
                </div>
                <div class="tip-item">
                  <span class="tip-icon">🔢</span>
                  <span>分支数应能整除分组长度</span>
                </div>
                <div class="tip-item">
                  <span class="tip-icon">⚡</span>
                  <span>轮数越多安全性越高但性能越低</span>
                </div>
              </div>
            </div>
          </div>
        </el-form>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useBasicParamsForm } from '@/composables/useBasicParamsForm'
import { useNodeStore } from '@/stores/useNodeStore'
import { ElMessage } from 'element-plus'

const { formRef, local, rules, syncToStore, onReset, fillExample, store } = useBasicParamsForm()
const saving = ref(false)
const nodeStore = useNodeStore()

const prettyParams = computed(() => JSON.stringify(store.config, null, 2))

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    syncToStore()

    const newBitwidth = Math.floor(local.blockSize / local.branchNum)
    if (!isNaN(newBitwidth) && newBitwidth > 0) {
      nodeStore.updateAllNodesBitwidth(newBitwidth)
    }

    ElMessage({
      message: '配置已保存',
      type: 'success',
      customClass: 'glass-message'
    })
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
}
</script>

<style lang="scss" scoped>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

.glass-page-wrapper {
  min-height: calc(100vh - 60px);
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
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
    filter: blur(80px);
    animation: float 20s infinite;

    &.sphere-1 {
      width: 600px;
      height: 600px;
      background: radial-gradient(circle, #f093fb 0%, transparent 70%);
      top: -10%;
      right: -5%;
      animation-delay: 0s;
    }

    &.sphere-2 {
      width: 500px;
      height: 500px;
      background: radial-gradient(circle, #5ee7df 0%, transparent 70%);
      bottom: -10%;
      left: -5%;
      animation-delay: -5s;
    }

    &.sphere-3 {
      width: 400px;
      height: 400px;
      background: radial-gradient(circle, #b490ca 0%, transparent 70%);
      top: 40%;
      left: 30%;
      animation-delay: -10s;
    }
  }

  .noise-overlay {
    position: absolute;
    inset: 0;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E");
    opacity: 0.03;
  }
}

@keyframes float {
  0%, 100% { transform: translate(0, 0) scale(1); }
  25% { transform: translate(30px, -30px) scale(1.05); }
  50% { transform: translate(-20px, 20px) scale(0.95); }
  75% { transform: translate(-30px, -20px) scale(1.02); }
}

// 主容器
.glass-container {
  position: relative;
  max-width: 1200px;
  margin: 0 auto;
  padding: 40px;
}

// 玻璃头部
.glass-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 20px 30px;
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  margin-bottom: 30px;

  .header-left {
    display: flex;
    align-items: center;
    gap: 16px;

    .logo-glass {
      width: 42px;
      height: 42px;
      background: rgba(255, 255, 255, 0.2);
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;
      border: 1px solid rgba(255, 255, 255, 0.3);
    }

    .header-info {
      .header-title {
        font-size: 20px;
        font-weight: 700;
        color: white;
        margin: 0;
        font-family: 'Inter', sans-serif;
      }
      .header-subtitle {
        font-size: 12px;
        color: rgba(255, 255, 255, 0.7);
        margin: 2px 0 0;
      }
    }
  }

  .header-right {
    .status-glass {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 16px;
      background: rgba(34, 197, 94, 0.2);
      border-radius: 20px;
      border: 1px solid rgba(34, 197, 94, 0.3);
      color: #4ade80;
      font-size: 12px;
      font-weight: 600;

      .status-dot {
        width: 8px;
        height: 8px;
        background: #4ade80;
        border-radius: 50%;
        animation: pulse 2s infinite;
      }
    }
  }
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.7; transform: scale(0.9); }
}

// 内容网格
.content-grid {
  display: grid;
  grid-template-columns: 1fr 320px;
  gap: 24px;
}

// 玻璃卡片
.glass-card {
  position: relative;
  background: rgba(255, 255, 255, 0.15);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  padding: 24px;
  margin-bottom: 20px;
  overflow: hidden;

  .card-glow {
    position: absolute;
    top: -50%;
    left: -50%;
    width: 200%;
    height: 200%;
    background: radial-gradient(circle, rgba(99, 102, 241, 0.1) 0%, transparent 50%);
    opacity: 0;
    transition: opacity 0.3s;
    pointer-events: none;

    &.green {
      background: radial-gradient(circle, rgba(16, 185, 129, 0.1) 0%, transparent 50%);
    }

    &.orange {
      background: radial-gradient(circle, rgba(245, 158, 11, 0.1) 0%, transparent 50%);
    }

    &.purple {
      background: radial-gradient(circle, rgba(139, 92, 246, 0.1) 0%, transparent 50%);
    }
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

      &.green {
        background: rgba(16, 185, 129, 0.3);
      }

      &.orange {
        background: rgba(245, 158, 11, 0.3);
      }

      &.purple {
        background: rgba(139, 92, 246, 0.3);
      }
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

.params-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}

.computed-badge {
  margin-top: 16px;
  padding: 12px 16px;
  background: rgba(16, 185, 129, 0.2);
  border-radius: 12px;
  border: 1px solid rgba(16, 185, 129, 0.3);
  color: #4ade80;
  font-size: 13px;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 8px;

  .badge-icon {
    font-size: 16px;
  }
}

.field-hint {
  font-size: 12px;
  color: rgba(255, 255, 255, 0.6);
  margin-top: 8px;
}

// 操作区域
.action-card {
  .action-buttons {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
}

.glass-btn {
  width: 100%;
  height: 44px;
  border-radius: 12px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: all 0.3s;
  border: 1px solid rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.1);
  color: white;

  &.primary {
    background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
    border: none;

    &:hover {
      transform: translateY(-2px);
      box-shadow: 0 10px 30px rgba(99, 102, 241, 0.4);
    }
  }

  &.link {
    background: transparent;
    border: none;
    color: rgba(255, 255, 255, 0.8);

    &:hover {
      color: white;
      background: rgba(255, 255, 255, 0.1);
    }
  }

  &:hover {
    background: rgba(255, 255, 255, 0.15);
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
      color: #a5f3fc;
      font-family: 'JetBrains Mono', monospace;
      overflow-x: auto;
      max-height: 180px;
    }
  }
}

// 提示卡片
.tips-card {
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(20px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.15);
  padding: 16px;

  .tip-item {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 10px 0;
    color: rgba(255, 255, 255, 0.8);
    font-size: 13px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);

    &:last-child {
      border-bottom: none;
    }

    .tip-icon {
      font-size: 16px;
    }
  }
}

// Element Plus 样式覆盖
:deep(.el-form-item__label) {
  color: rgba(255, 255, 255, 0.9) !important;
  font-weight: 600 !important;
  font-size: 13px !important;
}

:deep(.glass-input),
:deep(.glass-number),
:deep(.glass-textarea) {
  .el-input__wrapper,
  .el-input-number__wrapper,
  .el-textarea__inner {
    background: rgba(255, 255, 255, 0.1) !important;
    border: 1px solid rgba(255, 255, 255, 0.2) !important;
    border-radius: 10px !important;
    box-shadow: none !important;
    color: white !important;

    &::placeholder {
      color: rgba(255, 255, 255, 0.4) !important;
    }

    &:hover {
      border-color: rgba(255, 255, 255, 0.3) !important;
    }

    &.is-focus,
    &:focus {
      border-color: rgba(99, 102, 241, 0.5) !important;
      background: rgba(255, 255, 255, 0.15) !important;
    }
  }

  .el-input-number__decrease,
  .el-input-number__increase {
    background: transparent !important;
    border-color: rgba(255, 255, 255, 0.2) !important;
    color: white !important;
  }
}

// 响应式
@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: 1fr;
  }

  .params-row {
    grid-template-columns: 1fr;
  }
}
</style>