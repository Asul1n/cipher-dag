<template>
  <div class="x6-var-content">
    <span class="math-text">{{ name }}</span>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useNodeData } from '@/hooks/useNodeData';
import type { Node } from '@antv/x6'

const props = defineProps<{ node: Node }>()

const nodeData = useNodeData(props.node)
const name = computed(() => nodeData.value?.name || 'X')
</script>

<style scoped>
.x6-var-content {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}
.math-text {
  font-family: "Times New Roman", serif;
  font-style: italic;
  font-weight: bold;
  font-size: 14px;
}
</style>