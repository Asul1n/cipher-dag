<!-- frontend/src/components/analysis/ParamCard.vue -->
<template>
  <div class="param-card">
    <div class="param-header">
      <el-icon v-if="icon" class="param-icon"><component :is="icon" /></el-icon>
      <span class="param-label">{{ label }}</span>
    </div>
    <div class="param-body">
      <slot></slot>
      <span v-if="unit" class="param-unit">{{ unit }}</span>
    </div>
    <div v-if="hint" class="param-hint">{{ hint }}</div>
  </div>
</template>

<script setup lang="ts">
import type { Component } from 'vue'

interface Props {
  label: string
  icon?: Component
  unit?: string
  hint?: string
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.param-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: $spacing-lg;
  transition: border-color $transition-fast;

  &:hover,
  &:has(:focus) {
    border-color: $color-primary;
  }
}

.param-header {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin-bottom: $spacing-md;

  .param-icon {
    color: $color-primary;
    font-size: 18px;
  }

  .param-label {
    font-size: $font-size-sm;
    font-weight: $font-weight-semibold;
    color: $color-text-secondary-dark;
  }
}

.param-body {
  display: flex;
  align-items: center;
  gap: $spacing-sm;

  :deep(.el-input-number) {
    flex: 1;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border) inset !important;
    border-radius: var(--radius-sm);

    &.is-focus {
      box-shadow: 0 0 0 1px $color-primary inset !important;
    }
  }
}

.param-unit {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  font-weight: $font-weight-medium;
}

.param-hint {
  margin-top: $spacing-sm;
  font-size: $font-size-xs;
  color: $color-text-muted;
}
</style>