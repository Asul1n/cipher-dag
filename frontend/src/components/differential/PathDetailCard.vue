<!-- frontend/src/components/differential/PathDetailCard.vue -->
<template>
  <el-card class="path-detail-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <span class="path-title">差分路径 #{{ pathIndex }}</span>
        <el-tag v-if="weight" type="success" size="small">
          权重: {{ weightInt }}
        </el-tag>
      </div>
    </template>

    <div class="rounds-container">
      <el-collapse v-model="activeRounds">
        <el-collapse-item
          v-for="(roundData, roundNum) in rounds"
          :key="roundNum"
          :name="parseInt(roundNum)"
        >
          <template #title>
            <span class="round-title">Round {{ roundNum }}</span>
          </template>

          <el-row :gutter="12">
            <el-col
              v-for="(branchData, branchNum) in roundData.branches"
              :key="branchNum"
              :span="12"
            >
              <div class="branch-item">
                <div class="branch-header">
                  <span class="branch-label">分支 {{ branchNum }}</span>
                </div>
                <div class="branch-content">
                  <div class="io-item">
                    <span class="label">输入:</span>
                    <code class="value">{{ formatHex(branchData.input) }}</code>
                  </div>
                  <div class="io-item">
                    <span class="label">输出:</span>
                    <code class="value">{{ formatHex(branchData.output) }}</code>
                  </div>
                </div>
              </div>
            </el-col>
          </el-row>
        </el-collapse-item>
      </el-collapse>
    </div>

    <template #footer>
      <div class="card-footer">
        <el-button size="small" @click="copyPath">
          <el-icon><CopyDocument /></el-icon>
          复制路径
        </el-button>
        <el-button size="small" @click="exportPath">
          <el-icon><Download /></el-icon>
          导出 JSON
        </el-button>
      </div>
    </template>
  </el-card>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, Download } from '@element-plus/icons-vue'
import { extractVariables, formatHex } from '@/utils/diffResults'

interface Props {
  solution: Record<string, string>
  pathIndex: number
}

const props = defineProps<Props>()

// State
const activeRounds = ref([1]) // 默认展开第一轮

// Computed
const rounds = computed(() => {
  return extractVariables(props.solution)
})

const weight = computed(() => {
  return props.solution.total_weight || '0x0000'
})

const weightInt = computed(() => {
  return parseInt(weight.value, 16)
})

// Methods
const copyPath = async () => {
  try {
    const text = JSON.stringify(props.solution, null, 2)
    await navigator.clipboard.writeText(text)
    ElMessage.success('路径已复制到剪贴板')
  } catch (error) {
    ElMessage.error('复制失败')
  }
}

const exportPath = () => {
  const data = JSON.stringify(props.solution, null, 2)
  const blob = new Blob([data], { type: 'application/json' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `diff_path_${props.pathIndex}.json`
  a.click()
  URL.revokeObjectURL(url)
  ElMessage.success('导出成功')
}
</script>

<style scoped lang="scss">
.path-detail-card {
  margin: 16px 0;

  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;

    .path-title {
      font-size: 16px;
      font-weight: 600;
    }
  }

  .round-title {
    font-weight: 500;
    color: var(--el-color-primary);
  }

  .branch-item {
    padding: 12px;
    background: var(--el-fill-color-light);
    border-radius: 4px;
    margin-bottom: 8px;

    .branch-label {
      font-weight: 600;
      color: var(--el-color-primary);
      margin-bottom: 8px;
      display: block;
    }

    .io-item {
      margin: 8px 0;

      .label {
        display: inline-block;
        width: 40px;
        font-size: 12px;
        color: var(--el-text-color-secondary);
      }

      .value {
        font-family: 'Courier New', monospace;
        background: var(--el-fill-color);
        padding: 2px 6px;
        border-radius: 3px;
        font-size: 13px;
      }
    }
  }

  .card-footer {
    display: flex;
    gap: 8px;
  }
}
</style>