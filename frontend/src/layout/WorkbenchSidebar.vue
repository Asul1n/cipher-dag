<template>
  <div class="workbench-wrapper">
    <aside class="academic-sidebar">
      <div class="brand-section">
        <div class="logo-box">
          <el-icon :size="24" color="#fff"><Cpu /></el-icon>
        </div>
        <div class="brand-info">
          <h1 class="title">CRYPT-ANALYSIS</h1>
          <span class="subtitle">密码分析科研平台</span>
        </div>
      </div>

      <nav class="nav-menu">
        <div class="menu-group-title">核心功能</div>
        
        <router-link to="/basic-params" class="nav-item" active-class="is-active">
          <el-icon><Setting /></el-icon>
          <span>基本参数设置</span>
          <div class="active-indicator"></div>
        </router-link>

        <router-link to="/editor" class="nav-item" active-class="is-active">
          <el-icon><Monitor /></el-icon>
          <span>流程编辑器</span>
          <div class="active-indicator"></div>
        </router-link>

        <router-link to="/analysis" class="nav-item" active-class="is-active">
          <el-icon><DataAnalysis /></el-icon>
          <span>分析模式配置</span>
          <div class="active-indicator"></div>
        </router-link>
      </nav>

      <transition name="slide-fade">
        <div v-if="isEditorRoute" class="context-actions">
          <div class="menu-group-title">实验室操作台</div>
          <div class="action-card">
            <el-button 
              type="primary" 
              class="run-btn"
              @click="handleRun" 
              :loading="isAnalyzing"
            >
              <el-icon><VideoPlay /></el-icon> 启动全量分析
            </el-button>
            <el-button 
              plain 
              class="clear-btn"
              @click="handleClear"
            >
              <el-icon><Delete /></el-icon> 复位画布
            </el-button>
          </div>
          
          <div class="node-lib-wrapper">
            <div class="menu-group-title">算子组件库库</div>
            <NodeLibrary />
          </div>
        </div>
      </transition>

      <div class="sidebar-footer">
        <div class="version">v1.2.0-stable</div>
        <el-icon class="status-icon"><CircleCheckFilled color="#67C23A"/></el-icon>
      </div>
    </aside>

    <main class="main-content">
      <router-view v-slot="{ Component }">
        <transition name="page-fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { 
  Setting, Monitor, VideoPlay, Delete, 
  Cpu, DataAnalysis, CircleCheckFilled 
} from '@element-plus/icons-vue'
import NodeLibrary from '@/layout/NodeLibrary.vue'
import { useCanvasLogic } from '@/composables/useCanvasLogic'

const route = useRoute()
const isEditorRoute = computed(() => route.path.includes('/editor'))
const { isAnalyzing, nodeStore, edgeStore } = useCanvasLogic()

const handleRun = () => { console.log('Executing analysis...') }
const handleClear = () => {
  nodeStore.$reset()
  edgeStore.clearEdges()
}
</script>

<style lang="scss" scoped>
@use "@/styles/workbench_sidebar.scss" as *;
</style>