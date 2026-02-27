<template>
  <div class="key-var-node-compact">
    <span class="math-text">{{ displayName }}</span>
    <Handle type="source" :position="Position.Bottom" class="compact-handle pos-bottom" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { WorkflowNode } from '@/types/node-props'

const props = defineProps<WorkflowNode>()
const displayName = computed(() => props.data.props?.name || 'K')
</script>

<style lang="scss" scoped>
.key-var-node-compact {
  min-width: 28px;
  height: 24px;
  background: #f8fafc;
  border: 1.2px double #1e293b; // 双线边框增加严谨感
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 6px;

  .math-text {
    font-family: "Times New Roman", serif;
    font-style: italic;
    font-weight: bold;
    font-size: 15px;
  }

  :deep(.compact-handle) {
    width: 5px !important;
    height: 5px !important;
    background: #ffffff !important;
    border: 1px solid #94a3b8 !important;
    border-radius: 50% !important;
    bottom: 2px !important;
  }
}
</style>