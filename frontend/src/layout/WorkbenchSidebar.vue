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

        <router-link to="/results" class="nav-item" active-class="is-active">
          <el-icon><DocumentCopy /></el-icon>
          <span>结果历史</span>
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
          <keep-alive :include="['FlowCanvas']">
            <component :is="Component" />
          </keep-alive>
        </transition>
      </router-view>
    </main>

    <!-- Results Drawer Panel -->
    <ResultsDrawer />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import {
  Setting, Monitor, VideoPlay, Delete,
  Cpu, DataAnalysis, CircleCheckFilled, DocumentCopy
} from '@element-plus/icons-vue'
import NodeLibrary from '@/layout/NodeLibrary.vue'
import { useNodeStore } from '@/stores/useNodeStore'
import { useEdgeStore } from '@/stores/useEdgeStore'
import { useExportGraph } from '@/composables/useExportGraph'
import { useAnalysisStore } from '@/stores/useAnalysisStore'
import { useX6Graph } from '@/hooks/useX6Graph' // 确保能获取到全局 graph 实例
import { useAnfAnalysis } from '@/composables/useAnfAnalysis'
import { useDiffAnalysisService } from '@/api/analyze/diff'
import { ElMessageBox, ElMessage } from 'element-plus'
import ResultsDrawer from './ResultsDrawer.vue'

const route = useRoute()
const nodeStore = useNodeStore()
const edgeStore = useEdgeStore()
const analysisStore = useAnalysisStore()
const { startDifferentialAnalysis } = useDiffAnalysisService()
const { exportAnfGraph, exportGraph } = useExportGraph()

// 2. 获取画布实例以执行物理清空
const { graph } = useX6Graph() 

const isEditorRoute = computed(() => route.path.includes('/editor'))

const { runAnalysis, isAnalyzing } = useAnfAnalysis()

const handleRun = async () => {
  const result = await startDifferentialAnalysis('auto')
  if (result) {
    // 将结果存入 store，自动弹出分析面板
    analysisStore.setResult(result) 
  }
}

const handleClear = async () => {
  try {
    await ElMessageBox.confirm('确定要清空当前所有工作流吗？此操作不可撤销。', '实验室警告', {
      confirmButtonText: '确定复位',
      cancelButtonText: '取消',
      type: 'warning'
    })

    // A. 清空 X6 画布
    if (graph.value) {
      graph.value.clearCells()
    }

    // B. 清空 Store 数据
    nodeStore.clearNodes()
    edgeStore.clearEdges()
    
    ElMessage.success('画布已重置')
  } catch {
    // 用户取消操作
  }
}
</script>

<style lang="scss" scoped>
@use "@/styles/workbench_sidebar.scss" as *;
</style>