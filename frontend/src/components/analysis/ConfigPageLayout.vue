<!-- frontend/src/components/analysis/ConfigPageLayout.vue -->
<template>
  <div class="config-page-layout">
    <header class="page-header">
      <h1 class="page-title">{{ title }}</h1>
      <p v-if="subtitle" class="page-subtitle">{{ subtitle }}</p>
    </header>

    <div class="page-body">
      <div class="content-col">
        <slot name="content"></slot>
      </div>
      <aside class="summary-col">
        <slot name="summary"></slot>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Props {
  title: string
  subtitle?: string
}

defineProps<Props>()
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.config-page-layout {
  height: 100%;
  padding: var(--page-padding);
  overflow-y: auto;
  background: var(--bg-page);
}

.page-header {
  max-width: 1300px;
  margin: 0 auto $spacing-xxl;

  .page-title {
    font-family: $font-family-display;
    font-size: $font-size-xl;
    font-weight: $font-weight-bold;
    color: $color-text-primary-dark;
    margin: 0 0 $spacing-sm;
    letter-spacing: -0.5px;
  }

  .page-subtitle {
    font-size: $font-size-base;
    color: $color-text-secondary-dark;
    margin: 0;
  }
}

.page-body {
  max-width: 1300px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1fr 360px;
  gap: var(--gap-lg);
  align-items: start;
}

.content-col {
  display: flex;
  flex-direction: column;
  gap: var(--gap-lg);
}

.summary-col {
  position: sticky;
  top: var(--page-padding);
  display: flex;
  flex-direction: column;
  gap: var(--gap-md);
}

@media (max-width: 1023px) {
  .page-body {
    grid-template-columns: 1fr 300px;
  }
}

@media (max-width: 767px) {
  .config-page-layout {
    padding: 20px;
  }

  .page-body {
    grid-template-columns: 1fr;
  }

  .summary-col {
    position: static;
    order: -1;
  }
}
</style>