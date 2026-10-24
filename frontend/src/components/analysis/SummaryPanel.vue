<!-- frontend/src/components/analysis/SummaryPanel.vue -->
<template>
  <div class="summary-panel">
    <div v-if="$slots.actions" class="panel-section actions-section">
      <slot name="actions"></slot>
    </div>

    <div class="panel-section">
      <h3 class="panel-title">当前配置</h3>
      <dl class="summary-list">
        <div v-for="item in items" :key="item.label" class="summary-item">
          <dt>{{ item.label }}</dt>
          <dd>{{ item.value }}</dd>
        </div>
      </dl>
    </div>

    <div v-if="$slots.preview" class="panel-section preview-section">
      <h3 class="panel-title">配置预览</h3>
      <slot name="preview"></slot>
    </div>
  </div>
</template>

<script setup lang="ts">
interface SummaryItem {
  label: string
  value: string | number
}

interface Props {
  items: SummaryItem[]
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.summary-panel {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 8px;
  overflow: hidden;
}

.panel-section {
  padding: 10px 14px;

  & + .panel-section {
    border-top: 1px solid var(--border);
  }
}

.actions-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: var(--bg-subtle);
}

.panel-title {
  font-size: $font-size-xs;
  font-weight: $font-weight-semibold;
  color: $color-text-muted;
  text-transform: uppercase;
  letter-spacing: 1.2px;
  margin: 0 0 6px;
}

.summary-list {
  margin: 0;
}

.summary-item {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 10px;
  padding: 4px 0;
  font-size: $font-size-sm;

  & + .summary-item {
    border-top: 1px dashed var(--border);
  }

  dt {
    color: $color-text-secondary-dark;
    white-space: nowrap;
  }

  dd {
    margin: 0;
    color: $color-text-primary-dark;
    font-weight: $font-weight-medium;
    font-family: $font-family-mono;
    font-variant-numeric: tabular-nums;
    text-align: right;
  }
}

.preview-section {
  :deep(pre) {
    margin: 0;
    padding: $spacing-md;
    background: var(--bg-subtle);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    font-family: $font-family-mono;
    font-size: $font-size-sm;
    line-height: $line-height-base;
    overflow-x: auto;
  }
}
</style>