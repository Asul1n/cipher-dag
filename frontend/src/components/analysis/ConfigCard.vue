<!-- frontend/src/components/analysis/ConfigCard.vue -->

<template>
  <div class="config-card">
    <div
      class="card-header"
      :class="{ collapsed: isCollapsed }"
      @click="toggleCollapse"
    >
      <span class="card-title">{{ title }}</span>
      <span class="collapse-icon">
        <svg
          width="16"
          height="16"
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
      <slot></slot>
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
  defaultCollapsed?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  defaultCollapsed: false
})

// ==================== Store ====================

const layoutStore = useLayoutStore()

// ==================== Computed ====================

const isCollapsed = computed(() => {
  return layoutStore.isCardCollapsed(props.cardId)
})

// ==================== Methods ====================

function toggleCollapse() {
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
.config-card {
  background: #ffffff;
  border: 1px solid #e1e4e8;
  border-radius: 8px;
  overflow: hidden;
  transition: box-shadow 0.2s ease;

  &:hover {
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  }

  .card-header {
    padding: 16px 20px;
    background: #fafbfc;
    border-bottom: 1px solid #e1e4e8;
    display: flex;
    justify-content: space-between;
    align-items: center;
    cursor: pointer;
    user-select: none;

    .card-title {
      font-size: 14px;
      font-weight: 600;
      color: #24292e;
    }

    .collapse-icon {
      transition: transform 0.2s ease;
      color: #586069;
      display: flex;
      align-items: center;
    }

    &.collapsed {
      border-bottom: none;

      .collapse-icon {
        transform: rotate(-90deg);
      }
    }
  }

  .card-content {
    padding: 20px;
    max-height: 1000px;
    overflow: hidden;
    transition: max-height 0.3s ease, padding 0.3s ease, opacity 0.3s ease;

    &.collapsed {
      max-height: 0;
      padding-top: 0;
      padding-bottom: 0;
      opacity: 0;
    }
  }
}
</style>