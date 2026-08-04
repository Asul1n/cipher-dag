<template>
  <div class="industrial-page">
    <!-- 顶部工具栏 -->
    <header class="toolbar">
      <div class="toolbar-left">
        <span class="section-label">参数配置</span>
        <span class="separator"></span>
        <span class="breadcrumb">ALGORITHM / CONFIG</span>
      </div>
      <div class="toolbar-right">
        <div class="status-indicator"></div>
        <span class="status-text">ACTIVE</span>
      </div>
    </header>

    <!-- 主内容区 -->
    <div class="main-area">
      <!-- 左侧表单 -->
      <div class="form-column">
        <!-- 算法标识 -->
        <div class="input-group">
          <label class="input-label">算法名称</label>
          <input
            type="text"
            v-model="local.algorithmName"
            placeholder="AES / LEA / Speck"
            @input="syncToStore"
            class="text-input"
          />
        </div>

        <!-- 几何参数 -->
        <div class="input-group">
          <label class="input-label">几何参数</label>
          <div class="param-grid">
            <div class="param-item">
              <span class="param-label">分组</span>
              <input
                type="number"
                v-model="local.blockSize"
                @change="syncToStore"
                class="num-input"
              />
              <span class="param-unit">bits</span>
            </div>
            <div class="param-item">
              <span class="param-label">分支</span>
              <input
                type="number"
                v-model="local.branchNum"
                @change="syncToStore"
                class="num-input"
              />
              <span class="param-unit">个</span>
            </div>
            <div class="param-item">
              <span class="param-label">轮数</span>
              <input
                type="number"
                v-model="local.roundNum"
                @change="syncToStore"
                class="num-input"
              />
              <span class="param-unit">轮</span>
            </div>
          </div>
          <div class="computed-line" v-if="local.blockSize && local.branchNum">
            <span class="computed-label">计算:</span>
            <span class="computed-value">{{ Math.floor(local.blockSize / local.branchNum) }} bits/分支</span>
          </div>
        </div>

        <!-- 备注 -->
        <div class="input-group">
          <label class="input-label">备注</label>
          <textarea
            v-model="local.note"
            placeholder="配置说明..."
            @input="syncToStore"
            class="text-area"
            rows="2"
          ></textarea>
        </div>
      </div>

      <!-- 右侧操作栏 -->
      <div class="action-column">
        <!-- 操作按钮 -->
        <div class="action-group">
          <button class="btn-primary" @click="handleSave" :disabled="saving">
            {{ saving ? '保存中...' : '保存配置' }}
          </button>
          <button class="btn-secondary" @click="onReset">重置</button>
          <button class="btn-link" @click="fillExample">加载模板</button>
        </div>

        <!-- 配置预览 -->
        <div class="preview-box">
          <div class="preview-header">
            <span class="preview-label">CONFIG</span>
          </div>
          <pre class="preview-code">{{ prettyParams }}</pre>
        </div>

        <!-- 提示 -->
        <div class="hints">
          <div class="hint-item">
            <span class="hint-marker">▸</span>
            <span>分组长度建议使用标准值: 64, 128, 256</span>
          </div>
          <div class="hint-item">
            <span class="hint-marker">▸</span>
            <span>分支数应能整除分组长度</span>
          </div>
        </div>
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

    ElMessage({ message: '已保存', type: 'success' })
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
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
  font-family: 'JetBrains Mono', 'SF Mono', 'Fira Code', monospace;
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
      letter-spacing: 0.5px;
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
  grid-template-columns: 1fr 280px;
  gap: 1px;
  background: $gray-700;
}

// 左侧表单
.form-column {
  background: $gray-900;
  padding: 32px 40px;
  display: flex;
  flex-direction: column;
  gap: 32px;
  overflow-y: auto;
}

.input-group {
  display: flex;
  flex-direction: column;
  gap: 12px;

  .input-label {
    font-size: 11px;
    font-weight: 600;
    color: $gray-400;
    letter-spacing: 1px;
    text-transform: uppercase;
  }
}

