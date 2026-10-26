<!-- frontend/src/components/analysis/ConfigPageLayout.vue -->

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

    <div class="page-body" :class="{ 'no-summary': !hasSummary }">
      <div class="content-col">
        <slot name="content"></slot>
      </div>
      <aside v-if="hasSummary" class="summary-col">
        <div class="summary-sticky">
          <slot name="summary"></slot>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, useSlots } from 'vue'

interface Props {
  title: string
  subtitle?: string
}

defineProps<Props>()

// 没有 #summary 槽时不再保留 264px 空列，内容（表格）占满整行
const slots = useSlots()
const hasSummary = computed(() => Boolean(slots.summary))
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

.config-page-layout {
  min-height: 100%;
  padding: 18px 26px 26px;
  overflow-y: auto;
  background: var(--bg-page);
}

/* ========== 标题区域（工业式：小型标题行 + 细线） ========== */
.page-header {
  max-width: 1300px;
  margin: 0 auto 14px;
  position: relative;

  &::after {
    content: '';
    position: absolute;
    bottom: -8px;
    left: 0;
    width: 100%;
    height: 1px;
    background: linear-gradient(
      90deg,
      rgba(13, 148, 136, 0.5) 0%,
      rgba(13, 148, 136, 0.12) 30%,
      var(--border) 62%,
      transparent 100%
    );
  }
}

.header-inner {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.title-block {
  display: flex;
  align-items: center;
  gap: 10px;
}

.page-title {
  font-family: $font-family-base;
  font-size: 17px;
  font-weight: $font-weight-bold;
  color: $color-text-primary-dark;
  margin: 0;
  letter-spacing: -0.2px;
  line-height: 1.25;
}

.title-accent {
  width: 3px;
  height: 16px;
  border-radius: 2px;
  background: linear-gradient(180deg, #0d9488, #5eead4 90%);
  flex-shrink: 0;
}

.page-subtitle {
  font-size: $font-size-sm;
  color: $color-text-secondary-dark;
  margin: 0 0 0 13px;
  line-height: 1.5;
  max-width: 720px;
}

/* ========== 主体内容 ========== */
.page-body {
  max-width: 1300px;
  margin: 16px auto 0;
  display: grid;
  grid-template-columns: 1fr 264px;
  gap: 22px;
  align-items: start;

  // 无右侧摘要时内容占满（高优先级于媒体查询里的两栏规则）
  &.no-summary {
    grid-template-columns: 1fr;
  }
}

.content-col {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0; // 防止 flex item 溢出
}

/* ========== 侧边栏（工业式右侧动作栏：唯一的箱体） ========== */
.summary-col {
  min-width: 0;
}

.summary-sticky {
  position: sticky;
  top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;

  // 右侧动作栏是页面里唯一的箱体——工业面板惯例
  :deep(> *) {
    background: var(--bg-card, #fff);
    border: 1px solid var(--border);
    border-radius: 8px;
    box-shadow: 0 1px 2px rgba(20, 31, 29, 0.05);
  }
}

/* ========== 响应式 ========== */
@media (max-width: 1100px) {
  .page-body {
    grid-template-columns: 1fr 240px;
    gap: 18px;
  }
}

@media (max-width: 900px) {
  .config-page-layout {
    padding: 14px 16px 20px;
  }

  .page-header {
    margin-bottom: 10px;

    &::after {
      bottom: -6px;
    }
  }

  .page-title {
    font-size: 16px;
  }

  .title-accent {
    height: 14px;
  }

  .page-body {
    grid-template-columns: 1fr;
    gap: 14px;
  }

  .summary-col {
    order: -1;
  }

  .summary-sticky {
    position: static;
    display: grid;
    grid-template-columns: 1fr;
    gap: 10px;

    :deep(> *) {
      border-radius: 8px;
    }
  }
}

@media (max-width: 480px) {
  .config-page-layout {
    padding: 12px;
  }

  .title-block {
    gap: 8px;
  }

  .page-subtitle {
    margin-left: 11px;
    font-size: $font-size-xs;
  }

  .content-col {
    gap: 8px;
  }
}
</style>