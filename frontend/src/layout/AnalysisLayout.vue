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
          <transition name="page-fade" mode="out-in">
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
import { Cpu, Search, Filter } from 'lucide-vue-next'

const modes = [
  { key: 'auto', label: '自动机多路线挖掘', desc: '全局扫描多条候选路线。', icon: Cpu },
  { key: 'fixed', label: '固定场景挖掘', desc: '固定输入输出差分条件进行分析。', icon: Search },
  { key: 'constraint', label: '条件约束挖掘', desc: '可限制比特位、轮次或特征汉明重量。', icon: Filter }
]
</script>

<style lang="scss" scoped>
@use "@/styles/analysis_layout.scss" as *;
</style>