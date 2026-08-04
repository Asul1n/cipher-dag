<!-- frontend/src/components/differential/PathDetailCard.vue -->
<!-- Placeholder component - to be implemented in Task 4 -->
<template>
  <div class="path-detail-card-placeholder">
    <el-card shadow="hover">
      <template #header>
        <div class="card-header">
          <span class="path-title">差分路径 #{{ pathIndex }}</span>
          <el-tag v-if="weight" type="success" size="small">
            权重: {{ weightInt }}
          </el-tag>
        </div>
      </template>

      <div style="padding: 20px; text-align: center; color: var(--el-text-color-secondary);">
        <el-icon :size="32" style="margin-bottom: 8px;">
          <Document />
        </el-icon>
        <div>PathDetailCard 组件</div>
        <div style="font-size: 12px; margin-top: 8px;">
          待实现：展示完整路径详情、复制和导出功能
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Document } from '@element-plus/icons-vue'

interface Props {
  solution: Record<string, string>
  pathIndex: number
}

const props = defineProps<Props>()

const weight = computed(() => {
  return props.solution.total_weight || '0x0000'
})

const weightInt = computed(() => {
  return parseInt(weight.value, 16)
})
</script>

<style scoped lang="scss">
.path-detail-card-placeholder {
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
}
</style>