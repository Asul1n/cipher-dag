<template>
  <div class="academic-analysis-layout">
    <div class="bg-grid"></div>
    
    <div class="layout-container">
      <nav class="mode-top-nav">
        <router-link
          v-for="mode in modes"
          :key="mode.key"
          :to="`/analysis/${mode.key}`"
          class="mode-tab"
          active-class="is-active"
        >
          <div class="tab-content">
            <component :is="mode.icon" :size="16" class="tab-icon" />
            <span class="tab-label">{{ mode.label.toUpperCase() }}</span>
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
import { Cpu, Search, Filter, Activity, GitCompare } from 'lucide-vue-next'

const modes = [
  { key: 'auto', label: '自动搜索', desc: '全局扫描多条候选路线', icon: Cpu },
  { key: 'fixed', label: '固定路径验证', desc: '固定输入输出条件进行分析', icon: Search },
  { key: 'constraint', label: '约束挖掘', desc: '基于约束的路径挖掘', icon: Filter },
  { key: 'dlct', label: 'DLCT 分析', desc: '差分线性连接表分析', icon: Activity },
  { key: 'dl-decomposition', label: '差分线性分解', desc: '穷举真值 vs 论文矩阵法', icon: GitCompare },
]
</script>

<style lang="scss" scoped>
@use "@/styles/analysis_layout.scss" as *;

.mode-body {
  background: var(--bg-page);
}
</style>