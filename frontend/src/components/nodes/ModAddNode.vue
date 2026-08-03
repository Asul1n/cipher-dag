<template>
  <div class="x6-modadd-symbol">
    <svg viewBox="0 0 24 24" class="plus-icon">
      <path 
        d="M6 12H18M12 6V18" 
        stroke="currentColor" 
        stroke-width="2" 
        stroke-linecap="round"
      />
    </svg>
  </div>
</template>

<script setup lang="ts">
import type { Node } from '@antv/x6'
// 接收 X6 注入的 node 实例（即使暂时没用到，也建议声明）
defineProps<{ node: Node }>()
</script>

<style scoped>
.x6-modadd-symbol {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  color: #1e293b; /* 这里控制 + 号的颜色 */
  pointer-events: none;
  border: 1.2px solid #1e293b;
  border-radius: 2px;
  box-sizing: border-box;
}

.plus-icon {
  width: 60%;  /* 加号占容器宽度的 60%，留出呼吸感 */
  height: 60%;
}

/* 节点被选中时，让加号也跟着变色（可选） */
:deep(.x6-node-selected) .x6-modadd-symbol {
  color: #2563eb;
}
</style>