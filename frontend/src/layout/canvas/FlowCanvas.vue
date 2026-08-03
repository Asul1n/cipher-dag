<template>
  <div class="editor-main-container">

    <div 
      :id="canvasId" 
      class="canvas-wrapper" 
      @drop="handleDropToCanvas" 
      @dragover.prevent
    ></div>

    <transition name="el-zoom-in-top">
      <div v-if="analysisResult" class="floating-analysis-panel">
        <AnfResultPanel :data="analysisResult" @close="analysisResult = null" />
      </div>
    </transition>
    
    <RadialMenu 
      :visible="menuState.visible"
      :position="menuState.position"
      :type="menuState.target?.type || 'canvas'"
      @close="closeMenu"
      @action="handleMenuAction" 
    />
    
    <aside class="property-sidebar">
      <PropertyPanel />
    </aside>
  </div>
</template>

<script lang="ts">
export default {
  name: 'FlowCanvas' 
}
</script>

<script setup lang="ts">
import PropertyPanel from './PropertyPanel.vue'
import RadialMenu from './RadialMenu.vue'
import { useRadialMenu } from '@/composables/useRadialMenu'
import { onMounted } from 'vue'
import { useX6Graph } from '@/hooks/useX6Graph'
import { useCanvasInteraction } from '@/hooks/useCanvasInteraction'
import AnfResultPanel from '@/components/algebric/AnfResultPanel.vue'
import { useAnfAnalysis } from '@/composables/useAnfAnalysis'

const { analysisResult } = useAnfAnalysis() // 共享分析状态


const canvasId = 'cipher-x6-canvas'
// 底层 Hook：负责 X6 实例化与数据同步
const { graph, initGraph } = useX6Graph(canvasId)

// 逻辑提取 Hook：负责交互与业务逻辑
const { 
  menuState, closeMenu, 
  setupContextMenu, setupKeyboard, 
  handleMenuAction, handleDropToCanvas 
} = useCanvasInteraction(graph)


onMounted(() => {
  initGraph() // 1. 初始化 X6
  setupContextMenu() // 2. 注入右键逻辑
  setupKeyboard() // 3. 注入快捷键逻辑
})
</script>

<style lang="scss"scoped>
@use "@/styles/flow_canvas.scss" as *;
</style>