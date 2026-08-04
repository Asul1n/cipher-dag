<template>
  <div class="modern-page-wrapper">
    <!-- 背景装饰 -->
    <div class="bg-decoration">
      <div class="gradient-orb orb-1"></div>
      <div class="gradient-orb orb-2"></div>
    </div>

    <div class="main-container">
      <!-- 头部区域 -->
      <header class="page-header">
        <div class="header-left">
          <div class="icon-wrapper">
            <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="3"></circle>
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path>
            </svg>
          </div>
          <div class="header-text">
            <h1 class="page-title">算法参数配置</h1>
            <p class="page-subtitle">Algorithm Infrastructure Configuration</p>
          </div>
        </div>
        <div class="header-right">
          <div class="status-badge">
            <span class="status-dot"></span>
            <span class="status-text">SYSTEM ACTIVE</span>
          </div>
          <div class="algorithm-badge">{{ local.algorithmName || 'UNNAMED' }}</div>
        </div>
      </header>

      <!-- 内容区域 -->
      <el-form ref="formRef" :model="local" :rules="rules" label-position="top" class="modern-form">
        <div class="content-grid">
          <!-- 左侧主表单 -->
          <div class="main-content">
            <!-- 核心标识卡片 -->
            <div class="form-card">
              <div class="card-header">
                <div class="card-icon">
                  <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M12 2L2 7l10 5 10-5-10-5z"></path>
                    <path d="M2 17l10 5 10-5"></path>
                    <path d="M2 12l10 5 10-5"></path>
                  </svg>
                </div>
                <h3 class="card-title">核心标识</h3>
                <span class="card-label">CORE IDENTIFICATION</span>
              </div>
              <div class="card-body">
                <el-form-item label="算法名称" prop="algorithmName">
                  <el-input
                    v-model="local.algorithmName"
                    placeholder="例如: AES, LEA, Speck..."
                    @input="syncToStore"
                    class="modern-input"
                  >
                    <template #prefix>
                      <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"></path>
                        <polyline points="14 2 14 8 20 8"></polyline>
                      </svg>
                    </template>
                  </el-input>
                  <p class="field-hint">算法唯一标识符，将用于后续所有分析报告</p>
                </el-form-item>
              </div>
            </div>

            <!-- 几何参数卡片 -->
            <div class="form-card">
              <div class="card-header">
                <div class="card-icon geometry">
                  <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect>
                    <line x1="3" y1="9" x2="21" y2="9"></line>
                    <line x1="9" y1="21" x2="9" y2="9"></line>
                  </svg>
                </div>
                <h3 class="card-title">几何参数</h3>
                <span class="card-label">GEOMETRIC PARAMETERS</span>
              </div>
              <div class="card-body">
                <div class="params-grid">
                  <el-form-item label="分组长度 (bits)" prop="blockSize">
                    <el-input-number
                      v-model="local.blockSize"
                      :min="1"
                      controls-position="right"
                      @change="syncToStore"
                      class="modern-number"
                    />
                  </el-form-item>
                  <el-form-item label="分支数量" prop="branchNum">
                    <el-input-number
                      v-model="local.branchNum"
                      :min="1"
                      controls-position="right"
                      @change="syncToStore"
                      class="modern-number"
                    />
                  </el-form-item>
                  <el-form-item label="迭代轮数" prop="roundNum">
                    <el-input-number
                      v-model="local.roundNum"
                      :min="0"
                      controls-position="right"
                      @change="syncToStore"
                      class="modern-number"
                    />
                  </el-form-item>
                </div>
                <div class="computed-info" v-if="local.blockSize && local.branchNum">
                  <span class="info-label">计算结果:</span>
                  <span class="info-value">每分支 {{ Math.floor(local.blockSize / local.branchNum) }} bits</span>
                </div>
              </div>
            </div>

            <!-- 备注卡片 -->
            <div class="form-card">
              <div class="card-header">
                <div class="card-icon notes">
                  <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
                    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
                  </svg>
                </div>
                <h3 class="card-title">备注说明</h3>
                <span class="card-label">DOCUMENTATION</span>
              </div>
              <div class="card-body">
                <el-form-item label="说明文档">
                  <el-input
                    v-model="local.note"
                    type="textarea"
                    :rows="3"
                    placeholder="记录该配置的特殊性或实验目的..."
                    @input="syncToStore"
                    class="modern-textarea"
                  />
                </el-form-item>
              </div>
            </div>
          </div>

          <!-- 右侧边栏 -->
          <div class="side-panel">
            <!-- 操作面板 -->
            <div class="action-panel">
              <h4 class="panel-title">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <circle cx="12" cy="12" r="10"></circle>
                  <polygon points="10 8 16 12 10 16 10 8"></polygon>
                </svg>
                操作面板
              </h4>
              <div class="action-buttons">
                <el-button type="primary" class="action-btn primary" @click="handleSave" :loading="saving">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
                    <polyline points="17 21 17 13 7 13 7 21"></polyline>
                    <polyline points="7 3 7 8 15 8"></polyline>
                  </svg>
                  保存配置
                </el-button>
                <el-button class="action-btn secondary" @click="onReset">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="1 4 1 10 7 10"></polyline>
                    <path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>
                  </svg>
                  重置默认
                </el-button>
                <el-button class="action-btn link" @click="fillExample">
                  <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path>
                    <polyline points="14 2 14 8 20 8"></polyline>
                    <line x1="16" y1="13" x2="8" y2="13"></line>
                    <line x1="16" y1="17" x2="8" y2="17"></line>
                  </svg>
                  加载模板
                </el-button>
              </div>
            </div>

            <!-- 实时预览 -->
            <div class="preview-panel">
              <h4 class="panel-title">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                  <polyline points="16 18 22 12 16 6"></polyline>
                  <polyline points="8 6 2 12 8 18"></polyline>
                </svg>
                配置预览
              </h4>
              <div class="code-preview">
                <div class="code-header">
                  <span class="code-dot red"></span>
                  <span class="code-dot yellow"></span>
                  <span class="code-dot green"></span>
                  <span class="code-filename">config.json</span>
                </div>
                <pre class="code-content">{{ prettyParams }}</pre>
              </div>
            </div>

            <!-- 快捷信息 -->
            <div class="quick-info">
              <div class="info-item">
                <span class="info-icon">📐</span>
                <span class="info-text">分组长度可设置为 64, 128, 256 等标准值</span>
              </div>
              <div class="info-item">
                <span class="info-icon">🔄</span>
                <span class="info-text">分支数应能整除分组长度</span>
              </div>
              <div class="info-item">
                <span class="info-icon">⚡</span>
                <span class="info-text">轮数越多，安全性越高但性能越低</span>
              </div>
            </div>
          </div>
        </div>
      </el-form>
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
      message: '配置已保存并应用到所有节点',
      type: 'success',
      customClass: 'modern-message'
    })
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
}
</script>

