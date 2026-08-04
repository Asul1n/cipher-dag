<!-- frontend/src/components/analysis/AnalysisLayout.vue -->

<template>
  <div
    class="analysis-mode-container"
    :class="{ 'sidebar-collapsed': layoutStore?.sidebarCollapsed }"
  >
    <!-- 顶部模式标签 -->
    <!-- TODO: Uncomment when AnalysisTabs component is created -->
    <!-- <AnalysisTabs :active-mode="layoutStore.activeMode" @change="onModeChange" /> -->

    <!-- 临时占位：顶部模式标签 -->
    <div class="analysis-mode-tabs">
      <div
        class="tab-item"
        :class="{ active: currentMode === 'auto' }"
        @click="onModeChange('auto')"
      >
        自动模式
      </div>
      <div
        class="tab-item"
        :class="{ active: currentMode === 'fixed' }"
        @click="onModeChange('fixed')"
      >
        固定模式
      </div>
      <div
        class="tab-item"
        :class="{ active: currentMode === 'constraint' }"
        @click="onModeChange('constraint')"
      >
        约束模式
      </div>
    </div>

    <!-- 左侧配置区 -->
    <main class="analysis-mode-config">
      <slot name="config">
        <!-- 配置内容由父组件提供 -->
      </slot>

      <!-- 底部操作栏 -->
      <div class="analysis-mode-footer">
        <slot name="footer">
          <!-- 执行按钮由父组件提供 -->
        </slot>
      </div>
    </main>

    <!-- 右侧约束侧边栏 -->
    <aside
      class="analysis-mode-sidebar"
      :class="{ collapsed: layoutStore?.sidebarCollapsed }"
    >
      <div class="sidebar-header">
        <span v-if="!layoutStore?.sidebarCollapsed" class="sidebar-title">
          约束管理
        </span>
        <button class="toggle-btn" @click="handleToggleSidebar">
          <el-icon v-if="layoutStore?.sidebarCollapsed">
            <Expand />
          </el-icon>
          <el-icon v-else>
            <Fold />
          </el-icon>
        </button>
      </div>

      <div v-if="!layoutStore?.sidebarCollapsed" class="sidebar-content">
        <slot name="sidebar">
          <!-- 约束内容由父组件提供 -->
        </slot>
      </div>

      <div v-else class="sidebar-icon">
        <el-badge :value="constraintCount" type="primary">
          <el-icon :size="24">
            <Setting />
          </el-icon>
        </el-badge>
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { Expand, Fold, Setting } from '@element-plus/icons-vue'
// TODO: Uncomment when stores are created
// import { useLayoutStore } from '@/stores/useLayoutStore'
// import { useConstraintStore } from '@/stores/useConstraintStore'
// TODO: Uncomment when AnalysisTabs component is created
// import AnalysisTabs from './AnalysisTabs.vue'

// 临时状态管理（待 store 创建后替换）
const layoutStore = ref<{
  sidebarCollapsed: boolean
  toggleSidebar: () => void
} | null>(null)

const currentMode = ref<'auto' | 'fixed' | 'constraint'>('auto')
const constraintCount = ref(0)

const emit = defineEmits<{
  (e: 'mode-change', mode: 'auto' | 'fixed' | 'constraint'): void
}>()

function onModeChange(mode: 'auto' | 'fixed' | 'constraint') {
  currentMode.value = mode
  emit('mode-change', mode)
}

function handleToggleSidebar() {
  // 临时处理：待 layoutStore 创建后替换为 layoutStore.toggleSidebar()
  if (layoutStore.value) {
    layoutStore.value.sidebarCollapsed = !layoutStore.value.sidebarCollapsed
  }
}

onMounted(() => {
  // TODO: Initialize layoutStore when created
  // layoutStore.initResponsiveListener()
  console.log('AnalysisLayout mounted')
})
</script>

<style lang="scss">
@use '@/styles/analysis' as *;
</style>