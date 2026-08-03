<template>
  <div v-if="visible" class="radial-context-mask" @mousedown.self="$emit('close')" @contextmenu.prevent>
    <div class="radial-wrapper" :style="{ left: position.x + 'px', top: position.y + 'px' }">
      
      <div class="menu-center" @click="$emit('close')">
        <span class="center-text">CLOSE</span>
      </div>

      <div 
        v-for="(item, index) in activeItems" 
        :key="item.action"
        class="menu-item-slot"
        :style="getItemPos(index, activeItems.length)"
        @click="handleAction(item.action)"
      >
        <div class="item-circle">
          <el-icon class="item-icon"><component :is="item.icon" /></el-icon>
        </div>
        <span class="item-label">{{ item.label }}</span>
      </div>
      
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Delete, Camera, Connection, Refresh, Plus, Setting, Download } from '@element-plus/icons-vue'

const props = defineProps<{
  visible: boolean
  position: { x: number; y: number }
  type: 'node' | 'edge' | 'canvas'
}>()

const emit = defineEmits(['close', 'action'])

// 菜单配置表
const menuConfigs = {
  node: [
    { label: 'DELETE', icon: Delete, action: 'delete' },
    { label: 'SYNC_BIT', icon: Refresh, action: 'sync-params' },
    { label: 'SNAPSHOT', icon: Camera, action: 'snapshot' },
    { label: 'EXTEND', icon: Plus, action: 'extend' }
  ],
  edge: [
    { label: 'REMOVE', icon: Connection, action: 'delete' },
    { label: 'SNAPSHOT', icon: Camera, action: 'snapshot' }
  ],
  canvas: [
    { label: 'NEW_FLOW', icon: Plus, action: 'new' },
    { label: 'SNAPSHOT', icon: Camera, action: 'snapshot' },
    { label: 'SETTINGS', icon: Setting, action: 'config' },
    { label: 'EXPORT_GRAPH', icon: Download, action: 'export-graph' },
    { label: 'EXPORT_ANF', icon: Download, action: 'export-anf' }
  ]
}

const activeItems = computed(() => menuConfigs[props.type] || menuConfigs.canvas)

const getItemPos = (index: number, total: number) => {
  const radius = 90 // 固定半径，不再变动
  const angle = (index * (360 / total)) - 90 // 从正上方开始分布
  const x = Math.cos(angle * Math.PI / 180) * radius
  const y = Math.sin(angle * Math.PI / 180) * radius
  return {
    transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`
  }
}

const handleAction = (action: string) => {
  emit('action', action)
}
</script>

<style lang="scss" scoped>
@use "@/styles/radial_menu.scss" as *;
</style>