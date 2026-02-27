<template>
  <div class="mod-add-node-compact">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
      <rect 
        x="2" y="2" width="20" height="20" 
        :stroke="colors.stroke" 
        :stroke-width="vars.lineWidth" 
      />
      <path 
        d="M7 12H17M12 7V17" 
        :stroke="colors.stroke" 
        :stroke-width="vars.lineWidth" 
      />
    </svg>

    <Handle type="target" :position="Position.Top" id="in-l" class="compact-handle pos-top-l" />
    <Handle type="target" :position="Position.Top" id="in-r" class="compact-handle pos-top-r" />
    <Handle type="source" :position="Position.Bottom" id="out" class="compact-handle pos-bottom" />
  </div>
</template>

<script setup lang="ts">
import { Handle, Position } from '@vue-flow/core'

// 定义模板需要的变量
const vars = { lineWidth: 1.2 }
const colors = { stroke: '#1e293b' }
</script>

<style lang="scss" scoped>
.mod-add-node-compact {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;

  &:hover {
    svg rect, svg path {
      stroke: #2563eb;
    }
  }
}

/* 统一的紧凑 Handle 定位逻辑 */
:deep(.compact-handle) {
  width: 5px !important;
  height: 5px !important;
  background: #ffffff !important;
  border: 1px solid #94a3b8 !important;
  border-radius: 50% !important;
  z-index: 10;

  &.pos-top-l { 
    top: 2px !important; 
    left: 25% !important; 
  }
  &.pos-top-r { 
    top: 2px !important; 
    left: 75% !important; 
  }
  &.pos-bottom { 
    bottom: 2px !important; 
  }
}
</style>