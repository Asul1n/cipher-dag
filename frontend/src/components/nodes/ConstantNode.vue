<template>
  <div class="x6-const-container">
    <span class="const-val">0x{{ displayValue }}</span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useNodeData } from '@/hooks/useNodeData';
import type { Node } from '@antv/x6'

const props = defineProps<{ node: Node }>()

const nodeData = useNodeData(props.node)
const displayValue = computed(() => nodeData.value?.value || '00')
</script>

<style scoped>
.x6-const-container {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  /* 确保不遮挡 X6 渲染的背景色 */
  background: transparent; 
  pointer-events: none;
}

.const-val {
  font-family: 'Source Code Pro', 'Cascadia Code', monospace;
  font-size: 11px;
  font-weight: 600;
  color: #475569;
  line-height: 1;
  /* 禁止文字选中干扰拖拽 */
  user-select: none;
}

/* 当节点被选中时，文字颜色稍微加深 */
:deep(.x6-node-selected) .const-val {
  color: #1e293b;
}
</style>