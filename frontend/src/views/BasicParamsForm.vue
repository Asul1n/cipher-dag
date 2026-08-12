frontend/src/views/BasicParamsForm.vue
<template>
  <ConfigPageLayout title="算法基本参数" subtitle="定义分组结构、轮数与算法标识。">
    <template #content>
      <ConfigCard title="算法标识" cardId="algorithm-identity" :index="1">
        <el-form ref="formRef" :model="local" :rules="rules" label-position="top" class="config-form">
          <el-form-item label="算法名称" prop="algorithmName">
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

      <ConfigCard title="几何参数" cardId="geometry-params" :index="2">
        <div class="param-grid">
          <ParamCard label="分组长度" :icon="Grid" unit="bits" hint="标准值: 64, 128, 256, 512">
            <el-input-number
              v-model="local.blockSize"
              :min="16"
              :max="512"
              :step="16"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="分支数" :icon="Share" unit="个" hint="应能整除分组长度">
            <el-input-number
              v-model="local.branchNum"
              :min="1"
              :max="32"
              :step="1"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>

          <ParamCard label="轮数" :icon="Refresh" unit="轮" hint="建议: 测试时用 2-5 轮">
            <el-input-number
              v-model="local.roundNum"
              :min="1"
              :max="64"
              :step="1"
              @change="syncToStore"
              class="full-width"
            />
          </ParamCard>
        </div>

        <div v-if="computedWordSize" class="computed-result">
          <el-icon><Operation /></el-icon>
          <div class="computed-info">
            <span class="computed-label">每分支字长</span>
            <span class="computed-value">{{ computedWordSize }} bits</span>
          </div>
        </div>
      </ConfigCard>

      <ConfigCard title="快速模板" cardId="quick-templates" :index="3" :defaultCollapsed="true">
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
    </template>

    <template #summary>
      <SummaryPanel :items="summaryItems">
        <template #actions>
          <el-button class="primary-action" type="primary" @click="handleSave" :loading="saving">
            <el-icon><Check /></el-icon>
            <span>保存配置</span>
          </el-button>
          <el-button class="secondary-action" @click="handleReset">
            <el-icon><RefreshRight /></el-icon>
            <span>重置</span>
          </el-button>
        </template>

        <template #preview>
          <div class="preview-block">
            <div class="preview-header">
              <span class="preview-label">JSON CONFIG</span>
              <el-button size="small" text @click="copyConfig">
                <el-icon><DocumentCopy /></el-icon>
                复制
              </el-button>
            </div>
            <pre class="preview-code">{{ prettyParams }}</pre>
          </div>
        </template>
      </SummaryPanel>
    </template>
  </ConfigPageLayout>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import {
  Cpu,
  Grid,
  Share,
  Refresh,
  DocumentCopy,
  Check,
  RefreshRight,
  Operation
} from '@element-plus/icons-vue'
import { useBasicParamsForm } from '@/composables/useBasicParamsForm'
import { useNodeStore } from '@/stores/useNodeStore'
import { ElMessage } from 'element-plus'
import ConfigCard from '@/components/analysis/ConfigCard.vue'
import ConfigPageLayout from '@/components/analysis/ConfigPageLayout.vue'
import SummaryPanel from '@/components/analysis/SummaryPanel.vue'
import ParamCard from '@/components/analysis/ParamCard.vue'

const { formRef, local, rules, syncToStore, onReset, store } = useBasicParamsForm()
const saving = ref(false)
const nodeStore = useNodeStore()

const algorithmTemplates = [
  { name: 'ChaCha', icon: '🔐', desc: '256-bit, 16 branches, 20 rounds', config: { algorithmName: 'ChaCha', blockSize: 512, branchNum: 16, roundNum: 20 } },
  { name: 'AES', icon: '🔒', desc: '128-bit, 4 branches, 10 rounds', config: { algorithmName: 'AES', blockSize: 128, branchNum: 4, roundNum: 10 } },
  { name: 'LEA', icon: '🛡️', desc: '128-bit, 4 branches, 24 rounds', config: { algorithmName: 'LEA', blockSize: 128, branchNum: 4, roundNum: 24 } },
  { name: 'SPECK', icon: '⚙️', desc: '32-bit, 2 branches, 22 rounds', config: { algorithmName: 'SPECK', blockSize: 32, branchNum: 2, roundNum: 22 } },
  { name: 'SIMON', icon: '🔷', desc: '64-bit, 2 branches, 32 rounds', config: { algorithmName: 'SIMON', blockSize: 64, branchNum: 2, roundNum: 32 } },
  { name: 'Custom', icon: '✏️', desc: '自定义配置', config: { algorithmName: 'Custom', blockSize: 64, branchNum: 2, roundNum: 4 } }
]

