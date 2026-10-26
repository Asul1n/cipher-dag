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
  margin-bottom: 10px;
  min-width: 0;

  &:last-child {
    margin-bottom: 0;
  }

  &:focus-within .param-label {
    color: #0f766e;
  }
}

.param-header {
  display: flex;
  align-items: center;
  gap: $spacing-sm;
  margin-bottom: 5px;

  .param-icon {
    color: $color-primary;
    font-size: 15px;
  }

  .param-label {
    font-size: 12.5px;
    font-weight: 600;
    color: #3d4a47;
    letter-spacing: 0.1px;
    transition: color $transition-fast;
  }
}

.param-body {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;

  // 数字输入：定宽、去加减按钮（工业面板惯例——直接键入数值）
  :deep(.el-input-number) {
    width: 120px;
    flex: none;

    .el-input-number__decrease,
    .el-input-number__increase {
      display: none;
    }

    .el-input__wrapper {
      padding: 0 10px; // 收回 EP 为步进按钮预留的左右 42px
    }

    .el-input__inner {
      text-align: left;
      font-family: $font-family-mono;
      font-variant-numeric: tabular-nums;
    }
  }

  :deep(.el-input) {
    max-width: 560px;
  }

  // 输入框必须有明确的边界与白底：此前只有一根极淡的 1px 内阴影，
  // 和页面背景几乎融在一起，用户看不出这里能输入。
  :deep(.el-input__wrapper) {
    min-height: 34px;
    padding: 0 10px;
    background: #fcfcfb;
    border-radius: 7px;
    box-shadow:
      0 0 0 1px #cfcac4 inset,
      0 1px 1px rgba(20, 31, 29, 0.04) !important;
    transition:
      box-shadow $transition-fast,
      background-color $transition-fast;

    &:hover {
      box-shadow:
        0 0 0 1px #a8a29e inset,
        0 1px 1px rgba(20, 31, 29, 0.05) !important;
    }

    &.is-focus {
      background: #fff;
      box-shadow:
        0 0 0 1px #0d9488 inset,
        0 0 0 3px rgba(13, 148, 136, 0.12) !important;
    }
  }

  :deep(.el-input__inner) {
    color: #14201d;
    font-size: 13px;
    font-family: $font-family-mono;
    font-variant-numeric: tabular-nums;
  }
}

.param-unit {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  font-weight: $font-weight-medium;
}

.param-hint {
  margin-top: 5px;
  font-size: 11.5px;
  color: #8a8580;
  line-height: 1.45;
  max-width: 480px;
}
</style>