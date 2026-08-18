<!-- frontend/src/components/analysis/ConfigPageLayout.vue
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
</style> -->

<template>
  <div class="config-page-layout">
    <header class="page-header">
      <div class="header-inner">
        <div class="title-block">
          <h1 class="page-title">{{ title }}</h1>
          <div class="title-accent"></div>
        </div>
        <p v-if="subtitle" class="page-subtitle">{{ subtitle }}</p>
      </div>
    </header>

    <div class="page-body">
      <div class="content-col">
        <slot name="content"></slot>
      </div>
      <aside class="summary-col">
        <div class="summary-sticky">
          <slot name="summary"></slot>
        </div>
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
  min-height: 100%;
  padding: var(--page-padding, 32px);
  overflow-y: auto;
  background: var(--bg-page);
}

/* ========== 标题区域 ========== */
.page-header {
  max-width: 1300px;
  margin: 0 auto 32px;
  position: relative;

  &::after {
    content: '';
    position: absolute;
    bottom: -16px;
    left: 0;
    width: 100%;
    height: 1px;
    background: linear-gradient(
      90deg,
      var(--border) 0%,
      rgba($color-primary, 0.2) 20%,
      var(--border) 100%
    );
  }
}

.header-inner {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.title-block {
  display: flex;
  align-items: center;
  gap: 16px;
}

.page-title {
  font-family: $font-family-display;
  font-size: 28px;
  font-weight: $font-weight-bold;
  color: $color-text-primary-dark;
  margin: 0;
  letter-spacing: -0.5px;
  line-height: 1.2;
}

.title-accent {
  width: 4px;
  height: 28px;
  background: linear-gradient(180deg, $color-primary, rgba($color-primary, 0.3));
  border-radius: 2px;
  flex-shrink: 0;
}

.page-subtitle {
  font-size: $font-size-base;
  color: $color-text-secondary-dark;
  margin: 0 0 0 20px;
  line-height: 1.5;
  max-width: 640px;
}

/* ========== 主体内容 ========== */
.page-body {
  max-width: 1300px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: 1fr 340px;
  gap: 28px;
  align-items: start;
}

.content-col {
  display: flex;
  flex-direction: column;
  gap: 20px;
  min-width: 0; // 防止 flex item 溢出
}

/* ========== 侧边栏 ========== */
.summary-col {
  min-width: 0;
}

.summary-sticky {
  position: sticky;
  top: calc(var(--page-padding, 32px) + 8px);
  display: flex;
  flex-direction: column;
  gap: 16px;

  // 侧边栏内容通常由 SummaryPanel 提供，这里增加容器级样式
  :deep(> *) {
    background: var(--bg-card, var(--bg-subtle));
    border: 1px solid var(--border);
    border-radius: var(--radius-lg, 12px);
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  }
}

/* ========== 响应式 ========== */
@media (max-width: 1100px) {
  .page-body {
    grid-template-columns: 1fr 300px;
    gap: 24px;
  }
}

@media (max-width: 900px) {
  .config-page-layout {
    padding: 24px 20px;
  }

  .page-header {
    margin-bottom: 24px;

    &::after {
      bottom: -12px;
    }
  }

  .page-title {
    font-size: 24px;
  }

  .title-accent {
    height: 24px;
  }

  .page-body {
    grid-template-columns: 1fr;
    gap: 20px;
  }

  .summary-col {
    order: -1;
  }

  .summary-sticky {
    position: static;
    display: grid;
    grid-template-columns: 1fr;
    gap: 12px;

    :deep(> *) {
      border-radius: var(--radius-md, 8px);
    }
  }
}

@media (max-width: 480px) {
  .config-page-layout {
    padding: 16px;
  }

  .page-header {
    margin-bottom: 20px;
  }

  .title-block {
    gap: 12px;
  }

  .page-title {
    font-size: 22px;
    letter-spacing: -0.3px;
  }

  .title-accent {
    width: 3px;
    height: 22px;
  }

  .page-subtitle {
    margin-left: 15px;
    font-size: $font-size-sm;
  }

  .content-col {
    gap: 16px;
  }
}
</style>