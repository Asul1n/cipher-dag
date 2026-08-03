<template>
  <div class="x6-rotate-container">
    <span class="rotate-text">
      {{ direction === 'left' ? '≪' : '≫' }}{{ offset }}
    </span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useNodeData } from '@/hooks/useNodeData';
import type { Node } from '@antv/x6'

const props = defineProps<{ node: Node }>()

// 使用 Hook 获取具有响应性的数据对象
const nodeData = useNodeData(props.node)

// 下面的计算属性现在会随着 PropertyPanel 的修改实时更新了
const direction = computed(() => nodeData.value?.direction || 'left')
const offset = computed(() => nodeData.value?.offset || 1)
</script>

<style scoped>
.x6-rotate-container {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent; /* 关键：不要遮挡 X6 的 body */
  pointer-events: none;     /* 让点击穿透，保证拖拽流畅 */
  border: 1.2px solid #1e293b; 
  border-radius: 2px;
  box-sizing: border-box;
}

.rotate-text {
  font-family: 'Source Code Pro', monospace;
  font-weight: bold;
  font-size: 12px;
  color: #1e293b;
  line-height: 1;
  user-select: none;
}

/* 选中或悬停时的颜色联动 */
:deep(.x6-node-selected) .rotate-text {
  color: #2563eb;
}
</style>