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

// 工业式紧凑行：无框，标签定宽列 + 控件区 + 小字注脚；聚焦时标签着色。
.param-card {
  background: transparent;
  border: none;
  border-radius: 0;
  padding: 0;
  margin-bottom: 9px;

  &:last-child {
    margin-bottom: 0;
  }

  &:focus-within .param-label {
    color: #0f3d37;
  }
}

.param-header {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin-bottom: 4px;

  .param-icon {
    color: $color-primary;
    font-size: 15px;
  }

  .param-label {
    font-size: $font-size-sm;
    font-weight: $font-weight-medium;
    color: $color-text-secondary-dark;
    transition: color $transition-fast;
  }
}

.param-body {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  flex-wrap: wrap;

  // 数字输入：定宽、去加减按钮（工业面板惯例——直接键入数值）
  :deep(.el-input-number) {
    width: 132px;
    flex: none;

    .el-input-number__decrease,
    .el-input-number__increase {
      display: none;
    }

    .el-input__inner {
      text-align: left;
      font-family: $font-family-mono;
      font-variant-numeric: tabular-nums;
    }
  }

  :deep(.el-input) {
    max-width: 300px;
  }

  :deep(.el-input__wrapper) {
    box-shadow: 0 0 0 1px var(--border-strong) inset !important;
    border-radius: 6px;
    transition: box-shadow $transition-fast;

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
  margin-top: 3px;
  font-size: $font-size-xs;
  color: $color-text-muted;
  line-height: 1.45;
}
</style>