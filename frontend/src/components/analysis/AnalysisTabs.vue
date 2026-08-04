<!-- frontend/src/components/analysis/AnalysisTabs.vue -->

<template>
  <div class="analysis-mode-tabs">
    <div
      v-for="tab in tabs"
      :key="tab.value"
      class="tab-item"
      :class="{ active: activeMode === tab.value }"
      @click="handleTabChange(tab.value)"
    >
      {{ tab.label }}
    </div>
  </div>
</template>

<script setup lang="ts">
// Props
interface Props {
  activeMode: 'auto' | 'fixed' | 'constraint'
}

defineProps<Props>()

// Emits
const emit = defineEmits<{
  (e: 'change', mode: 'auto' | 'fixed' | 'constraint'): void
}>()

// 标签配置
interface TabItem {
  label: string
  value: 'auto' | 'fixed' | 'constraint'
}

const tabs: TabItem[] = [
  { label: '自动扫描', value: 'auto' },
  { label: '固定场景', value: 'fixed' },
  { label: '约束挖掘', value: 'constraint' }
]

// 处理标签切换
function handleTabChange(mode: 'auto' | 'fixed' | 'constraint') {
  emit('change', mode)
}
</script>

<style lang="scss">
@use '@/styles/analysis' as *;
</style>