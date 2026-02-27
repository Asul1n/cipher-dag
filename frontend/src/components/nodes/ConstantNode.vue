<template>
  <div class="const-node-compact">
    <span class="const-val">0x{{ displayValue }}</span>
    <Handle type="source" :position="Position.Bottom" class="compact-handle pos-bottom" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { WorkflowNode } from '@/types/node-props'

const props = defineProps<WorkflowNode>()

// 将 value 改名为 displayValue 避免与原生属性冲突，并确保导出
const displayValue = computed(() => props.data.props.value ?? 'C')
</script>

<style lang="scss" scoped>
.const-node-compact {
  padding: 2px 6px;
  background: #f1f5f9;
  border: 1px solid #cbd5e1;
  border-radius: 2px;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 32px;
  height: 20px;

  .const-val {
    font-family: 'Source Code Pro', monospace;
    font-size: 11px;
    font-weight: 600;
    color: #475569;
    line-height: 1;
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