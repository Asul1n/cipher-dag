<template>
  <div class="editor-main-container">
    
    <div class="canvas-wrapper" @drop="handleDrop" @dragover="onDragOver">
      <VueFlow
        class="flow"
        :node-types="nodeTypeMap"
        v-model:nodes="nodeStore.nodes"
        v-model:edges="edgeStore.edges"
        v-model:selected-nodes="selectedNodeIds"
        v-model:selected-edges="selectedEdgeIds"
        @nodes-change="onNodesChange"
        @connect="onConnect"
        @node-click="onNodeClick"
        @node-context-menu="onNodeContextMenu"
        @edge-context-menu="onEdgeContextMenu"
        @pane-context-menu="onPaneContextMenu"
        @pane-click="handlePaneClick"
      >
        <Background />
      </VueFlow>

      <RadialMenu 
        :visible="menuState.visible"
        :position="menuState.position"
        :type="menuState.target?.type || 'canvas'"
        @close="closeMenu"
        @action="handleRadialAction"
      />
    </div>

    <aside class="property-sidebar">
      <PropertyPanel />
    </aside>
  </div>
</template>

<script setup lang="ts">
import { VueFlow, Handle, Position } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { nodeComponentMap } from '@/config/nodeComponentMap' 
import { useCanvasLogic } from '@/composables/useCanvasLogic'
import { useRadialMenu } from '@/composables/useRadialMenu'
import PropertyPanel from './PropertyPanel.vue'
import RadialMenu from './RadialMenu.vue'

const nodeTypeMap = nodeComponentMap

const {
  nodeStore, edgeStore,
  selectedNodeIds, selectedEdgeIds,
  onDragOver, handleDrop, onNodeClick, onNodesChange, onConnect,
  handlePaneClick,
  getHandlePos
} = useCanvasLogic()

const { 
  menuState, 
  onEdgeContextMenu, onNodeContextMenu, onPaneContextMenu, closeMenu,
  handleRadialAction, 
} = useRadialMenu()
</script>

<style lang="scss"scoped>
@use "@/styles/flow_canvas.scss" as *;
</style>