<style lang="scss" scoped>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

.modern-page-wrapper {
  min-height: calc(100vh - 60px);
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 40px;
  position: relative;
  overflow: hidden;
}

.bg-decoration {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;

  .gradient-orb {
    position: absolute;
    border-radius: 50%;
    filter: blur(80px);
    opacity: 0.3;

    &.orb-1 {
      width: 600px;
      height: 600px;
      background: radial-gradient(circle, #f093fb 0%, transparent 70%);
      top: -200px;
      right: -200px;
    }

    &.orb-2 {
      width: 500px;
      height: 500px;
      background: radial-gradient(circle, #5ee7df 0%, transparent 70%);
      bottom: -150px;
      left: -150px;
    }
  }
}

.main-container {
  position: relative;
  max-width: 1200px;
  margin: 0 auto;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(20px);
  border-radius: 24px;
  box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
  overflow: hidden;
}

// 头部样式
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 30px 40px;
  background: linear-gradient(90deg, #1e293b 0%, #334155 100%);
  color: white;

  .header-left {
    display: flex;
    align-items: center;
    gap: 20px;

    .icon-wrapper {
      width: 48px;
      height: 48px;
      background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      border-radius: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 4px 12px rgba(99, 102, 241, 0.3);
    }

    .header-text {
      .page-title {
        font-size: 24px;
        font-weight: 700;
        margin: 0;
        font-family: 'Inter', sans-serif;
      }

      .page-subtitle {
        font-size: 13px;
        color: #94a3b8;
        margin: 4px 0 0;
        font-family: 'JetBrains Mono', monospace;
      }
    }
  }

  .header-right {
    display: flex;
    align-items: center;
    gap: 16px;

    .status-badge {
      display: flex;
      align-items: center;
      gap: 8px;
      background: rgba(34, 197, 94, 0.1);
      border: 1px solid rgba(34, 197, 94, 0.3);
      padding: 8px 16px;
      border-radius: 20px;

      .status-dot {
        width: 8px;
        height: 8px;
        background: #22c55e;
        border-radius: 50%;
        animation: pulse 2s infinite;
      }

      .status-text {
        font-size: 12px;
        font-weight: 600;
        color: #22c55e;
        font-family: 'JetBrains Mono', monospace;
      }
    }

    .algorithm-badge {
      background: linear-gradient(135deg, #f59e0b 0%, #f97316 100%);
      color: white;
      padding: 8px 20px;
      border-radius: 20px;
      font-size: 13px;
      font-weight: 600;
      font-family: 'JetBrains Mono', monospace;
    }
  }
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

// 内容网格
.content-grid {
  display: grid;
  grid-template-columns: 1fr 360px;
  gap: 0;
}

.main-content {
  padding: 30px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

// 表单卡片
.form-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 16px;
  overflow: hidden;
  transition: all 0.3s ease;

  &:hover {
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.08);
    border-color: #c7d2fe;
  }

  .card-header {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 20px 24px;
    background: linear-gradient(90deg, #f8fafc 0%, #f1f5f9 100%);
    border-bottom: 1px solid #e2e8f0;

    .card-icon {
      width: 36px;
      height: 36px;
      border-radius: 10px;
      background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      color: white;

      &.geometry {
        background: linear-gradient(135deg, #10b981 0%, #059669 100%);
      }

      &.notes {
        background: linear-gradient(135deg, #f59e0b 0%, #f97316 100%);
      }
    }

    .card-title {
      font-size: 15px;
      font-weight: 600;
      color: #1e293b;
      margin: 0;
    }

    .card-label {
      font-size: 10px;
      color: #94a3b8;
      font-family: 'JetBrains Mono', monospace;
      margin-left: auto;
    }
  }

  .card-body {
    padding: 24px;
  }
}

.params-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
}

.computed-info {
  margin-top: 16px;
  padding: 12px 16px;
  background: linear-gradient(90deg, #ecfdf5 0%, #f0fdf4 100%);
  border-radius: 8px;
  border-left: 3px solid #10b981;

  .info-label {
    font-size: 12px;
    color: #6b7280;
    margin-right: 8px;
  }

  .info-value {
    font-size: 13px;
    font-weight: 600;
    color: #059669;
    font-family: 'JetBrains Mono', monospace;
  }
}

.field-hint {
  font-size: 12px;
  color: #94a3b8;
  margin-top: 8px;
  font-style: italic;
}

// 侧边栏
.side-panel {
  background: #f8fafc;
  padding: 24px;
  border-left: 1px solid #e2e8f0;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.panel-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 600;
  color: #1e293b;
  margin: 0 0 16px;
  font-family: 'Inter', sans-serif;

  svg {
    color: #6366f1;
  }
}

.action-panel {
  .action-buttons {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .action-btn {
    width: 100%;
    height: 44px;
    border-radius: 12px;
    font-weight: 600;
    font-family: 'Inter', sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    transition: all 0.3s ease;

    &.primary {
      background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);
      border: none;

      &:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 20px rgba(99, 102, 241, 0.4);
      }
    }

    &.secondary {
      background: white;
      border: 2px solid #e2e8f0;
      color: #475569;

      &:hover {
        border-color: #6366f1;
        color: #6366f1;
      }
    }

    &.link {
      background: transparent;
      border: none;
      color: #6366f1;

      &:hover {
        background: rgba(99, 102, 241, 0.1);
      }
    }
  }
}

.preview-panel {
  .code-preview {
    background: #1e293b;
    border-radius: 12px;
    overflow: hidden;

    .code-header {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 12px 16px;
      background: #0f172a;

      .code-dot {
        width: 12px;
        height: 12px;
        border-radius: 50%;

        &.red { background: #ef4444; }
        &.yellow { background: #f59e0b; }
        &.green { background: #22c55e; }
      }

      .code-filename {
        margin-left: auto;
        font-size: 12px;
        color: #64748b;
        font-family: 'JetBrains Mono', monospace;
      }
    }

    .code-content {
      padding: 16px;
      margin: 0;
      font-size: 11px;
      color: #a5f3fc;
      font-family: 'JetBrains Mono', monospace;
      overflow-x: auto;
      max-height: 200px;
    }
  }
}

.quick-info {
  .info-item {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    padding: 12px;
    background: white;
    border-radius: 10px;
    margin-bottom: 10px;
    border: 1px solid #e2e8f0;

    .info-icon {
      font-size: 18px;
    }

    .info-text {
      font-size: 12px;
      color: #475569;
      line-height: 1.5;
    }
  }
}

// 深度覆盖 Element Plus 样式
:deep(.el-form-item__label) {
  font-weight: 600 !important;
  font-size: 13px !important;
  color: #334155 !important;
  padding-bottom: 8px !important;
  font-family: 'Inter', sans-serif;
}

:deep(.el-input__wrapper),
:deep(.el-input-number),
:deep(.el-textarea__inner) {
  border-radius: 10px !important;
  border: 2px solid #e2e8f0 !important;
  box-shadow: none !important;
  transition: all 0.3s ease !important;

  &:hover {
    border-color: #c7d2fe !important;
  }

  &.is-focus,
  &:focus {
    border-color: #6366f1 !important;
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
  }
}

:deep(.el-input-number) {
  width: 100%;
}

:deep(.el-textarea__inner) {
  padding: 12px 16px;
  font-family: 'Inter', sans-serif;
}

// 响应式设计
@media (max-width: 1024px) {
  .content-grid {
    grid-template-columns: 1fr;
  }

  .side-panel {
    border-left: none;
    border-top: 1px solid #e2e8f0;
  }

  .params-grid {
    grid-template-columns: 1fr;
  }
}
</style>