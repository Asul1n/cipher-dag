<template>
  <div class="academic-analysis-layout">
    <div class="bg-grid"></div>

    <div class="layout-container">
      <nav class="mode-top-nav">
        <router-link
          v-for="mode in ANALYSIS_MODES"
          :key="mode.key"
          :to="`/analysis/${mode.key}`"
          class="mode-tab"
          active-class="is-active"
        >
          <div class="tab-content">
            <component :is="mode.icon" :size="16" class="tab-icon" />
            <span class="tab-label">{{ mode.label }}</span>
          </div>
          <div class="active-bar"></div>
        </router-link>
        <div class="nav-filler"></div>
        <div class="system-status">SYS_READY</div>
      </nav>

      <main class="mode-body">
        <router-view v-slot="{ Component }">
          <transition name="page-fade">
            <keep-alive>
              <component :is="Component" />
            </keep-alive>
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ANALYSIS_MODES } from '@/config/analysisModes'

// 顶层 keep-alive（WorkbenchSidebar）按名缓存整个分析区，
// 离开 /analysis 去编辑器/结果页再回来，各面板的表单与候选状态不丢。
defineOptions({ name: 'AnalysisLayout' })
</script>

<style lang="scss" scoped>
@use "@/styles/analysis_layout.scss" as *;

.mode-body {
  background: var(--bg-page);
}
</style>
