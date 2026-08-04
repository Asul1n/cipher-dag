<!-- frontend/src/layout/ResultsDrawer.vue -->
<template>
  <el-drawer
    v-model="visible"
    title="差分分析结果"
    direction="rtl"
    size="45%"
    append-to-body
  >
    <template #header>
      <div class="drawer-header">
        <span class="title">差分分析结果</span>
        <el-button
          type="primary"
          size="small"
          @click="openHistoryPage"
        >
          <el-icon><FolderOpened /></el-icon>
          查看历史记录
        </el-button>
      </div>
    </template>

    <ResultsPanel
      v-if="resultsStore.currentResult"
      :data="resultsStore.currentResult"
      :compact="true"
    />

    <el-empty
      v-else
      description="暂无分析结果"
      :image-size="100"
    />
  </el-drawer>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { FolderOpened } from '@element-plus/icons-vue'
import { useResultsStore } from '@/stores/useResultsStore'
import ResultsPanel from '@/components/differential/ResultsPanel.vue'

const router = useRouter()
const resultsStore = useResultsStore()

const visible = ref(false)

// 监听结果变化，自动打开
watch(() => resultsStore.currentResult, (newResult) => {
  if (newResult && newResult.data?.solve_status === 'sat') {
    visible.value = true
  }
})

const openHistoryPage = () => {
  router.push('/results')
  visible.value = false
}
</script>

<style scoped lang="scss">
.drawer-header {
  display: flex;
  justify-content: space-between;
  align-items: center;

  .title {
    font-size: 18px;
    font-weight: 600;
  }
}
</style>