<!-- frontend/src/layout/ResultsDrawer.vue -->
<template>
  <el-drawer
    v-model="visible"
    title="分析结果"
    direction="rtl"
    size="45%"
    append-to-body
  >
    <template #header>
      <div class="drawer-header">
        <span class="title">{{ drawerTitle }}</span>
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

    <!-- Linear Analysis Results -->
    <LinearResultPanel
      v-if="resultsStore.currentResult?.domain === 'linear'"
      :data="resultsStore.currentResult"
      :compact="true"
    />

    <!-- Differential Analysis Results -->
    <ResultsPanel
      v-else-if="resultsStore.currentResult?.domain === 'differential'"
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
import { ref, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { FolderOpened } from '@element-plus/icons-vue'
import { useResultsStore } from '@/stores/useResultsStore'
import ResultsPanel from '@/components/differential/ResultsPanel.vue'
import LinearResultPanel from '@/components/linear/LinearResultPanel.vue'

const router = useRouter()
const route = useRoute()
const resultsStore = useResultsStore()

const visible = ref(false)

// 路由变化时关闭结果抽屉，避免抽屉的全屏遮罩盖住其他页面（表现为“切到结果页就卡住”）
watch(() => route.fullPath, () => {
  visible.value = false
})

// Dynamic drawer title based on analysis domain
const drawerTitle = computed(() => {
  const domain = resultsStore.currentResult?.domain
  return domain === 'linear' ? '线性分析结果' : '差分分析结果'
})

// 监听结果变化，自动打开（覆盖 sat / unsat / timeout / error，避免吞掉不可能差分与超时反馈）
watch(() => resultsStore.currentResult, (newResult) => {
  if (newResult) {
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