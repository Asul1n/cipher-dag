<!-- frontend/src/components/analysis/ConfigCard.vue -->

<template>
  <div class="config-card">
    <div
      class="card-header"
      :class="{ collapsed: isCollapsed, collapsible: collapsible }"
      @click="toggleCollapse"
    >
      <div class="header-title">
        <span v-if="index" class="section-index">{{ formattedIndex }}</span>
        <span class="card-title">{{ title }}</span>
      </div>
      <span v-if="collapsible" class="collapse-icon" :class="{ collapsed: isCollapsed }">
        <svg
          width="14"
          height="14"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        >
          <polyline points="6 9 12 15 18 9"></polyline>
        </svg>
      </span>
    </div>
    <div class="card-content" :class="{ collapsed: isCollapsed }">
      <div class="card-content-clip">
        <slot></slot>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useLayoutStore } from '@/stores/useLayoutStore'

// ==================== Props ====================

interface Props {
  title: string
  cardId: string
  index?: number
  defaultCollapsed?: boolean
  collapsible?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  defaultCollapsed: false,
  collapsible: true
})

// ==================== Store ====================

const layoutStore = useLayoutStore()

// ==================== Computed ====================

const isCollapsed = computed(() => {
  return layoutStore.isCardCollapsed(props.cardId)
})

const formattedIndex = computed(() => {
  return props.index ? String(props.index).padStart(2, '0') : ''
})

// ==================== Methods ====================

function toggleCollapse() {
  if (!props.collapsible) return
  layoutStore.toggleCard(props.cardId)
}

// ==================== Lifecycle ====================

onMounted(() => {
  // 如果设置了默认折叠且当前没有状态，则初始化为折叠状态
  if (props.defaultCollapsed && !layoutStore.collapsedCards.has(props.cardId)) {
    layoutStore.toggleCard(props.cardId)
  }
})
</script>

<style scoped lang="scss">
@use '@/styles/analysis' as *;

// 工业式扁平段落：无外框，段落头 = 索引 + 标题 + 右延细线；内容紧贴其下。
.config-card {
  background: transparent;
  border: none;
  border-radius: 0;
  overflow: visible;
}

.card-header {
  display: flex;
  align-items: center;
  gap: $spacing-md;
  padding: 10px 0 7px;
  cursor: default;
  user-select: none;

  &.collapsible {
    cursor: pointer;

    &:hover .card-title {
      color: #0f3d37;
    }
  }

  .header-title {
    display: flex;
    align-items: baseline;
    gap: $spacing-sm;
    white-space: nowrap;
  }

  .section-index {
    font-family: $font-family-mono;
    font-size: $font-size-xs;
    font-weight: $font-weight-bold;
    color: $color-primary;
    letter-spacing: 1px;
  }

  .card-title {
    font-family: $font-family-base;
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
    transition: color $transition-fast;
  }

  // 标题右侧的延展细线（工业面板的段落分隔）
  &::after {
    content: '';
    flex: 1;
    height: 1px;
    background: linear-gradient(90deg, var(--border-strong), transparent 82%);
  }

  .collapse-icon {
    color: $color-text-muted;
    transition: transform $transition-base;
    display: flex;
    align-items: center;

    &.collapsed {
      transform: rotate(-90deg);
    }
  }
}

.card-content {
  display: grid;
  grid-template-rows: 1fr;
  padding: 0 0 6px 2px;
  opacity: 1;
  transition:
    grid-template-rows $transition-base ease-out,
    opacity $transition-base ease-out,
    padding $transition-base ease-out;

  &.collapsed {
    grid-template-rows: 0fr;
    padding-bottom: 0;
    opacity: 0;
  }
}

.card-content-clip {
  min-height: 0;
  overflow: hidden;
}
</style>