const computedWordSize = computed(() => {
  if (local.blockSize && local.branchNum && local.blockSize % local.branchNum === 0) {
    return local.blockSize / local.branchNum
  }
  return null
})

const prettyParams = computed(() => JSON.stringify(store.config, null, 2))

const summaryItems = computed(() => [
  { label: '算法名称', value: local.algorithmName || '-' },
  { label: '分组长度', value: `${local.blockSize || 0} bits` },
  { label: '分支数', value: local.branchNum || 0 },
  { label: '轮数', value: `${local.roundNum || 0} 轮` },
  { label: '每分支字长', value: computedWordSize.value ? `${computedWordSize.value} bits` : '-' }
])

function applyTemplate(template: typeof algorithmTemplates[0]) {
  Object.assign(local, template.config)
  syncToStore()
  ElMessage.success(`已加载 ${template.name} 模板`)
}

async function handleSave() {
  if (!formRef.value) return
  try {
    await formRef.value.validate()
    saving.value = true
    syncToStore()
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

function handleReset() {
  onReset()
  ElMessage.info('已重置配置')
}

function copyConfig() {
  navigator.clipboard.writeText(prettyParams.value)
  ElMessage.success('已复制到剪贴板')
}
</script>

<style lang="scss" scoped>
@use '@/styles/analysis' as *;

.config-form {
  :deep(.el-form-item) {
    margin-bottom: $spacing-lg;
  }

  :deep(.el-form-item__label) {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
    padding-bottom: $spacing-xs;
  }

  :deep(.el-input__wrapper),
  :deep(.el-textarea__inner) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: $spacing-lg;
  margin-bottom: $spacing-lg;
}

.computed-result {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-lg;
  background: $color-primary-subtle;
  border: 1px solid rgba($color-primary, 0.2);
  border-radius: var(--radius-lg);

  .el-icon {
    font-size: 20px;
    color: $color-primary;
  }

  .computed-label {
    font-size: $font-size-sm;
    color: $color-text-secondary-dark;
    margin-right: $spacing-sm;
  }

  .computed-value {
    font-size: $font-size-lg;
    font-weight: $font-weight-bold;
    color: $color-primary;
    font-family: $font-family-mono;
  }
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: $spacing-md;
}

.template-card {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: $spacing-md;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  cursor: pointer;
  transition: border-color $transition-fast, transform $transition-fast;

  &:hover {
    border-color: $color-primary;
    transform: translateY(-2px);
  }

  .template-icon {
    font-size: 24px;
    width: 44px;
    height: 44px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--bg-subtle);
    border-radius: var(--radius-md);
  }

  .template-name {
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
  }

  .template-desc {
    font-size: $font-size-xs;
    color: $color-text-muted;
    margin-top: 2px;
  }
}

.preview-block {
  .preview-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: $spacing-sm;

    .preview-label {
      font-size: $font-size-xs;
      font-weight: $font-weight-semibold;
      color: $color-text-muted;
      letter-spacing: 0.5px;
    }
  }

  .preview-code {
    color: $color-text-secondary-dark;
  }
}

.primary-action {
  width: 100%;
  height: 44px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.secondary-action {
  width: 100%;
  height: 40px;
  border-radius: var(--radius-md);
  font-weight: $font-weight-semibold;
}

.full-width {
  width: 100%;
}

@media (max-width: 1023px) {
  .param-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 767px) {
  .param-grid {
    grid-template-columns: 1fr;
  }

  .template-grid {
    grid-template-columns: 1fr;
  }
}
</style>