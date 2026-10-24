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
          <div class="node-lib-wrapper">
            <div class="menu-group-title">算子组件库</div>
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
        <transition name="page-fade">
          <!-- AnalysisLayout 整树缓存：离开分析页去编辑器/结果页，
               已填表单、导入候选、步骤状态全部保留 -->
          <keep-alive :include="['FlowCanvas', 'AnalysisLayout']">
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
  Setting, Monitor, Cpu, DataAnalysis, CircleCheckFilled, DocumentCopy
} from '@element-plus/icons-vue'
import NodeLibrary from '@/layout/NodeLibrary.vue'
import ResultsDrawer from './ResultsDrawer.vue'

const route = useRoute()

const isEditorRoute = computed(() => route.path.includes('/editor'))
</script>

<style lang="scss" scoped>
@use "@/styles/workbench_sidebar.scss" as *;
</style>