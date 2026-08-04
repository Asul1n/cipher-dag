<!-- frontend/src/components/differential/ResultsTable.vue -->
<!-- Placeholder component - to be implemented in Task 3 -->
<template>
  <div class="results-table-placeholder">
    <el-card shadow="never">
      <div style="padding: 20px; text-align: center; color: var(--el-text-color-secondary);">
        <el-icon :size="32" style="margin-bottom: 8px;">
          <Document />
        </el-icon>
        <div>ResultsTable 组件</div>
        <div style="font-size: 12px; margin-top: 8px;">
          待实现：展示 {{ solutions?.length || 0 }} 条差分路径
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { Document } from '@element-plus/icons-vue'

interface Props {
  solutions: Array<Record<string, string>>
  compact?: boolean
}

withDefaults(defineProps<Props>(), {
  compact: false
})
</script>

<style scoped lang="scss">
.results-table-placeholder {
  margin: 16px 0;
}
</style>