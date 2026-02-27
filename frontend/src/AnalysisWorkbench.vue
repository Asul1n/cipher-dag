<template>
  <div class="layout">
    <EditorSidebar />

    <main class="canvas-area">
      <EditorOverlays />

      <EditorCanvas />

      <!-- <ContextMenu />
      <SnapshotPanel v-if="ui.showSnapshotPanel" /> -->
    </main>

    <!-- <PropertyPanel v-if="ui.selectedNode && ui.showPropPanel" /> -->
  </div>
</template>

<script setup lang="ts">
import WorkbenchSidebar from './layout/WorkbenchSidebar.vue';
import FlowCanvas from './layout/canvas/FlowCanvas.vue';

</script>