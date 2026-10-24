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
  border-radius: var(--radius-xl);
  overflow: hidden;
}

.panel-section {
  padding: $spacing-lg $spacing-xl;

  & + .panel-section {
    border-top: 1px solid var(--border);
  }
}

.actions-section {
  display: flex;
  flex-direction: column;
  gap: $spacing-md;
  background: linear-gradient(180deg, #f0efea 0%, var(--bg-subtle) 100%);
  border-bottom: 1px solid var(--border);
}

.panel-title {
  font-size: $font-size-xs;
  font-weight: $font-weight-semibold;
  color: $color-text-muted;
  text-transform: uppercase;
  letter-spacing: 1.2px;
  margin: 0 0 $spacing-md;
}

.summary-list {
  margin: 0;
}

.summary-item {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  padding: $spacing-sm 0;
  font-size: $font-size-base;

  & + .summary-item {
    border-top: 1px solid var(--border);
  }

  dt {
    color: $color-text-secondary-dark;
  }

  dd {
    margin: 0;
    color: $color-text-primary-dark;
    font-weight: $font-weight-medium;
    font-family: $font-family-mono;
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