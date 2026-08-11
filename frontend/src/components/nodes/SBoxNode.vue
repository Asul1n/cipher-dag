<template>
  <div class="sbox-node-content" :class="validationClass">
    <svg viewBox="0 0 24 24" class="node-svg">
      <!-- 外框 -->
      <rect x="3" y="3" width="18" height="18" rx="2"
            :stroke="strokeColor" stroke-width="1.5" fill="none"/>

      <!-- 内部分割线 -->
      <line x1="3" y1="12" x2="21" y2="12"
            :stroke="strokeColor" stroke-width="0.5"/>
      <line x1="12" y1="3" x2="12" y2="21"
            :stroke="strokeColor" stroke-width="0.5"/>

      <!-- 替换箭头 -->
      <circle cx="8" cy="8" r="2" :fill="strokeColor"/>
      <circle cx="16" cy="16" r="2" :fill="strokeColor"/>
      <path d="M8 8 Q 12 12 15 15"
            :stroke="strokeColor" stroke-width="1.5" fill="none"/>
      <path d="M13 13 L16 16 L15 13"
            :stroke="strokeColor" stroke-width="1" fill="none"/>
    </svg>

    <!-- 状态指示器 -->
    <div v-if="configSummary" class="config-badge">
      {{ configSummary }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Node } from '@antv/x6'
import type { SBoxNodeData } from '@/types/sbox'
import { getPresetDisplayName } from '@/types/sbox'

const props = defineProps<{ node: Node }>()

// 从节点数据中提取配置
const nodeData = computed(() => {
  const data = props.node.getData() as SBoxNodeData
  return data || {}
})

// 验证状态类
const validationClass = computed(() => {
  const status = nodeData.value.validationStatus
  if (!status) return ''
  return status.valid ? 'valid' : 'invalid'
})

// 描边颜色
const strokeColor = computed(() => {
  const status = nodeData.value.validationStatus
  if (!status) return '#64748b'
  return status.valid ? '#10b981' : '#ef4444'
})

// 配置摘要
const configSummary = computed(() => {
  const { sboxType, presetName, bitwidth } = nodeData.value

  if (sboxType === 'preset' && presetName) {
    return getPresetDisplayName(presetName)
  } else if (sboxType === 'custom') {
    return `${bitwidth}-bit`
  }

  return null
})
</script>

<style scoped>
.sbox-node-content {
  width: 100%;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
}

.node-svg {
  width: 80%;
  height: 80%;
}

.valid .node-svg {
  filter: drop-shadow(0 0 4px rgba(16, 185, 129, 0.3));
}

.invalid .node-svg {
  filter: drop-shadow(0 0 4px rgba(239, 68, 68, 0.3));
}

.config-badge {
  position: absolute;
  bottom: -18px;
  left: 50%;
  transform: translateX(-50%);
  font-size: 9px;
  font-weight: 600;
  color: #64748b;
  background: #f1f5f9;
  padding: 2px 6px;
  border-radius: 4px;
  white-space: nowrap;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
</style>