.text-input {
  background: $gray-800;
  border: 1px solid $gray-700;
  border-radius: 0;
  padding: 12px 16px;
  font-size: 14px;
  color: $gray-50;
  font-family: inherit;
  outline: none;
  transition: border-color 0.15s;

  &:focus {
    border-color: $accent;
    background: $gray-700;
  }

  &::placeholder {
    color: $gray-500;
  }
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1px;
  background: $gray-700;
}

.param-item {
  background: $gray-800;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;

  .param-label {
    font-size: 10px;
    color: $gray-500;
    letter-spacing: 0.5px;
  }

  .num-input {
    background: $gray-900;
    border: none;
    padding: 8px 0;
    font-size: 20px;
    font-weight: 300;
    color: $gray-50;
    font-family: inherit;
    outline: none;
    width: 100%;
    text-align: left;

    &::-webkit-inner-spin-button,
    &::-webkit-outer-spin-button {
      -webkit-appearance: none;
    }
  }

  .param-unit {
    font-size: 10px;
    color: $gray-500;
  }
}

.computed-line {
  padding: 12px 16px;
  background: $gray-800;
  border-left: 2px solid $accent;
  font-size: 12px;

  .computed-label {
    color: $gray-500;
    margin-right: 8px;
  }

  .computed-value {
    color: $accent;
    font-weight: 500;
  }
}

.text-area {
  background: $gray-800;
  border: 1px solid $gray-700;
  border-radius: 0;
  padding: 12px 16px;
  font-size: 13px;
  color: $gray-100;
  font-family: inherit;
  outline: none;
  resize: none;
  line-height: 1.6;

  &:focus {
    border-color: $accent;
    background: $gray-700;
  }

  &::placeholder {
    color: $gray-500;
  }
}

// 右侧操作栏
.action-column {
  background: $gray-800;
  padding: 32px 24px;
  display: flex;
  flex-direction: column;
  gap: 24px;
  border-left: 1px solid $gray-700;
}

.action-group {
  display: flex;
  flex-direction: column;
  gap: 8px;

  button {
    padding: 14px 16px;
    font-size: 13px;
    font-weight: 500;
    font-family: inherit;
    border: none;
    cursor: pointer;
    transition: all 0.15s;
    letter-spacing: 0.5px;
  }

  .btn-primary {
    background: $gray-50;
    color: $gray-900;

    &:hover:not(:disabled) {
      background: $accent;
      color: white;
    }

    &:disabled {
      opacity: 0.5;
      cursor: not-allowed;
    }
  }

  .btn-secondary {
    background: $gray-700;
    color: $gray-200;

    &:hover {
      background: $gray-600;
    }
  }

  .btn-link {
    background: transparent;
    color: $gray-400;
    text-align: left;
    padding: 8px 16px;

    &:hover {
      color: $gray-200;
    }
  }
}

.preview-box {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: $gray-900;
  border: 1px solid $gray-700;

  .preview-header {
    padding: 8px 12px;
    background: $gray-800;
    border-bottom: 1px solid $gray-700;

    .preview-label {
      font-size: 10px;
      color: $gray-500;
      letter-spacing: 1px;
    }
  }

  .preview-code {
    margin: 0;
    padding: 12px;
    font-size: 10px;
    color: $gray-400;
    overflow: auto;
    line-height: 1.5;
    flex: 1;
  }
}

.hints {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 16px;
  background: $gray-900;
  border-left: 2px solid $gray-600;

  .hint-item {
    font-size: 11px;
    color: $gray-400;
    display: flex;
    gap: 8px;

    .hint-marker {
      color: $gray-500;
    }
  }
}

// 响应式
@media (max-width: 768px) {
  .main-area {
    grid-template-columns: 1fr;
  }

  .action-column {
    border-left: none;
    border-top: 1px solid $gray-700;
  }

  .param-grid {
    grid-template-columns: 1fr;
  }
}
</style>