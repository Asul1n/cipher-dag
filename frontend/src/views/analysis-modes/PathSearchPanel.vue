<!-- frontend/src/views/analysis-modes/PathSearchPanel.vue -->
<template>
  <div class="path-search-wrapper">
    <nav class="scenario-nav">
      <button
        v-for="s in scenarios"
        :key="s.key"
        type="button"
        class="scenario-tab"
        :class="{ 'is-active': active === s.key }"
        :data-testid="`scenario-${s.key}`"
        @click="active = s.key"
      >
        <component :is="s.icon" :size="14" />
        <span>{{ s.label }}</span>
      </button>
    </nav>
    <!-- v-show 保状态：切场景不丢已填参数（FixedModePanel 的差分输入等是本地 ref） -->
    <AutoModePanel v-show="active === 'auto'" />
    <FixedModePanel v-show="active === 'fixed'" />
    <ConstraintModePanel v-show="active === 'constraint'" />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Cpu, Search, Filter } from 'lucide-vue-next'
import AutoModePanel from './AutoModePanel.vue'
import FixedModePanel from './FixedModePanel.vue'
import ConstraintModePanel from './ConstraintModePanel.vue'

const scenarios = [
  { key: 'auto', label: '自动发现', icon: Cpu },
  { key: 'fixed', label: '固定路径', icon: Search },
  { key: 'constraint', label: '约束导向', icon: Filter },
] as const

type ScenarioKey = (typeof scenarios)[number]['key']
const active = ref<ScenarioKey>('auto')
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.path-search-wrapper {
  min-height: 100%;
}

.scenario-nav {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  margin: $spacing-sm var(--page-padding, 32px) $spacing-md;
  background: #edece7;
  border: 1px solid rgba(20, 31, 29, 0.1);
  border-radius: 10px;
  box-shadow: inset 0 1px 2px rgba(20, 31, 29, 0.05);

  .scenario-tab {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 7px 16px;
    border: none;
    background: transparent;
    color: $color-text-secondary-dark;
    font-size: $font-size-base;
    cursor: pointer;
    border-radius: 8px;
    transition:
      color $transition-fast,
      background-color $transition-fast,
      box-shadow $transition-fast;

    &:hover {
      color: $color-text-primary-dark;
    }

    &.is-active {
      color: #0f3d37;
      background: #fff;
      font-weight: $font-weight-semibold;
      box-shadow:
        0 1px 2px rgba(17, 60, 54, 0.1),
        0 0 0 1px rgba(13, 148, 136, 0.22);
    }
  }
}
</style>
