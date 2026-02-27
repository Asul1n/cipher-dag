<template>
  <div class="xor-node-compact">
    <div class="xor-symbol">
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
        <circle 
          cx="12" cy="12" r="10" 
          :stroke="colors.stroke" 
          :stroke-width="vars.lineWidth" 
          fill="transparent" 
        />
        <path 
          d="M6 12H18M12 6V18" 
          :stroke="colors.stroke" 
          :stroke-width="vars.lineWidth" 
        />
      </svg>
    </div>

    <Handle type="target" :position="Position.Top" id="in-l" class="compact-handle pos-120-left" />
    <Handle type="target" :position="Position.Top" id="in-r" class="compact-handle pos-120-right" />
    <Handle type="source" :position="Position.Bottom" id="out" class="compact-handle pos-bottom" />
  </div>
</template>

<script setup lang="ts">
import { Handle, Position } from '@vue-flow/core'

const vars = { lineWidth: 1.2 }
const colors = { stroke: '#1e293b' }
</script>

<style lang="scss" scoped>
.xor-node-compact {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;

  &:hover {
    .xor-symbol svg {
      circle, path { stroke: #2563eb; }
    }
  }
}

.xor-symbol {
  line-height: 0;
}

/* 极简 Handle 样式复用 */
:deep(.compact-handle) {
  width: 5px !important;
  height: 5px !important;
  background: #ffffff !important;
  border: 1px solid #94a3b8 !important;
  border-radius: 50% !important;
  min-width: 0;
  min-height: 0;
  z-index: 10;
  transition: all 0.1s;

  &:hover {
    background: #2563eb !important;
    border-color: #2563eb !important;
    transform: scale(1.2) translate(-50%, -50%);
  }

  /* 核心改动：利用百分比定位模拟 120 度分布 */
  
  /* 左上点：对应 120度 间隔中的一环 */
  &.pos-120-left {
    top: 13% !important;  /* 约 3px */
    left: 13% !important; /* 约 3px */
  }

  /* 右上点：对称分布 */
  &.pos-120-right {
    top: 13% !important;
    left: 87% !important;
  }

  /* 底部输出点：保持正中，距离圆心与上方一致 */
  &.pos-bottom {
    bottom: 2px !important; 
    left: 50% !important;
  }
}
</style>