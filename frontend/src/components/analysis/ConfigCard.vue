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

.config-card {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius-xl);
  overflow: hidden;
  transition:
    border-color $transition-fast,
    box-shadow $transition-base;

  &:hover {
    border-color: rgba(13, 148, 136, 0.35);
    box-shadow: 0 6px 20px -10px rgba(17, 60, 54, 0.18);
  }
}

.card-header {
  padding: $spacing-lg $spacing-xl;
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: default;
  user-select: none;
  background: linear-gradient(180deg, rgba(245, 245, 244, 0.6), transparent 80%);

  &.collapsible {
    cursor: pointer;

    &:hover {
      background: rgba(13, 148, 136, 0.05);

      .card-title {
        color: #0f3d37;
      }
    }
  }

  .header-title {
    display: flex;
    align-items: baseline;
    gap: $spacing-md;
  }

  .section-index {
    font-family: $font-family-mono;
    font-size: $font-size-xs;
    font-weight: $font-weight-bold;
    color: $color-primary;
    letter-spacing: 1.5px;
  }

  .card-title {
    font-family: $font-family-base;
    font-size: $font-size-md;
    font-weight: $font-weight-semibold;
    color: $color-text-primary-dark;
    transition: color $transition-fast;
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
  padding: 0 $spacing-xl $spacing-xl;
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
