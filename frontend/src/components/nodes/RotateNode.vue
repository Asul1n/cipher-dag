<template>
  <div class="rotate-node-compact">
    <div class="rotate-body">
      <svg width="32" height="24" viewBox="0 0 32 24" fill="none">
        <rect 
          x="1" y="1" width="30" height="22" 
          :stroke="colors.stroke" 
          :stroke-width="vars.lineWidth" 
          fill="white" 
        />
        <text 
          x="16" y="16" 
          text-anchor="middle" 
          :fill="colors.stroke" 
          font-family="'Source Code Pro', monospace" 
          font-weight="bold" 
          font-size="11"
        >
          {{ direction === 'left' ? '≪' : '≫' }}{{ offset }}
        </text>
      </svg>
    </div>

    <Handle type="target" :position="Position.Top" id="in" class="compact-handle pos-top" />
    <Handle type="source" :position="Position.Bottom" id="out" class="compact-handle pos-bottom" />
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import type { WorkflowNode } from '@/types/node-props'

const props = defineProps<WorkflowNode>()

// 确保从 props 中提取变量并导出给模板使用
const direction = computed(() => props.data.props?.direction || 'left')
const offset = computed(() => props.data.props?.offset || 1)

const vars = { lineWidth: 1.2 }
const colors = { stroke: '#1e293b' }
</script>

<style lang="scss" scoped>
.rotate-node-compact {
  width: 32px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;

  &:hover {
    .rotate-body svg {
      rect { stroke: #2563eb; }
      text { fill: #2563eb; }
    }
  }
}

.rotate-body {
  line-height: 0;
}

/* 统一的圆点 Handle 样式 */
:deep(.compact-handle) {
  width: 5px !important;
  height: 5px !important;
  background: #ffffff !important;
  border: 1px solid #94a3b8 !important;
  border-radius: 50% !important;
  z-index: 10;
  transition: all 0.1s;

  &:hover {
    background: #2563eb !important;
    border-color: #2563eb !important;
    transform: scale(1.2) translate(-50%, -50%);
  }

  /* 贴合方框边缘 */
  &.pos-top { 
    top: 1px !important; 
  }
  &.pos-bottom { 
    bottom: 1px !important; 
  }
}
</style>