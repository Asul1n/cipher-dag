<template>
  <div class="editor-main-container">

    <div
      :id="canvasId"
      class="canvas-wrapper"
      @drop="handleDropToCanvas"
      @dragover.prevent
    ></div>

    <!-- 差分值徽标覆盖层（position:fixed，配合 graph.localToClient 定位） -->
    <div ref="markOverlay" class="path-mark-overlay"></div>

    <transition name="el-zoom-in-top">
      <div v-if="analysisResult" class="floating-analysis-panel">
        <AnfResultPanel :data="analysisResult" @close="analysisResult = null" />
      </div>
    </transition>

    <PathMarkToolbar
      v-if="pathVizStore.visible"
      :store="pathVizStore"
      @close="pathVizStore.close()"
    />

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
import { ref } from 'vue'
import PathMarkToolbar from '@/components/path/PathMarkToolbar.vue'
import { usePathVisualization } from '@/composables/usePathVisualization'
import { usePathVizStore } from '@/stores/usePathVizStore'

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

const pathVizStore = usePathVizStore() // 图可视化状态（模板直接用响应式 store）
const markOverlay = ref<HTMLElement | null>(null) // 差分值徽标覆盖层

onMounted(() => {
  initGraph() // 1. 初始化 X6
  setupContextMenu() // 2. 注入右键逻辑
  setupKeyboard() // 3. 注入快捷键逻辑
  usePathVisualization(graph, markOverlay) // 4. 挂载图可视化（graph.value 已就绪）
})
</script>

<style lang="scss"scoped>
@use "@/styles/flow_canvas.scss" as *;

.path-mark-overlay {
  position: fixed;
  top: 0;
  left: 0;
  z-index: 40;
  pointer-events: none;
}
</style>