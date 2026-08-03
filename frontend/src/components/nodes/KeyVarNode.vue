<template>
  <div class="x6-key-node-wrapper">
    <div class="inner-border">
      <span class="math-text">{{ displayName }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useNodeData } from '@/hooks/useNodeData';
import type { Node } from '@antv/x6'

const props = defineProps<{ node: Node }>()

const nodeData = useNodeData(props.node)
const displayName = computed(() => nodeData.value?.name || 'K')
</script>

<style lang="scss" scoped>
.x6-key-node-wrapper {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 2px; // 为内边框留出间距
  box-sizing: border-box;
  background: transparent;
  pointer-events: none;
}

.inner-border {
  width: 100%;
  height: 100%;
  border: 1px solid #1e293b; // 这是第二道线
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
}

.math-text {
  font-family: "Times New Roman", serif;
  font-style: italic;
  font-weight: bold;
  font-size: 14px;
  color: #1e293b;
}

/* 选中时双线同时变色 */
:deep(.x6-node-selected) {
  .inner-border { border-color: #2563eb; }
  .math-text { color: #2563eb; }
}
</style>