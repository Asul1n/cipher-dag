<template>
  <div class="var-node-compact" :class="mode">
    <span class="math-text">{{ name }}</span>
    <Handle :type="handleConfig.type" :position="handleConfig.pos" class="compact-handle" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { WorkflowNode } from '@/types/node-props'

const props = defineProps<WorkflowNode>()

const name = computed(() => props.data.props.name || 'X')
const mode = computed(() => props.data.props.mode || 'output')

const handleConfig = computed(() => ({
  type: (mode.value === 'input' ? 'target' : 'source') as any,
  pos: mode.value === 'input' ? Position.Top : Position.Bottom
}))
</script>

<style lang="scss" scoped>
.var-node-compact {
  position: relative; // 确保 Handle 相对于节点定位
  min-width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1.2px solid #1e293b;
  background: #fff;
  padding: 0 6px;

  &.input { border-style: dashed; }

  .math-text {
    font-family: "Times New Roman", serif;
    font-style: italic;
    font-weight: bold;
    font-size: 15px;
    color: #1e293b;
  }

  :deep(.compact-handle) {
    width: 6px !important; // 稍微增大一点方便连线
    height: 6px !important;
    background: #ffffff !important;
    border: 1px solid #94a3b8 !important;
    border-radius: 50% !important;
    left: 50% !important;
    transform: translateX(-50%) !important; // 水平绝对居中
    top: v-bind('mode === "input" ? "-3px" : "auto"'); 
    bottom: v-bind('mode === "output" ? "-3px" : "auto"');
  }
}
</style>