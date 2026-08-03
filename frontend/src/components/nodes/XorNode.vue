<template>
  <div class="x6-node-content">
    <svg viewBox="0 0 24 24" class="node-svg">
      <circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.5" fill="none" />
      <path d="M7 12H17M12 7V17" stroke="currentColor" stroke-width="1.5" />
    </svg>
  </div>
</template>

<script setup lang="ts">
import type { Node } from '@antv/x6'
defineProps<{ node: Node }>()
</script>

<style scoped>
.x6-node-content {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #1e293b; /* 统一颜色控制 */
}
.node-svg {
  width: 80%; /* 留出一点内边距，防止贴边 */
  height: 80%;
}
</style>