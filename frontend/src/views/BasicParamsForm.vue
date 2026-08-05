<template>
  <div class="basic-params-content">
    <!-- 配置内容 -->
    <div class="config-section">
      <!-- 算法标识 -->
      <ConfigCard title="算法标识" cardId="algorithm-identity">
        <el-form label-position="top" class="config-form">
          <el-form-item label="算法名称">
            <el-input
              v-model="local.algorithmName"
              placeholder="例如: ChaCha, AES, LEA, Speck"
              @input="syncToStore"
            >
              <template #prefix>
                <el-icon><Cpu /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item label="算法描述（可选）">
            <el-input
              v-model="local.note"
              type="textarea"
              :rows="2"
              placeholder="例如: 256-bit block cipher with 32 rounds"
              @input="syncToStore"
            />
          </el-form-item>
        </el-form>
      </ConfigCard>

      <!-- 几何参数 -->
      <ConfigCard title="几何参数" cardId="geometry-params">
        <div class="geometry-grid">
          <div class="param-card">
            <div class="param-header">
              <el-icon class="param-icon"><Grid /></el-icon>
              <span class="param-label">分组长度</span>
            </div>
            <div class="param-content">
              <el-input-number
                v-model="local.blockSize"
                :min="16"
                :max="512"
                :step="16"
                @change="syncToStore"
                class="param-input"
              />
              <span class="param-unit">bits</span>
            </div>
            <div class="param-hint">标准值: 64, 128, 256, 512</div>
          </div>

          <div class="param-card">
            <div class="param-header">
              <el-icon class="param-icon"><Share /></el-icon>
              <span class="param-label">分支数</span>
            </div>
            <div class="param-content">
              <el-input-number
                v-model="local.branchNum"
                :min="1"
                :max="32"
                :step="1"
                @change="syncToStore"
                class="param-input"
              />
              <span class="param-unit">个</span>
            </div>
            <div class="param-hint">应能整除分组长度</div>
          </div>

          <div class="param-card">
            <div class="param-header">
              <el-icon class="param-icon"><Refresh /></el-icon>
              <span class="param-label">轮数</span>
            </div>
            <div class="param-content">
              <el-input-number
                v-model="local.roundNum"
                :min="1"
                :max="64"
                :step="1"
                @change="syncToStore"
                class="param-input"
              />
              <span class="param-unit">轮</span>
            </div>
            <div class="param-hint">建议: 测试时用 2-5 轮</div>
          </div>
        </div>

        <!-- 计算结果 -->
        <div v-if="computedWordSize" class="computed-result">
          <el-icon><Calculator /></el-icon>
          <div class="computed-info">
            <span class="computed-label">每分支字长：</span>
            <span class="computed-value">{{ computedWordSize }} bits</span>
          </div>
        </div>
      </ConfigCard>

      <!-- 快速模板 -->
      <ConfigCard title="快速模板" cardId="quick-templates" :defaultCollapsed="true">
        <div class="template-grid">
          <div
            v-for="template in algorithmTemplates"
            :key="template.name"
            class="template-card"
            @click="applyTemplate(template)"
          >
            <div class="template-icon">{{ template.icon }}</div>
            <div class="template-info">
              <div class="template-name">{{ template.name }}</div>
              <div class="template-desc">{{ template.desc }}</div>
            </div>
          </div>
        </div>
      </ConfigCard>

      <!-- 配置预览 -->
      <ConfigCard title="配置预览" cardId="config-preview" :defaultCollapsed="true">
        <div class="preview-container">
          <div class="preview-header">
            <span class="preview-label">JSON CONFIG</span>
            <el-button
              size="small"
              text
              @click="copyConfig"
            >
              <el-icon><DocumentCopy /></el-icon>
              复制
            </el-button>
          </div>
          <pre class="preview-code">{{ prettyParams }}</pre>
        </div>
      </ConfigCard>
    </div>

    <!-- 底部操作按钮 -->
    <div class="action-footer">
      <el-button class="save-btn" type="primary" @click="handleSave" :loading="saving">
        <el-icon><Check /></el-icon>
        <span>保存配置</span>
      </el-button>
      <el-button class="reset-btn" @click="handleReset">
        <el-icon><RefreshRight /></el-icon>
        <span>重置</span>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Cpu,
  Grid,
  Share,
  Refresh,
  Calculator,
  DocumentCopy,
  Check,
  RefreshRight
} from '@element-plus/icons-vue'
import { useBasicParamsForm } from '@/composables/useBasicParamsForm'
import { useNodeStore } from '@/stores/useNodeStore'
import { ElMessage } from 'element-plus'
import ConfigCard from '@/components/analysis/ConfigCard.vue'

const { formRef, local, rules, syncToStore, onReset, store } = useBasicParamsForm()
const saving = ref(false)
const nodeStore = useNodeStore()

// 预定义算法模板
const algorithmTemplates = [
  {
    name: 'ChaCha',
    icon: '🔐',
    desc: '256-bit, 16 branches, 20 rounds',
    config: { algorithmName: 'ChaCha', blockSize: 512, branchNum: 16, roundNum: 20 }
  },
  {
    name: 'AES',
    icon: '🔒',
    desc: '128-bit, 4 branches, 10 rounds',
    config: { algorithmName: 'AES', blockSize: 128, branchNum: 4, roundNum: 10 }
  },
  {
    name: 'LEA',
    icon: '🛡️',
    desc: '128-bit, 4 branches, 24 rounds',
    config: { algorithmName: 'LEA', blockSize: 128, branchNum: 4, roundNum: 24 }
  },
  {
    name: 'SPECK',
    icon: '⚙️',
    desc: '32-bit, 2 branches, 22 rounds',
    config: { algorithmName: 'SPECK', blockSize: 32, branchNum: 2, roundNum: 22 }
  },
  {
    name: 'SIMON',
    icon: '🔷',
    desc: '64-bit, 2 branches, 32 rounds',
    config: { algorithmName: 'SIMON', blockSize: 64, branchNum: 2, roundNum: 32 }
  },
  {
    name: 'Custom',
    icon: '✏️',
    desc: '自定义配置',
    config: { algorithmName: 'Custom', blockSize: 64, branchNum: 2, roundNum: 4 }
  }
]

// 计算每分支字长
const computedWordSize = computed(() => {
  if (local.blockSize && local.branchNum && local.blockSize % local.branchNum === 0) {
    return local.blockSize / local.branchNum
  }
  return null
})

// 格式化配置显示
const prettyParams = computed(() => JSON.stringify(store.config, null, 2))

// 应用模板
function applyTemplate(template: typeof algorithmTemplates[0]) {
  Object.assign(local, template.config)
  syncToStore()
  ElMessage.success(`已加载 ${template.name} 模板`)
}

// 保存配置
async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    syncToStore()

    // 更新节点比特宽度
    if (computedWordSize.value && computedWordSize.value > 0) {
      nodeStore.updateAllNodesBitwidth(computedWordSize.value)
    }

    ElMessage.success('配置已保存')
  } catch (error) {
    console.error('Validate error:', error)
  } finally {
    saving.value = false
  }
}

// 重置配置
function handleReset() {
  onReset()
  ElMessage.info('已重置配置')
}

// 复制配置
function copyConfig() {
  navigator.clipboard.writeText(prettyParams.value)
  ElMessage.success('已复制到剪贴板')
}
</script>

<style lang="scss" scoped>
.basic-params-content {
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

// 几何参数网格
.geometry-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}

.param-card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  padding: 16px;
  transition: all 0.2s;

  &:hover {
    border-color: #3b82f6;
    box-shadow: 0 2px 8px rgba(59, 130, 246, 0.1);
  }
}

.param-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;

  .param-icon {
    color: #3b82f6;
    font-size: 18px;
  }

  .param-label {
    font-size: 13px;
    font-weight: 600;
    color: #334155;
  }
}

.param-content {
  display: flex;
  align-items: center;
  gap: 8px;

  .param-input {
    flex: 1;
  }

  .param-unit {
    font-size: 12px;
    color: #64748b;
    font-weight: 500;
  }
}

.param-hint {
  margin-top: 8px;
  font-size: 11px;
  color: #94a3b8;
}

// 计算结果
.computed-result {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  background: linear-gradient(135deg, #eff6ff 0%, #f0f9ff 100%);
  border: 1px solid #bfdbfe;
  border-radius: 8px;
  margin-top: 16px;

  .el-icon {
    font-size: 20px;
    color: #3b82f6;
  }

  .computed-info {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .computed-label {
    font-size: 13px;
    color: #64748b;
  }

  .computed-value {
    font-size: 18px;
    font-weight: 700;
    color: #1e40af;
    font-family: 'JetBrains Mono', monospace;
  }
}

// 快速模板
.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 12px;
}

.template-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;

  &:hover {
    border-color: #3b82f6;
    background: #f8fafc;
    transform: translateY(-2px);
  }

  .template-icon {
    font-size: 24px;
    width: 40px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #f1f5f9;
    border-radius: 8px;
  }

  .template-info {
    flex: 1;
  }

  .template-name {
    font-size: 14px;
    font-weight: 600;
    color: #1e293b;
  }

  .template-desc {
    font-size: 11px;
    color: #94a3b8;
    margin-top: 2px;
  }
}

// 预览容器
.preview-container {
  background: #0f172a;
  border-radius: 8px;
  overflow: hidden;

  .preview-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 12px;
    background: #1e293b;
    border-bottom: 1px solid #334155;

    .preview-label {
      font-size: 10px;
      color: #64748b;
      letter-spacing: 1px;
      font-weight: 600;
    }
  }

  .preview-code {
    margin: 0;
    padding: 16px;
    font-size: 11px;
    color: #38bdf8;
    font-family: 'JetBrains Mono', 'Courier New', monospace;
    line-height: 1.6;
    overflow-x: auto;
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

.save-btn {
  flex: 1;
  height: 48px;
  font-weight: 700;
  font-size: 14px;
  border-radius: 6px;
}

.reset-btn {
  height: 48px;
  font-weight: 600;
  font-size: 14px;
  border-radius: 6px;
  padding: 0 24px;
}

// 响应式
@media (max-width: 768px) {
  .geometry-grid {
    grid-template-columns: 1fr;
  }

  .template-grid {
    grid-template-columns: 1fr;
  }

  .action-footer {
    flex-direction: column;
  }
}
</style>